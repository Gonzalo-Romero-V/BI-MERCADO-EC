"""Configuración compartida del pipeline: rutas, conexión a DB, alcance de años.

Ver docs/05_Planificacion/Decisiones_arquitectura.md para el razonamiento detrás
de estos valores (motor Postgres, alcance de 5 años, hosts de descarga SRI).
"""
from __future__ import annotations

import os
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_RAW_DIR = PROJECT_ROOT / "data" / "raw"
DATA_PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DATA_EXTERNAL_DIR = PROJECT_ROOT / "data" / "external"

TODAY_STR = date.today().isoformat()  # AAAA-MM-DD, usado para carpetas de snapshot

# Alcance de años confirmado para Fase 1 (ver Decisiones_arquitectura.md).
ANIO_ACTUAL = date.today().year
REEM_ANIOS = list(range(ANIO_ACTUAL - 5, ANIO_ACTUAL + 1))  # ultimos 5 anios + actual
SRI_ANIOS = list(range(ANIO_ACTUAL - 5, ANIO_ACTUAL + 1))

# --- REEM/DIEE (INEC) ---
# DECISION (2026-07-03, ver docs/03_Investigacion/Verificacion_ANDA_INEC_REEM.md, seccion
# "CORRECCION CRITICA"): NO usar ANDA como fuente de descarga. Se verifico empiricamente
# que para 2022-2025 el catalogo de ANDA sirve una MUESTRA DEL 1% (o un extracto reducido
# de tamano sospechoso) en vez del microdato completo, con una advertencia textual en la
# ficha del recurso que remite al portal ecuadorencifras.gob.ec para la base completa. Se
# confirmo por tamano de archivo real (HEAD request) que ecuadorencifras.gob.ec sirve el
# dato completo y consistente (300-770 MB por anio) para los 5 anios en alcance, mientras
# ANDA daba archivos de 12-72 MB para los mismos anios (solo 2021 resulto genuinamente
# completo en ANDA, pero para mantener una sola fuente/mecanismo simple se usa
# ecuadorencifras.gob.ec tambien para 2021).
#
# Cada entrada es una PAGINA (no necesariamente 1:1 con un anio): algunas paginas de
# ecuadorencifras.gob.ec bundlean dos anios en un mismo release (ej. "2024 definitivo y
# 2025 provisional" comparten los mismos archivos). Descargar cada pagina UNA sola vez.
REEM_SOURCE_PAGES = [
    {"periodo": "2021", "url": "https://www.ecuadorencifras.gob.ec/directorio-de-empresas-2021/"},
    {"periodo": "2022_y_2023-provisional", "url": "https://www.ecuadorencifras.gob.ec/registro-estadistico-de-empresas-2022-definitivo-y-2023-provisional/"},
    {"periodo": "2023", "url": "https://www.ecuadorencifras.gob.ec/registro-estadistico-de-empresas-2023-definitivo/"},
    {"periodo": "2024_y_2025-provisional", "url": "https://www.ecuadorencifras.gob.ec/directoriodeempresas/"},
]

# Umbral de alerta: los archivos principales de datos (SPSS_REEM_*, DATOS_ABIERTOS_REEM_*,
# SPSS_DIEE_*, BDD_DATOS_ABIERTOS_DIEE_*) deberian pesar cientos de MB. Un archivo con ese
# patron de nombre pero por debajo de este umbral es sospechoso de ser un extracto/muestra
# incompleta y debe generar una advertencia explicita, no fallar silenciosamente.
REEM_TAMANO_MINIMO_SOSPECHOSO_BYTES = 100 * 1024 * 1024  # 100 MB
REEM_PATRON_ARCHIVO_PRINCIPAL = r"(?i)(SPSS_REEM|DATOS_ABIERTOS_REEM|SPSS_DIEE|DATOS_ABIERTOS_DIEE)"

# ANDA queda documentado por si se necesita en el futuro como fuente secundaria, pero el
# pipeline de ingesta NO debe usarlo por defecto (ver decision arriba).
ANDA_BASE_URL = "https://anda.inec.gob.ec/anda5/index.php/api/catalog"

