-- Las tablas B y C (fuente SRI) asumian codigo_ciiu a nivel de clase, pero se confirmo
-- inspeccionando los archivos reales que SRI solo reporta seccion (1 letra, ~21 categorias).
-- Ver docs/03_Investigacion/Estructura_real_archivos_crudos.md
SET search_path TO inec_sri_bi;

CREATE TABLE catalogo_ciiu_seccion (
    codigo_seccion  CHAR(1) PRIMARY KEY,
    descripcion     TEXT NOT NULL
);

-- dinamica_provincial (Tabla B, fuente SRI catastro/recaudacion/F104): cambia de codigo_ciiu
-- (clase) a codigo_seccion, que es lo que el dato real permite.
ALTER TABLE dinamica_provincial DROP CONSTRAINT dinamica_provincial_codigo_ciiu_4d_fkey;
ALTER TABLE dinamica_provincial DROP CONSTRAINT dinamica_provincial_codigo_provincia_codigo_ciiu_4d_anio_me_key;
ALTER TABLE dinamica_provincial RENAME COLUMN codigo_ciiu TO codigo_seccion;
ALTER TABLE dinamica_provincial ALTER COLUMN codigo_seccion TYPE CHAR(1);
ALTER TABLE dinamica_provincial ADD CONSTRAINT dinamica_provincial_codigo_seccion_fkey
    FOREIGN KEY (codigo_seccion) REFERENCES catalogo_ciiu_seccion(codigo_seccion);
ALTER TABLE dinamica_provincial ADD CONSTRAINT dinamica_provincial_unico
    UNIQUE (codigo_provincia, codigo_seccion, anio, mes);

-- actividad_transaccional_cantonal (Tabla C, fuente SRI-CEL): mismo ajuste.
ALTER TABLE actividad_transaccional_cantonal DROP CONSTRAINT actividad_transaccional_cantonal_codigo_ciiu_4d_fkey;
ALTER TABLE actividad_transaccional_cantonal RENAME COLUMN codigo_ciiu TO codigo_seccion;
ALTER TABLE actividad_transaccional_cantonal ALTER COLUMN codigo_seccion TYPE CHAR(1);
ALTER TABLE actividad_transaccional_cantonal ADD CONSTRAINT actividad_transaccional_cantonal_codigo_seccion_fkey
    FOREIGN KEY (codigo_seccion) REFERENCES catalogo_ciiu_seccion(codigo_seccion);

DROP INDEX IF EXISTS idx_dinamica_provincial_ciiu_periodo;
CREATE INDEX idx_dinamica_provincial_seccion_periodo ON dinamica_provincial (codigo_seccion, anio, mes);
DROP INDEX IF EXISTS idx_actividad_cel_canton_periodo;
CREATE INDEX idx_actividad_cel_canton_periodo ON actividad_transaccional_cantonal (codigo_canton, codigo_seccion, anio, mes);
