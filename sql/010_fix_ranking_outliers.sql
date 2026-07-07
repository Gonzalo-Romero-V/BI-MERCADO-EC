-- Fix: el ranking_oportunidades quedaba dominado por outliers de una sola empresa gigante
-- (ej. refineria estatal) y por sectores regulados que la lista original (por seccion) no cubria
-- porque pertenecen a secciones mayormente no reguladas (ej. C=manufactura incluye refinacion).
-- Ver docs/07_Hallazgos para el detalle del hallazgo.
SET search_path TO inec_sri_bi;

-- Exclusiones a nivel de CLASE CIIU (mas especifico que catalogo_sector_regulado, que es por
-- SECCION completa). Cubre actividades puntuales oligopolicas/licenciadas dentro de secciones
-- por lo demas normales.
-- Sin FK a catalogo_ciiu a proposito: esta migracion siembra datos antes de que el pipeline
-- (03_normalizacion_ciiu.py) puebla catalogo_ciiu con clases reales de REEM. Son codigos CIIU4
-- estandar conocidos de antemano, no dependen de que ya haya datos cargados.
CREATE TABLE catalogo_ciiu_regulado (
    codigo_ciiu VARCHAR(5) PRIMARY KEY,
    motivo      TEXT NOT NULL
);
INSERT INTO catalogo_ciiu_regulado (codigo_ciiu, motivo) VALUES
    ('C1920', 'Refinacion de petroleo: monopolio estatal de facto (Petroecuador), no accesible como emprendimiento'),
    ('G4661', 'Venta al por mayor de combustibles: distribucion regulada/concesionada'),
    ('G4730', 'Venta al por menor de combustibles para vehiculos (gasolineras): concesion regulada'),
    ('J6110', 'Telecomunicaciones por cable: infraestructura de red, barrera de entrada por capital/licencia'),
    ('J6120', 'Telecomunicaciones inalambricas: infraestructura de red, barrera de entrada por capital/licencia'),
    ('J6130', 'Telecomunicaciones satelitales: barrera de entrada por capital/licencia'),
    ('R9200', 'Juegos de azar y apuestas: actividad licenciada/concesionada'),
    ('H5310', 'Actividades postales: historicamente monopolio/cuasi-monopolio estatal');

-- Columna nueva para transparencia: tamano del universo nacional de la clase ese anio, para poder
-- filtrar outliers de "una sola empresa" sin adivinar el umbral en cada consulta.
ALTER TABLE ranking_oportunidades ADD COLUMN empresas_nacional_clase_anio INTEGER;
