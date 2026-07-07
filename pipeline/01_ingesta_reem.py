"""Descarga y registra los archivos crudos REEM/DIEE publicados por INEC."""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import re
import time
from datetime import datetime, timezone
from urllib.parse import unquote, urljoin, urlsplit

import requests

from pipeline.common.config import (
    REEM_PATRON_ARCHIVO_PRINCIPAL,
    REEM_SOURCE_PAGES,
    REEM_TAMANO_MINIMO_SOSPECHOSO_BYTES,
)
from pipeline.common.db import get_connection, registrar_ingesta
from pipeline.common.io_utils import registrar_manifest, sha256_de_archivo, snapshot_dir


TIMEOUT_PAGINA = 30
TIMEOUT_DESCARGA = (30, 60)
REINTENTOS_DESCARGA = 3
TAMANO_BLOQUE = 1024 * 1024
PATRON_ENLACE = re.compile(
    r"href\s*=\s*(['\"])([^'\"]+\.(?:zip|rar|sav)(?:\?[^'\"]*)?)\1",
    re.IGNORECASE,
)


def extraer_enlaces(session: requests.Session, pagina_url: str) -> list[str]:
    respuesta = session.get(pagina_url, timeout=TIMEOUT_PAGINA)
    respuesta.raise_for_status()
    enlaces = [
        urljoin(pagina_url, coincidencia[1])
        for coincidencia in PATRON_ENLACE.findall(respuesta.text)
    ]
    return list(dict.fromkeys(enlaces))


def nombre_recurso(url: str) -> str:
    nombre = Path(unquote(urlsplit(url).path)).name
    nombre = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", nombre)
    if not nombre:
        raise ValueError(f"el enlace no contiene un nombre de archivo: {url}")
    return nombre


def descargar_recurso(
    session: requests.Session, url: str, destino: Path
) -> tuple[Path, bool]:
    if destino.exists() and destino.stat().st_size > 0:
        return destino, True

    temporal = destino.with_name(f"{destino.name}.part")
    ultimo_error: Exception | None = None
    for intento in range(1, REINTENTOS_DESCARGA + 1):
        posicion = temporal.stat().st_size if temporal.exists() else 0
        headers = {"Range": f"bytes={posicion}-"} if posicion else {}
        try:
            with session.get(
                url, stream=True, timeout=TIMEOUT_DESCARGA, headers=headers
            ) as respuesta:
                respuesta.raise_for_status()
                reanudando = posicion > 0 and respuesta.status_code == 206
                modo = "ab" if reanudando else "wb"
                bytes_respuesta = 0
                with open(temporal, modo) as archivo:
                    for bloque in respuesta.iter_content(chunk_size=TAMANO_BLOQUE):
                        if bloque:
                            archivo.write(bloque)
                            bytes_respuesta += len(bloque)

                content_length = respuesta.headers.get("Content-Length")
                if content_length is not None and bytes_respuesta != int(content_length):
                    raise IOError(
                        f"respuesta incompleta: {bytes_respuesta} de {content_length} bytes"
                    )
                temporal.replace(destino)
                return destino, False
        except Exception as exc:
            ultimo_error = exc
            if intento < REINTENTOS_DESCARGA:
                print(
                    f"    Reintento {intento + 1}/{REINTENTOS_DESCARGA} para "
                    f"{destino.name}: {exc}",
                    flush=True,
                )
                time.sleep(2**intento)

    raise RuntimeError(
        f"descarga incompleta tras {REINTENTOS_DESCARGA} intentos: {ultimo_error}"
    )


def registrar_descarga(
    carpeta: Path, periodo: str, url: str, ruta: Path
) -> None:
    hash_archivo = sha256_de_archivo(ruta)
    entrada = {
        "fuente": "INEC-REEM",
        "dataset": ruta.name,
        "periodo": periodo,
        "url_origen": url,
        "ruta_archivo_crudo": str(ruta),
        "hash_archivo": hash_archivo,
        "fecha_descarga": datetime.now(timezone.utc).isoformat(),
    }
    registrar_manifest(carpeta, entrada)
    with get_connection() as conn:
        registrar_ingesta(
            conn,
            fuente=entrada["fuente"],
            dataset=entrada["dataset"],
            periodo=periodo,
            url_origen=url,
            ruta_archivo_crudo=str(ruta),
            hash_archivo=hash_archivo,
        )


def main() -> int:
    contadores = {
        "paginas": 0,
        "encontrados": 0,
        "descargados": 0,
        "omitidos": 0,
        "fallidos": 0,
    }
    sospechosos: list[str] = []
    carpeta = snapshot_dir("inec_reem")
    session = requests.Session()
    session.headers["User-Agent"] = "INEC-SRI-BI/1.0"

    for fuente in REEM_SOURCE_PAGES:
        periodo = fuente["periodo"]
        pagina_url = fuente["url"]
        contadores["paginas"] += 1
        print(f"Página {periodo}: {pagina_url}", flush=True)
        try:
            enlaces = extraer_enlaces(session, pagina_url)
            contadores["encontrados"] += len(enlaces)
            print(f"  Enlaces encontrados: {len(enlaces)}", flush=True)
        except Exception as exc:
            contadores["fallidos"] += 1
            print(f"  ERROR al procesar la página: {exc}", flush=True)
            continue

        for url in enlaces:
            try:
                destino = carpeta / f"{periodo}_{nombre_recurso(url)}"
                ruta, omitido = descargar_recurso(session, url, destino)
                if omitido:
                    contadores["omitidos"] += 1
                    print(f"  OMITIDO (ya existe): {ruta.name}", flush=True)
                    continue

                tamano = ruta.stat().st_size
                if (
                    re.search(REEM_PATRON_ARCHIVO_PRINCIPAL, ruta.name)
                    and tamano < REEM_TAMANO_MINIMO_SOSPECHOSO_BYTES
                ):
                    advertencia = (
                        f"{ruta.name} pesa solo {tamano} bytes, sospechoso de ser "
                        "muestra incompleta"
                    )
                    sospechosos.append(advertencia)
                    print(f"  ADVERTENCIA: {advertencia}", flush=True)

                registrar_descarga(carpeta, periodo, url, ruta)
                contadores["descargados"] += 1
                print(
                    f"  DESCARGADO Y REGISTRADO: {ruta.name} ({tamano} bytes)",
                    flush=True,
                )
            except Exception as exc:
                contadores["fallidos"] += 1
                print(f"  ERROR al descargar {url}: {exc}", flush=True)

    print(
        "Resumen: "
        f"páginas procesadas={contadores['paginas']}, "
        f"archivos encontrados={contadores['encontrados']}, "
        f"descargados={contadores['descargados']}, "
        f"omitidos={contadores['omitidos']}, "
        f"fallidos={contadores['fallidos']}",
        flush=True,
    )
    if sospechosos:
        print("Archivos con tamaño sospechoso:", flush=True)
        for advertencia in sospechosos:
            print(f"  - {advertencia}", flush=True)
    else:
        print("Archivos con tamaño sospechoso: ninguno", flush=True)
    return 1 if contadores["encontrados"] == 0 else 0


if __name__ == "__main__":
    sys.exit(main())
