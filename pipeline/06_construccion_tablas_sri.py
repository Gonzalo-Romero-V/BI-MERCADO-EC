"""Normaliza los cinco datasets SRI y los carga en sus tablas analiticas."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import csv
import hashlib
import io
import re
import tarfile
import time
import unicodedata
import zipfile
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation

from pipeline.common.config import DATA_RAW_DIR, TODAY_STR
from pipeline.common.db import get_connection

SNAPSHOT = "2026-07-03" if (DATA_RAW_DIR / "sri_catastro" / "2026-07-03").exists() else TODAY_STR

ALIAS_CANTON = {
    ("PICHINCHA", "QUITO"): "Distrito Metropolitano de Quito",
    ("ORELLANA", "ORELLANA"): "Francisco de Orellana",
}


@dataclass
class Resultado:
    leidas: int = 0
    insertadas: int = 0
    descartadas_geografia: int = 0
    segundos: float = 0.0
    error: str | None = None


def normalizar(valor: str | None) -> str:
    texto = unicodedata.normalize("NFKD", (valor or "").strip().replace("-", " "))
    return " ".join(texto.encode("ascii", "ignore").decode().upper().split())


def numero(valor: str | None, *, entero: bool = False):
    texto = (valor or "").strip()
    if not texto:
        return None
    try:
        valor_decimal = Decimal(texto.replace(",", "."))
        return int(valor_decimal) if entero else valor_decimal
    except InvalidOperation as error:
        raise ValueError(f"numero SRI invalido: {texto!r}") from error


def mes_descripcion(valor: str) -> int:
    coincidencia = re.match(r"\s*(\d{1,2})", valor or "")
    if not coincidencia:
        raise ValueError(f"mes SRI invalido: {valor!r}")
    return int(coincidencia.group(1))


def lookups_geografia(conn):
    provincias = {}
    cantones = {}
    for cp, provincia, cc, canton in conn.execute(
        "SELECT codigo_provincia, provincia, codigo_canton, canton FROM catalogo_geografia"
    ):
        provincias[normalizar(provincia)] = (cp, provincia)
        if canton:
            clave_provincia = normalizar(provincia)
            dato = (cp, provincia, cc, canton)
            cantones[(clave_provincia, normalizar(canton))] = dato
            if "(" in canton:
                cantones[(clave_provincia, normalizar(canton.split("(", 1)[0]))] = dato
    return provincias, cantones


def resolver_provincia(provincias, nombre):
    return provincias.get(normalizar(nombre))


def resolver_canton(cantones, provincia, canton):
    clave = (normalizar(provincia), normalizar(canton))
    alias = ALIAS_CANTON.get(clave)
    if alias:
        return cantones.get((clave[0], normalizar(alias)))
    return cantones.get(clave)


def archivos_unicos(rutas):
    vistos = set()
    for ruta in sorted(set(rutas)):
        digest = hashlib.sha256(ruta.read_bytes()).digest()
        if digest not in vistos:
            vistos.add(digest)
            yield ruta


@contextmanager
def csv_tar(ruta):
    with tarfile.open(ruta, "r:gz") as archivo:
        miembros = [m for m in archivo.getmembers() if m.isfile()]
        if len(miembros) != 1:
            raise ValueError(f"{ruta.name}: se esperaba un miembro, hay {len(miembros)}")
        binario = archivo.extractfile(miembros[0])
        with io.TextIOWrapper(binario, encoding="latin1", newline="") as texto:
            yield csv.DictReader(texto, delimiter="|")


@contextmanager
def csv_plano(ruta):
    with ruta.open("rb") as binario:
        muestra = binario.read(4096)
        binario.seek(0)
        encoding = "utf-8-sig" if muestra.startswith(b"\xef\xbb\xbf") else "latin1"
        primera = muestra.decode(encoding, errors="replace").splitlines()[0]
        delimitador = max(("|", ",", "\t"), key=primera.count)
        with io.TextIOWrapper(binario, encoding=encoding, newline="") as texto:
            yield csv.DictReader(texto, delimiter=delimitador)


@contextmanager
def csv_zip(ruta):
    with zipfile.ZipFile(ruta) as archivo:
        miembros = [n for n in archivo.namelist() if not n.endswith("/")]
        if len(miembros) != 1:
            raise ValueError(f"{ruta.name}: se esperaba un miembro, hay {len(miembros)}")
        with archivo.open(miembros[0]) as binario:
            muestra = binario.read(4096)
            binario.seek(0)
            try:
                muestra.decode("utf-8-sig")
                encoding = "utf-8-sig"
            except UnicodeDecodeError:
                encoding = "latin1"
            primera = muestra.decode(encoding, errors="replace").splitlines()[0]
            delimitador = max(("|", ",", "\t"), key=primera.count)
            with io.TextIOWrapper(binario, encoding=encoding, newline="") as texto:
                yield csv.DictReader(texto, delimiter=delimitador)


def cargar_catastro_activos() -> Resultado:
    resultado = Resultado()
    inicio = time.perf_counter()
    carpeta = DATA_RAW_DIR / "sri_catastro" / SNAPSHOT
    rutas = [
        ruta for ruta in carpeta.glob("*.csv")
        if re.search(r"(?i)(?:^|_)sri_activos_\d{4}\.csv$", ruta.name)
    ]
    with get_connection() as conn, conn.cursor() as cursor:
        _, cantones = lookups_geografia(conn)
        secciones = {fila[0] for fila in conn.execute("SELECT codigo_seccion FROM catalogo_ciiu_seccion")}
        cursor.execute("TRUNCATE sri_catastro_activos RESTART IDENTITY")
        consulta = """COPY sri_catastro_activos
            (codigo_provincia, provincia, canton, parroquia, codigo_seccion, anio, mes,
             tipo_contribuyente, total_contribuyentes) FROM STDIN"""
        with cursor.copy(consulta) as copia:
            for ruta in archivos_unicos(rutas):
                try:
                    with tarfile.open(ruta, mode="r:gz"):
                        lector = csv_tar
                except tarfile.ReadError:
                    lector = csv_plano
                with lector(ruta) as filas:
                    requeridas = {"DESCRIPCION_CANTON", "DESCRIPCION_PARROQUIA", "DESCRIPCION_TIPO"}
                    if not requeridas.issubset(filas.fieldnames or []):
                        continue
                    for fila in filas:
                        resultado.leidas += 1
                        if fila["CODIGO_OPERA_FAMILIA"].strip() not in secciones:
                            continue
                        geo = resolver_canton(cantones, fila["DESCRIPCION_PROVINCIA"], fila["DESCRIPCION_CANTON"])
                        if not geo:
                            resultado.descartadas_geografia += 1
                            continue
                        cp, provincia, _, canton = geo
                        copia.write_row((cp, provincia, canton, fila["DESCRIPCION_PARROQUIA"].strip() or None,
                            fila["CODIGO_OPERA_FAMILIA"].strip(), int(fila["DFC_ANIO_PK"]),
                            mes_descripcion(fila["DFC_DESCRIPCION_MES"]), fila["DESCRIPCION_TIPO"].strip() or None,
                            numero(fila["TOTAL"], entero=True)))
                        resultado.insertadas += 1
        conn.commit()
    resultado.segundos = time.perf_counter() - inicio
    return resultado


def cargar_inscripciones_suspensiones() -> Resultado:
    resultado = Resultado()
    inicio = time.perf_counter()
    carpeta = DATA_RAW_DIR / "sri_catastro" / SNAPSHOT
    candidatos = [p for p in carpeta.glob("*.csv") if re.search(r"(?i)(inscripciones|cierres|suspensiones)", p.name)]
    acumulados = {}
    with get_connection() as conn, conn.cursor() as cursor:
        provincias, _ = lookups_geografia(conn)
        secciones = {fila[0] for fila in conn.execute("SELECT codigo_seccion FROM catalogo_ciiu_seccion")}
        cursor.execute("TRUNCATE dinamica_provincial RESTART IDENTITY")
        for ruta in archivos_unicos(candidatos):
            try:
                with tarfile.open(ruta, mode="r:gz"):
                    lector = csv_tar
            except tarfile.ReadError:
                lector = csv_plano
            campo = "inscripciones_nuevas" if re.search(r"(?i)inscripciones", ruta.name) else "suspensiones"
            with lector(ruta) as filas:
                requeridas = {"DESCRIPCION_PROVINCIA", "CODIGO_OPERA_FAMILIA", "DFC_ANIO_PK"}
                if not requeridas.issubset(filas.fieldnames or []):
                    continue
                for fila in filas:
                    resultado.leidas += 1
                    if fila["CODIGO_OPERA_FAMILIA"].strip() not in secciones:
                        continue
                    geo = resolver_provincia(provincias, fila["DESCRIPCION_PROVINCIA"])
                    if not geo:
                        resultado.descartadas_geografia += 1
                        continue
                    cp, provincia = geo
                    clave = (cp, provincia, fila["CODIGO_OPERA_FAMILIA"].strip(), int(fila["DFC_ANIO_PK"]), mes_descripcion(fila["DFC_DESCRIPCION_MES"]))
                    dato = acumulados.setdefault(clave, [0, 0])
                    dato[0 if campo == "inscripciones_nuevas" else 1] += numero(fila["TOTAL"], entero=True) or 0
        consulta = """INSERT INTO dinamica_provincial
            (codigo_provincia, provincia, codigo_seccion, anio, mes, inscripciones_nuevas, suspensiones)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (codigo_provincia, codigo_seccion, anio, mes) DO UPDATE SET
              provincia=EXCLUDED.provincia,
              inscripciones_nuevas=EXCLUDED.inscripciones_nuevas,
              suspensiones=EXCLUDED.suspensiones, fecha_carga=now()"""
        filas_db = [(*clave, valores[0], valores[1]) for clave, valores in acumulados.items()]
        cursor.executemany(consulta, filas_db)
        resultado.insertadas = len(filas_db)
        conn.commit()
    resultado.segundos = time.perf_counter() - inicio
    return resultado


def cargar_recaudacion() -> Resultado:
    resultado = Resultado()
    inicio = time.perf_counter()
    carpeta = DATA_RAW_DIR / "sri_recaudacion" / SNAPSHOT
    with get_connection() as conn, conn.cursor() as cursor:
        _, cantones = lookups_geografia(conn)
        secciones = {fila[0] for fila in conn.execute("SELECT codigo_seccion FROM catalogo_ciiu_seccion")}
        cursor.execute("TRUNCATE sri_recaudacion RESTART IDENTITY")
        with cursor.copy("""COPY sri_recaudacion (codigo_provincia, provincia, canton, codigo_seccion,
            anio, mes, grupo_impuesto, tipo_contribuyente, valor_recaudado) FROM STDIN""") as copia:
            for ruta in archivos_unicos(carpeta.glob("*sri_recaudacion_*.csv")):
                with csv_plano(ruta) as filas:
                    for fila in filas:
                        resultado.leidas += 1
                        if fila["CODIGO_OPERA_FAMILIA"].strip() not in secciones:
                            continue
                        geo = resolver_canton(cantones, fila["PROVINCIA"], fila["CANTON"])
                        if not geo:
                            resultado.descartadas_geografia += 1
                            continue
                        cp, provincia, _, canton = geo
                        copia.write_row((cp, provincia, canton, fila["CODIGO_OPERA_FAMILIA"].strip(),
                            int(fila["ANIO"]), mes_descripcion(fila["MES"]), fila["GRUPO_IMPUESTO"].strip() or None,
                            fila["TIPO_CONTRIBUYENTE"].strip() or None, numero(fila["VALOR_RECAUDADO"])))
                        resultado.insertadas += 1
        conn.commit()
    resultado.segundos = time.perf_counter() - inicio
    return resultado


def cargar_f104() -> Resultado:
    resultado = Resultado()
    inicio = time.perf_counter()
    carpeta = DATA_RAW_DIR / "sri_f104" / SNAPSHOT
    campos = ["VENTAS_NETAS_TARIFA_12", "VENTAS_NETAS_TARIFA_0", "EXPORTACIONES",
              "COMPRAS_NETAS_TARIFA_12", "COMPRAS_NETAS_TARIFA_0", "IMPORTACIONES",
              "TOTAL_VENTAS", "TOTAL_COMPRAS"]
    with get_connection() as conn, conn.cursor() as cursor:
        _, cantones = lookups_geografia(conn)
        secciones = {fila[0] for fila in conn.execute("SELECT codigo_seccion FROM catalogo_ciiu_seccion")}
        cursor.execute("TRUNCATE sri_ventas_f104 RESTART IDENTITY")
        with cursor.copy("""COPY sri_ventas_f104 (codigo_provincia, provincia, canton, codigo_seccion,
            anio, mes, ventas_netas_tarifa_12, ventas_netas_tarifa_0, exportaciones,
            compras_netas_tarifa_12, compras_netas_tarifa_0, importaciones, total_ventas, total_compras)
            FROM STDIN""") as copia:
            for ruta in archivos_unicos(carpeta.glob("*sri_ventas_*.csv")):
                with csv_plano(ruta) as filas:
                    for fila in filas:
                        resultado.leidas += 1
                        if fila["CODIGO_SECTOR_N1"].strip() not in secciones:
                            continue
                        geo = resolver_canton(cantones, fila["PROVINCIA"], fila["CANTON"])
                        if not geo:
                            resultado.descartadas_geografia += 1
                            continue
                        cp, provincia, _, canton = geo
                        anio = fila.get("AÑO") or fila.get("AÃ‘O") or fila.get("ANIO")
                        valores = dict(fila)
                        valores["VENTAS_NETAS_TARIFA_12"] = valores.get("VENTAS_NETAS_TARIFA_12") or valores.get("VENTAS_NETAS_TARIFA_GRAVADA")
                        valores["COMPRAS_NETAS_TARIFA_12"] = valores.get("COMPRAS_NETAS_TARIFA_12") or valores.get("COMPRAS_NETAS_TARIFA_GRAVADA")
                        copia.write_row((cp, provincia, canton, fila["CODIGO_SECTOR_N1"].strip(), int(anio),
                            int(fila["MES"]), *(numero(valores.get(c)) for c in campos)))
                        resultado.insertadas += 1
        conn.commit()
    resultado.segundos = time.perf_counter() - inicio
    return resultado


def cargar_cel() -> Resultado:
    resultado = Resultado()
    inicio = time.perf_counter()
    carpeta = DATA_RAW_DIR / "sri_comprobantes" / SNAPSHOT
    nombres = [
        f"comprobantes_cel_{anio}_SRI_comprobantes_cel_{anio}.zip" for anio in range(2021, 2024)
    ] + ["comprobantes_cel_2024_COMPROBANTES_CEL_2024.zip", "comprobantes_cel_2025_COMPROBANTES_CEL_2025.csv"]
    with get_connection() as conn, conn.cursor() as cursor:
        _, cantones = lookups_geografia(conn)
        cursor.execute("TRUNCATE actividad_transaccional_cantonal RESTART IDENTITY")
        with cursor.copy("""COPY actividad_transaccional_cantonal
            (codigo_provincia, provincia, codigo_canton, canton, parroquia, codigo_seccion, anio, mes,
             tipo_documento, tipo_contribuyente, total_comprobantes, descripcion_actividad_texto)
            FROM STDIN""") as copia:
            for nombre in nombres:
                ruta = carpeta / nombre
                with ruta.open("rb") as prueba:
                    if prueba.read(2) != b"PK":
                        raise ValueError(f"{nombre} no tiene magic bytes ZIP")
                with csv_zip(ruta) as filas:
                    for fila in filas:
                        resultado.leidas += 1
                        geo = resolver_canton(cantones, fila["PROVINCIA_CONTRIBUYENTE"], fila["CANTON_CONTRIBUYENTE"])
                        if not geo:
                            resultado.descartadas_geografia += 1
                            continue
                        cp, provincia, cc, canton = geo
                        total = fila.get("SUM_TOTAL") or fila.get("TOTAL_COMPROBANTES") or fila.get("SUM(BDW_MVW_ESTADISTICA_GENRAL_CEL.TOTAL_COMPROBANTES)")
                        tipo_documento = fila.get("COD_OPE_TIPO_DOCUMENTO_ADM") or fila.get("TIPO_DOCUMENTO")
                        if tipo_documento is None:
                            tipo_documento = next((v for k, v in fila.items() if k.startswith("CASEWHEN")), None)
                        copia.write_row((cp, provincia, cc, canton, fila["PARROQUIA_CONTRIBUYENTE"].strip() or None,
                            None, int(fila["ANIO_EMISION"]), int(fila["MES_EMISION"]),
                            (tipo_documento or "").strip() or None,
                            fila["TIPO_CONTRIBUYENTE"].strip() or None, numero(total, entero=True),
                            fila["ACTIVIDAD_ECONOMICA_PRINCIPAL"].strip() or None))
                        resultado.insertadas += 1
        conn.commit()
    resultado.segundos = time.perf_counter() - inicio
    return resultado


def ejecutar() -> None:
    with get_connection() as conn:
        geografia, ciiu = conn.execute("""SELECT (SELECT count(*) FROM catalogo_geografia),
            (SELECT count(*) FROM catalogo_ciiu_seccion)""").fetchone()
    print(f"Prerequisitos: catalogo_geografia={geografia}, catalogo_ciiu_seccion={ciiu}", flush=True)
    if not geografia or not ciiu:
        print("Carga detenida: los catalogos requeridos estan vacios.")
        return
    pasos = [
        ("catastro_activos", cargar_catastro_activos),
        ("inscripciones_suspensiones", cargar_inscripciones_suspensiones),
        ("recaudacion", cargar_recaudacion),
        ("f104", cargar_f104),
        ("cel", cargar_cel),
    ]
    resultados = {}
    for nombre, funcion in pasos:
        print(f"Iniciando {nombre}...", flush=True)
        inicio = time.perf_counter()
        try:
            resultados[nombre] = funcion()
        except Exception as error:
            resultados[nombre] = Resultado(segundos=time.perf_counter() - inicio, error=f"{type(error).__name__}: {error}")
        dato = resultados[nombre]
        print(f"{nombre}: leidas={dato.leidas}, insertadas={dato.insertadas}, descartadas_geografia={dato.descartadas_geografia}, tiempo={dato.segundos:.2f}s" + (f", ERROR={dato.error}" if dato.error else ""), flush=True)


if __name__ == "__main__":
    ejecutar()
