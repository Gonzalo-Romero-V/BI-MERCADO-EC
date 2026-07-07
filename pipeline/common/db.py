"""Conexion a PostgreSQL compartida por los scripts del pipeline."""
from __future__ import annotations

import psycopg

from pipeline.common.config import postgres_dsn


def get_connection() -> psycopg.Connection:
    conn = psycopg.connect(postgres_dsn())
    with conn.cursor() as cur:
        cur.execute("SET search_path TO inec_sri_bi")
    return conn


def registrar_ingesta(
    conn: psycopg.Connection,
    *,
    fuente: str,
    dataset: str,
    periodo: str | None,
    url_origen: str,
    ruta_archivo_crudo: str,
    hash_archivo: str | None,
) -> None:
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO registro_ingesta
                (fuente, dataset, periodo, url_origen, ruta_archivo_crudo, hash_archivo)
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (fuente, dataset, periodo, url_origen, ruta_archivo_crudo, hash_archivo),
        )
    conn.commit()
