"""Descarga y registra los datasets SRI publicados en el portal CKAN."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import re
from datetime import datetime, timezone
from urllib.parse import urlparse

import requests

from pipeline.common.config import (
    CKAN_BASE_URL,
    CKAN_ORGANIZATION,
    SRI_ANIOS,
    SRI_DATASETS_EN_ALCANCE,
    SRI_DOWNLOAD_HOSTS_PERMITIDOS,
)
from pipeline.common.db import get_connection, registrar_ingesta
from pipeline.common.io_utils import (
    descargar_archivo,
    registrar_manifest,
    sha256_de_archivo,
    snapshot_dir,
)


PATRON_ANIO = re.compile(r"\b(20\d{2})\b")
CARACTERES_INVALIDOS = re.compile(r'[<>:"/\\|?*\x00-\x1f]')


def extraer_anio(paquete: dict) -> int | None:
    for campo in (paquete.get("title"), paquete.get("name")):
        for coincidencia in PATRON_ANIO.finditer(campo or ""):
            anio = int(coincidencia.group(1))
            if anio in SRI_ANIOS:
                return anio
    return None


def buscar_paquetes(dataset: dict) -> list[tuple[dict, int]]:
    respuesta = requests.get(
        f"{CKAN_BASE_URL}/api/3/action/package_search",
        params={"q": dataset["busqueda"], "rows": 100},
        timeout=60,
    )
    respuesta.raise_for_status()
    contenido = respuesta.json()
    if not contenido.get("success"):
        raise RuntimeError("CKAN devolvió success=false")

    encontrados = []
    for paquete in contenido.get("result", {}).get("results", []):
        organizacion = (paquete.get("organization") or {}).get("name")
        anio = extraer_anio(paquete)
        if organizacion == CKAN_ORGANIZATION and anio is not None:
            encontrados.append((paquete, anio))
    return encontrados


def extension_recurso(recurso: dict) -> str:
    formato = str(recurso.get("format") or "").strip().lower().lstrip(".")
    if formato:
        return CARACTERES_INVALIDOS.sub("_", formato)
    sufijo = Path(urlparse(recurso.get("url") or "").path).suffix.lower().lstrip(".")
    return CARACTERES_INVALIDOS.sub("_", sufijo or "bin")


def nombre_recurso(recurso: dict) -> str:
    nombre = str(recurso.get("name") or recurso.get("id") or "recurso").strip()
    return CARACTERES_INVALIDOS.sub("_", nombre).rstrip(". ") or "recurso"


def ejecutar() -> int:
    descargados = 0
    omitidos = 0
    fallidos = 0
    datasets_sin_paquetes = 0

    with get_connection() as conn:
        for dataset in SRI_DATASETS_EN_ALCANCE:
            try:
                paquetes = buscar_paquetes(dataset)
            except Exception as error:
                print(f"ADVERTENCIA: no se pudo buscar {dataset['clave']}: {error}")
                paquetes = []

            if not paquetes:
                datasets_sin_paquetes += 1
                print(f"ADVERTENCIA: no se encontraron paquetes para {dataset['clave']}")
                continue

            carpeta_snapshot = snapshot_dir(dataset["carpeta_raw"])
            patron_recurso = dataset.get("patron_recurso")
            recurso_esperado_por_anio = {
                anio: patron_recurso is None for _, anio in paquetes
            }
            for paquete, anio in paquetes:
                for recurso in paquete.get("resources") or []:
                    if patron_recurso and re.search(patron_recurso, str(recurso.get("name") or "")):
                        recurso_esperado_por_anio[anio] = True
                    url = str(recurso.get("url") or "").strip()
                    formato = str(recurso.get("format") or "").strip()
                    if not url and not formato:
                        continue
                    if not url:
                        print(f"ADVERTENCIA: recurso sin URL en {paquete.get('name', 'paquete desconocido')}")
                        fallidos += 1
                        continue

                    host = (urlparse(url).hostname or "").lower()
                    if host not in SRI_DOWNLOAD_HOSTS_PERMITIDOS:
                        print(f"ADVERTENCIA: host de descarga no esperado: {host or '(vacío)'} ({url})")

                    archivo = (
                        f"{dataset['clave']}_{anio}_{nombre_recurso(recurso)}."
                        f"{extension_recurso(recurso)}"
                    )
                    destino = carpeta_snapshot / archivo
                    if destino.exists():
                        print(f"{destino}: ya existe, se omite")
                        omitidos += 1
                        continue

                    try:
                        descargar_archivo(url, destino)
                        hash_archivo = sha256_de_archivo(destino)
                        ruta_archivo = str(destino)
                        entrada = {
                            "fuente": "SRI",
                            "dataset": dataset["clave"],
                            "periodo": str(anio),
                            "url_origen": url,
                            "ruta_archivo_crudo": ruta_archivo,
                            "hash_archivo": hash_archivo,
                            "fecha_descarga": datetime.now(timezone.utc).isoformat(),
                        }
                        registrar_manifest(carpeta_snapshot, entrada)
                        registrar_ingesta(
                            conn,
                            fuente="SRI",
                            dataset=dataset["clave"],
                            periodo=str(anio),
                            url_origen=url,
                            ruta_archivo_crudo=ruta_archivo,
                            hash_archivo=hash_archivo,
                        )
                        descargados += 1
                        print(f"Descargado: {destino}")
                    except Exception as error:
                        fallidos += 1
                        if destino.exists() and destino.stat().st_size == 0:
                            destino.unlink()
                        print(f"ERROR al procesar {url}: {error}")
            for anio, encontrado in sorted(recurso_esperado_por_anio.items()):
                if not encontrado:
                    print(
                        "ADVERTENCIA: no se encontró un recurso que matchee el patrón "
                        f"esperado para {dataset['clave']} año {anio} — revisar manualmente"
                    )

    print(
        "Resumen: "
        f"datasets procesados={len(SRI_DATASETS_EN_ALCANCE)}, "
        f"recursos descargados={descargados}, "
        f"recursos omitidos={omitidos}, "
        f"recursos fallidos={fallidos}"
    )
    return 1 if datasets_sin_paquetes == len(SRI_DATASETS_EN_ALCANCE) else 0


if __name__ == "__main__":
    sys.exit(ejecutar())
