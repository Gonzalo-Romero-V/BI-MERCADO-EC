---
tipo: fuente
institucion: HDX (derivado de INEC)
estado_acceso: confirmado
---

# Cartografía cantonal (límites geográficos para mapas)

Insumo externo nuevo, necesario para visualización tipo mapa coroplético (no estaba en el alcance
original de Fase 1-3, que era solo tabular).

## Fuente elegida
**Humanitarian Data Exchange (HDX), dataset "Ecuador - Subnational Administrative Boundaries"**
(`cod-ab-ecu`), niveles admin 0-4, actualizado a 2024, con fuente primaria declarada **INEC**.
HDX corre sobre CKAN (misma familia de API que `datosabiertos.gob.ec`) — API funcional vía
`https://data.humdata.org/api/3/action/package_show?id=cod-ab-ecu`.

**Por qué esta fuente y no otra:** se investigó primero CONALI (fuente oficial real de límites
internos de Ecuador) y el geoportal IGM, pero no se logró confirmar un enlace de descarga directa
funcional en esta sesión (portal SNI caído, geoportal IGM redirige sin link directo). HDX es la
alternativa de mejor calidad disponible: **explícitamente derivada de INEC**, mantenida por OCHA/ITOS
con estándar humanitario (COD-AB), revisada en diciembre 2024. GADM (otra alternativa evaluada) se
descartó por estar desactualizado (2022) y no ser trazable a una fuente oficial ecuatoriana
específica.

## Archivo usado
- Original: `ecu_adm_2024.zip` (703 MB, niveles admin 0-4, shapefile completo alta resolución).
- Procesado: `cantones_ecuador_2024_simplificado.geojson` (342 KB) — solo nivel admin 2 (cantón),
  geometría simplificada con `shapely.simplify(0.005, preserve_topology=True)` para uso web/Streamlit
  (GDAL/ogr2ogr de este entorno no tiene soporte GEOS, la simplificación se hizo en Python).

## Mapeo de campos
`ADM2_PCODE` (ej. `"EC0101"`) se descompone directamente en nuestro esquema: quitar el prefijo
`"EC"` → los primeros 2 dígitos son `codigo_provincia`, los 4 dígitos completos son `codigo_canton`
— coincide exactamente con `catalogo_geografia`. `ADM2_ES` = nombre del cantón en español.

## Cobertura
221 cantones (mismo conteo que `poblacion_cantonal`) — falta el mismo cantón de creación reciente
(Sevilla Don Bosco, Morona Santiago) que tampoco aparece en las proyecciones poblacionales INEC.
Consistente, no es un error de esta fuente en particular.

## Ver también
- [[catalogo_geografia]] (ver [[Esquema_conceptual]])
- Usado en la app de visualización (`app/`)
