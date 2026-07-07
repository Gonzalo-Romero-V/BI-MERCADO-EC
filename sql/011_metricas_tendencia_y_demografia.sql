-- Metricas de tendencia multianual (para distinguir crecimiento sostenido de saltos aislados)
-- y demograficas (crecimiento poblacional), mas revision del score de ranking_oportunidades.
-- Ver docs/07_Hallazgos para el hallazgo que motivo esto (score dominado por outliers de escala
-- y de universo nacional chico).
SET search_path TO inec_sri_bi;

-- Tendencia 2021-2024 (los 4 anios "estables", excluye 2025 provisional), grano canton x clase.
CREATE TABLE metricas_tendencia_cantonal (
    id                   BIGSERIAL PRIMARY KEY,
    codigo_provincia     VARCHAR(2) NOT NULL,
    codigo_canton        VARCHAR(4) NOT NULL,
    codigo_ciiu          VARCHAR(5) NOT NULL REFERENCES catalogo_ciiu(codigo_ciiu),
    empresas_2021        INTEGER,
    empresas_2024        INTEGER,
    ventas_2021          NUMERIC(18,2),
    ventas_2024          NUMERIC(18,2),
    cagr_empresas        NUMERIC(8,4),
    cagr_ventas          NUMERIC(8,4),
    yoy_empresas_2022    NUMERIC(8,4),
    yoy_empresas_2023    NUMERIC(8,4),
    yoy_empresas_2024    NUMERIC(8,4),
    volatilidad_empresas NUMERIC(8,4),
    clasificacion_tendencia TEXT,
    fecha_calculo        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (codigo_canton, codigo_ciiu)
);

-- Crecimiento poblacional cantonal 2021-2024.
CREATE TABLE metricas_demograficas_cantonal (
    codigo_provincia     VARCHAR(2) NOT NULL,
    codigo_canton        VARCHAR(4) NOT NULL,
    poblacion_2021       INTEGER,
    poblacion_2024       INTEGER,
    cagr_poblacion       NUMERIC(8,4),
    fecha_calculo        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (codigo_provincia, codigo_canton)
);

-- Señal cruzada SRI: crecimiento de recaudacion provincial 2021-2024 por seccion CIIU.
CREATE TABLE metricas_recaudacion_tendencia_provincial (
    codigo_provincia     VARCHAR(2) NOT NULL,
    codigo_seccion       CHAR(1) NOT NULL REFERENCES catalogo_ciiu_seccion(codigo_seccion),
    recaudacion_2021     NUMERIC(18,2),
    recaudacion_2024     NUMERIC(18,2),
    cagr_recaudacion     NUMERIC(8,4),
    fecha_calculo        TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (codigo_provincia, codigo_seccion)
);

-- Nuevas columnas en ranking_oportunidades para el score revisado (aditivo, no se borra nada).
ALTER TABLE ranking_oportunidades ADD COLUMN z_log_ventas NUMERIC(8,4);
ALTER TABLE ranking_oportunidades ADD COLUMN z_cagr_empresas_ajustado NUMERIC(8,4);
ALTER TABLE ranking_oportunidades ADD COLUMN z_crecimiento_poblacional NUMERIC(8,4);
ALTER TABLE ranking_oportunidades ADD COLUMN peso_muestra NUMERIC(4,3);
ALTER TABLE ranking_oportunidades ADD COLUMN clasificacion_tendencia TEXT;
ALTER TABLE ranking_oportunidades ADD COLUMN score_v2 NUMERIC(8,4);

COMMENT ON COLUMN ranking_oportunidades.score_compuesto IS
    'Score v1 (original): z_ventas crudo + z_densidad_inversa + z_crecimiento interanual simple. Dominado por outliers de escala y de universo nacional chico, ver docs/07_Hallazgos. Se conserva por trazabilidad, usar score_v2 para analisis nuevo.';
COMMENT ON COLUMN ranking_oportunidades.score_v2 IS
    'Score v2: z_log_ventas + z_densidad_inversa + z_cagr_empresas_ajustado (amortiguado por tamano de universo nacional) + z_crecimiento_poblacional. Ver docs/01_Dominio/Metricas_derivadas.md.';
