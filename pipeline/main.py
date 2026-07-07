"""Ejecuta el pipeline completo, paso por paso, en orden numerico.

Cada paso 0N_*.py es ejecutable de forma independiente (python pipeline/0N_paso.py)
o a traves de este orquestador. Se detiene en el primer paso que falle.
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline.common.db import get_connection

PIPELINE_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = PIPELINE_DIR.parent

PASOS = [
    "00_preparar_cartografia.py",
    "01_ingesta_reem.py",
    "02_ingesta_sri.py",
    "03_normalizacion_ciiu.py",
    "04_normalizacion_geografia.py",
    "05_construccion_mercado_local.py",
    "06_construccion_tablas_sri.py",
    "07_normalizacion_poblacion.py",
    "08_metricas_derivadas.py",
    "09_matriz_cuadrantes.py",
    "10_clustering_y_ranking.py",
    "11_metricas_tendencia_demografia.py",
    "12_tipo_contribuyente_reem.py",
    "13_verificar_estado_fuentes.py",
    "14_validar_calidad_datos.py",
]


def main() -> None:
    for paso in PASOS:
        ruta = PIPELINE_DIR / paso
        if not ruta.exists():
            print(f"[main] SALTADO (no implementado aun): {paso}")
            continue
        print(f"[main] Ejecutando {paso} ...")
        with get_connection() as conn:
            registro_id = conn.execute(
                """INSERT INTO registro_ejecucion_pipeline (paso, resultado)
                   VALUES (%s, 'en_progreso') RETURNING id""",
                (paso,),
            ).fetchone()[0]
            conn.commit()
        resultado = subprocess.run(
            [sys.executable, str(ruta)],
            cwd=str(PROJECT_ROOT),
            stdout=subprocess.PIPE,
            text=True,
        )
        if resultado.stdout:
            print(resultado.stdout, end="" if resultado.stdout.endswith("\n") else "\n")
        with get_connection() as conn:
            conn.execute(
                """UPDATE registro_ejecucion_pipeline
                   SET fin = now(), resultado = %s, resumen = %s
                   WHERE id = %s""",
                ("exito" if resultado.returncode == 0 else "error", resultado.stdout[-2000:], registro_id),
            )
            conn.commit()
        if resultado.returncode != 0:
            print(f"[main] FALLO en {paso} (codigo {resultado.returncode}). Deteniendo pipeline.")
            sys.exit(resultado.returncode)
    print("[main] Pipeline completo.")


if __name__ == "__main__":
    registro_main_id = os.environ.get("PIPELINE_MAIN_REGISTRO_ID")
    resultado_main = "exito"
    resumen_main = "Pipeline completo."
    try:
        main()
    except BaseException as exc:
        resultado_main = "error"
        resumen_main = f"{type(exc).__name__}: {exc}"
        raise
    finally:
        if registro_main_id:
            with get_connection() as conn:
                conn.execute(
                    """UPDATE registro_ejecucion_pipeline
                       SET fin = now(), resultado = %s, resumen = %s
                       WHERE id = %s AND paso = 'main.py' AND resultado = 'en_progreso'""",
                    (resultado_main, resumen_main, int(registro_main_id)),
                )
                conn.commit()
