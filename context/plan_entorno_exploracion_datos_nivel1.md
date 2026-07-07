
# Plan de Entorno de Exploración de Datos — Nivel 1 (INEC + SRI)
### Investigación de mercado data-driven para identificación de dominios de negocio en Ecuador
**Contexto:** julio 2026 | **Alcance de esta fase:** solo fuentes estructurales públicas (INEC + SRI). Google Trends, Places y redes sociales quedan fuera deliberadamente hasta que este backbone esté validado.

---

## 0. Objetivo del entorno

Construir una base de datos unificada, consultable y versionada que permita, para cualquier combinación de **sector económico (CIIU) × ubicación geográfica × tiempo**, responder:

1. ¿Cuántos negocios operan ahí? ¿Está creciendo o decreciendo ese número?
2. ¿Cuánto se factura en ese sector/zona? ¿Cómo se distribuye (pocos negocios grandes vs. muchos pequeños)?
3. ¿Qué tan formal/informal es el sector (proxy de barrera de entrada real vs. aparente)?
4. ¿Dónde hay combinaciones de alto tamaño de mercado + baja densidad de competencia + tendencia de crecimiento? (candidatos a "desatendidos")
5. ¿Dónde hay combinaciones de mercado estancado + alta densidad? (candidatos a "saturados", descartar)

Este entorno **no dice qué vender** — dice dónde mirar primero con evidencia, reemplazando la heurística de "le fue bien al vecino".

---

## 1. Fuentes de datos (Nivel 1)

### 1.1 INEC — Registro Estadístico de Empresas (REEM, ex-DIEE)

| Campo | Detalle |
|---|---|
| **Qué es** | Registro estadístico basado en registros administrativos (SRI + IESS + encuestas INEC) de todas las unidades económicas activas del país. Es el dataset más completo de estructura empresarial ecuatoriana. |
| **Nombre exacto** | Hasta 2021: *Directorio de Empresas y Establecimientos (DIEE)*. Desde 2023: *Registro Estadístico de Empresas (REEM)* — mismo objeto, nombre actualizado. |
| **Cobertura temporal** | Serie anual continua desde 2012 hasta 2025 (2025 en versión provisional; 2024 es la última definitiva). |
| **Desagregación geográfica** | **Nacional, provincial y cantonal.** Este es el nivel que hace viable el análisis de "dónde poner la tienda". |
| **Desagregación sectorial** | Actividad económica según CIIU (Clasificación Industrial Internacional Uniforme), permite drill-down por rama. |
| **Variables principales** | RUC, razón social, nombre comercial, tipo de unidad legal, forma institucional, número de establecimientos, provincia/cantón/parroquia, dirección, actividad económica (CIIU), tamaño de empresa (estrato), ventas, personal ocupado/afiliado (plazas de empleo IESS), fecha de inicio y cese de actividades. |
| **Universo cubierto** | Sector formal: sociedades y personas naturales obligadas o no a llevar contabilidad, más instituciones educativas públicas/fiscomisionales. **No cubre economía informal** (relevante: excluye a la mayoría de minería artesanal individual, comercio ambulante, negocios sin RUC). |
| **Formato de entrega** | CSV / Excel / SPSS, con diccionario de variables incluido. |
| **Acceso** | **Manual, vía descarga directa.** Portal principal: `ecuadorencifras.gob.ec/directoriodeempresas/` (paquete de datos abiertos del año más reciente, formato ZIP con CSV). Serie histórica completa (2012-2021) vía el catálogo de microdatos ANDA-INEC: `anda.inec.gob.ec` (buscar "Directorio de Empresas y Establecimientos" / "Registro Estadístico de Empresas"). No se identificó una API REST pública — **Claude Code debe verificar esto como primer paso** (ver sección 6), porque no se descarta que ANDA exponga un endpoint de consulta programática no documentado explícitamente en las búsquedas realizadas. |
| **Nota de calidad** | Dato "duro" (no auto-reportado por encuesta), pero con rezago de publicación (el año 2025 aparece como provisional; el dato definitivo más reciente es 2024). |

### 1.2 SRI — Datasets abiertos relevantes (portal `datosabiertos.gob.ec`)

El SRI publica varios datasets independientes en el portal de datos abiertos del gobierno (que corre sobre una plataforma tipo CKAN — relevante para la sección 6). Los relevantes para este entorno:

