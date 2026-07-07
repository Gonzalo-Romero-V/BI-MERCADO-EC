---
tipo: estado_ejecucion
---

# Bitácora de ejecución

## 2026-07-03
- Creada estructura base del proyecto: `docs/` (vault Obsidian), `pipeline/`, `data/raw/{inec_reem,sri_catastro,sri_recaudacion,sri_f104,sri_comprobantes,sri_iaenp}`, `data/processed/`, `data/external/`, `app/`.
- Confirmado entorno Python 3.11 en `venv/` (vacío, sin dependencias instaladas aún).
- Confirmado Codex CLI disponible (`codex-cli 0.141.0`) para tareas de desarrollo mecánico.
- Ejecutada Fase 0 (verificación de acceso) — ver [[Plan_ejecucion_fases]]:
  - [[Verificacion_API_CKAN_datosabiertos]]: API CKAN funcional en `www.datosabiertos.gob.ec` (con `www.`, el dominio raíz da 403). Automatización viable.
  - [[Verificacion_ANDA_INEC_REEM]]: API REST funcional en ANDA (`anda.inec.gob.ec/anda5/...`), acceso libre a microdatos 2011-2025. Automatización viable.
  - [[Verificacion_CIIU_compatibilidad]]: cruzable con mapeo simple (truncar prefijo), certeza moderada, pendiente de confirmar contra diccionarios reales en Fase 1.
  - [[Verificacion_geografia_comprobantes_SRI]]: comprobantes CEL del SRI **sí es cantonal y parroquial** (alta certeza, confirmado con datos reales) — sube de prioridad respecto al plan original.
- **Fase 0 completada.**
- **Cambios de supuesto respecto al plan original:**
  1. El plan asumía que el acceso probablemente sería manual con calendario de revisión. La evidencia dice lo contrario — ambas fuentes son automatizables vía API. Requiere manejar 3 hosts distintos del lado SRI (`www.datosabiertos.gob.ec`, `descargas.sri.gob.ec`, `www.sri.gob.ec`).
  2. Comprobantes CEL del SRI es cantonal, no solo provincial — cambia su rol en el modelo de datos (ver nota en [[Esquema_conceptual]]).
  3. La serie REEM disponible es más larga (2011-2025) que lo asumido (2012-2021).
- Redactada propuesta de arquitectura técnica en [[Decisiones_arquitectura]] (DuckDB + Parquet, versionado por snapshot fechado para datos crudos, git para código/docs) — pendiente de validar con el usuario antes de iniciar Fase 1.

## 2026-07-03 (continuación) — Ejecución real de Fase 1 y hallazgo crítico de calidad de datos
- Se ejecutaron `01_ingesta_reem.py` y `02_ingesta_sri.py` (delegados a Codex) de forma paralela.
- **SRI**: corrió limpio. 233 recursos descargados (~1.13 GB), 78 omitidos, 55 fallidos (URLs internas
  `sriintra01` no resolubles + algunos 404 — ruido esperado de metadata del portal).
- **REEM**: se detectó un problema serio de calidad de datos, diagnosticado a mano (no delegado a
  Codex, por pedido explícito del usuario de garantizar calidad):
  1. La búsqueda por palabra clave contra ANDA trajo catálogos no relacionados (ENESEM, MIEAE,
     Cuenta Satélite de Trabajo No Remunerado).
  2. **Hallazgo mayor**: para 2022-2025, ANDA sirve solo una muestra reducida (documentado
     explícitamente como "1% de muestra" en la ficha de recurso) en vez del microdato completo.
     Confirmado por comparación de tamaño real de archivo: lo descargado vía ANDA para 2023 pesaba
     12.4 MB; el archivo real en `ecuadorencifras.gob.ec` pesa 770 MB. Mismo patrón en 2024 y 2025.
  3. Se decidió abandonar ANDA como fuente de ingesta y usar exclusivamente
     `ecuadorencifras.gob.ec` (portal principal + archivo histórico por año), verificado
     empíricamente como completo y consistente (300-770 MB por año) para los 5 años en alcance.
     Ver detalle completo en [[Verificacion_ANDA_INEC_REEM]], sección "CORRECCIÓN CRÍTICA".
