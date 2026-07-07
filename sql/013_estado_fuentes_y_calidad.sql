-- Seguimiento de frescura/estado de cada fuente (provisional vs consolidado) y alertas de
-- calidad automaticas, para detectar en el futuro problemas como el de REEM 2025 (ventas_totales
-- vacio en el provisional) sin depender de que un humano lo note por casualidad.
SET search_path TO inec_sri_bi;

CREATE TABLE estado_fuentes (
    id                          BIGSERIAL PRIMARY KEY,
    fuente                      TEXT NOT NULL,           -- 'INEC-REEM', 'SRI-recaudacion', etc.
    periodo                     TEXT NOT NULL,            -- '2025' o '2025-06' segun granularidad
    estado                      TEXT NOT NULL CHECK (estado IN ('provisional','consolidado','desconocido')),
    url_origen                  TEXT,
    fecha_verificacion          TIMESTAMPTZ NOT NULL DEFAULT now(),
    fecha_ultimo_cambio_estado  TIMESTAMPTZ,
    notas                       TEXT,
    UNIQUE (fuente, periodo)
);

CREATE TABLE alertas_calidad (
    id              BIGSERIAL PRIMARY KEY,
    fecha_deteccion TIMESTAMPTZ NOT NULL DEFAULT now(),
    severidad       TEXT NOT NULL CHECK (severidad IN ('info','advertencia','critica')),
    fuente          TEXT NOT NULL,
    periodo         TEXT,
    descripcion     TEXT NOT NULL,
    resuelta        BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE registro_ejecucion_pipeline (
    id              BIGSERIAL PRIMARY KEY,
    paso            TEXT NOT NULL,
    inicio          TIMESTAMPTZ NOT NULL DEFAULT now(),
    fin             TIMESTAMPTZ,
    resultado       TEXT CHECK (resultado IN ('exito','error','en_progreso')),
    resumen         TEXT
);