# --- Fase 2: normalizacion ---
# Archivo REEM elegido como fuente unica para catalogo_ciiu y mercado_local (Tabla A): el bundle
# "2024_y_2025-provisional" contiene un ZIP anidado con EMPRESAS_periodo_2012_2024.zip (acumulado,
# cubre 2021-2024) + EMPRESAS_periodo_2025.zip (provisional). Usar SOLO estos dos, no los bundles
# de anios anteriores (2021, 2022_y_2023-provisional, 2023) que quedan como snapshot crudo sin uso
# activo en la normalizacion, para evitar duplicar/mezclar revisiones distintas del mismo dato.
# Ver docs/03_Investigacion/Estructura_real_archivos_crudos.md
REEM_ARCHIVO_PRINCIPAL = "2024_y_2025-provisional_DATOS_ABIERTOS_REEM_2025.zip"
REEM_RUTA_INTERNA_EMPRESAS_2012_2024 = (
    "DATOS_ABIERTOS_REEM_2025/BDD_DATOS_ABIERTOS_EMPRESAS.zip",
    "EMPRESAS_periodo_2012_2024.zip",
    "EMPRESAS_periodo_2012_2024.csv",
)
REEM_RUTA_INTERNA_EMPRESAS_2025 = (
    "DATOS_ABIERTOS_REEM_2025/BDD_DATOS_ABIERTOS_EMPRESAS.zip",
    "EMPRESAS_periodo_2025.zip",
    "EMPRESAS_periodo_2025.csv",
)
REEM_ENCODING = "utf-16"
REEM_SEPARADOR = ";"

# --- SRI / datosabiertos.gob.ec (CKAN) ---
# IMPORTANTE: el dominio raiz (sin www) da 403. Usar siempre www.
CKAN_BASE_URL = "https://www.datosabiertos.gob.ec"
CKAN_ORGANIZATION = "sri-servicio-de-rentas-internas"

# Hosts de descarga de recursos reales observados durante la verificacion de Fase 0.
# Un mismo dataset puede resolver a cualquiera de estos hosts segun el recurso.
SRI_DOWNLOAD_HOSTS_PERMITIDOS = {
    "www.datosabiertos.gob.ec",
    "descargas.sri.gob.ec",
    "www.sri.gob.ec",
}

# Datasets SRI en alcance para Fase 1 (ver docs/02_Fuentes/SRI_Datasets_Abiertos.md).
# `busqueda` es el termino usado contra package_search; el slug real varia por año
# (naming inconsistente confirmado en Fase 0), no construir el slug por convencion.
SRI_DATASETS_EN_ALCANCE = [
    {"clave": "catastro_activos", "busqueda": "contribuyentes-activos-catastro", "carpeta_raw": "sri_catastro", "patron_recurso": r"(?i)^sri_activos"},
    {"clave": "catastro_inscripciones", "busqueda": "inscripciones-catastro", "carpeta_raw": "sri_catastro", "patron_recurso": r"(?i)inscripcion"},
    {"clave": "catastro_suspensiones", "busqueda": "suspensiones-catastro", "carpeta_raw": "sri_catastro", "patron_recurso": r"(?i)(suspension|cierre)"},
    {"clave": "recaudacion", "busqueda": "recaudacion", "carpeta_raw": "sri_recaudacion", "patron_recurso": r"(?i)recaudacion"},
    {"clave": "ventas_compras_f104", "busqueda": "ventas_compras", "carpeta_raw": "sri_f104", "patron_recurso": r"(?i)ventas"},
    {"clave": "comprobantes_cel", "busqueda": "comprobantes-emitidos-cel", "carpeta_raw": "sri_comprobantes", "patron_recurso": r"(?i)^(sri_)?comprobantes_cel"},
]

# Datasets detectados en Fase 0 pero diferidos por decision explicita del usuario.
# No incluir en la Fase 1. Ver docs/02_Fuentes/SRI_Datasets_Abiertos.md.
SRI_DATASETS_DIFERIDOS = [
    "contribuyentes_especiales",
    "catastro-empresas-fantasmas",
    "sri_autorizados_oficio_fe",
]


def postgres_dsn() -> str:
    host = os.environ.get("POSTGRES_HOST", "localhost")
    port = os.environ.get("POSTGRES_PORT", "5432")
    db = os.environ.get("POSTGRES_DB", "inec_sri_bi")
    user = os.environ.get("POSTGRES_USER", "inec_sri_bi")
    password = os.environ.get("POSTGRES_PASSWORD", "inec_sri_bi")
    return f"postgresql://{user}:{password}@{host}:{port}/{db}"
