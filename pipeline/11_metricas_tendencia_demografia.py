"""Calcula tendencias 2021-2024, demografia y el score de oportunidades v2."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.common.db import get_connection


SQL_TENDENCIA = """
TRUNCATE metricas_tendencia_cantonal RESTART IDENTITY;
WITH serie AS (
    SELECT codigo_provincia, codigo_canton, codigo_ciiu,
           max(numero_empresas_activas) FILTER (WHERE anio = 2021) AS e21,
           max(numero_empresas_activas) FILTER (WHERE anio = 2022) AS e22,
           max(numero_empresas_activas) FILTER (WHERE anio = 2023) AS e23,
           max(numero_empresas_activas) FILTER (WHERE anio = 2024) AS e24,
           max(ventas_totales) FILTER (WHERE anio = 2021) AS v21,
           max(ventas_totales) FILTER (WHERE anio = 2024) AS v24,
           count(*) FILTER (WHERE anio = 2021) AS n21,
           count(*) FILTER (WHERE anio = 2024) AS n24
    FROM mercado_local
    WHERE anio BETWEEN 2021 AND 2024
    GROUP BY codigo_provincia, codigo_canton, codigo_ciiu
), tasas AS (
    SELECT *,
           power(e24::numeric / NULLIF(e21, 0), 1.0 / 3) - 1 AS cagr_e,
           power(v24::numeric / NULLIF(v21, 0), 1.0 / 3) - 1 AS cagr_v,
           (e22 - e21)::numeric / NULLIF(e21, 0) AS yoy22,
           (e23 - e22)::numeric / NULLIF(e22, 0) AS yoy23,
           (e24 - e23)::numeric / NULLIF(e23, 0) AS yoy24
    FROM serie
    WHERE n21 > 0 AND n24 > 0
), calculadas AS (
    SELECT t.*, CASE WHEN x.n >= 2 THEN x.vol END AS volatilidad
    FROM tasas t
    CROSS JOIN LATERAL (
        SELECT count(valor) AS n, stddev_pop(valor) AS vol
        FROM (VALUES (t.yoy22), (t.yoy23), (t.yoy24)) AS y(valor)
    ) x
)
INSERT INTO metricas_tendencia_cantonal
    (codigo_provincia, codigo_canton, codigo_ciiu, empresas_2021, empresas_2024,
     ventas_2021, ventas_2024, cagr_empresas, cagr_ventas, yoy_empresas_2022,
     yoy_empresas_2023, yoy_empresas_2024, volatilidad_empresas,
     clasificacion_tendencia)
SELECT codigo_provincia, codigo_canton, codigo_ciiu, e21, e24, v21, v24,
       cagr_e, cagr_v, yoy22, yoy23, yoy24, volatilidad,
       CASE
         WHEN cagr_e IS NULL THEN NULL
         WHEN cagr_e BETWEEN -0.02 AND 0.02 THEN 'plano'
         WHEN cagr_e > 0.02 AND volatilidad <= abs(cagr_e) * 2 THEN 'estable_creciendo'
         WHEN cagr_e > 0.02 THEN 'explosivo_reciente'
         WHEN cagr_e < -0.02 AND volatilidad <= abs(cagr_e) * 2 THEN 'estable_declinando'
         ELSE NULL
       END
FROM calculadas;
"""

SQL_DEMOGRAFIA = """
TRUNCATE metricas_demograficas_cantonal;
WITH datos AS (
    SELECT codigo_provincia, codigo_canton,
           max(poblacion) FILTER (WHERE anio = 2021) AS p21,
           max(poblacion) FILTER (WHERE anio = 2024) AS p24,
           count(*) FILTER (WHERE anio = 2021) AS n21,
           count(*) FILTER (WHERE anio = 2024) AS n24
    FROM poblacion_cantonal
    WHERE anio IN (2021, 2024)
    GROUP BY codigo_provincia, codigo_canton
)
INSERT INTO metricas_demograficas_cantonal
    (codigo_provincia, codigo_canton, poblacion_2021, poblacion_2024, cagr_poblacion)
