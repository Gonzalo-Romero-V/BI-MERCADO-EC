-- Desglose personas naturales vs sociedades para REEM (SRI ya lo trae en sus propias tablas).
-- Codigo decodificado comparando el archivo 2012-2024 (numerico) contra el archivo 2012-2023
-- (texto) del mismo campo: unidad_legal_tipo 1='PERSONAS NATURALES', 2='SOCIEDADES'.
-- Nomenclatura alineada con SRI para poder comparar/filtrar de forma consistente en la app.
-- Ver docs/03_Investigacion/Estructura_real_archivos_crudos.md
SET search_path TO inec_sri_bi;

CREATE TABLE mercado_local_tipo_contribuyente (
    id                      BIGSERIAL PRIMARY KEY,
    codigo_provincia        VARCHAR(2) NOT NULL,
    codigo_canton           VARCHAR(4) NOT NULL,
    codigo_ciiu             VARCHAR(5) NOT NULL REFERENCES catalogo_ciiu(codigo_ciiu),
    anio                    INTEGER NOT NULL,
    tipo_contribuyente      TEXT NOT NULL CHECK (tipo_contribuyente IN ('PERSONAS NATURALES', 'SOCIEDADES')),
    numero_empresas_activas INTEGER,
    ventas_totales          NUMERIC(18,2),
    personal_ocupado        INTEGER,
    fecha_calculo           TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (codigo_canton, codigo_ciiu, anio, tipo_contribuyente)
);
CREATE INDEX idx_mercado_local_tipo_canton_anio ON mercado_local_tipo_contribuyente (codigo_canton, anio);
