-- Fase 4: matriz de cuadrantes, clustering sectorial, ranking compuesto. Puramente aditivo,
-- no modifica ninguna tabla de Fases 1-3. Ver docs/01_Dominio/Metodologia_dominios.md.
SET search_path TO inec_sri_bi;

-- Sectores intensivos en capital / muy regulados: no son "oportunidad accesible" aunque el
-- cuadrante crudo los marque como desatendidos (pocas empresas por barreras de entrada legales/
-- de capital, no por descuido de mercado). Se marcan, no se borran, para transparencia total.
-- Sin FK a catalogo_ciiu_seccion a proposito: esta tabla se siembra en la misma migracion, antes
-- de que el pipeline (03_normalizacion_ciiu.py) puebla catalogo_ciiu_seccion con datos reales de
-- REEM. Los codigos A-U son el estandar CIIU4 fijo, no dependen de haber cargado datos todavia.
CREATE TABLE catalogo_sector_regulado (
    codigo_seccion CHAR(1) PRIMARY KEY,
    motivo         TEXT NOT NULL
);
INSERT INTO catalogo_sector_regulado (codigo_seccion, motivo) VALUES
    ('B', 'Minería/hidrocarburos: barrera de entrada por capital y concesión estatal, no por desatención de mercado'),
    ('K', 'Financiero/seguros: barrera de entrada regulatoria (licencia SB/SCVS), no comparable con emprendimiento típico'),
    ('D', 'Electricidad/gas: sector concesionado, estructuralmente de pocos actores'),
    ('O', 'Administración pública: no es mercado privado');

-- Matriz de cuadrantes: grano identico a metricas_mercado_local (canton x clase CIIU x anio).
-- Umbrales por mediana DENTRO de cada anio (evita comparar escalas de anios distintos).
CREATE TABLE matriz_cuadrantes (
    id                   BIGSERIAL PRIMARY KEY,
    codigo_provincia     VARCHAR(2) NOT NULL,
    codigo_canton        VARCHAR(4) NOT NULL,
    codigo_ciiu          VARCHAR(5) NOT NULL REFERENCES catalogo_ciiu(codigo_ciiu),
    anio                 INTEGER NOT NULL,
    ventas_totales       NUMERIC(18,2),
    densidad_negocios    NUMERIC(12,6),
    crecimiento_empresas_yoy NUMERIC(8,4),
    mediana_ventas_anio  NUMERIC(18,2),
    mediana_densidad_anio NUMERIC(12,6),
    tamano_mercado       TEXT,  -- 'alto' | 'bajo'
    densidad_competencia TEXT,  -- 'alta' | 'baja'
    tendencia            TEXT,  -- 'creciendo' | 'plano_o_declive'
    cuadrante            TEXT,  -- 'desatendido' | 'saturado' | 'otro'
    es_sector_regulado   BOOLEAN NOT NULL DEFAULT FALSE,
    fecha_calculo        TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (codigo_canton, codigo_ciiu, anio)
);
CREATE INDEX idx_matriz_cuadrantes_cuadrante ON matriz_cuadrantes (cuadrante, anio);

-- Clustering de sectores (grano: clase CIIU, features nacionales agregadas 2021-2024, sin 2025
-- provisional). k-means sobre variables normalizadas.
CREATE TABLE clustering_sectores (
    codigo_ciiu             VARCHAR(5) PRIMARY KEY REFERENCES catalogo_ciiu(codigo_ciiu),
    crecimiento_ventas_prom NUMERIC(8,4),
    ticket_promedio_2024    NUMERIC(18,2),
    hhi_ventas_2024         NUMERIC(10,2),
    ventas_totales_2024     NUMERIC(18,2),
    cluster_id              INTEGER,
    fecha_calculo           TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Ranking compuesto: mismo grano que matriz_cuadrantes, con cada componente del score visible
-- por separado (no caja negra).
CREATE TABLE ranking_oportunidades (
    id                       BIGSERIAL PRIMARY KEY,
    codigo_provincia         VARCHAR(2) NOT NULL,
    codigo_canton            VARCHAR(4) NOT NULL,
    codigo_ciiu              VARCHAR(5) NOT NULL REFERENCES catalogo_ciiu(codigo_ciiu),
    anio                     INTEGER NOT NULL,
    z_ventas                 NUMERIC(8,4),
    z_densidad_inversa       NUMERIC(8,4),
    z_crecimiento            NUMERIC(8,4),
    score_compuesto          NUMERIC(8,4),
    cuadrante                TEXT,
    es_sector_regulado       BOOLEAN,
    fecha_calculo            TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (codigo_canton, codigo_ciiu, anio)
);
CREATE INDEX idx_ranking_score ON ranking_oportunidades (score_compuesto DESC);