- Se limpiaron los archivos incorrectos (`data/raw/inec_reem/` vaciado) y sus registros en Postgres
  (`registro_ingesta`, 30 filas borradas).
- Se actualizó `pipeline/common/config.py` con la nueva estrategia (`REEM_SOURCE_PAGES`) y se
  despachó a Codex la reescritura de `01_ingesta_reem.py` sobre la nueva fuente, mucho más simple
  (ya no requiere sesión/CSRF).

## 2026-07-03 (continuación 2) — Ingesta REEM corregida completada + Metabase
- Ejecuté `01_ingesta_reem.py` reescrito directamente (fuera del sandbox de red de Codex, que no
  podía alcanzar `ecuadorencifras.gob.ec`). Resultado: **32 archivos, 4.5 GB, 0 fallidos, 0
  archivos con tamaño sospechoso** — los 5 años en alcance (2021-2025) con datos completos y
  verificados. Ver [[Verificacion_ANDA_INEC_REEM]].
- Se agregó Metabase a `docker-compose.yml` (servicio `metabase`, imagen `metabase/metabase:v0.51.4`,
  metadata propia en H2 embebido persistido en volumen `metabase_data`, puerto `METABASE_PORT`
  por defecto 3000) como capa de exploración ad-hoc sobre la misma Postgres del proyecto — decisión
  tomada con el usuario: Metabase primero para exploración inmediata, app custom (Streamlit) más
  adelante en Fase 4 para clustering/cuadrantes/ranking.

## 2026-07-03 (continuación 3) — Inspección de recaudación/F104 y rediseño del esquema SRI
- Inspeccionados los archivos reales de recaudación y F104 (no solo su documentación).
- **Hallazgo importante**: 4 de 5 datasets SRI (catastro-activos, recaudación, F104, comprobantes
  CEL) **sí llegan a cantón**, contradiciendo la conclusión original de Fase 0 ("SRI = provincia").
  Solo catastro-inscripciones/suspensiones quedan en provincia. La limitación real de SRI es la
  **clasificación sectorial** (solo sección CIIU, 1 letra, ~21 categorías), no la geografía.
- Se rediseñó el esquema físico: se descartó forzar todo SRI en una "Tabla B provincial" única.
  Ahora hay una tabla por dataset fuente (`dinamica_provincial` acotada a inscripciones/
  suspensiones, más `sri_catastro_activos`, `sri_recaudacion`, `sri_ventas_f104`,
  `actividad_transaccional_cantonal` para CEL), todas referenciando la nueva
  `catalogo_ciiu_seccion` en vez de `catalogo_ciiu` (clase). Migraciones `sql/002`, `sql/003`,
  `sql/004` aplicadas sobre Postgres. Ver [[Estructura_real_archivos_crudos]] y
  [[Esquema_conceptual]] actualizados.
- [[Matriz_compatibilidad_fuentes]] actualizada — invierte parcialmente la conclusión metodológica
  original del plan (SRI aporta más geografía de lo esperado, pero con sectorización más gruesa).

## 2026-07-03 (continuación 4) — Corrección de comprobantes CEL y cierre de investigación de Fase 2
- Se detectó que la ingesta original de comprobantes CEL trajo, para 2021-2023, el recurso
  equivocado (`SRI_emisores_cel_*`, sin código CIIU) en vez del correcto
  (`SRI_comprobantes_cel_*` / `COMPROBANTES_CEL_*`). Corregido manualmente descargando los 4
  archivos correctos (2021-2024) desde las URLs reales confirmadas vía CKAN. Nota técnica: el host
  `descargas.sri.gob.ec` requiere HTTPS, HTTP simple da connection refused.
- Se confirmó que la actividad económica en comprobantes CEL viene como **texto libre**, sin código
  CIIU — se ajustó el esquema (`codigo_seccion` nullable + `descripcion_actividad_texto`) en vez de
  forzar un cruce no soportado por el dato real.
- **Esquema físico final aplicado** (migraciones `sql/002` a `sql/007`): `catalogo_ciiu` y
  `catalogo_ciiu_seccion` corregidos a las columnas reales de REEM; `catalogo_geografia`
  simplificado a provincia+cantón (sin códigos de parroquia confiables); tablas SRI separadas por
  dataset fuente en vez de una "Tabla B" única forzada.
