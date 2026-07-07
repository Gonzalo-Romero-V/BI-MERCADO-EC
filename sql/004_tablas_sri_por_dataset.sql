-- Redefine el modelo SRI como una tabla por dataset fuente, en vez de forzar una unificacion
-- prematura. Motivo: los datasets SRI comparten cantón×sección×mes en su mayoria, pero cada uno
-- trae columnas propias (recaudacion por grupo de impuesto, F104 por tarifa IVA, CEL por tipo de
-- documento/contribuyente) que no encajan limpio en una sola fila compartida. Ver
-- docs/04_Modelo_Datos/Esquema_conceptual.md.
SET search_path TO inec_sri_bi;

-- dinamica_provincial pasa a ser EXCLUSIVAMENTE inscripciones/suspensiones (los unicos datasets
-- SRI confirmados como solo-provincia). Se quita todo lo que en la practica es cantonal.
ALTER TABLE dinamica_provincial DROP COLUMN IF EXISTS contribuyentes_activos;
ALTER TABLE dinamica_provincial DROP COLUMN IF EXISTS ventas_declaradas_f104;
ALTER TABLE dinamica_provincial DROP COLUMN IF EXISTS recaudación_impuestos;
COMMENT ON TABLE dinamica_provincial IS
    'SOLO catastro-inscripciones y catastro-suspensiones (SRI). Unicos datasets SRI confirmados como provincia-only. Ver Estructura_real_archivos_crudos.md.';

-- catastro-activos (SRI): cantonal + parroquial, grano propio.
CREATE TABLE sri_catastro_activos (
    id                  BIGSERIAL PRIMARY KEY,
    codigo_provincia    VARCHAR(2)  NOT NULL,
    provincia           TEXT        NOT NULL,
    canton              TEXT        NOT NULL,
    parroquia           TEXT,
    codigo_seccion      CHAR(1)     NOT NULL REFERENCES catalogo_ciiu_seccion(codigo_seccion),
    anio                INTEGER     NOT NULL,
    mes                 INTEGER     NOT NULL CHECK (mes BETWEEN 1 AND 12),
    tipo_contribuyente  TEXT,
    total_contribuyentes INTEGER,
    fuente              TEXT        NOT NULL DEFAULT 'SRI-catastro-activos',
    fecha_carga         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_sri_catastro_activos_canton_periodo ON sri_catastro_activos (canton, codigo_seccion, anio, mes);

-- recaudacion de impuestos (SRI): cantonal, con grupo de impuesto como dimension.
CREATE TABLE sri_recaudacion (
    id                  BIGSERIAL PRIMARY KEY,
    codigo_provincia    VARCHAR(2)  NOT NULL,
    provincia           TEXT        NOT NULL,
    canton              TEXT        NOT NULL,
    codigo_seccion      CHAR(1)     NOT NULL REFERENCES catalogo_ciiu_seccion(codigo_seccion),
    anio                INTEGER     NOT NULL,
    mes                 INTEGER     NOT NULL CHECK (mes BETWEEN 1 AND 12),
    grupo_impuesto      TEXT,
    tipo_contribuyente  TEXT,
    valor_recaudado     NUMERIC(18,2),
    fuente              TEXT        NOT NULL DEFAULT 'SRI-recaudacion',
    fecha_carga         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_sri_recaudacion_canton_periodo ON sri_recaudacion (canton, codigo_seccion, anio, mes);

-- ventas y compras declaradas F104 (SRI): cantonal.
CREATE TABLE sri_ventas_f104 (
    id                      BIGSERIAL PRIMARY KEY,
    codigo_provincia        VARCHAR(2)  NOT NULL,
    provincia               TEXT        NOT NULL,
    canton                  TEXT        NOT NULL,
    codigo_seccion          CHAR(1)     NOT NULL REFERENCES catalogo_ciiu_seccion(codigo_seccion),
    anio                    INTEGER     NOT NULL,
    mes                     INTEGER     NOT NULL CHECK (mes BETWEEN 1 AND 12),
    ventas_netas_tarifa_12  NUMERIC(18,2),
    ventas_netas_tarifa_0   NUMERIC(18,2),
    exportaciones           NUMERIC(18,2),
    compras_netas_tarifa_12 NUMERIC(18,2),
    compras_netas_tarifa_0  NUMERIC(18,2),
    importaciones           NUMERIC(18,2),
    total_ventas            NUMERIC(18,2),
    total_compras           NUMERIC(18,2),
    fuente                  TEXT        NOT NULL DEFAULT 'SRI-F104',
    fecha_carga             TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_sri_ventas_f104_canton_periodo ON sri_ventas_f104 (canton, codigo_seccion, anio, mes);

COMMENT ON TABLE actividad_transaccional_cantonal IS
    'SOLO comprobantes electronicos CEL (SRI). Grano canton x parroquia x seccion x mes x tipo_documento x tipo_contribuyente.';
