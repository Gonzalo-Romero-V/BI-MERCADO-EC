"""Descarga y simplifica la cartografía cantonal de Ecuador."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import requests
try:
    import shapefile
except ImportError:  # GDAL permite verificar localmente aun antes de instalar requirements.
    shapefile = None
from shapely.geometry import mapping, shape

from pipeline.common.config import DATA_EXTERNAL_DIR, TODAY_STR

NOMBRE_SALIDA = "cantones_ecuador_2024_simplificado.geojson"
PREFIJO_ADM2 = "ecu_adm_adm2_2024."
URL_CARTOGRAFIA = (
    "https://data.humdata.org/dataset/ab3c7592-3b0c-41cd-999a-2919a6b243f2/"
    "resource/d00145f6-141c-4bf2-a881-c32341ddec75/download/ecu_adm_2024.zip"
)
PROPIEDADES = ("ADM2_PCODE", "ADM2_ES", "ADM1_PCODE", "ADM1_ES")


def buscar_existente() -> Path | None:
    raiz = DATA_EXTERNAL_DIR / "cartografia_cantonal"
    candidatos = sorted(raiz.glob(f"*/{NOMBRE_SALIDA}"), reverse=True)
    return candidatos[0] if candidatos else None


def descargar_zip(url: str, destino: Path) -> None:
    print(f"Descargando cartografía desde {url}")
    with requests.get(url, stream=True, timeout=120) as respuesta:
        respuesta.raise_for_status()
        total = 0
        with destino.open("wb") as archivo:
            for bloque in respuesta.iter_content(chunk_size=4 * 1024 * 1024):
                archivo.write(bloque)
                total += len(bloque)
        print(f"ZIP descargado: {total / (1024 * 1024):.1f} MB")


def extraer_adm2(ruta_zip: Path, destino: Path) -> Path:
    extraidos = []
    with zipfile.ZipFile(ruta_zip) as comprimido:
        for miembro in comprimido.infolist():
            nombre = Path(miembro.filename).name
            if nombre.lower().startswith(PREFIJO_ADM2):
                salida = destino / nombre
                with comprimido.open(miembro) as origen, salida.open("wb") as archivo:
                    while bloque := origen.read(4 * 1024 * 1024):
                        archivo.write(bloque)
                extraidos.append(nombre)
    shp = destino / "ecu_adm_adm2_2024.shp"
    if not shp.exists():
        raise RuntimeError("El ZIP no contiene el shapefile cantonal ecu_adm_adm2_2024.shp")
    print(f"Archivos ADM2 extraídos ({len(extraidos)}): {', '.join(sorted(extraidos))}")
    return shp


def convertir(shp: Path, salida: Path) -> int:
    if shapefile is None:
        ogr2ogr = shutil.which("ogr2ogr")
        if ogr2ogr is None:
            raise RuntimeError(
                "Falta pyshp. Instale las dependencias con `pip install -r requirements.txt`."
            )
        temporal = salida.with_suffix(".geojsonl")
        subprocess.run(
            [
                ogr2ogr, "-f", "GeoJSONSeq", str(temporal), str(shp),
                "-select", ",".join(PROPIEDADES),
            ],
            check=True,
        )
        try:
            with temporal.open(encoding="utf-8") as origen:
                registros = (json.loads(linea.lstrip("\x1e")) for linea in origen if linea.strip())
                return escribir_features(registros, salida)
        finally:
            temporal.unlink(missing_ok=True)

    lector = shapefile.Reader(str(shp), encoding="utf-8")
    campos = [campo[0] for campo in lector.fields[1:]]
    faltantes = set(PROPIEDADES) - set(campos)
    if faltantes:
        raise RuntimeError(f"Faltan campos esperados en el shapefile: {sorted(faltantes)}")
    registros = (
        {
            "properties": dict(zip(campos, registro.record)),
            "geometry": registro.shape.__geo_interface__,
        }
        for registro in lector.iterShapeRecords()
    )
    return escribir_features(registros, salida)


def escribir_features(registros, salida: Path) -> int:
    features = []
    for registro in registros:
        atributos = registro["properties"]
        geometria = shape(registro["geometry"]).simplify(
            0.005, preserve_topology=True
        )
        features.append(
            {
                "type": "Feature",
                "properties": {clave: atributos.get(clave) for clave in PROPIEDADES},
                "geometry": mapping(geometria),
            }
        )
    salida.write_text(
        json.dumps({"type": "FeatureCollection", "features": features}, ensure_ascii=False),
        encoding="utf-8",
    )
    return len(features)


def main() -> None:
    existente = buscar_existente()
    if existente:
        print(f"{existente}: ya existe, nada que hacer")
        return

    destino = DATA_EXTERNAL_DIR / "cartografia_cantonal" / TODAY_STR
    destino.mkdir(parents=True, exist_ok=True)
    ruta_zip = destino / "ecu_adm_2024.zip"
    salida = destino / NOMBRE_SALIDA
    try:
        descargar_zip(URL_CARTOGRAFIA, ruta_zip)
        shp = extraer_adm2(ruta_zip, destino)
        cantidad = convertir(shp, salida)
    except Exception:
        if salida.exists():
            salida.unlink()
        raise
    print(f"GeoJSON generado: {salida}")
    print(f"Tamaño final: {salida.stat().st_size / 1024:.1f} KB")
    print(f"Features: {cantidad} (221 es el valor esperado)")


if __name__ == "__main__":
    main()