- Ver [[Estructura_real_archivos_crudos]] y [[Esquema_conceptual]] para el detalle completo.
- **Cierre de la fase de investigación de estructura cruda** — se pasa a construir los scripts de
  normalización (Fase 2) con el esquema y las columnas ya verificadas contra los datos reales, no
  contra supuestos de documentación.

## 2026-07-03 (continuación 5) — Fase 2 completada (normalización REEM + SRI)
- **Lado REEM** (scripts 03/04/05, delegados a Codex con spec verificado a mano): `catalogo_ciiu_seccion`
  (20 secciones), `catalogo_ciiu` (416 clases), `catalogo_geografia` (222 combinaciones
  provincia×cantón), `mercado_local` (**161,622 filas**, 2021-2025, 28k-34k por año). Solo 22 filas
  descartadas por CIIU sin descripción.
- **Lado SRI** (script 06, delegado a Codex): primera corrida reveló dos bugs reales, diagnosticados
  a mano comparando bytes crudos: (1) el archivo de comprobantes CEL está en **UTF-8**, no latin1
  como los demás formatos SRI — decodificarlo como latin1 corrompía las Ñ; (2) nombres de cantón con
  variantes no cubiertas por normalización simple (paréntesis alternativos, guion vs espacio, nombre
  oficial largo vs nombre común — ej. "QUITO" vs "Distrito Metropolitano de Quito"). Corregido y
  re-ejecutado:
  - `sri_catastro_activos`: 384,767 filas (descarte por geografía: 41,302 → 2,479)
  - `dinamica_provincial` (inscripciones/suspensiones): 23,399 filas (sin descartes)
  - `sri_recaudacion`: 3,154,599 filas (descarte: 546,163 → 388,363 — **queda un residuo de ~12%,
    límite conocido, no investigado más allá por rendimientos decrecientes**)
  - `sri_ventas_f104`: 243,285 filas (descarte: 9,431 → 2,456)
  - `actividad_transaccional_cantonal` (CEL): 9,307,100 filas (descarte: 2,487,810 → 23,759 — mejora
    del 99%)
- También se corrigió manualmente la ingesta original de comprobantes CEL 2021-2023 (traía el
  recurso equivocado, `SRI_emisores_cel_*` en vez de `SRI_comprobantes_cel_*`).
- **Fase 2 completa.** Base de datos analítica poblada y consultable desde Metabase.

## 2026-07-03 (continuación 6) — Gap detectado por el usuario en Metabase: catastro-activos solo tenía 2025
- El usuario, explorando `sri_catastro_activos` en Metabase, notó que solo aparecía el año 2025.
- Diagnóstico: la ingesta original (Fase 1) nunca trajo el recurso real `sri_activos_{año}.csv`
  para 2021-2024 (confirmado que sí existe en CKAN). Descargado manualmente + corregido el
  normalizador para manejar el formato mixto (2021-2024 texto plano, 2025 tar.gz).
- Resultado final: `sri_catastro_activos` con los 5 años (2021-2025), ~380-400k filas/año, ~99.3%
  de geografía resuelta. Ver [[Estructura_real_archivos_crudos]].
- **Lección para el pipeline**: el buscador CKAN no garantiza que se descargue el recurso de datos
  esperado solo por nombre de dataset — pendiente reforzar `02_ingesta_sri.py` en una iteración
  futura con una verificación explícita por año/dataset en vez de asumir éxito.

## 2026-07-03 (continuación 7) — Auditoría de consistencia completa (pedida por el usuario)
Tras el gap de catastro-activos, se auditó sistemáticamente la distribución por año de **todas**
las tablas antes de pasar a Fase 3. Se encontró y corrigió un segundo gap del mismo tipo:

- **`dinamica_provincial` le faltaba 2025** — causa: la función de carga descartaba explícitamente
  (`continue`) cualquier archivo comprimido en gzip, y los archivos de inscripciones/suspensiones
  de 2025 sí vienen en ese formato (a diferencia de 2021-2024, en texto plano). Corregido para
  detectar el formato por archivo, igual que ya se hacía en `cargar_catastro_activos`. Se revisó el
  resto del script buscando el mismo patrón de bug (archivo completo descartado por formato) y no
  se encontró ningún otro caso.

