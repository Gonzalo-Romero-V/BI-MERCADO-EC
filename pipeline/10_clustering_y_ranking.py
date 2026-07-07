"""Agrupa sectores y calcula el ranking compuesto de oportunidades (Fase 4)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from pipeline.common.db import get_connection


SQL_FEATURES = """
WITH crecimiento AS (
    SELECT codigo_ciiu, avg(crecimiento_ventas_yoy) AS crecimiento_ventas_prom
    FROM metricas_mercado_local
    WHERE anio BETWEEN 2021 AND 2024 AND crecimiento_ventas_yoy IS NOT NULL
    GROUP BY codigo_ciiu
), nacional_2024 AS (
    SELECT codigo_ciiu,
           sum(ventas_totales) / NULLIF(sum(numero_empresas_activas), 0)
               AS ticket_promedio_2024
    FROM metricas_mercado_local
    WHERE anio = 2024
    GROUP BY codigo_ciiu
), concentracion AS (
    SELECT codigo_ciiu, hhi_ventas, ventas_totales_nacional
    FROM metricas_concentracion_sectorial
    WHERE anio = 2024
)
SELECT c.codigo_ciiu, c.crecimiento_ventas_prom, n.ticket_promedio_2024,
       x.hhi_ventas, x.ventas_totales_nacional
FROM crecimiento c
JOIN nacional_2024 n USING (codigo_ciiu)
JOIN concentracion x USING (codigo_ciiu)
WHERE n.ticket_promedio_2024 IS NOT NULL
  AND x.hhi_ventas IS NOT NULL
  AND x.ventas_totales_nacional > 0
ORDER BY c.codigo_ciiu
"""

SQL_RANKING = """
TRUNCATE ranking_oportunidades RESTART IDENTITY;
WITH estadisticas AS (
    SELECT m.*,
           avg(ventas_totales) OVER (PARTITION BY anio) AS avg_ventas,
           stddev_samp(ventas_totales) OVER (PARTITION BY anio) AS sd_ventas,
           avg(densidad_negocios) OVER (PARTITION BY anio) AS avg_densidad,
           stddev_samp(densidad_negocios) OVER (PARTITION BY anio) AS sd_densidad,
           avg(crecimiento_empresas_yoy) OVER (PARTITION BY anio) AS avg_crecimiento,
           stddev_samp(crecimiento_empresas_yoy) OVER (PARTITION BY anio) AS sd_crecimiento
    FROM metricas_mercado_local m
), componentes AS (
    SELECT e.*,
           (ventas_totales - avg_ventas) / NULLIF(sd_ventas, 0) AS z_ventas,
           -- Se invierte el signo para que una densidad baja aporte positivamente.
           -1 * (densidad_negocios - avg_densidad) / NULLIF(sd_densidad, 0)
               AS z_densidad_inversa,
           (crecimiento_empresas_yoy - avg_crecimiento) /
               NULLIF(sd_crecimiento, 0) AS z_crecimiento
    FROM estadisticas e
)
INSERT INTO ranking_oportunidades
    (codigo_provincia, codigo_canton, codigo_ciiu, anio, z_ventas,
      z_densidad_inversa, z_crecimiento, score_compuesto, cuadrante,
      es_sector_regulado, empresas_nacional_clase_anio)
SELECT x.codigo_provincia, x.codigo_canton, x.codigo_ciiu, x.anio,
       x.z_ventas, x.z_densidad_inversa, x.z_crecimiento,
       x.z_ventas + x.z_densidad_inversa + x.z_crecimiento,
       q.cuadrante,
       q.es_sector_regulado OR EXISTS (
           SELECT 1
           FROM catalogo_ciiu_regulado cr
           WHERE cr.codigo_ciiu = x.codigo_ciiu
       ),
       mc.empresas_totales_nacional
FROM componentes x
JOIN matriz_cuadrantes q
  USING (codigo_canton, codigo_ciiu, anio)
JOIN metricas_concentracion_sectorial mc
  USING (codigo_ciiu, anio);
