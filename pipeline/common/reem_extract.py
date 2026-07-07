"""Apertura en streaming de CSV de EMPRESAS dentro del ZIP REEM anidado."""
from __future__ import annotations

import shutil
import tempfile
from io import BufferedReader, TextIOWrapper
from contextlib import contextmanager
from pathlib import Path
from typing import BinaryIO, Iterator, TextIO
from zipfile import ZipFile

from pipeline.common.config import DATA_PROCESSED_DIR, REEM_ARCHIVO_PRINCIPAL, REEM_ENCODING


def _archivo_principal() -> Path:
    coincidencias = list(
        (Path(__file__).resolve().parents[2] / "data" / "raw" / "inec_reem").glob(
            f"*/{REEM_ARCHIVO_PRINCIPAL}"
        )
    )
    if len(coincidencias) != 1:
        raise FileNotFoundError(
            f"se esperaba exactamente un {REEM_ARCHIVO_PRINCIPAL}; encontrados={len(coincidencias)}"
        )
    return coincidencias[0]


def _miembro(zip_archivo: ZipFile, ruta: str) -> str:
    if ruta in zip_archivo.namelist():
        return ruta
    coincidencias = [nombre for nombre in zip_archivo.namelist() if Path(nombre).name == ruta]
    if len(coincidencias) != 1:
        raise KeyError(f"miembro ZIP no identificado de forma unica: {ruta}")
    return coincidencias[0]


@contextmanager
def abrir_csv_empresas(ruta_interna: tuple[str, str, str]) -> Iterator[BinaryIO]:
    """Materializa los ZIP intermedios en disco y entrega el CSV binario."""
    ruta_zip_empresas, ruta_zip_periodo, ruta_csv = ruta_interna
    carpeta_tmp = DATA_PROCESSED_DIR / "_tmp"
    carpeta_tmp.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="reem_", dir=carpeta_tmp) as tmp:
        tmp_path = Path(tmp)
        zip_empresas = tmp_path / "empresas.zip"
        zip_periodo = tmp_path / "periodo.zip"

        with ZipFile(_archivo_principal()) as origen, origen.open(ruta_zip_empresas) as entrada:
            with zip_empresas.open("wb") as salida:
                shutil.copyfileobj(entrada, salida, length=1024 * 1024)
        with ZipFile(zip_empresas) as empresas, empresas.open(
            _miembro(empresas, ruta_zip_periodo)
        ) as entrada:
            with zip_periodo.open("wb") as salida:
                shutil.copyfileobj(entrada, salida, length=1024 * 1024)
        with ZipFile(zip_periodo) as periodo, periodo.open(
            _miembro(periodo, ruta_csv)
        ) as csv_binario:
            yield csv_binario


@contextmanager
def abrir_csv_empresas_texto(ruta_interna: tuple[str, str, str]) -> Iterator[TextIO]:
    """Abre el CSV como texto respetando su BOM real y el encoding configurado."""
    with abrir_csv_empresas(ruta_interna) as binario:
        buffer = BufferedReader(binario)
        encoding = "utf-8-sig" if buffer.peek(3)[:3] == b"\xef\xbb\xbf" else REEM_ENCODING
        texto = TextIOWrapper(buffer, encoding=encoding, newline="")
        try:
            yield texto
        finally:
            texto.detach()