**Snapshot final de consistencia (2026-07-03), todas las tablas:**

| Tabla | Filas | Años |
|---|---:|---|
| `mercado_local` (REEM) | 161,622 | 2021-2025 |
| `sri_catastro_activos` | 1,964,190 | 2021-2025 |
| `dinamica_provincial` (inscripciones/suspensiones) | 30,971 | 2017, 2021-2026 (2017 y 2026 son datos extra fuera del alcance declarado, capturados incidentalmente — no son un error, se dejan) |
| `sri_recaudacion` | 3,154,599 | 2021-2026 (2026 parcial, año en curso) |
| `sri_ventas_f104` | 243,285 | 2021-2026 (2026 parcial) |
| `actividad_transaccional_cantonal` (CEL) | 9,307,100 | 2021-2025 |
| `catalogo_ciiu` | 416 clases | — |
| `catalogo_ciiu_seccion` | 20 de 21 secciones estándar CIIU4 (falta sección T — "actividades de los hogares como empleadores", plausiblemente ausente por ser el tipo de actividad menos probable de registrarse como "empresa" formal; no se confirmó exhaustivamente, ver [[Limitaciones]]) | — |
| `catalogo_geografia` | 222 combinaciones provincia×cantón (24 provincias — cobertura nacional completa) | — |

**Fase 2 verificada y cerrada con esta auditoría.** Todas las tablas fact tienen cobertura 2021-2025
completa (con extras de 2017/2026 donde aparecieron incidentalmente en los archivos fuente, no
bloqueantes).

## 2026-07-03 (continuación 8) — Fase 3 completa (métricas derivadas) + primeros hallazgos
- Se sumó una fuente externa nueva: proyecciones poblacionales cantonales INEC (censo 2022, revisión
  2024), necesaria para "densidad de negocios". Descargada de `ecuadorencifras.gob.ec`, 221 de 222
  cantones con población (falta 1, sin investigar).
- `metricas_mercado_local` (161,622 filas: ticket promedio, densidad, crecimiento interanual),
  `metricas_concentracion_sectorial` (2,062 filas, HHI por sector×año), `metricas_informalidad_cantonal`
  (20,170 filas, brecha REEM vs SRI), vista `metricas_renovacion_provincial` — todo delegado a Codex,
  ejecutado con éxito (un desborde numérico en tasas de crecimiento extremas se resolvió con NULL en
  los ~57 casos no representables, sin alterar el esquema).
- **Primeros hallazgos documentados** en [[Hallazgos_preliminares_nivel1]]: 7 preguntas de
  investigación de mercado respondidas con datos reales, cada una con nivel de confiabilidad
  explícito (alta/media/proxy). Hallazgo metodológico importante: el régimen **RIMPE** (formalización
  masiva desde 2022) infla el "crecimiento de empresas activas" en REEM — cualquier cifra de
  crecimiento debe citarse con esa advertencia. También se encontró una tensión real entre REEM
  (empresas activas creciendo) y SRI (más suspensiones que inscripciones en provincias grandes) —
  documentada explícitamente, no oculta.
- **Fase 3 completa.**

## 2026-07-03 (continuación 9) — Fase 4 completa (cuadrantes, clustering, ranking), con corrección de outliers
- `matriz_cuadrantes` (161,622 filas): 2,454 combinaciones "desatendido", 6,483 "saturado", resto
  "otro"/sin clasificar por falta de dato de densidad o tendencia. Sectores regulados (minería,
  financiero, electricidad, admin pública) marcados con flag, NO excluidos de la tabla (transparencia).
- `clustering_sectores` (398 clases, k-means k=6): resultado **sesgado hacia agricultura** por la
  enorme cantidad de códigos CIIU agrícolas granulares — 5 de 6 clusters son variantes de
  cultivo/ganadería, 1 cluster con un solo miembro. **Marcado como limitación conocida, no refinado
  todavía** (pendiente: revisar features/k o excluir sección A antes de clusterizar, si se retoma).
