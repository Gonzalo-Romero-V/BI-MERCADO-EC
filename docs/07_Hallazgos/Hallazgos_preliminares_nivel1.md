---
tipo: hallazgo
fecha: 2026-07-03
estado: entregable_fase5
---

# Documento de hallazgos — Entregable Fase 5 (Nivel 1: INEC + SRI, 2021-2025)

Este es el documento de hallazgos que pide la Fase 5 del plan original: qué combinaciones
cantón×sector aparecen como candidatas "desatendidas" y cuáles como "saturadas", con el detalle de
qué métrica llevó a cada clasificación — más una evaluación honesta de confiabilidad, porque no
todas las fuentes/métricas tienen la misma calidad. Ver [[Limitaciones]] y
[[Matriz_compatibilidad_fuentes]] para el detalle completo de cada advertencia referenciada aquí.

## Cómo leer la confiabilidad

- 🟢 **Alta** — dato administrativo oficial (no encuesta), serie consistente, sin gaps conocidos.
- 🟡 **Media** — oficial pero con limitaciones de granularidad/cobertura documentadas.
- 🟠 **Proxy/derivado** — métrica construida cruzando fuentes con supuestos metodológicos propios; útil como hipótesis a validar, no como hecho establecido.

---

### 1. ¿Qué cantones tuvieron mayor crecimiento neto de empresas activas entre 2021 y 2024?

**Respuesta:** Isabela (+120%), Daule (+105%, de 5,559 a 11,382), El Pangui (+88%), Samborondón (+84%), Santa Cruz-Galápagos (+84%), Guayaquil en términos absolutos (+76,340 empresas, +64%).

**Confiabilidad: 🟡 Media-Alta.** Fuente: REEM (registro administrativo INEC, no encuesta) — 🟢 en principio. **Pero hay una advertencia metodológica importante que baja la confiabilidad a media**: Ecuador introdujo el régimen **RIMPE** (Régimen Simplificado para Emprendedores y Negocios Populares) a partir de 2022, que formalizó masivamente a pequeños negocios que antes no aparecían como "empresa" en el registro. Parte de este "crecimiento" es negocios preexistentes que recién se formalizaron, no necesariamente negocios nuevos. **Defendible como "aumento del universo formal registrado", no defendible sin matiz como "crecimiento orgánico del mercado".**

---

### 2. ¿Qué sectores concentran más facturación a nivel nacional?

**Respuesta (2024):** Comercio (sección G) $81.7B con 406,925 empresas; Manufactura (C) $45.5B; Financiero (K) $16.7B con solo 3,359 empresas (ticket promedio ~$5M); Agricultura (A) $16.1B.

**Confiabilidad: 🟢 Alta.** REEM, dato administrativo anual, agregación directa sin cruces entre fuentes. Es la respuesta más defendible de todo este documento — cifra oficial, sin supuestos adicionales.

---

### 3. ¿Dónde hay negocios de ticket alto con baja competencia en ciudades reales (no solo nichos triviales)?

**Respuesta (2024, filtrando ciudades de 30k-400k habitantes, excluyendo sectores intensivos en capital como minería/petróleo/banca):** seguridad privada en Ambato (35 empresas, ticket ~$184k, crecimiento +13%) y La Libertad (14 empresas, ticket ~$194k, crecimiento +100%); venta al por mayor de equipo electrónico en Ambato (ticket ~$199k, +16%); fabricación de carrocerías en Riobamba (+37.5%); pompas fúnebres en Quevedo (+33%).

**Confiabilidad: 🟠 Proxy/derivado.** Esto es exactamente la "matriz de cuadrantes" del plan (sección 5.1) funcionando como se diseñó — pero es una **hipótesis a validar en campo, no un hecho**. Nota importante encontrada al construir esto: **el filtro naive de "ticket alto + densidad baja" sin excluir sectores regulados/intensivos en capital (petróleo, banca) devuelve resultados sin sentido para un emprendedor** (ej. "Quito tiene baja densidad de refinerías" es técnicamente cierto pero irrelevante como oportunidad de negocio accesible) — la lista de arriba ya tiene ese filtro aplicado a mano. **Cualquier uso de esta metodología debe repetir ese filtrado de sentido común, no tomar el ranking crudo.**

---

### 4. ¿Qué tan concentrados geográficamente están los sectores (HHI)?

**Respuesta (2024, sectores con ≥15 cantones activos y >$5M de mercado):** bebidas malteadas (HHI 9,776 — casi monopolio geográfico), acuicultura de agua dulce (HHI 9,536), apoyo a extracción de petróleo/gas (HHI 8,877, mercado de $4.47B), publicación de software (HHI 8,560, mercado pequeño de $54M pero muy concentrado — probablemente Quito/Guayaquil).

