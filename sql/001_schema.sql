-- Esquema inicial. Ver docs/04_Modelo_Datos/Esquema_conceptual.md para el diseño conceptual
-- y docs/05_Planificacion/Decisiones_arquitectura.md para el razonamiento de motor.

CREATE SCHEMA IF NOT EXISTS inec_sri_bi;
SET search_path TO inec_sri_bi;

-- Catálogo de referencia: homologación CIIU entre fuentes.
-- Ver docs/03_Investigacion/Verificacion_CIIU_compatibilidad.md
CREATE TABLE catalogo_ciiu (
    codigo_ciiu_4d      VARCHAR(4)  PRIMARY KEY,   -- nivel de clase, usado por REEM
    descripcion         TEXT        NOT NULL,
    seccion             CHAR(1)     NOT NULL,
    division            VARCHAR(2)  NOT NULL,
    grupo               VARCHAR(3)  NOT NULL
);

-- Catálogo de referencia: homologación geográfica (división político-administrativa INEC)
CREATE TABLE catalogo_geografia (
    codigo_provincia    VARCHAR(2)  NOT NULL,
    provincia           TEXT        NOT NULL,
    codigo_canton       VARCHAR(4),
    canton              TEXT,
    codigo_parroquia    VARCHAR(6),
    parroquia           TEXT,
    PRIMARY KEY (codigo_provincia, codigo_canton, codigo_parroquia)
);

-- Tabla A: mercado_local (grano cantón x CIIU x año, fuente REEM/INEC)
CREATE TABLE mercado_local (
    id                      BIGSERIAL PRIMARY KEY,
    codigo_provincia        VARCHAR(2)  NOT NULL,
    provincia               TEXT        NOT NULL,
    codigo_canton           VARCHAR(4)  NOT NULL,
    canton                  TEXT        NOT NULL,
    codigo_ciiu_4d          VARCHAR(4)  NOT NULL REFERENCES catalogo_ciiu(codigo_ciiu_4d),
    anio                    INTEGER     NOT NULL,
    numero_empresas_activas INTEGER,
    ventas_totales          NUMERIC(18,2),
    personal_ocupado        INTEGER,
    es_provisional          BOOLEAN     NOT NULL DEFAULT FALSE,
    fuente                  TEXT        NOT NULL DEFAULT 'REEM',
    fecha_carga             TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (codigo_canton, codigo_ciiu_4d, anio)
);

-- Tabla B: dinamica_provincial (grano provincia x CIIU x mes, fuente SRI catastro/recaudación/F104)
CREATE TABLE dinamica_provincial (
    id                      BIGSERIAL PRIMARY KEY,
    codigo_provincia        VARCHAR(2)  NOT NULL,
    provincia               TEXT        NOT NULL,
    codigo_ciiu_4d          VARCHAR(4)  NOT NULL REFERENCES catalogo_ciiu(codigo_ciiu_4d),
    anio                    INTEGER     NOT NULL,
    mes                     INTEGER     NOT NULL CHECK (mes BETWEEN 1 AND 12),
    contribuyentes_activos  INTEGER,
    inscripciones_nuevas    INTEGER,
    suspensiones            INTEGER,
    ventas_declaradas_f104  NUMERIC(18,2),
    recaudacion_impuestos   NUMERIC(18,2),
    fuente                  TEXT        NOT NULL DEFAULT 'SRI',
    fecha_carga             TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (codigo_provincia, codigo_ciiu_4d, anio, mes)
);

-- Tabla C: actividad_transaccional_cantonal (grano cantón x parroquia x CIIU x mes, fuente SRI comprobantes CEL)
-- Añadida tras verificar que CEL SÍ llega a nivel cantonal/parroquial.
-- Ver docs/03_Investigacion/Verificacion_geografia_comprobantes_SRI.md
-- OJO: la ubicación es domicilio fiscal del contribuyente emisor, no necesariamente el punto de venta.
CREATE TABLE actividad_transaccional_cantonal (
    id                      BIGSERIAL PRIMARY KEY,
    codigo_provincia        VARCHAR(2)  NOT NULL,
    provincia               TEXT        NOT NULL,
    codigo_canton           VARCHAR(4)  NOT NULL,
    canton                  TEXT        NOT NULL,
    parroquia               TEXT,
    codigo_ciiu_4d          VARCHAR(4)  NOT NULL REFERENCES catalogo_ciiu(codigo_ciiu_4d),
    anio                    INTEGER     NOT NULL,
    mes                     INTEGER     NOT NULL CHECK (mes BETWEEN 1 AND 12),
    tipo_documento          TEXT,
    tipo_contribuyente      TEXT,
    total_comprobantes      INTEGER,
    fuente                  TEXT        NOT NULL DEFAULT 'SRI-CEL',
    fecha_carga             TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_mercado_local_ciiu_anio ON mercado_local (codigo_ciiu_4d, anio);
CREATE INDEX idx_dinamica_provincial_ciiu_periodo ON dinamica_provincial (codigo_ciiu_4d, anio, mes);
CREATE INDEX idx_actividad_cel_canton_periodo ON actividad_transaccional_cantonal (codigo_canton, codigo_ciiu_4d, anio, mes);

-- Tabla de control de ingesta: qué se descargó, de dónde, cuándo (metadatos de manifest)
CREATE TABLE registro_ingesta (
    id                  BIGSERIAL PRIMARY KEY,
    fuente              TEXT        NOT NULL,
    dataset             TEXT        NOT NULL,
    periodo             TEXT,
    url_origen          TEXT        NOT NULL,
    ruta_archivo_crudo  TEXT        NOT NULL,
    fecha_descarga      TIMESTAMPTZ NOT NULL DEFAULT now(),
    hash_archivo        TEXT
);