- `ranking_oportunidades` (161,622 filas): **primera versión salió dominada por outliers**
  (refinería estatal de petróleo con z_ventas=69.7 como "top 1") — corregido en una segunda pasada:
  - Nueva tabla `catalogo_ciiu_regulado` (8 clases: refinación de petróleo, distribución de
    combustibles, gasolineras, telecom de infraestructura, juegos de azar, correos) para exclusiones
    específicas que la tabla de secciones reguladas no cubría.
  - Nuevo filtro `empresas_nacional_clase_anio >= 5` para descartar combinaciones dominadas por una
    sola firma nacional.
  - Top 15 final (2024): dominado por Guayaquil/Quito en comercio mayorista/minorista de
    alimentos (esperado, son las ciudades más grandes) — los hallazgos más "no obvios" están más
    abajo en la lista: procesamiento de pescado (Guayaquil, Durán), fundición de hierro y acero
    (Guayaquil), ambos marcados 'desatendido'.
- **Fase 4 completa**, con la limitación del clustering documentada como pendiente de refinar.

## 2026-07-04 — Capa de visualización (app Streamlit) + cartografía cantonal
- **Cartografía cantonal conseguida**: se investigó CONALI (fuente oficial real) e IGM, pero los
  portales no respondieron con enlaces de descarga funcionales en esta sesión (SNI caído, geoportal
  IGM sin link directo). Se usó **HDX (Humanitarian Data Exchange), dataset `cod-ab-ecu`**,
  explícitamente derivado de INEC, revisado dic-2024 — vía su API CKAN (misma familia que
  `datosabiertos.gob.ec`). Procesado con `shapely` (GDAL local no tiene soporte GEOS) a
  `cantones_ecuador_2024_simplificado.geojson` (342 KB, 221 cantones — mismo cantón faltante que en
  población: Sevilla Don Bosco, creación reciente). Ver [[Cartografia_cantonal]].
- **App de visualización** (`app/streamlit_app.py`): 3 pestañas — scatter de matriz de cuadrantes
  (coloreado por clasificación), tabla interactiva de ranking de oportunidades, mapa coroplético
  cantonal (3 métricas seleccionables). **Nota de proceso**: el primer y segundo intento de
  delegar esto a Codex fallaron por saturación del modelo del lado de OpenAI (no relacionado con el
  spec); ante la persistencia del error se construyó directamente. Verificado: arranca sin errores
  (`http://localhost:8501`, HTTP 200) y las 3 consultas SQL principales se probaron directamente
  contra la base real antes de dar el trabajo por terminado (se encontraron y corrigieron 2 bugs de
  nombres de columna en el proceso: `matriz_cuadrantes` no tiene `canton` ni
  `numero_empresas_activas` propios, se resuelven vía join con `catalogo_geografia` y
  `mercado_local`).
- Documento de hallazgos (Fase 5) actualizado con los resultados formales de `matriz_cuadrantes` y
  `ranking_oportunidades`. Ver [[Hallazgos_preliminares_nivel1]].

## 2026-07-04 (continuación) — Score v2 y mejoras de visualización
- **Diagnóstico del usuario sobre el ranking v1**: el score original estaba dominado por (a) el
  sesgo de escala de Guayaquil/Quito en `z_ventas`, y (b) crecimientos interanuales explosivos de
  universos nacionales chicos (ej. "Fabricación de locomotoras" con 49 empresas en todo el país).
- **Score v2 implementado** (`pipeline/11_metricas_tendencia_demografia.py`): ventas en escala
  logarítmica, CAGR de 3 años (2021-2024) en vez de interanual simple, amortiguado por tamaño de
  universo nacional (`peso_muestra`), más crecimiento poblacional cantonal. Nuevas tablas
  `metricas_tendencia_cantonal` (con clasificación `estable_creciendo` / `explosivo_reciente` /
  `estable_declinando` / `plano`), `metricas_demograficas_cantonal`,
  `metricas_recaudacion_tendencia_provincial` (señal cruzada SRI, calculada pero aún no usada en el
  score). **Resultado validado**: los 3 casos sospechosos cayeron del top 15 (ej. Pucará pasó de
  +14.0 a -0.25). Nuevo top 15 mucho más diverso geográficamente (Daule aparece 5 veces, coincide
  con el crecimiento real ya visto en REEM; Loreto, El Pangui, Jaramijó — cantones pequeños con
  tendencia "estable_creciendo", la etiqueta más confiable).