**Confiabilidad: 🟢 Alta** para el cálculo en sí (fórmula estándar sobre datos REEM). **🟠 Con matiz**: el HHI sin filtrar por tamaño mínimo de mercado da resultados triviales (sectores de 1 sola empresa nacional "concentran" 100% por definición, no es información útil) — ya filtrado arriba. El software (J5820) concentrado con mercado pequeño es la señal más interesante para la hipótesis del plan de "sectores no obvios con oportunidad" — vale la pena mirar en qué cantones NO hay presencia.

---

### 5. ¿Dónde hay más negocios por habitante (densidad)?

**Respuesta (2024):** Cantones agrícolas pequeños en Azuay dominan (ej. cría de ganado bovino con 24-46 negocios por cada 1,000 habitantes) — refleja estructura rural de minifundio, no necesariamente "saturación" en sentido de mercado urbano.

**Confiabilidad: 🟡 Media.** Población: 🟢 fuente oficial INEC (proyecciones censo 2022, revisión 2024), pero **cobertura de 221 de 222 cantones** (falta 1, sin investigar cuál ni por qué — probablemente un cantón de creación muy reciente aún no incluido en las proyecciones). El resultado en sí es correcto pero la interpretación "densidad alta = saturado" requiere contexto (zonas agrícolas naturalmente tienen muchas unidades productivas pequeñas por habitante, no es comparable 1:1 con densidad de comercio urbano).

---

### 6. ¿Qué provincias muestran más dinamismo de entrada/salida de negocios (SRI)?

**Respuesta (2021-2024):** Guayas, Pichincha, Azuay e Imbabura muestran **tasa de renovación <1** (más suspensiones que inscripciones nuevas) — es decir, contracción neta del padrón de contribuyentes en las provincias más grandes durante este período.

**Confiabilidad: 🟡 Media, y con una tensión real que hay que declarar explícitamente:** este resultado **contradice** el hallazgo #1 (REEM mostrando fuerte crecimiento de empresas activas en las mismas zonas). No es un error — son métricas distintas (SRI mide altas/bajas de RUC; REEM mide un stock de "empresas activas" que además se infló por RIMPE) — pero significa que **no se puede citar un solo número como "la verdad" sobre si el mercado ecuatoriano crece o se contrae** sin aclarar de qué fuente y qué definición viene. Además, geografía SRI aquí es solo provincial (no cantonal) y sectorización es solo por sección CIIU (1 letra).

---

### 7. ¿Qué tan grande es la brecha de informalidad (universo SRI vs. universo REEM) por cantón/sector?

**Respuesta:** Calculada para 20,170 combinaciones cantón×sección×año (`metricas_informalidad_cantonal`), lista para explorar en Metabase.

**Confiabilidad: 🟠 Proxy/derivado, la más frágil de este documento.** Motivos: (a) `sri_catastro_activos` es un stock mensual, se usó el último mes de cada año como proxy anual — decisión razonable pero no la única posible; (b) el cruce geografía SRI↔REEM tiene ~99.3% de resolución de nombre (bueno, pero no 100%); (c) compara "contribuyentes SRI" (incluye personas naturales muy pequeñas bajo RIMPE) contra "empresas REEM" — la brecha mezcla informalidad real con diferencias de definición legal entre ambos registros. **Usar como screening de hipótesis (¿dónde investigar primero?), nunca como cifra de informalidad citable públicamente.**

---

---

## Fase 4 — Resultados formales (matriz de cuadrantes y ranking compuesto)

Las preguntas 1-7 de arriba usaron consultas ad-hoc sobre las métricas de Fase 3. La Fase 4
construyó una **clasificación pre-calculada y un score transparente** sobre las 161,622
combinaciones cantón×clase×año, disponibles ahora como tablas propias (`matriz_cuadrantes`,
`ranking_oportunidades`).

### Distribución de cuadrantes (todos los años, todas las clases)

| Cuadrante | Combinaciones | Qué significa |
|---|---:|---|
| Otro | 112,414 | No cumple el patrón "desatendido" ni "saturado" completo |
| Sin clasificar (NULL) | 40,271 | Falta densidad (sin match de población) o tendencia (primer año de la serie) |
| Saturado | 6,483 | Mercado grande + alta densidad de competencia + estancado/en declive |
| **Desatendido** | **2,454** | Mercado grande + baja densidad de competencia + creciendo |

De las 2,454 combinaciones "desatendido", **199 son sectores regulados/intensivos en capital**
(minería, financiero, electricidad, admin. pública) — quedan marcadas, no borradas, para
transparencia total.

### Top 15 de `ranking_oportunidades` (2024, sectores regulados y outliers de una sola empresa excluidos)

