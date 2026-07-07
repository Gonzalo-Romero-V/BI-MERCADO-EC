"""Construye la matriz anual de cuadrantes de mercado (Fase 4)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.common.db import get_connection


SQL_MATRIZ = """
TRUNCATE matriz_cuadrantes RESTART IDENTITY;
WITH medianas AS (
    SELECT anio,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY ventas_totales)
               FILTER (WHERE ventas_totales > 0) AS mediana_ventas_anio,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY densidad_negocios)
               FILTER (WHERE densidad_negocios IS NOT NULL) AS mediana_densidad_anio
    FROM metricas_mercado_local
    GROUP BY anio
), clasificada AS (
    SELECT m.*, md.mediana_ventas_anio, md.mediana_densidad_anio,
           CASE WHEN md.mediana_ventas_anio IS NULL THEN NULL
                WHEN m.ventas_totales > 0
                     AND m.ventas_totales >= md.mediana_ventas_anio
                THEN 'alto' ELSE 'bajo' END AS tamano_mercado,
           CASE WHEN m.densidad_negocios IS NULL THEN NULL
                WHEN m.densidad_negocios >= md.mediana_densidad_anio THEN 'alta'
                ELSE 'baja' END AS densidad_competencia,
           CASE WHEN m.crecimiento_empresas_yoy IS NULL THEN NULL
                WHEN m.crecimiento_empresas_yoy > 0 THEN 'creciendo'
                ELSE 'plano_o_declive' END AS tendencia,
           (csr.codigo_seccion IS NOT NULL) AS es_sector_regulado
    FROM metricas_mercado_local m
    JOIN medianas md USING (anio)
    JOIN catalogo_ciiu c USING (codigo_ciiu)
    LEFT JOIN catalogo_sector_regulado csr USING (codigo_seccion)
)
INSERT INTO matriz_cuadrantes
    (codigo_provincia, codigo_canton, codigo_ciiu, anio, ventas_totales,
     densidad_negocios, crecimiento_empresas_yoy, mediana_ventas_anio,
     mediana_densidad_anio, tamano_mercado, densidad_competencia, tendencia,
     cuadrante, es_sector_regulado)
SELECT codigo_provincia, codigo_canton, codigo_ciiu, anio, ventas_totales,
       densidad_negocios, crecimiento_empresas_yoy, mediana_ventas_anio,
       mediana_densidad_anio, tamano_mercado, densidad_competencia, tendencia,
       CASE WHEN tamano_mercado IS NULL OR densidad_competencia IS NULL OR tendencia IS NULL THEN NULL
            WHEN tamano_mercado = 'alto' AND densidad_competencia = 'baja'
                 AND tendencia = 'creciendo' THEN 'desatendido'
            WHEN tamano_mercado = 'alto' AND densidad_competencia = 'alta'
                 AND tendencia = 'plano_o_declive' THEN 'saturado'
            ELSE 'otro' END,
       es_sector_regulado
FROM clasificada;
"""


def main() -> None:
    with get_connection() as conn, conn.cursor() as cursor:
        cursor.execute(SQL_MATRIZ)
        conn.commit()
        cursor.execute("""
            SELECT coalesce(cuadrante, 'NULL') AS cuadrante, count(*)
            FROM matriz_cuadrantes
            GROUP BY cuadrante
            ORDER BY cuadrante NULLS LAST
        """)
        conteos = cursor.fetchall()
        cursor.execute("""
            SELECT count(*) FROM matriz_cuadrantes
            WHERE cuadrante = 'desatendido' AND es_sector_regulado
        """)
        regulados = cursor.fetchone()[0]

    print("Filas por cuadrante:")
    for cuadrante, total in conteos:
        print(f"  {cuadrante}: {total}")
    print(f"Desatendidos regulados: {regulados}")


if __name__ == "__main__":
    main()
