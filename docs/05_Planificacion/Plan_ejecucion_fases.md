---
tipo: planificacion
---

# Plan de ejecución por fases

**Fase 0 — Verificación de acceso.** ✅ Completada para las 4 preguntas técnicas. Ver [[Verificacion_API_CKAN_datosabiertos]], [[Verificacion_ANDA_INEC_REEM]], [[Verificacion_CIIU_compatibilidad]], [[Verificacion_geografia_comprobantes_SRI]]. Resultado clave: **ambas fuentes son automatizables vía API**, no descarga manual — cambia el diseño del pipeline de Fase 1 respecto al supuesto inicial del plan.

**Fase 1 — Ingesta cruda**
- Descargar REEM serie completa 2011-2025 vía API ANDA.
- Descargar catastro SRI (activos, inscripciones, suspensiones) vía API CKAN.
- Descargar recaudación y F104 SRI desde 2017 vía API CKAN + hosts de descarga asociados.
- Almacenar todo en `data/raw/`, sin transformar, con metadatos de fecha de descarga y fuente.

**Fase 2 — Normalización** ✅ Completada 2026-07-03.
- Catálogos `catalogo_ciiu_seccion` (20), `catalogo_ciiu` (416), `catalogo_geografia` (222
  provincia×cantón) construidos desde REEM.
- `mercado_local` (Tabla A): 161,622 filas, 2021-2025.
- 5 tablas SRI pobladas (`sri_catastro_activos`, `dinamica_provincial`, `sri_recaudacion`,
  `sri_ventas_f104`, `actividad_transaccional_cantonal`), con homologación geográfica por nombre
  (REEM↔SRI) y correcciones de encoding/alias documentadas en [[Estructura_real_archivos_crudos]].
  Detalle de filas y tasas de descarte en [[Bitacora]].

**Fase 3 — Construcción de métricas**
- Calcular las 6 métricas de [[Metricas_derivadas]] para todas las combinaciones disponibles.

**Fase 4 — Exploración** ✅ Completada 2026-07-03.
- `matriz_cuadrantes`: 161,622 filas clasificadas (2,454 "desatendido", 6,483 "saturado").
- `clustering_sectores`: 398 clases, k=6 — **resultado sesgado hacia agricultura, pendiente de
  refinar** si se necesita para análisis futuro (ver [[Bitacora]]).
- `ranking_oportunidades`: score transparente (z_ventas + z_densidad_inversa + z_crecimiento),
  corregido tras detectar outliers de una sola empresa dominando el top inicial. Ver
  [[Hallazgos_preliminares_nivel1]] para el top 15 y su interpretación.
- Ver [[Metodologia_dominios]].

**Fase 5 — Entregable**
- Un dataset consolidado consultable (no necesariamente un dashboard visual en esta fase).
- Un documento de hallazgos en [[../07_Hallazgos]]: qué combinaciones cantón×sector aparecen como candidatas "desatendidas" y cuáles como "saturadas", con detalle de qué métrica llevó a esa clasificación (transparencia del score).

## Estado actual
Ver [[Bitacora]] para el registro cronológico de avance.

## Ver también
- [[Preguntas_abiertas]]
- [[Decisiones_arquitectura]]