- **App actualizada**: escala de color logarítmica en el mapa (con valor real en el hover), toggle
  score v1/v2 en el ranking (v2 por defecto), nueva 4ta pestaña "Evolución mensual (SRI)" para ver
  estacionalidad/explosividad mes a mes en la ventana 2021-2024. Verificado con Streamlit AppTest
  (sin excepciones) y consultas SQL probadas directamente antes de dar el trabajo por terminado.
- Pendiente/limitación conocida: 1,972 combinaciones cantón×clase quedaron sin `clasificacion_tendencia`
  (caso "declive con alta volatilidad" no cubierto por las 4 categorías definidas) — NULL seguro,
  no bloqueante. La señal cruzada de recaudación SRI se calculó pero no se incorporó todavía al
  score (queda como columna informativa para una iteración futura si se decide usarla).

## 2026-07-04 (continuación 2) — App reorganizada: 7 pestañas, vistas por cantón y comparación
- Reorganización completa de `app/streamlit_app.py` (629 líneas) a partir de feedback de UX del
  usuario ("faltan vistas centradas en cantón, comparación, más tipos de gráfico, más claridad de
  interpretación"). Orden final: **Guía rápida** (glosario + ejemplo real trabajado paso a paso +
  tabla "qué pestaña usar para qué pregunta"), Matriz de cuadrantes, Ranking de oportunidades,
  **Cantón en detalle** (KPIs, barras de top actividades por score, torta de composición económica
  por sección, radar de perfil normalizado), **Comparar cantones** (2-4 cantones, barras agrupadas,
  radar superpuesto, tabla de top 5 por cantón), Mapa cantonal, Evolución mensual (SRI).
- Verificado con `streamlit.testing.v1.AppTest` (7 pestañas, 0 excepciones) + consultas SQL
  probadas directamente antes de dar el trabajo por terminado.

## 2026-07-04 (continuación 3) — Desglose Personas Naturales/Sociedades + vista por actividad
- **Desglose PN/Sociedades para REEM**: se decodificaron los códigos numéricos de
  `unidad_legal_tipo` (que en este vintage del CSV vienen como '1'/'2' en vez de texto) comparando
  por frecuencia contra el archivo hermano 2012-2023 que sí trae texto legible — confirmado
  `1='PERSONAS NATURALES'`, `2='SOCIEDADES'`, mismo vocabulario que ya usan las tablas SRI. Nueva
  tabla `mercado_local_tipo_contribuyente` (207,520 filas), verificada 1:1 contra `mercado_local`
  (0 discrepancias). **Dato real 2024: 86.3% Personas Naturales, 13.7% Sociedades** (la app lo
  calcula en vivo, no está hardcodeado). Alcance declarado explícitamente: se agregó el desglose
  como capa informativa/de composición en la app, **no se recalculó el score/cuadrante por separado
  para cada tipo** — decisión consciente para no rehacer las Fases 3-4 a un grano más fino sin
  confirmarlo antes con el usuario.
- **Nueva 8va pestaña "Actividad en detalle"**: el usuario notó que el Mapa cantonal filtra por
  sección CIIU (20 categorías gruesas) mientras el ranking/score v2 trabaja a nivel de clase (~400
  actividades específicas) — pidió una vista que una ambos niveles. Nueva pestaña: elegir sección →
  clase CIIU específica, ver KPIs nacionales (empresas, ventas, HHI, cantones activos), top 15
  cantones para esa actividad puntual, mapa coroplético a ese mismo nivel de detalle, y distribución
  de `clasificacion_tendencia` entre cantones para esa actividad.
- Ambas tareas verificadas con `AppTest` (0 excepciones) y consultas SQL probadas antes de dar por
  terminado. App con 8 pestañas en `http://localhost:8501`.

