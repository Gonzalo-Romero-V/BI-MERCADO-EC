"""Verifica el estado publicado de las fuentes sin descargar sus datos pesados."""
from __future__ import annotations

import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import requests

from pipeline.common.config import (
    CKAN_BASE_URL,
    CKAN_ORGANIZATION,
    REEM_ANIOS,
    REEM_SOURCE_PAGES,
    SRI_DATASETS_EN_ALCANCE,
)
from pipeline.common.db import get_connection


PATRON_ANIO = re.compile(r"\b(20\d{2})\b")
PATRON_TITULO = re.compile(r"<title[^>]*>(.*?)</title>", re.IGNORECASE | re.DOTALL)
PATRON_ESTADO = re.compile(r"\b(definitivo|provisional)\b", re.IGNORECASE)


def estados_reem_del_titulo(titulo: str) -> dict[int, str]:
    """Asocia cada anio con la primera palabra de estado en los 30 caracteres siguientes."""
    estados: dict[int, str] = {}
    for coincidencia in PATRON_ANIO.finditer(titulo):
        ventana = titulo[coincidencia.end() : coincidencia.end() + 31]
        estado = PATRON_ESTADO.search(ventana)
        if estado:
            estados[int(coincidencia.group(1))] = (
                "consolidado" if estado.group(1).lower() == "definitivo" else "provisional"
            )
    return estados


def insertar_alerta(cursor, severidad: str, fuente: str, periodo: str | None, descripcion: str) -> None:
    cursor.execute(
        """INSERT INTO alertas_calidad (severidad, fuente, periodo, descripcion)
           VALUES (%s, %s, %s, %s)""",
        (severidad, fuente, periodo, descripcion),
    )


def verificar_reem(session: requests.Session, cursor) -> tuple[int, list[str], list[int]]:
    actualizadas = 0
    alertas: list[str] = []
    cambios: list[int] = []
    anios_identificados: set[int] = set()

    for pagina in REEM_SOURCE_PAGES:
        url = pagina["url"]
        try:
            respuesta = session.get(url, timeout=45)
            respuesta.raise_for_status()
            coincidencia = PATRON_TITULO.search(respuesta.text)
            titulo = re.sub(r"\s+", " ", coincidencia.group(1)).strip() if coincidencia else ""
            estados = estados_reem_del_titulo(titulo)
            print(f"REEM {pagina['periodo']}: titulo={titulo!r}")
            if not estados:
                descripcion = f"No se pudo determinar el estado REEM desde el titulo de {url}."
                insertar_alerta(cursor, "advertencia", "INEC-REEM", pagina["periodo"], descripcion)
                alertas.append(descripcion)
                continue
            for anio, estado in sorted(estados.items()):
                anterior = cursor.execute(
                    "SELECT estado FROM estado_fuentes WHERE fuente = 'INEC-REEM' AND periodo = %s",
                    (str(anio),),
                ).fetchone()
                cambio = anterior is not None and anterior[0] == "provisional" and estado == "consolidado"
                cursor.execute(
                    """INSERT INTO estado_fuentes
                           (fuente, periodo, estado, url_origen, fecha_verificacion,
                            fecha_ultimo_cambio_estado)
                       VALUES ('INEC-REEM', %s, %s, %s, now(), CASE WHEN %s THEN now() END)
                       ON CONFLICT (fuente, periodo) DO UPDATE SET
                           estado = EXCLUDED.estado,
                           url_origen = EXCLUDED.url_origen,
                           fecha_verificacion = now(),
                           fecha_ultimo_cambio_estado = CASE
                               WHEN %s THEN now()
                               ELSE estado_fuentes.fecha_ultimo_cambio_estado
                           END""",
                    (str(anio), estado, url, cambio, cambio),
                )
                actualizadas += 1
                anios_identificados.add(anio)
                print(f"  REEM {anio}: {estado}")
                if cambio:
                    descripcion = (
                        f"REEM {anio} paso de provisional a consolidado, conviene re-ingerir."
                    )
                    insertar_alerta(cursor, "info", "INEC-REEM", str(anio), descripcion)
                    alertas.append(descripcion)
                    cambios.append(anio)
        except Exception as exc:
            descripcion = f"No se pudo verificar el estado REEM en {url}: {exc}"
            insertar_alerta(cursor, "advertencia", "INEC-REEM", pagina["periodo"], descripcion)
            alertas.append(descripcion)
            print(f"REEM {pagina['periodo']}: ERROR: {exc}")

    for anio in sorted(set(REEM_ANIOS) - anios_identificados):
        descripcion = f"No se pudo determinar el estado de REEM {anio}: no aparecio en ningun titulo."
        insertar_alerta(cursor, "advertencia", "INEC-REEM", str(anio), descripcion)
        alertas.append(descripcion)
    return actualizadas, alertas, cambios


