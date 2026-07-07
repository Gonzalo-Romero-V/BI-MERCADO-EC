"""Construye los catalogos CIIU de secciones y clases desde REEM."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import csv

from pipeline.common.config import REEM_RUTA_INTERNA_EMPRESAS_2012_2024, REEM_SEPARADOR
from pipeline.common.db import get_connection
from pipeline.common.reem_extract import abrir_csv_empresas_texto


def ejecutar() -> None:
    secciones: dict[str, str] = {}
    clases: dict[str, tuple[str, str, str, str]] = {}
    with abrir_csv_empresas_texto(REEM_RUTA_INTERNA_EMPRESAS_2012_2024) as archivo:
        for fila in csv.DictReader(archivo, delimiter=REEM_SEPARADOR):
            codigo_seccion = fila["codigo_seccion"].strip()
            codigo_clase = fila["codigo_clase"].strip()
            codigo_division = fila["codigo_division"].strip()
            if codigo_seccion and fila["seccion"].strip():
                secciones[codigo_seccion] = fila["seccion"].strip()
            if all((codigo_clase, fila["clase"].strip(), codigo_seccion, codigo_division)):
                clases[codigo_clase] = (
                    fila["clase"].strip(),
                    codigo_seccion,
                    codigo_division,
                    fila["division"].strip(),
                )

    with get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO catalogo_ciiu_seccion (codigo_seccion, descripcion)
                   VALUES (%s, %s) ON CONFLICT DO NOTHING""",
                sorted(secciones.items()),
            )
        conn.commit()
        with conn.cursor() as cursor:
            cursor.executemany(
                """INSERT INTO catalogo_ciiu
                       (codigo_ciiu, descripcion, codigo_seccion, codigo_division,
                        descripcion_division)
                   VALUES (%s, %s, %s, %s, %s) ON CONFLICT DO NOTHING""",
                [(codigo, *datos) for codigo, datos in sorted(clases.items())],
            )
        conn.commit()
    print(f"Secciones distintas procesadas: {len(secciones)}")
    print(f"Clases distintas procesadas: {len(clases)}")


if __name__ == "__main__":
    ejecutar()