| Dataset | Periodicidad | Desagregación | Qué aporta que REEM no da |
|---|---|---|---|
| **Catastro Tributario — Contribuyentes Activos** | Publicación periódica (se identificaron paquetes anuales 2022 a 2026) | Actividad económica × **provincia** (no cantón) | Número de contribuyentes activos por sector — permite cruzar con REEM para estimar la brecha entre "empresas" (REEM, más estricto) y "contribuyentes" (SRI, incluye personas naturales más pequeñas bajo RIMPE). |
| **Catastro Tributario — Inscripciones y Suspensiones** | Igual que el anterior | Actividad × provincia | Proxy directo de **entrada y salida** de negocios por sector — mejor señal de dinamismo/mortalidad empresarial que REEM, que solo muestra activos por año. |
| **Recaudación de impuestos** | **Mensual**, desde 2017 a la actualidad | Impuesto × provincia × actividad económica (CIIU) | Serie temporal de mayor resolución que REEM (mensual vs. anual) — permite ver estacionalidad y tendencias de corto plazo dentro de un sector. |
| **Ventas y compras declaradas (Formulario 104)** | Mensual | Tarifa de IVA × provincia × actividad económica | Estimador de **facturación real mensual** por sector/provincia — el dato más cercano a "tamaño de mercado en tiempo casi real" que existe en fuentes abiertas ecuatorianas. |
| **Comprobantes electrónicos y físicos emitidos** | Periódico | Actividad económica × **ubicación geográfica** (verificar si es provincial o cantonal — no confirmado en la investigación preliminar) | Proxy de actividad transaccional real (no solo existencia del negocio, sino que está facturando). |
| **Índice de Actividad Empresarial no Petrolera (IAENP)** | Serie de coyuntura | Agregado nacional/sectorial | Útil como referencia macro de ciclo económico, no para decisiones de nicho específico. |
| **Acceso** | **Manual vía descarga directa** de CSV/XLSX desde `datosabiertos.gob.ec` (cada dataset tiene su propia página, ej. `datosabiertos.gob.ec/dataset/contribuyentes-activos-catastro-2025`). El portal corre sobre una plataforma de datos abiertos que típicamente expone una **API programática estándar** (family CKAN) — **debe verificarse como tarea técnica inicial**, ya que si existe, permite automatizar la actualización periódica del entorno en vez de descargar manualmente cada nueva publicación. |

---

## 2. Matriz de compatibilidad y limitación de cruce (crítico — leer antes de construir nada)

| Dimensión | REEM (INEC) | SRI (catastro/recaudación) | Implicación |
|---|---|---|---|
| Geografía | Provincia + **cantón** | **Provincia únicamente** (salvo que comprobantes electrónicos resulte cantonal — verificar) | El análisis de **siting a nivel de cantón/ciudad** (ej. "tienda de barrio") solo puede hacerse con REEM. SRI sirve para **validar tendencia y dinamismo a nivel provincial**, no para elegir barrio. |
| Temporalidad | Anual | Mensual (recaudación, F104) / periódico (catastro) | SRI da mejor resolución temporal — útil para detectar estacionalidad o quiebres recientes que REEM (anual, con rezago) no capturará hasta el próximo corte. |
| Universo | Formal, empresas y establecimientos con actividad registrada | Formal, contribuyentes con RUC (incluye personas naturales más pequeñas, RIMPE) | SRI probablemente captura un universo más amplio "hacia abajo" (negocios muy pequeños con RUC pero sin llegar al umbral de "empresa" en REEM). Cruce útil para estimar la proporción de informalidad residual por sector. |
| Clasificación sectorial | CIIU | CIIU | **Compatibles en teoría** — debe verificarse que ambas fuentes usen la misma versión/nivel de CIIU (CIIU4, y a qué dígito) para que el cruce sea válido. Este es un paso de validación obligatorio, no asumir. |

**Conclusión metodológica:** REEM es el dataset primario para decisiones de ubicación (cantón). SRI es el dataset de **validación temporal y de formalidad** a nivel provincial. Ningún negocio de "nivel barrio" debería decidirse solo con SRI; ningún análisis de tendencia mensual debería intentarse solo con REEM.

---

## 3. Modelo de datos objetivo (esquema conceptual)

