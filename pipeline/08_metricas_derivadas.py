"""Recalcula las metricas derivadas de mercado, concentracion e informalidad."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.common.db import get_connection


SQL_MERCADO = """
TRUNCATE metricas_mercado_local RESTART IDENTITY;
WITH base AS (
  SELECT ml.*,
         lag(numero_empresas_activas) OVER
           (PARTITION BY codigo_canton, codigo_ciiu ORDER BY anio) AS empresas_anterior,
         lag(ventas_totales) OVER
           (PARTITION BY codigo_canton, codigo_ciiu ORDER BY anio) AS ventas_anterior
  FROM mercado_local ml
)
INSERT INTO metricas_mercado_local
  (codigo_provincia, codigo_canton, codigo_ciiu, anio,
   numero_empresas_activas, ventas_totales, ticket_promedio, poblacion,
   densidad_negocios, crecimiento_empresas_yoy, crecimiento_ventas_yoy)
SELECT b.codigo_provincia, b.codigo_canton, b.codigo_ciiu, b.anio,
       b.numero_empresas_activas, b.ventas_totales,
       b.ventas_totales / NULLIF(b.numero_empresas_activas, 0), p.poblacion,
       b.numero_empresas_activas::numeric / NULLIF(p.poblacion, 0) * 1000,
       (b.numero_empresas_activas - b.empresas_anterior)::numeric /
         NULLIF(b.empresas_anterior, 0),
       CASE
         WHEN abs((b.ventas_totales - b.ventas_anterior) /
                  NULLIF(b.ventas_anterior, 0)) < 10000
         THEN (b.ventas_totales - b.ventas_anterior) / NULLIF(b.ventas_anterior, 0)
       END
FROM base b
LEFT JOIN poblacion_cantonal p USING (codigo_provincia, codigo_canton, anio);
"""

SQL_CONCENTRACION = """
TRUNCATE metricas_concentracion_sectorial RESTART IDENTITY;
WITH totales AS (
  SELECT codigo_ciiu, anio, sum(ventas_totales) AS ventas_total,
         sum(numero_empresas_activas) AS empresas_total
  FROM mercado_local GROUP BY codigo_ciiu, anio
)
INSERT INTO metricas_concentracion_sectorial
  (codigo_ciiu, anio, hhi_ventas, hhi_empresas, numero_cantones_activos,
   ventas_totales_nacional, empresas_totales_nacional)
SELECT ml.codigo_ciiu, ml.anio,
       sum(power(ml.ventas_totales / NULLIF(t.ventas_total, 0), 2)) * 10000,
       sum(power(ml.numero_empresas_activas::numeric /
                 NULLIF(t.empresas_total, 0), 2)) * 10000,
       count(DISTINCT ml.codigo_canton) FILTER (WHERE ml.numero_empresas_activas > 0),
       t.ventas_total, t.empresas_total
FROM mercado_local ml
JOIN totales t USING (codigo_ciiu, anio)
GROUP BY ml.codigo_ciiu, ml.anio, t.ventas_total, t.empresas_total;
"""

SQL_INFORMALIDAD = """
TRUNCATE metricas_informalidad_cantonal RESTART IDENTITY;
WITH reem AS (
  SELECT ml.codigo_provincia, ml.codigo_canton, c.codigo_seccion, ml.anio,
         sum(ml.numero_empresas_activas)::integer AS empresas_reem
  FROM mercado_local ml JOIN catalogo_ciiu c USING (codigo_ciiu)
  GROUP BY ml.codigo_provincia, ml.codigo_canton, c.codigo_seccion, ml.anio
), sri_mensual AS (
  SELECT s.codigo_provincia, g.codigo_canton, s.codigo_seccion, s.anio, s.mes,
         sum(s.total_contribuyentes)::integer AS contribuyentes_sri
  FROM sri_catastro_activos s
  JOIN catalogo_geografia g
    ON g.codigo_provincia = s.codigo_provincia AND g.canton = s.canton
  GROUP BY s.codigo_provincia, g.codigo_canton, s.codigo_seccion, s.anio, s.mes
), sri AS (
  SELECT DISTINCT ON (codigo_canton, codigo_seccion, anio)
         codigo_provincia, codigo_canton, codigo_seccion, anio, contribuyentes_sri
  FROM sri_mensual
  ORDER BY codigo_canton, codigo_seccion, anio, mes DESC
)
INSERT INTO metricas_informalidad_cantonal
  (codigo_provincia, codigo_canton, codigo_seccion, anio,
   empresas_reem, contribuyentes_sri, brecha_informalidad)
SELECT coalesce(r.codigo_provincia, s.codigo_provincia),
       coalesce(r.codigo_canton, s.codigo_canton),
       coalesce(r.codigo_seccion, s.codigo_seccion), coalesce(r.anio, s.anio),
       r.empresas_reem, s.contribuyentes_sri,
       (s.contribuyentes_sri - r.empresas_reem)::numeric /
         NULLIF(s.contribuyentes_sri, 0)
FROM reem r FULL OUTER JOIN sri s
  USING (codigo_canton, codigo_seccion, anio);
"""


def imprimir_filas(cursor, titulo, consulta):
    print(titulo)
    cursor.execute(consulta)
    nombres = [columna.name for columna in cursor.description]
    print(" | ".join(nombres))
    for fila in cursor.fetchall():
        print(" | ".join("NULL" if valor is None else str(valor) for valor in fila))


def main():
    with get_connection() as conn, conn.cursor() as cursor:
        conteos = []
        for tabla, consulta in (
            ("metricas_mercado_local", SQL_MERCADO),
            ("metricas_concentracion_sectorial", SQL_CONCENTRACION),
            ("metricas_informalidad_cantonal", SQL_INFORMALIDAD),
        ):
            cursor.execute(consulta)
            cursor.execute(f"SELECT count(*) FROM {tabla}")
            conteos.append((tabla, cursor.fetchone()[0]))
        conn.commit()
        print("Filas insertadas:")
        for tabla, total in conteos:
            print(f"  {tabla}: {total}")
        imprimir_filas(cursor, "\nTop 5 concentracion por HHI de ventas:",
            "SELECT * FROM metricas_concentracion_sectorial ORDER BY hhi_ventas DESC NULLS LAST LIMIT 5")
        imprimir_filas(cursor, "\nTop 5 densidad de negocios:",
            "SELECT * FROM metricas_mercado_local WHERE densidad_negocios IS NOT NULL ORDER BY densidad_negocios DESC LIMIT 5")


if __name__ == "__main__":
    main()
