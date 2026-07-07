"""Construye el catalogo geografico cantonal desde REEM."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import csv

from pipeline.common.config import REEM_RUTA_INTERNA_EMPRESAS_2012_2024, REEM_SEPARADOR
from pipeline.common.db import get_connection
from pipeline.common.reem_extract import abrir_csv_empresas_texto


def ejecutar() -> None:
    geografia: dict[tuple[str, str], tuple[str, str]] = {}
    with abrir_csv_empresas_texto(REEM_RUTA_INTERNA_EMPRESAS_2012_2024) as archivo:
        for fila in csv.DictReader(archivo, delimiter=REEM_SEPARADOR):
            codigo_provincia = fila["codigo_provincia"].strip()
            codigo_canton = fila["codigo_canton"].strip()
            provincia = fila["provincia"].strip()
            canton = fila["canton"].strip()
            if all((codigo_provincia, codigo_canton, provincia, canton)):
                geografia[(codigo_provincia, codigo_canton)] = (provincia, canton)

    parametros = [
        (codigo_provincia, provincia, codigo_canton, canton)
        for (codigo_provincia, codigo_canton), (provincia, canton) in sorted(geografia.items())
    ]
    with get_connection() as conn, conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO catalogo_geografia
                   (codigo_provincia, provincia, codigo_canton, canton)
               VALUES (%s, %s, %s, %s) ON CONFLICT DO NOTHING""",
            parametros,
        )
        conn.commit()
    print(f"Combinaciones provincia x canton distintas procesadas: {len(geografia)}")


if __name__ == "__main__":
    ejecutar()