## 2026-07-04 (continuación 4) — Diagnóstico del bug de 2025 + mecanismo de actualización
- **Bug real encontrado y corregido**: `matriz_cuadrantes` clasificaba TODO 2025 como "otro" (cero
  desatendido/saturado). Causa raíz: el archivo fuente REEM 2025 (provisional) tiene
  `ventas_totales` completamente vacío (confirmado 0% de cobertura sobre 500,000 filas muestreadas
  — características real del dato provisional, las ventas dependen de declaraciones SRI con más
  rezago que el empleo vía IESS, no un bug de ingesta). Esto hacía que la mediana de ventas de 2025
  fuera NULL, y la comparación `>= NULL` siempre cae en `'bajo'` en vez de quedar sin clasificar.
  Corregido en `pipeline/09_matriz_cuadrantes.py` (NULL explícito cuando falta la mediana) y
  reejecutado — 2021-2024 sin cambios, 2025 ahora correctamente sin clasificar en vez de "otro"
  engañoso. `ranking_oportunidades.score_compuesto` en NULL para 2025 se confirmó matemáticamente
  correcto (varianza cero en ventas → z-score indefinido), no requería fix.
- **Mecanismo de actualización construido** (pedido explícito del usuario: manual con botón, no
  automático/programado; debe sobrevivir a futuros cambios de formato de fuente):
  - `estado_fuentes`: trackea provisional/consolidado por fuente×período, parseando los títulos de
    las páginas REEM (`"REEM 2024 (Definitivo) y 2025 (Provisional)"`) y comparando última fecha
    vista en SRI vs. lo ya ingerido. **Ya detectó algo real en su primera corrida: REEM 2023 pasó de
    provisional a consolidado.**
  - `alertas_calidad`: 5 chequeos de sanidad fijos (ventas en cero por año, caída de cobertura
    interanual, consistencia PN/Sociedad, años faltantes en tablas SRI, desfase cantones
    geografía/población) — hubiera detectado automáticamente el bug de 2025 y los gaps de
    catastro-activos/inscripciones que se corrigieron a mano esta sesión.
  - `registro_ejecucion_pipeline`: historial de cada corrida de cada paso del pipeline.
  - **Corregido de paso `pipeline/main.py`**: tenía la lista de pasos desactualizada, le faltaban 5
    scripts completos (población, métricas, cuadrantes, ranking, score v2, tipo de contribuyente) y
    un nombre de archivo obsoleto — si alguien hubiera apretado "actualizar todo" antes de esta
    corrección, se habría saltado más de la mitad del pipeline sin avisar. Ahora referencia los 14
    scripts en orden correcto.
  - **9na pestaña "Actualización de datos"** en la app: tabla de estado de fuentes con badges
    🟡provisional/🟢consolidado, tabla de alertas de calidad por severidad, botón "Verificar
    actualizaciones" (síncrono, rápido, solo chequea sin descargar), botón "Actualizar datos ahora"
    (lanza `main.py` completo como proceso en segundo plano, no bloqueante, con log a archivo e
    historial de ejecuciones).
- Verificado con AppTest (9 pestañas, 0 excepciones) y ejecución real de los scripts 13/14 antes de
  dar el trabajo por terminado.

## 2026-07-04 (continuación 5) — Fix crash real de la app con año 2025
- El usuario reportó `TypeError: Column 'score_compuesto' has dtype object, cannot use method
  'nlargest'` al usar la app con 2025 seleccionado. Causa: cuando una columna `NUMERIC` de Postgres
  viene con el 100% de sus valores NULL (como `score_compuesto`/`score_v2` en 2025, por la ausencia
  de ventas ya documentada), `pandas.read_sql` la tipa como `object` en vez de numérica — y eso
  rompe `.nlargest()`/`.sort_values()`/`.mean()` incluso después de filtrar los NULL. Afectaba 5
  puntos de `app/streamlit_app.py` (Cantón en detalle, Comparar cantones, Actividad en detalle).
- Corregido con conversión explícita `pd.to_numeric(..., errors="coerce")` antes de cualquier
  operación numérica sobre columnas de score/z-scores, más mensajes `st.info` honestos cuando ni
  score v1 ni v2 están disponibles (en vez de fallar o mostrar un gráfico vacío).