Tabla maestra unificada, grano = **(cantón, código CIIU, año)** para REEM, con una tabla secundaria de series mensuales **(provincia, código CIIU, mes)** para SRI, unidas por provincia y CIIU:

**Tabla A — `mercado_local` (grano: cantón × CIIU × año, fuente REEM)**
- provincia, cantón
- código_ciiu, descripción_actividad
- número_empresas_activas
- ventas_totales
- personal_ocupado
- año

**Tabla B — `dinamica_provincial` (grano: provincia × CIIU × mes, fuente SRI)**
- provincia
- código_ciiu
- mes
- contribuyentes_activos
- inscripciones_nuevas
- suspensiones
- ventas_declaradas_f104
- recaudación_impuestos

**Tabla de referencia — `catalogo_ciiu`**: mapeo homogéneo de códigos CIIU usados por ambas fuentes, con nivel de agregación consistente (a resolver en fase de verificación).

---

## 4. Métricas derivadas a construir

A partir de las tablas anteriores, calcular por combinación cantón×CIIU (o provincia×CIIU donde solo haya SRI):

1. **Densidad de negocios** = número_empresas_activas / población del cantón (requiere cruzar con censo poblacional INEC, dato adicional a incorporar).
2. **Ticket promedio del sector** = ventas_totales / número_empresas_activas.
3. **Tasa de crecimiento interanual** del número de empresas y de ventas (serie REEM 2012-2025).
4. **Tasa de renovación empresarial** = inscripciones_nuevas / suspensiones (SRI, mensual) — sectores con alta rotación son señal de barrera de entrada baja pero también de alta mortalidad.
5. **Índice de concentración geográfica** (tipo HHI simplificado) — para saber si un sector está disperso en muchos cantones o concentrado en 2-3 ciudades (afecta si el modelo de negocio escala geográficamente o no).
6. **Proxy de informalidad** = comparación entre universo SRI (contribuyentes) y universo REEM (empresas formales más estrictas) por sector — sectores con brecha grande sugieren mucha actividad informal no capturada, lo cual es riesgo y oportunidad a la vez.

---

## 5. Metodología para identificar dominios (clusters, saturación, desatención)

1. **Matriz de cuadrantes** por combinación cantón×CIIU: eje X = tamaño de mercado (ventas totales), eje Y = densidad de competencia (empresas por habitante). Cuadrante de interés: tamaño medio-alto + densidad baja + tendencia de crecimiento positiva = candidato "desatendido". Tamaño alto + densidad alta + crecimiento plano = "saturado", descartar.
2. **Clustering de sectores** (ej. k-means sobre variables normalizadas: crecimiento, ticket promedio, tasa de renovación, concentración geográfica) para agrupar actividades CIIU con perfiles económicos similares — esto ayuda a detectar dominios "no obvios" que se comportan como oportunidad aunque no lo parezcan a simple vista (conecta con la hipótesis original de que sectores no asociados históricamente a tecnología pueden ser los más beneficiados).
3. **Ranking compuesto** combinando las métricas de la sección 4 en un score simple y documentado (no una caja negra) para ordenar combinaciones cantón×sector de mayor a menor atractivo, siempre dejando visible cada componente del score para poder cuestionarlo.

---

## 6. Acceso a los datos: automático vs. manual — tareas de verificación para Claude Code

Esto **no se puede afirmar con certeza total** sin ejecutarlo, así que el plan incluye explícitamente la verificación como primer sprint de trabajo, no como supuesto:

1. **Verificar si `datosabiertos.gob.ec` expone API CKAN estándar** (típicamente en rutas `/api/3/action/package_search` o similares). Si existe, automatizar la descarga periódica de los datasets del SRI. Si no responde o está bloqueada, documentar y proceder con descarga manual programada (ej. script que recuerde revisar actualizaciones trimestrales).
2. **Verificar si ANDA-INEC (`anda.inec.gob.ec`) tiene endpoint de consulta programática** para la serie histórica REEM/DIEE, o si es exclusivamente descarga de archivo por catálogo.
3. **Confirmar la versión y nivel de CIIU** usada en cada fuente (REEM vs. catastro SRI vs. recaudación SRI) — sin esto, cualquier cruce sectorial es inválido aunque los números "encajen" superficialmente.
4. **Confirmar el nivel geográfico real del dataset de comprobantes electrónicos del SRI** (dice "ubicación geográfica", ambiguo entre provincia y cantón) — si es cantonal, sube de Nivel 2 a Nivel 1 en importancia porque cerraría la brecha geográfica descrita en la sección 2.
5. En todos los casos donde el acceso resulte ser manual, el plan de ejecución debe incluir un **calendario de actualización** (REEM: revisión anual cuando se publique el dato definitivo; SRI catastro: revisión conforme se publiquen nuevos períodos; SRI recaudación/F104: posible actualización mensual si se automatiza).

