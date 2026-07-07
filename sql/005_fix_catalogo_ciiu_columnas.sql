-- Ajusta catalogo_ciiu a las columnas que realmente trae REEM:
-- codigo_seccion, seccion(desc), codigo_division, division(desc), codigo_clase, clase(desc).
-- No existe un nivel "grupo" independiente en el dato de origen; se elimina en vez de fabricarlo.
-- Ver docs/03_Investigacion/Estructura_real_archivos_crudos.md
SET search_path TO inec_sri_bi;

ALTER TABLE catalogo_ciiu DROP COLUMN grupo;
ALTER TABLE catalogo_ciiu RENAME COLUMN seccion TO codigo_seccion;
ALTER TABLE catalogo_ciiu ALTER COLUMN division TYPE VARCHAR(3);
ALTER TABLE catalogo_ciiu RENAME COLUMN division TO codigo_division;
ALTER TABLE catalogo_ciiu ADD COLUMN descripcion_division TEXT;
ALTER TABLE catalogo_ciiu ADD CONSTRAINT catalogo_ciiu_codigo_seccion_fkey
    FOREIGN KEY (codigo_seccion) REFERENCES catalogo_ciiu_seccion(codigo_seccion);