SELECT codigo_provincia, codigo_canton, p21, p24,
       power(p24::numeric / NULLIF(p21, 0), 1.0 / 3) - 1
FROM datos WHERE n21 > 0 AND n24 > 0;
"""

SQL_RECAUDACION = """
TRUNCATE metricas_recaudacion_tendencia_provincial;
WITH anual AS (
    SELECT codigo_provincia, codigo_seccion, anio, sum(valor_recaudado) AS valor
    FROM sri_recaudacion
    WHERE anio IN (2021, 2024)
    GROUP BY codigo_provincia, codigo_seccion, anio
), datos AS (
    SELECT codigo_provincia, codigo_seccion,
           max(valor) FILTER (WHERE anio = 2021) AS r21,
           max(valor) FILTER (WHERE anio = 2024) AS r24,
           count(*) FILTER (WHERE anio = 2021) AS n21,
           count(*) FILTER (WHERE anio = 2024) AS n24
    FROM anual GROUP BY codigo_provincia, codigo_seccion
)
INSERT INTO metricas_recaudacion_tendencia_provincial
    (codigo_provincia, codigo_seccion, recaudacion_2021, recaudacion_2024,
     cagr_recaudacion)
SELECT codigo_provincia, codigo_seccion, r21, r24,
       power(r24::numeric / NULLIF(r21, 0), 1.0 / 3) - 1
FROM datos WHERE n21 > 0 AND n24 > 0;
"""

SQL_SCORE_V2 = """
UPDATE ranking_oportunidades
SET z_log_ventas = NULL, z_cagr_empresas_ajustado = NULL,
    z_crecimiento_poblacional = NULL, peso_muestra = NULL,
    clasificacion_tendencia = NULL, score_v2 = NULL;

WITH ventas AS (
    SELECT r.id, ln(m.ventas_totales + 1) AS log_ventas
    FROM ranking_oportunidades r
    JOIN mercado_local m USING (codigo_provincia, codigo_canton, codigo_ciiu, anio)
    WHERE r.anio BETWEEN 2021 AND 2024
), ventas_z AS (
    SELECT id, (log_ventas - avg(log_ventas) OVER (PARTITION BY r.anio)) /
               NULLIF(stddev_samp(log_ventas) OVER (PARTITION BY r.anio), 0) AS z_log
    FROM ventas JOIN ranking_oportunidades r USING (id)
), tendencia_z AS (
    SELECT codigo_canton, codigo_ciiu, clasificacion_tendencia,
           (cagr_empresas - avg(cagr_empresas) OVER ()) /
           NULLIF(stddev_samp(cagr_empresas) OVER (), 0) AS z_cagr
    FROM metricas_tendencia_cantonal
), demografia_z AS (
    SELECT codigo_provincia, codigo_canton,
           (cagr_poblacion - avg(cagr_poblacion) OVER ()) /
           NULLIF(stddev_samp(cagr_poblacion) OVER (), 0) AS z_poblacion
    FROM metricas_demograficas_cantonal
), componentes AS (
    SELECT r.id, v.z_log, LEAST(1.0, r.empresas_nacional_clase_anio / 50.0) AS peso,
           t.z_cagr * LEAST(1.0, r.empresas_nacional_clase_anio / 50.0) AS z_cagr_ajustado,
           d.z_poblacion, t.clasificacion_tendencia
    FROM ranking_oportunidades r
    JOIN ventas_z v USING (id)
    LEFT JOIN tendencia_z t USING (codigo_canton, codigo_ciiu)
    LEFT JOIN demografia_z d USING (codigo_provincia, codigo_canton)
    WHERE r.anio BETWEEN 2021 AND 2024
)
UPDATE ranking_oportunidades r
SET z_log_ventas = c.z_log,
    peso_muestra = c.peso,
    z_cagr_empresas_ajustado = c.z_cagr_ajustado,
    z_crecimiento_poblacional = c.z_poblacion,
    clasificacion_tendencia = c.clasificacion_tendencia,
    score_v2 = c.z_log + r.z_densidad_inversa + c.z_cagr_ajustado + c.z_poblacion
