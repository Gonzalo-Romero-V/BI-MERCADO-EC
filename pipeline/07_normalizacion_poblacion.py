"""Carga las proyecciones cantonales de poblacion del INEC para 2021-2025."""
import importlib.util
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from openpyxl import load_workbook
import requests

from pipeline.common.config import DATA_EXTERNAL_DIR, TODAY_STR
from pipeline.common.db import get_connection

NOMBRE_ARCHIVO = "Total_cantonal_2010-2035.xlsx"
URL_POBLACION = (
    "https://www.ecuadorencifras.gob.ec/documentos/web-inec/Poblacion_y_Demografia/"
    "Proyecciones_Poblacionales/censo_2022/revision_2024_areas/Cantonal.zip"
)
ANIOS = set(range(2021, 2026))
ALIAS_PROVINCIA_HOJA = {
    "Morona": "Morona Santiago",
    "Zamora": "Zamora Chinchipe",
    "Santo Domingo": "Santo Domingo de los Tsachilas",
}


def cargar_geografia_compartida():
    ruta = Path(__file__).with_name("06_construccion_tablas_sri.py")
    spec = importlib.util.spec_from_file_location("construccion_tablas_sri", ruta)
    modulo = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = modulo
    spec.loader.exec_module(modulo)
    return modulo.lookups_geografia, modulo.resolver_canton


def asegurar_archivo_poblacion() -> Path:
    raiz = DATA_EXTERNAL_DIR / "poblacion_inec"
    existentes = sorted(raiz.glob(f"*/{NOMBRE_ARCHIVO}"), reverse=True)
    if existentes:
        print(f"Archivo de población existente: {existentes[0]}")
        return existentes[0]

    destino_dir = raiz / TODAY_STR
    destino_dir.mkdir(parents=True, exist_ok=True)
    ruta_zip = destino_dir / "Cantonal.zip"
    destino = destino_dir / NOMBRE_ARCHIVO
    try:
        print(f"Descargando proyecciones cantonales desde {URL_POBLACION}")
        with requests.get(URL_POBLACION, stream=True, timeout=120) as respuesta:
            respuesta.raise_for_status()
            with ruta_zip.open("wb") as archivo:
                for bloque in respuesta.iter_content(chunk_size=1024 * 1024):
                    archivo.write(bloque)
        with zipfile.ZipFile(ruta_zip) as comprimido:
            miembros = [m for m in comprimido.infolist() if Path(m.filename).name == NOMBRE_ARCHIVO]
            if not miembros:
                raise RuntimeError(f"el ZIP no contiene {NOMBRE_ARCHIVO}")
            with comprimido.open(miembros[0]) as origen, destino.open("wb") as salida:
                while bloque := origen.read(1024 * 1024):
                    salida.write(bloque)
        print(f"Archivo de población descargado y extraído: {destino}")
        return destino
    except Exception as error:
        if destino.exists():
            destino.unlink()
        raise RuntimeError(
            "No se pudo obtener el archivo de población del INEC; "
            "verifique la conexión y si la URL de origen cambió."
        ) from error


def main():
    ruta = asegurar_archivo_poblacion()
    lookups_geografia, resolver_canton = cargar_geografia_compartida()
    insertadas = 0
    descartadas = 0
    libro = load_workbook(ruta, read_only=True, data_only=True)
    with get_connection() as conn, conn.cursor() as cursor:
        _, cantones = lookups_geografia(conn)
        consulta = """INSERT INTO poblacion_cantonal
            (codigo_provincia, codigo_canton, anio, poblacion)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (codigo_provincia, codigo_canton, anio) DO UPDATE SET
              poblacion = EXCLUDED.poblacion, fecha_carga = now()"""
        for hoja in libro.worksheets:
            if hoja.title == "Indice":
                continue
            filas = hoja.iter_rows(values_only=True)
            for encabezado in filas:
                if any(valor == 2010 for valor in encabezado):
                    break
            else:
                raise ValueError(f"{hoja.title}: no se encontro el encabezado de anios")
            columnas = {i: int(valor) for i, valor in enumerate(encabezado)
                        if isinstance(valor, (int, float)) and int(valor) in ANIOS}
            next(filas, None)  # total provincial
            for fila in filas:
                canton = fila[1] if len(fila) > 1 else None
                if canton is None or not str(canton).strip():
                    break
                provincia = ALIAS_PROVINCIA_HOJA.get(hoja.title, hoja.title)
                geo = resolver_canton(cantones, provincia, str(canton))
                if not geo:
                    descartadas += len(columnas)
                    continue
                cp, _, cc, _ = geo
                datos = [(cp, cc, anio, int(fila[columna]))
                         for columna, anio in columnas.items() if fila[columna] is not None]
                cursor.executemany(consulta, datos)
                insertadas += len(datos)
        conn.commit()
        cursor.execute("SELECT COUNT(DISTINCT codigo_canton) FROM poblacion_cantonal")
        cantones_cargados = cursor.fetchone()[0]
    libro.close()
    print(f"Filas insertadas/actualizadas: {insertadas}")
    print(f"Filas descartadas por geografia: {descartadas}")
    print(f"Cantones distintos en poblacion_cantonal: {cantones_cargados} (catalogo: 222)")


if __name__ == "__main__":
    main()