def verificar_sri(session: requests.Session, cursor) -> tuple[int, list[str]]:
    actualizadas = 0
    alertas: list[str] = []
    for dataset in SRI_DATASETS_EN_ALCANCE:
        clave = dataset["clave"]
        try:
            respuesta = session.get(
                f"{CKAN_BASE_URL}/api/3/action/package_search",
                params={"q": dataset["busqueda"], "rows": 100},
                timeout=45,
            )
            respuesta.raise_for_status()
            paquetes = respuesta.json()["result"]["results"]
            candidatos: list[tuple[int, dict]] = []
            for paquete in paquetes:
                organizacion = paquete.get("organization") or {}
                if organizacion.get("name") != CKAN_ORGANIZATION:
                    continue
                texto = f"{paquete.get('title', '')} {paquete.get('name', '')}"
                candidatos.extend((int(anio), paquete) for anio in PATRON_ANIO.findall(texto))
            if not candidatos:
                descripcion = f"No se encontro ningun periodo SRI en el portal para {clave}."
                insertar_alerta(cursor, "advertencia", f"SRI-{clave}", None, descripcion)
                alertas.append(descripcion)
                print(f"SRI {clave}: sin periodos detectables")
                continue
            anio_portal = max(anio for anio, _ in candidatos)
            paquetes_maximos = [p for anio, p in candidatos if anio == anio_portal]
            texto_paquetes = " ".join(
                f"{p.get('title', '')} {p.get('notes', '')}" for p in paquetes_maximos
            )
            estado = "provisional" if re.search(r"\bprovisional\b", texto_paquetes, re.I) else "desconocido"
            anios_ingeridos = []
            for (periodo,) in cursor.execute(
                "SELECT periodo FROM registro_ingesta WHERE dataset = %s", (clave,)
            ).fetchall():
                anios_ingeridos.extend(int(anio) for anio in PATRON_ANIO.findall(periodo or ""))
            anio_ingerido = max(anios_ingeridos, default=None)
            url = paquetes_maximos[0].get("url") or f"{CKAN_BASE_URL}/dataset/{paquetes_maximos[0].get('name', '')}"
            cursor.execute(
                """INSERT INTO estado_fuentes
                       (fuente, periodo, estado, url_origen, fecha_verificacion)
                   VALUES (%s, %s, %s, %s, now())
                   ON CONFLICT (fuente, periodo) DO UPDATE SET
                       estado = EXCLUDED.estado,
                       url_origen = EXCLUDED.url_origen,
                       fecha_verificacion = now()""",
                (f"SRI-{clave}", str(anio_portal), estado, url),
            )
            actualizadas += 1
            print(f"SRI {clave}: portal={anio_portal}, ingerido={anio_ingerido}, estado={estado}")
            if anio_ingerido is None or anio_portal > anio_ingerido:
                descripcion = (
                    f"Hay un periodo mas reciente disponible para {clave}: {anio_portal}, "
                    "no ingerido todavia."
                )
                insertar_alerta(cursor, "info", f"SRI-{clave}", str(anio_portal), descripcion)
                alertas.append(descripcion)
        except Exception as exc:
            descripcion = f"No se pudo verificar el portal SRI para {clave}: {exc}"
            insertar_alerta(cursor, "advertencia", f"SRI-{clave}", None, descripcion)
            alertas.append(descripcion)
            print(f"SRI {clave}: ERROR: {exc}")
    return actualizadas, alertas


def ejecutar() -> None:
    session = requests.Session()
    session.headers.update({"User-Agent": "INEC-SRI-BI/1.0 verificacion-fuentes"})
    with get_connection() as conn, conn.cursor() as cursor:
        reem_actualizadas, alertas_reem, cambios = verificar_reem(session, cursor)
        sri_actualizadas, alertas_sri = verificar_sri(session, cursor)
        conn.commit()

    alertas = alertas_reem + alertas_sri
    print("\nResumen:")
    print(f"Filas de estado_fuentes insertadas/actualizadas: {reem_actualizadas + sri_actualizadas}")
    print(f"Alertas_calidad nuevas: {len(alertas)}")
    for descripcion in alertas:
        print(f"  - {descripcion}")
    if cambios:
        print("Cambios provisional->consolidado: " + ", ".join(f"REEM {anio}" for anio in cambios))
    else:
        print("Cambios provisional->consolidado: ninguno")


if __name__ == "__main__":
    ejecutar()