FROM componentes c WHERE r.id = c.id;
"""


def imprimir(cursor, consulta: str) -> None:
    cursor.execute(consulta)
    print(" | ".join(col.name for col in cursor.description))
    for fila in cursor.fetchall():
        print(" | ".join("NULL" if valor is None else str(valor) for valor in fila))


def main() -> None:
    with get_connection() as conn, conn.cursor() as cursor:
        cursor.execute(SQL_TENDENCIA)
        cursor.execute(SQL_DEMOGRAFIA)
        cursor.execute("SELECT count(*), avg(cagr_poblacion) FROM metricas_demograficas_cantonal")
        filas_demografia, promedio_poblacion = cursor.fetchone()
        conn.commit()

        print("Distribucion de tendencias:")
        imprimir(cursor, """SELECT clasificacion_tendencia, count(*) AS filas
            FROM metricas_tendencia_cantonal GROUP BY clasificacion_tendencia
            ORDER BY clasificacion_tendencia NULLS LAST""")
        print(f"\nFilas demograficas: {filas_demografia}")
        print(f"CAGR poblacional promedio nacional: {promedio_poblacion}")
        if promedio_poblacion is None or promedio_poblacion <= 0 or promedio_poblacion > 0.5:
            raise RuntimeError("CAGR poblacional fuera del rango de sanity check; se detiene antes de continuar")

        cursor.execute(SQL_RECAUDACION)
        cursor.execute("SELECT count(*) FROM metricas_recaudacion_tendencia_provincial")
        print(f"Filas de tendencia de recaudacion: {cursor.fetchone()[0]}")
        cursor.execute(SQL_SCORE_V2)
        conn.commit()

        print("\nComparacion de casos sospechosos (2024):")
        imprimir(cursor, """
            SELECT g.canton, c.descripcion AS actividad, r.score_compuesto AS score_v1,
                   r.score_v2, r.peso_muestra, r.clasificacion_tendencia
            FROM ranking_oportunidades r
            JOIN catalogo_geografia g USING (codigo_provincia, codigo_canton)
            JOIN catalogo_ciiu c USING (codigo_ciiu)
            WHERE r.anio = 2024 AND ((r.codigo_canton = '0901' AND r.codigo_ciiu = 'C2431')
               OR (r.codigo_canton = '1801' AND r.codigo_ciiu = 'C3020')
               OR (r.codigo_canton = '0106' AND r.codigo_ciiu = 'G4630'))
            ORDER BY g.canton
        """)
        print("\nTop 15 por score_v2, 2024 (sectores regulados excluidos):")
        imprimir(cursor, """
            SELECT g.canton, c.descripcion AS actividad, r.empresas_nacional_clase_anio,
                   r.peso_muestra, r.z_log_ventas, r.z_densidad_inversa,
                   r.z_cagr_empresas_ajustado, r.z_crecimiento_poblacional,
                   r.score_v2, r.cuadrante, r.clasificacion_tendencia
            FROM ranking_oportunidades r
            JOIN catalogo_geografia g USING (codigo_provincia, codigo_canton)
            JOIN catalogo_ciiu c USING (codigo_ciiu)
            WHERE r.anio = 2024 AND NOT r.es_sector_regulado AND r.score_v2 IS NOT NULL
            ORDER BY r.score_v2 DESC, r.codigo_canton, r.codigo_ciiu LIMIT 15
        """)
        print("\nNota: score_v2 permanece NULL para 2025 por no existir tendencia multianual hacia adelante.")


if __name__ == "__main__":
    main()
