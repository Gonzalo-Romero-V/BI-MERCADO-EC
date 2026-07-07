-- Fase 3: tablas de poblacion (insumo externo) y metricas derivadas.
-- Ver docs/01_Dominio/Metricas_derivadas.md y docs/05_Planificacion/Plan_ejecucion_fases.md
SET search_path TO inec_sri_bi;

-- Poblacion cantonal (INEC, proyecciones censo 2022, revision 2024). Insumo externo, no crudo de
-- REEM/SRI. Fuente: ecuadorencifras.gob.ec/proyecciones-poblacionales/, archivo Total_cantonal_2010-2035.xlsx
CREATE TABLE poblacion_cantonal (
    codigo_provincia VARCHAR(2) NOT NULL,
    codigo_canton    VARCHAR(4) NOT NULL,
    anio             INTEGER NOT NULL,
    poblacion        INTEGER NOT NULL,
    fuente           TEXT NOT NULL DEFAULT 'INEC-Proyecciones-Poblacionales-Censo2022-Rev2024',
    fecha_carga      TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (codigo_provincia, codigo_canton, anio),
    FOREIGN KEY (codigo_provincia, codigo_canton) REFERENCES catalogo_geografia(codigo_provincia, codigo_canton)
);

-- Metricas a nivel mercado_local (canton x clase CIIU x anio): ticket promedio, densidad de
-- negocios, crecimiento interanual. Grano identico a mercado_local, 1:1 opcional (puede haber
-- filas de mercado_local sin poblacion si el canton no matcheo, por eso poblacion/densidad son
-- nullable).
CREATE TABLE metricas_mercado_local (
    id                        BIGSERIAL PRIMARY KEY,
    codigo_provincia          VARCHAR(2) NOT NULL,
    codigo_canton             VARCHAR(4) NOT NULL,
    codigo_ciiu               VARCHAR(5) NOT NULL REFERENCES catalogo_ciiu(codigo_ciiu),
    anio                      INTEGER NOT NULL,
    numero_empresas_activas   INTEGER,
    ventas_totales            NUMERIC(18,2),
    ticket_promedio           NUMERIC(18,2),
    poblacion                 INTEGER,
    densidad_negocios         NUMERIC(12,6),
    crecimiento_empresas_yoy  NUMERIC(8,4),
    crecimiento_ventas_yoy    NUMERIC(8,4),
    fecha_calculo             TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (codigo_canton, codigo_ciiu, anio)
);
CREATE INDEX idx_metricas_mercado_local_ciiu_anio ON metricas_mercado_local (codigo_ciiu, anio);

-- Concentracion geografica por sector (HHI), grano clase CIIU x anio, nacional.
CREATE TABLE metricas_concentracion_sectorial (
    id                     BIGSERIAL PRIMARY KEY,
    codigo_ciiu            VARCHAR(5) NOT NULL REFERENCES catalogo_ciiu(codigo_ciiu),
    anio                   INTEGER NOT NULL,
    hhi_ventas             NUMERIC(10,2),
    hhi_empresas           NUMERIC(10,2),
    numero_cantones_activos INTEGER,
    ventas_totales_nacional NUMERIC(18,2),
    empresas_totales_nacional INTEGER,
    fecha_calculo          TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (codigo_ciiu, anio)
);

-- Proxy de informalidad, grano canton x seccion CIIU x anio (REEM agregado a seccion vs SRI catastro).
CREATE TABLE metricas_informalidad_cantonal (
    id                      BIGSERIAL PRIMARY KEY,
    codigo_provincia        VARCHAR(2) NOT NULL,
    codigo_canton           VARCHAR(4) NOT NULL,
    codigo_seccion          CHAR(1) NOT NULL REFERENCES catalogo_ciiu_seccion(codigo_seccion),
    anio                    INTEGER NOT NULL,
    empresas_reem           INTEGER,
    contribuyentes_sri      INTEGER,
    brecha_informalidad     NUMERIC(8,4),
    fecha_calculo           TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (codigo_canton, codigo_seccion, anio)
);

-- Tasa de renovacion empresarial: vista simple sobre dinamica_provincial, no requiere tabla propia.
CREATE VIEW metricas_renovacion_provincial AS
SELECT codigo_provincia, provincia, codigo_seccion, anio, mes,
       inscripciones_nuevas, suspensiones,
       CASE WHEN suspensiones > 0
            THEN ROUND(inscripciones_nuevas::numeric / suspensiones, 4)
            ELSE NULL END AS tasa_renovacion
FROM dinamica_provincial;
