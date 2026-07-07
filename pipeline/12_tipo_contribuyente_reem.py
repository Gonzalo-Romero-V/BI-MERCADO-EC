"""Agrega el microdato REEM por canton, clase CIIU, anio y tipo de contribuyente."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import csv
from collections import Counter
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from importlib import import_module

from pipeline.common.config import (
    REEM_RUTA_INTERNA_EMPRESAS_2012_2024,
    REEM_RUTA_INTERNA_EMPRESAS_2025,
    REEM_SEPARADOR,
)
from pipeline.common.db import get_connection
from pipeline.common.reem_extract import abrir_csv_empresas_texto

numero = import_module("pipeline.05_construccion_mercado_local").numero


TIPOS_CONTRIBUYENTE = {
    "1": "PERSONAS NATURALES",
    "2": "SOCIEDADES",
}


@dataclass
class Acumulado:
    codigo_provincia: str
    ventas_totales: Decimal = Decimal(0)
    personal_ocupado: Decimal = Decimal(0)
    empresas_activas: set[str] = field(default_factory=set)


def agregar_archivo(
    ruta: tuple[str, str, str],
    anios: set[int],
    acumulados: dict[tuple[str, str, int, str], Acumulado],
    codigos_ciiu_validos: set[str],
    tipos_inesperados: Counter[str],
) -> None:
    """Lee un CSV en streaming y acumula las filas que pertenecen al universo de mercado_local."""
    with abrir_csv_empresas_texto(ruta) as archivo:
        for fila in csv.DictReader(archivo, delimiter=REEM_SEPARADOR):
            anio_texto = fila["anio"].strip()
            if not anio_texto or int(anio_texto) not in anios:
                continue
            codigo_ciiu = fila["codigo_clase"].strip()
            if codigo_ciiu not in codigos_ciiu_validos:
                continue
            codigo_canton = fila["codigo_canton"].strip()
            codigo_provincia = fila["codigo_provincia"].strip()
            provincia = fila["provincia"].strip()
            canton = fila["canton"].strip()
            if not all((codigo_canton, codigo_ciiu, codigo_provincia, provincia, canton)):
                continue

            unidad_legal_tipo = fila["unidad_legal_tipo"].strip()
            tipo_contribuyente = TIPOS_CONTRIBUYENTE.get(unidad_legal_tipo)
            if tipo_contribuyente is None:
                tipos_inesperados[unidad_legal_tipo or "(vacio)"] += 1
                continue

            clave = (codigo_canton, codigo_ciiu, int(anio_texto), tipo_contribuyente)
            acumulado = acumulados.get(clave)
            if acumulado is None:
                acumulado = acumulados[clave] = Acumulado(codigo_provincia)
            acumulado.ventas_totales += numero(fila["ventas_totales"])
            acumulado.personal_ocupado += numero(fila["empleo_equiv"])
            # Mismo criterio de empresa activa que 05_construccion_mercado_local.py.
            if fila["situacion"].strip() == "1":
                acumulado.empresas_activas.add(fila["id_empresa"].strip())


def ejecutar() -> None:
    acumulados: dict[tuple[str, str, int, str], Acumulado] = {}
    tipos_inesperados: Counter[str] = Counter()
    with get_connection() as conn:
        codigos_ciiu_validos = {
            fila[0] for fila in conn.execute("SELECT codigo_ciiu FROM catalogo_ciiu")
        }

    agregar_archivo(
        REEM_RUTA_INTERNA_EMPRESAS_2012_2024,
        {2021, 2022, 2023, 2024},
        acumulados,
        codigos_ciiu_validos,
        tipos_inesperados,
    )
    agregar_archivo(
        REEM_RUTA_INTERNA_EMPRESAS_2025,
        {2025},
        acumulados,
        codigos_ciiu_validos,
        tipos_inesperados,
    )

    filas = [
        (
            dato.codigo_provincia,
            codigo_canton,
            codigo_ciiu,
            anio,
            tipo_contribuyente,
            len(dato.empresas_activas),
            dato.ventas_totales,
            int(dato.personal_ocupado.quantize(Decimal("1"), rounding=ROUND_HALF_UP)),
        )
        for (codigo_canton, codigo_ciiu, anio, tipo_contribuyente), dato in acumulados.items()
    ]
    consulta = """INSERT INTO mercado_local_tipo_contribuyente
        (codigo_provincia, codigo_canton, codigo_ciiu, anio, tipo_contribuyente,
         numero_empresas_activas, ventas_totales, personal_ocupado)
        VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (codigo_canton, codigo_ciiu, anio, tipo_contribuyente) DO UPDATE SET
            codigo_provincia = EXCLUDED.codigo_provincia,
            numero_empresas_activas = EXCLUDED.numero_empresas_activas,
            ventas_totales = EXCLUDED.ventas_totales,
            personal_ocupado = EXCLUDED.personal_ocupado,
            fecha_calculo = now()"""
    with get_connection() as conn, conn.cursor() as cursor:
        for inicio in range(0, len(filas), 5000):
            cursor.executemany(consulta, filas[inicio : inicio + 5000])
        conn.commit()

        cursor.execute(
            """WITH por_tipo AS (
                   SELECT codigo_canton, codigo_ciiu, anio,
                          SUM(numero_empresas_activas) AS empresas
                   FROM mercado_local_tipo_contribuyente
                   GROUP BY codigo_canton, codigo_ciiu, anio
               )
               SELECT COALESCE(t.codigo_canton, m.codigo_canton) AS codigo_canton,
                      COALESCE(t.codigo_ciiu, m.codigo_ciiu) AS codigo_ciiu,
                      COALESCE(t.anio, m.anio) AS anio,
                      COALESCE(t.empresas, 0) AS empresas_por_tipo,
                      COALESCE(m.numero_empresas_activas, 0) AS empresas_mercado_local,
                      COALESCE(t.empresas, 0) - COALESCE(m.numero_empresas_activas, 0) AS diferencia
               FROM por_tipo t
               FULL OUTER JOIN mercado_local m USING (codigo_canton, codigo_ciiu, anio)
               WHERE COALESCE(t.empresas, 0) <> COALESCE(m.numero_empresas_activas, 0)
               ORDER BY ABS(COALESCE(t.empresas, 0) - COALESCE(m.numero_empresas_activas, 0)) DESC"""
        )
        discrepancias = cursor.fetchall()

        cursor.execute(
            """SELECT tipo_contribuyente, SUM(numero_empresas_activas) AS empresas,
                      100.0 * SUM(numero_empresas_activas)
                        / NULLIF(SUM(SUM(numero_empresas_activas)) OVER (), 0) AS porcentaje
               FROM mercado_local_tipo_contribuyente
               WHERE anio = 2024
               GROUP BY tipo_contribuyente
               ORDER BY tipo_contribuyente"""
        )
        porcentajes_2024 = cursor.fetchall()

    print(f"Valores inesperados de unidad_legal_tipo: {dict(sorted(tipos_inesperados.items()))}")
    print(f"Filas insertadas/actualizadas: {len(filas)}")
    print("Porcentaje nacional de empresas activas por tipo de contribuyente (2024):")
    for tipo, empresas, porcentaje in porcentajes_2024:
        print(f"  {tipo}: {empresas:,} ({porcentaje:.2f}%)")
    if discrepancias:
        diferencia_absoluta = sum(abs(fila[5]) for fila in discrepancias)
        print(
            f"ERROR de consistencia: {len(discrepancias)} grupos difieren; "
            f"diferencia absoluta acumulada={diferencia_absoluta}."
        )
        for fila in discrepancias[:20]:
            print(f"  canton={fila[0]}, CIIU={fila[1]}, anio={fila[2]}: tipos={fila[3]}, mercado_local={fila[4]}, diferencia={fila[5]}")
        raise RuntimeError("Los totales de empresas activas no coinciden con mercado_local")
    print("Consistencia verificada: 0 discrepancias frente a mercado_local.")


if __name__ == "__main__":
    ejecutar()