- **Lección de proceso**: la verificación anterior con `AppTest` solo había probado la app con el
  año por defecto (2024), no con 2025 explícitamente seleccionado — por eso no se detectó antes.
  Esta vez se exigió explícitamente simular el cambio de año en la prueba.

## 2026-07-07 — Auditoría de reproducibilidad (antes de subir a repo remoto)
El usuario pidió confirmar que todo el entorno es reproducible desde cero en otra máquina antes de
subir a GitHub (`BI-MERCADO-EC`). Auditoría honesta, no se asumió que "ya estaba bien":

- **🔴 Cero commits de git existían** hasta este punto — todo el trabajo de la sesión estaba sin
  versionar. Corregido con el commit inicial.
- **🔴 Migraciones SQL no aplicaban limpio desde cero**: se probó de verdad levantando un Postgres
  temporal aislado (no se tocó la base real) y corriendo `sql/001` a `sql/013` en secuencia — falló
  en `009_fase4_exploracion.sql` porque sembraba `catalogo_sector_regulado` con una FK a
  `catalogo_ciiu_seccion`, tabla que en un arranque 100% limpio todavía está vacía (se puebla recién
  con `pipeline/03_normalizacion_ciiu.py`, que corre DESPUÉS de las migraciones, no antes). Mismo
  problema en `010_fix_ranking_outliers.sql` con `catalogo_ciiu_regulado`. Corregido quitando esas
  FK (son códigos CIIU4 estándar conocidos de antemano, no dependen de que ya haya datos cargados) —
  reverificado: 27 tablas/vistas desde cero, sin errores.
- **🔴 Población y cartografía cantonal eran descargas manuales mías, sin script**: `pipeline/07_normalizacion_poblacion.py`
  y (lo que usaba) `app/streamlit_app.py` tenían rutas hardcodeadas a fechas de descargas manuales
  de esta sesión — en una máquina nueva esos archivos no existen. Corregido: ambos ahora
  auto-descargan si no encuentran el archivo (`pipeline/00_preparar_cartografia.py` nuevo +
  `asegurar_archivo_poblacion()` en el script de población), usando la carpeta fechada más reciente
  si existe. Cartografía usa `pyshp` (Python puro, sin depender de GDAL en el sistema). **Se probó
  el camino de descarga real de punta a punta para ambos**, no solo el camino "ya existe".
- **🔴 `pipeline/02_ingesta_sri.py` nunca se corrigió a nivel de código** para el bug de "recurso
  equivocado" que originalmente trajo `SRI_emisores_cel_*` en vez de `SRI_comprobantes_cel_*` para
  CEL 2021-2023 — solo se había parchado el DATO ya cargado. Corregido: cada dataset SRI en
  `config.py` ahora tiene un `patron_recurso` esperado, y el script emite una advertencia explícita
  si ningún recurso de un período matchea el patrón esperado (**se verificó en vivo: correctamente
  silencioso para 2021-2025, correctamente advirtió para 2026** — que aún no tiene el recurso
  completo publicado, esperado dado que es el año en curso).
- **🟡 `requirements.txt` incompleto**: faltaban `numpy` y `openpyxl` (usados directamente, no solo
  transitivamente) — agregados. `pyshp` agregado por el fix de cartografía.
- **🟡 `main.py` desactualizado** (encontrado en una revisión anterior de esta misma sesión, ver
  entrada previa): también corregido para incluir `00_preparar_cartografia.py` primero.
- Se escribió `README.md` con instrucciones de puesta en marcha desde cero.
- **No se probó una reconstrucción 100% completa en una máquina distinta** (fuera del alcance
  posible en esta sesión) — la verificación se hizo simulando cada gap individualmente (Postgres
  aislado para el esquema, mover carpetas para forzar el camino de descarga real). Es la mejor
  verificación posible sin una segunda máquina física/VM limpia.

## Próximos pasos
- Cerrar verificación de CIIU y geografía de comprobantes.
- Decidir arquitectura técnica (motor de almacenamiento, estructura de `main.py`) — ver [[Decisiones_arquitectura]] — y validar con el usuario antes de escribir código de ingesta.
- Delegar a Codex la implementación mecánica de `01_ingesta_reem.py` y `02_ingesta_sri.py` una vez aprobada la arquitectura.