---

## 7. Plan de ejecución por fases (para Claude Code)

**Fase 0 — Verificación de acceso** (sección 6 completa). No avanzar a ingesta sin esto resuelto, porque determina si el pipeline es un job programado o un proceso de actualización manual documentado.

**Fase 1 — Ingesta cruda**
- Descargar REEM último año definitivo (2024) + histórico disponible desde 2012.
- Descargar catastro SRI (activos, inscripciones, suspensiones) de los períodos disponibles.
- Descargar recaudación y F104 SRI desde 2017.
- Almacenar todo en crudo, sin transformar, con metadatos de fecha de descarga y fuente.

**Fase 2 — Normalización**
- Homologar catálogo CIIU entre fuentes (resultado de la verificación de la Fase 0).
- Homologar nombres de provincia/cantón (variaciones de escritura son comunes en datasets de gobierno ecuatoriano — verificar contra el catálogo oficial de división político-administrativa del INEC).
- Construir las tablas A y B del modelo de datos (sección 3).

**Fase 3 — Construcción de métricas**
- Calcular las 6 métricas de la sección 4 para todas las combinaciones disponibles.

**Fase 4 — Exploración**
- Generar la matriz de cuadrantes (sección 5.1).
- Ejecutar clustering exploratorio (sección 5.2).
- Producir el ranking compuesto documentado (sección 5.3).

**Fase 5 — Entregable**
- Un dataset consolidado consultable (no necesariamente un dashboard visual en esta fase — el objetivo es la tabla analítica, no la interfaz).
- Un documento de hallazgos: qué combinaciones cantón×sector aparecen como candidatas "desatendidas" y cuáles como "saturadas", con el detalle de qué métrica llevó a esa clasificación en cada caso (transparencia del score, no caja negra).

---

## 8. Limitaciones a declarar explícitamente en cualquier hallazgo que salga de este entorno

- **Excluye economía informal.** Sectores donde la informalidad es estructural (ej. minería artesanal individual, comercio ambulante) van a aparecer sub-representados o directamente invisibles en REEM y parcialmente en SRI. Esto es una limitación conocida, no un error del análisis.
- **Rezago de publicación.** El dato más reciente y definitivo de REEM corresponde a 2024, no a 2026. Las decisiones de 2026 se apoyan en la mejor foto disponible, no en tiempo real.
- **Asimetría geográfica** entre REEM (cantonal) y SRI (mayormente provincial) — cualquier hallazgo a nivel cantonal que dependa de SRI debe marcarse como menos confiable que uno que dependa solo de REEM.
- **Correlación no es causalidad.** Un cuadrante "desatendido" en los datos es una hipótesis a validar en campo (Nivel 2/3, fuera de este entorno), no una garantía de que el negocio funcionará.

---

## 9. Preguntas abiertas que el propio proceso de ejecución debe responder (no asumidas de antemano)

1. ¿Existe API funcional en `datosabiertos.gob.ec` y en ANDA-INEC, o todo es descarga manual?
2. ¿Coinciden las versiones/niveles de CIIU entre INEC y SRI sin necesidad de mapeo manual adicional?
3. ¿El dataset de comprobantes electrónicos del SRI es cantonal o provincial?
4. ¿Qué tan grande es la brecha entre el universo REEM (empresas) y el universo SRI (contribuyentes) por sector — y qué tan estable es esa brecha entre sectores (si es muy dispareja, es en sí misma una señal de dónde hay más informalidad, que es información valiosa)?

---

*Documento preparado como especificación de entrada para ejecución técnica en Claude Code. No contiene código — el diseño de implementación (lenguaje, librerías, estructura de repositorio) queda a criterio de la ejecución técnica, respetando el modelo de datos y las fases descritas arriba.*
