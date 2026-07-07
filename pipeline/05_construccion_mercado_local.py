"""Agrega el microdato REEM al grano canton por clase CIIU y anio."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import csv
from collections import Counter
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from pipeline.common.config import (
    REEM_RUTA_INTERNA_EMPRESAS_2012_2024,
    REEM_RUTA_INTERNA_EMPRESAS_2025,
    REEM_SEPARADOR,
)
from pipeline.common.db import get_connection
from pipeline.common.reem_extract import abrir_csv_empresas_texto


@dataclass
class Acumulado:
    codigo_provincia: str
    provincia: str
    canton: str
    ventas_totales: Decimal = Decimal(0)
    personal_ocupado: Decimal = Decimal(0)
    empresas_activas: set[str] = field(default_factory=set)


def numero(valor: str) -> Decimal:
    valor = valor.strip()
    if not valor:
        return Decimal(0)
    try:
        return Decimal(valor.replace(",", "."))
    except InvalidOperation as error:
        raise ValueError(f"valor numerico REEM invalido: {valor!r}") from error


def agregar_archivo(
    ruta: tuple[str, str, str],
    anios: set[int],
    acumulados: dict[tuple[str, str, int], Acumulado],
    situaciones: Counter[str],
    codigos_ciiu_validos: set[str],
    descartados: Counter[str],
) -> None:
    with abrir_csv_empresas_texto(ruta) as archivo:
        for fila in csv.DictReader(archivo, delimiter=REEM_SEPARADOR):
            anio_texto = fila["anio"].strip()
            if not anio_texto or int(anio_texto) not in anios:
                continue
            anio = int(anio_texto)
            situacion = fila["situacion"].strip()
            situaciones[situacion] += 1
            codigo_canton = fila["codigo_canton"].strip()
            codigo_ciiu = fila["codigo_clase"].strip()
            if codigo_ciiu not in codigos_ciiu_validos:
                descartados[codigo_ciiu or "(vacio)"] += 1
                continue
            codigo_provincia = fila["codigo_provincia"].strip()
            provincia = fila["provincia"].strip()
            canton = fila["canton"].strip()
            if not all((codigo_canton, codigo_ciiu, codigo_provincia, provincia, canton)):
                continue
            clave = (codigo_canton, codigo_ciiu, anio)
            acumulado = acumulados.get(clave)
            if acumulado is None:
                acumulado = acumulados[clave] = Acumulado(codigo_provincia, provincia, canton)
            acumulado.ventas_totales += numero(fila["ventas_totales"])
            # empleo_equiv tiene mayor cobertura conceptual: personas equivalentes a jornada completa.
            acumulado.personal_ocupado += numero(fila["empleo_equiv"])
            if situacion == "1":
                acumulado.empresas_activas.add(fila["id_empresa"].strip())


def ejecutar() -> None:
    acumulados: dict[tuple[str, str, int], Acumulado] = {}
    situaciones: Counter[str] = Counter()
    descartados: Counter[str] = Counter()
    with get_connection() as conn:
        codigos_ciiu_validos = {fila[0] for fila in conn.execute("SELECT codigo_ciiu FROM catalogo_ciiu")}
    agregar_archivo(
        REEM_RUTA_INTERNA_EMPRESAS_2012_2024,
        {2021, 2022, 2023, 2024},
        acumulados,
        situaciones,
        codigos_ciiu_validos,
        descartados,
    )
    agregar_archivo(
        REEM_RUTA_INTERNA_EMPRESAS_2025,
        {2025},
        acumulados,
        situaciones,
        codigos_ciiu_validos,
        descartados,
    )
    print(f"Valores observados de situacion: {dict(sorted(situaciones.items()))}")
    print(f"Filas descartadas por CIIU sin descripcion: {dict(sorted(descartados.items()))}")

    filas = []
    por_anio: Counter[int] = Counter()
    for (codigo_canton, codigo_ciiu, anio), dato in acumulados.items():
        filas.append(
            (
                dato.codigo_provincia,
                dato.provincia,
                codigo_canton,
                dato.canton,
                codigo_ciiu,
                anio,
                len(dato.empresas_activas),
                dato.ventas_totales,
                int(dato.personal_ocupado.quantize(Decimal("1"), rounding=ROUND_HALF_UP)),
                anio == 2025,
            )
        )
        por_anio[anio] += 1

    consulta = """INSERT INTO mercado_local
        (codigo_provincia, provincia, codigo_canton, canton, codigo_ciiu, anio,
         numero_empresas_activas, ventas_totales, personal_ocupado, es_provisional, fuente)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'REEM')
        ON CONFLICT (codigo_canton, codigo_ciiu, anio) DO UPDATE SET
            codigo_provincia = EXCLUDED.codigo_provincia,
            provincia = EXCLUDED.provincia,
            canton = EXCLUDED.canton,
            numero_empresas_activas = EXCLUDED.numero_empresas_activas,
            ventas_totales = EXCLUDED.ventas_totales,
            personal_ocupado = EXCLUDED.personal_ocupado,
            es_provisional = EXCLUDED.es_provisional,
            fuente = EXCLUDED.fuente,
            fecha_carga = now()"""
    with get_connection() as conn, conn.cursor() as cursor:
        for inicio in range(0, len(filas), 5000):
            cursor.executemany(consulta, filas[inicio : inicio + 5000])
        conn.commit()
    print(f"Filas insertadas/actualizadas: {len(filas)}")
    for anio, cantidad in sorted(por_anio.items()):
        print(f"  {anio}: {cantidad}")


if __name__ == "__main__":
    ejecutar()
