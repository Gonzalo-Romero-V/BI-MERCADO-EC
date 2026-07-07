-- Corrige el formato de codigo_ciiu: el dato real de REEM es letra+4digitos (ej. 'A0141'),
-- no 4 digitos numericos puros. Ver docs/03_Investigacion/Estructura_real_archivos_crudos.md
SET search_path TO inec_sri_bi;

ALTER TABLE mercado_local RENAME COLUMN codigo_ciiu_4d TO codigo_ciiu;
ALTER TABLE mercado_local ALTER COLUMN codigo_ciiu TYPE VARCHAR(5);

ALTER TABLE dinamica_provincial RENAME COLUMN codigo_ciiu_4d TO codigo_ciiu;
ALTER TABLE dinamica_provincial ALTER COLUMN codigo_ciiu TYPE VARCHAR(5);

ALTER TABLE actividad_transaccional_cantonal RENAME COLUMN codigo_ciiu_4d TO codigo_ciiu;
ALTER TABLE actividad_transaccional_cantonal ALTER COLUMN codigo_ciiu TYPE VARCHAR(5);

ALTER TABLE catalogo_ciiu RENAME COLUMN codigo_ciiu_4d TO codigo_ciiu;
ALTER TABLE catalogo_ciiu ALTER COLUMN codigo_ciiu TYPE VARCHAR(5);

-- Codigo de seccion SRI catastro (1 letra, ej. 'G') homologa contra el primer caracter de codigo_ciiu.
-- No se agrega columna nueva: catalogo_ciiu.seccion ya existe (CHAR(1)) y sirve para este cruce.
