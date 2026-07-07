-- El CSV real de comprobantes CEL trae ACTIVIDAD_ECONOMICA_PRINCIPAL como texto libre (descripcion
-- de la clase CIIU), sin codigo. No se puede unir de forma confiable a catalogo_ciiu_seccion sin
-- un paso de homologacion por texto (pendiente, no bloqueante). Se guarda el texto tal cual y se
-- deja codigo_seccion nullable, a poblar mas adelante si se construye un matcher de texto.
-- Ver docs/03_Investigacion/Estructura_real_archivos_crudos.md
SET search_path TO inec_sri_bi;

ALTER TABLE actividad_transaccional_cantonal ALTER COLUMN codigo_seccion DROP NOT NULL;
ALTER TABLE actividad_transaccional_cantonal ADD COLUMN descripcion_actividad_texto TEXT;
