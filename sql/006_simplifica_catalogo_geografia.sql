-- catalogo_geografia exigia codigo_parroquia NOT NULL como parte de la PK, pero ninguna fuente
-- trae un codigo de parroquia confiable y consistente (solo nombres sueltos en SRI catastro-activos
-- y CEL). Se simplifica a provincia+canton, que es el nivel con codigos reales y estables en REEM.
-- La parroquia (cuando existe) se guarda como texto libre directamente en las tablas que la traen
-- (sri_catastro_activos.parroquia, actividad_transaccional_cantonal.parroquia), sin catalogo propio.
SET search_path TO inec_sri_bi;

ALTER TABLE catalogo_geografia DROP CONSTRAINT catalogo_geografia_pkey;
ALTER TABLE catalogo_geografia DROP COLUMN codigo_parroquia;
ALTER TABLE catalogo_geografia DROP COLUMN parroquia;
ALTER TABLE catalogo_geografia ALTER COLUMN canton SET NOT NULL;
ALTER TABLE catalogo_geografia ADD PRIMARY KEY (codigo_provincia, codigo_canton);

ALTER TABLE mercado_local ADD CONSTRAINT mercado_local_geografia_fkey
    FOREIGN KEY (codigo_provincia, codigo_canton) REFERENCES catalogo_geografia(codigo_provincia, codigo_canton);