| # | Cantón | Actividad | Empresas a nivel nacional | Score | Cuadrante |
|---:|---|---|---:|---:|---|
| 1 | Guayaquil | Venta al por mayor de alimentos, bebidas y tabaco | 17,658 | 43.78 | otro |
| 2 | Quito DM | Venta al por mayor de otros enseres domésticos | 10,399 | 36.34 | saturado |
| 3 | Guayaquil | Venta al por menor no especializada de alimentos/bebidas/tabaco | 65,980 | 29.70 | saturado |
| 4 | Quito DM | Venta de vehículos automotores | 1,765 | 29.41 | saturado |
| 5 | Guayaquil | Elaboración y conservación de pescados, crustáceos y moluscos | 456 | 28.64 | **desatendido** |
| 6-7 | Guayaquil | Venta al por mayor de otros enseres domésticos / Acuicultura marina | 10,399 / 3,505 | 27.30 / 23.87 | otro / saturado |
| 8 | Guayaquil | Fundición de hierro y acero | 151 | 19.99 | **desatendido** |
| 9-10 | Rumiñahui / Quito DM | Venta minorista alimentos / mayorista alimentos | 65,980 / 17,658 | 18.72 / 18.32 | saturado |
| 11 | Durán | Elaboración y conservación de pescados, crustáceos y moluscos | 456 | 15.92 | **desatendido** |
| 12-15 | Durán, Quito DM, Pucará, Patate | Alimentos para animales, carnes, mayorista alimentos, agropecuaria mixta | 228-17,658 | 13.4-15.6 | otro |

**Lectura honesta de este resultado:** el top está naturalmente dominado por Guayaquil y Quito
simplemente por ser las ciudades más grandes (mayor `z_ventas` en términos absolutos) — esto **no es
un hallazgo sorprendente por sí mismo**, es lo esperable. Las señales más "no obvias" son las
etiquetadas **desatendido** fuera de las categorías triviales: **procesamiento de pescado/mariscos**
(Guayaquil y Durán, ambas ciudades portuarias/cercanas al Guayas, mercado nacional de 456 empresas,
no saturado pese al tamaño) y **fundición de hierro y acero** en Guayaquil (mercado de 151 empresas
a nivel nacional). Estas dos son las candidatas más defendibles de esta lista para investigar en
Nivel 2/3 — **como hipótesis, no como conclusión.**

**Nota metodológica importante (auto-corrección durante esta sesión):** la primera versión de este
ranking estaba dominada por outliers de una sola empresa gigante (ej. la refinería estatal de
petróleo aparecía en el puesto #1 con un score artificialmente alto). Se corrigió agregando (a)
una lista explícita de clases CIIU adicionales excluidas por ser oligopólicas/licenciadas más allá
de las ya excluidas por sección completa, y (b) un filtro de mínimo 5 empresas a nivel nacional
para descartar combinaciones dominadas por un solo actor. **Esto ilustra por qué ningún ranking
automático de este tipo debe tomarse crudo — siempre requiere una revisión de sentido común antes
de presentarse como hallazgo.**

### Clustering de sectores — limitación conocida, no usable todavía

Se intentó agrupar 398 clases CIIU en 6 clusters (k-means) usando crecimiento, ticket promedio, HHI
y tamaño de mercado. **Resultado sesgado**: 5 de 6 clusters terminaron siendo variantes de
agricultura/ganadería (por la enorme cantidad de códigos CIIU agrícolas granulares en la
clasificación), y un cluster quedó con un solo miembro. **No se recomienda usar este clustering para
ninguna decisión todavía** — pendiente de refinar (ej. excluir sección A antes de clusterizar, o
ajustar features/k) si se retoma en una iteración futura.

## Resumen ejecutivo de confiabilidad

| Nivel | Preguntas | Uso recomendado |
|---|---|---|
| 🟢 Alta | #2 (sectores por facturación) | Citable directamente, es dato oficial agregado sin cruces |
| 🟡 Media | #1 (crecimiento cantonal), #5 (densidad), #6 (dinamismo SRI) | Citable con la advertencia metodológica explícita (RIMPE, definición de fuente) |
| 🟠 Proxy | #3 (candidatos desatendidos), #4 (HHI, con matiz), #7 (informalidad), ranking Fase 4 | Hipótesis de trabajo para investigar en campo (Nivel 2/3), no conclusiones finales |
| ⚫ No usable aún | Clustering de sectores (Fase 4) | Sesgado hacia agricultura, no usar para decisiones hasta refinar |

**Ninguna pregunta de este documento es "no confiable"** — todas usan datos oficiales (INEC/SRI), no encuestas ni fuentes de dudosa procedencia. La diferencia entre niveles es **cuántos supuestos metodológicos propios se apilan encima del dato crudo** antes de llegar a la respuesta. Cuantos más cruces/supuestos, más se degrada de "hecho" a "hipótesis bien fundamentada".

## Ver también
- [[Limitaciones]]
- [[Matriz_compatibilidad_fuentes]]
- [[Metricas_derivadas]]
- [[Metodologia_dominios]]
- [[Cartografia_cantonal]]
- `app/streamlit_app.py` — visualización interactiva de estos mismos resultados (scatter de
  cuadrantes, tabla de ranking, mapa coroplético por cantón)
