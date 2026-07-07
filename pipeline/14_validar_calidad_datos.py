"""Ejecuta los chequeos fijos de calidad de los datos normalizados."""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.common.db import get_connection


def alerta(cursor, severidad: str, fuente: str, periodo: str | None, descripcion: str) -> dict[str, str | None]:
    cursor.execute(
        "INSERT INTO alertas_calidad (severidad, fuente, periodo, descripcion) VALUES (%s, %s, %s, %s)",
        (severidad, fuente, periodo, descripcion),
    )
    return {"severidad": severidad, "fuente": fuente, "periodo": periodo, "descripcion": descripcion}


def ventas_totales(cursor) -> list[dict]:
    nuevas = []
    filas = cursor.execute(
        """SELECT anio, COUNT(*), SUM(ventas_totales)
           FROM mercado_local GROUP BY anio ORDER BY anio"""
    ).fetchall()
    for anio, cantidad, ventas in filas:
        if cantidad > 0 and (ventas is None or ventas == 0):
            nuevas.append(alerta(cursor, "advertencia", "mercado_local", str(anio),
                f"mercado_local tiene {cantidad} filas en {anio}, pero SUM(ventas_totales) es cero o NULL."))
    print(f"Chequeo 1 - ventas totales por anio: OK ({len(filas)} anios revisados, {len(nuevas)} alertas)")
    return nuevas


def cobertura_interanual(cursor) -> list[dict]:
    nuevas = []
    filas = cursor.execute(
        "SELECT anio, COUNT(*) FROM mercado_local GROUP BY anio ORDER BY anio"
    ).fetchall()
    for (anio_anterior, cantidad_anterior), (anio, cantidad) in zip(filas, filas[1:]):
        if anio == anio_anterior + 1 and cantidad < cantidad_anterior * 0.5:
            nuevas.append(alerta(cursor, "advertencia", "mercado_local", str(anio),
                f"Cobertura de mercado_local cayo abruptamente en {anio}: {cantidad} filas frente a {cantidad_anterior} en {anio_anterior} (menos del 50%)."))
    print(f"Chequeo 2 - cobertura interanual: OK ({len(filas)} anios revisados, {len(nuevas)} alertas)")
    return nuevas


def consistencia_tipo_contribuyente(cursor) -> list[dict]:
    fila = cursor.execute(
        """WITH por_tipo AS (
               SELECT codigo_canton, codigo_ciiu, anio, SUM(numero_empresas_activas) AS empresas
               FROM mercado_local_tipo_contribuyente GROUP BY codigo_canton, codigo_ciiu, anio
           ), discrepancias AS (
               SELECT COALESCE(t.codigo_canton, m.codigo_canton) AS codigo_canton,
                      COALESCE(t.codigo_ciiu, m.codigo_ciiu) AS codigo_ciiu,
                      COALESCE(t.anio, m.anio) AS anio,
                      COALESCE(t.empresas, 0) - COALESCE(m.numero_empresas_activas, 0) AS diferencia
               FROM por_tipo t FULL OUTER JOIN mercado_local m USING (codigo_canton, codigo_ciiu, anio)
               WHERE COALESCE(t.empresas, 0) <> COALESCE(m.numero_empresas_activas, 0)
           )
           SELECT COUNT(*), COALESCE(SUM(ABS(diferencia)), 0) FROM discrepancias"""
    ).fetchone()
    cantidad, diferencia = fila
    nuevas = []
    if cantidad:
        nuevas.append(alerta(cursor, "critica", "mercado_local_tipo_contribuyente", None,
            f"Consistencia mercado_local vs mercado_local_tipo_contribuyente: {cantidad} grupos difieren; diferencia absoluta acumulada={diferencia}."))
    print(f"Chequeo 3 - consistencia por tipo de contribuyente: OK ({cantidad} discrepancias, {len(nuevas)} alertas)")
    return nuevas


def cobertura_tablas_sri(cursor) -> list[dict]:
    nuevas = []
    tablas = [
        "sri_catastro_activos", "sri_recaudacion", "sri_ventas_f104",
        "actividad_transaccional_cantonal", "dinamica_provincial",
    ]
    esperados = set(range(2021, 2025))
    for tabla in tablas:
        presentes = {fila[0] for fila in cursor.execute(f"SELECT DISTINCT anio FROM {tabla} WHERE anio BETWEEN 2021 AND 2024")}
        for anio in sorted(esperados - presentes):
            nuevas.append(alerta(cursor, "critica", tabla, str(anio),
                f"La tabla {tabla} no tiene filas para el anio esperado {anio}."))
        print(f"Chequeo 4 - {tabla}: presentes={sorted(presentes)}, faltantes={sorted(esperados - presentes)}")
    return nuevas


def consistencia_cantones(cursor) -> list[dict]:
    catalogo = cursor.execute("SELECT COUNT(DISTINCT codigo_canton) FROM catalogo_geografia").fetchone()[0]
    poblacion = cursor.execute("SELECT COUNT(DISTINCT codigo_canton) FROM poblacion_cantonal").fetchone()[0]
    diferencia = abs(catalogo - poblacion)
    nuevas = []
    if diferencia > 5:
        nuevas.append(alerta(cursor, "advertencia", "geografia-poblacion", None,
            f"Los conteos de cantones difieren en {diferencia}: catalogo_geografia={catalogo}, poblacion_cantonal={poblacion}."))
    print(f"Chequeo 5 - conteo de cantones: catalogo={catalogo}, poblacion={poblacion}, diferencia={diferencia}, alertas={len(nuevas)}")
    return nuevas


def ejecutar() -> None:
    chequeos = [ventas_totales, cobertura_interanual, consistencia_tipo_contribuyente,
                cobertura_tablas_sri, consistencia_cantones]
    nuevas: list[dict] = []
    errores: list[str] = []
    with get_connection() as conn, conn.cursor() as cursor:
        for numero, chequeo in enumerate(chequeos, start=1):
            try:
                nuevas.extend(chequeo(cursor))
                conn.commit()
            except Exception as exc:
                conn.rollback()
                mensaje = f"Chequeo {numero} ({chequeo.__name__}) fallo: {type(exc).__name__}: {exc}"
                errores.append(mensaje)
                print(mensaje)

    conteos = Counter(item["severidad"] for item in nuevas)
    print("\nResumen:")
    print(f"Alertas nuevas: {len(nuevas)} (info={conteos['info']}, advertencia={conteos['advertencia']}, critica={conteos['critica']})")
    for item in nuevas:
        periodo = f", periodo={item['periodo']}" if item["periodo"] else ""
        print(f"  - [{item['severidad']}] fuente={item['fuente']}{periodo}: {item['descripcion']}")
    print(f"Chequeos con error: {len(errores)}")
    for error in errores:
        print(f"  - {error}")


if __name__ == "__main__":
    ejecutar()
