"""Utilidades de E/S compartidas por los scripts de ingesta.

Convenciones (ver docs/05_Planificacion/Decisiones_arquitectura.md):
- Cada fuente escribe su crudo en data/raw/<carpeta_raw>/<AAAA-MM-DD>/
- Cada descarga se registra en manifest.jsonl dentro de esa misma carpeta de snapshot,
  una linea JSON por archivo descargado (fuente, dataset, periodo, url, ruta, hash, fecha).
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import requests

from pipeline.common.config import DATA_RAW_DIR, TODAY_STR


def snapshot_dir(carpeta_raw: str) -> Path:
    d = DATA_RAW_DIR / carpeta_raw / TODAY_STR
    d.mkdir(parents=True, exist_ok=True)
    return d


def sha256_de_archivo(ruta: Path) -> str:
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for bloque in iter(lambda: f.read(1024 * 1024), b""):
            h.update(bloque)
    return h.hexdigest()


def descargar_archivo(url: str, destino: Path, timeout: int = 120) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with requests.get(url, stream=True, timeout=timeout) as r:
        r.raise_for_status()
        with open(destino, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 1024):
                f.write(chunk)
    return destino


def registrar_manifest(carpeta_snapshot: Path, entrada: dict[str, Any]) -> None:
    manifest_path = carpeta_snapshot / "manifest.jsonl"
    with open(manifest_path, "a", encoding="utf-8") as f:
        f.write(json.dumps(entrada, ensure_ascii=False) + "\n")