"""


def imprimir_tabla(cursor, consulta: str) -> None:
    cursor.execute(consulta)
    print(" | ".join(col.name for col in cursor.description))
    for fila in cursor.fetchall():
        print(" | ".join("NULL" if valor is None else str(valor) for valor in fila))


def main() -> None:
    with get_connection() as conn, conn.cursor() as cursor:
        cursor.execute(SQL_FEATURES)
        filas = cursor.fetchall()
        if len(filas) < 6:
            raise RuntimeError(f"KMeans(k=6) requiere al menos 6 clases; se obtuvieron {len(filas)}")

        originales = np.asarray([[float(v) for v in fila[1:]] for fila in filas])
        # Las variables monetarias sesgadas se transforman antes de estandarizar.
        para_modelo = originales.copy()
        para_modelo[:, 1] = np.log1p(para_modelo[:, 1])
        para_modelo[:, 3] = np.log1p(para_modelo[:, 3])
        normalizadas = StandardScaler().fit_transform(para_modelo)
        clusters = KMeans(n_clusters=6, random_state=42, n_init="auto").fit_predict(normalizadas)

        cursor.execute("TRUNCATE clustering_sectores")
        cursor.executemany("""
            INSERT INTO clustering_sectores
                (codigo_ciiu, crecimiento_ventas_prom, ticket_promedio_2024,
                 hhi_ventas_2024, ventas_totales_2024, cluster_id)
            VALUES (%s, %s, %s, %s, %s, %s)
        """, [(*fila, int(cluster)) for fila, cluster in zip(filas, clusters)])
        conn.commit()

        print(f"Clases agrupadas: {len(filas)}")
        print("Tamano por cluster:")
        imprimir_tabla(cursor, """
            SELECT cluster_id, count(*) AS clases
            FROM clustering_sectores GROUP BY cluster_id ORDER BY cluster_id
        """)
        print("\nTres ejemplos por cluster:")
        imprimir_tabla(cursor, """
            WITH ejemplos AS (
                SELECT s.cluster_id, s.codigo_ciiu, c.descripcion,
                       row_number() OVER (
                           PARTITION BY s.cluster_id ORDER BY s.codigo_ciiu
                       ) AS posicion
                FROM clustering_sectores s JOIN catalogo_ciiu c USING (codigo_ciiu)
            )
            SELECT cluster_id, codigo_ciiu, descripcion
            FROM ejemplos WHERE posicion <= 3 ORDER BY cluster_id, posicion
        """)

        cursor.execute(SQL_RANKING)
        cursor.execute("SELECT count(*) FROM ranking_oportunidades")
        total_ranking = cursor.fetchone()[0]
        conn.commit()
        print(f"\nFilas ranking insertadas: {total_ranking}")
        imprimir_tabla(cursor, """
            WITH top_50_crudo AS (
                SELECT r.empresas_nacional_clase_anio
                FROM ranking_oportunidades r
                WHERE r.anio = 2024 AND NOT r.es_sector_regulado
                  AND r.score_compuesto IS NOT NULL
                ORDER BY r.score_compuesto DESC, r.codigo_canton, r.codigo_ciiu
                LIMIT 50
            )
            SELECT count(*) AS excluidas_top_50_por_empresas_nacionales_menor_5
            FROM top_50_crudo
            WHERE empresas_nacional_clase_anio < 5
        """)
        print("\nTop 15 oportunidades 2024 (sectores regulados y clases con menos de 5 empresas nacionales excluidos):")
        imprimir_tabla(cursor, """
            SELECT g.canton, r.codigo_ciiu, c.descripcion AS actividad,
                    r.empresas_nacional_clase_anio,
                    r.z_ventas, r.z_densidad_inversa, r.z_crecimiento,
                    r.score_compuesto, r.cuadrante
            FROM ranking_oportunidades r
            JOIN catalogo_geografia g
              ON g.codigo_provincia = r.codigo_provincia
             AND g.codigo_canton = r.codigo_canton
            JOIN catalogo_ciiu c USING (codigo_ciiu)
            WHERE r.anio = 2024 AND NOT r.es_sector_regulado
              AND r.score_compuesto IS NOT NULL
              AND r.empresas_nacional_clase_anio >= 5
            ORDER BY r.score_compuesto DESC, r.codigo_canton, r.codigo_ciiu
            LIMIT 15
        """)


if __name__ == "__main__":
    main()
