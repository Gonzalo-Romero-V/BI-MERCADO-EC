---
tipo: investigacion
fecha: 2026-07-03
estado: confirmado
---

# Estructura real de los archivos crudos (inspección directa, no solo diccionarios)

Antes de diseñar la normalización (Fase 2) se inspeccionó el contenido real de los archivos ya
descargados (no solo su documentación), abriendo los ZIP anidados y CSV reales. Varios hallazgos
cambian supuestos previos.

## REEM — archivo `EMPRESAS_periodo_2012_2023.csv` (dentro de `DATOS_ABIERTOS_REEM_2023.zip` → `BDD_DATOS_ABIERTOS_EMPRESAS.zip` → `EMPRESAS_periodo_2012_2023.zip`)

**Es el insumo correcto para la Tabla A** (`mercado_local`): panel a nivel empresa, acumulado
2012-2023 en un solo CSV (no hace falta un archivo por año — cada fila ya trae su propia `anio`).
Codificación **UTF-16**, separador `;`.

Columnas relevantes confirmadas: `id_empresa`, `anio`, `situacion` (Activo/Inactivo — filtrar por
Activo para "empresas activas"), `codigo_seccion`, `codigo_division`, `codigo_clase` (CIIU, formato
**letra + 4 dígitos**, ej. `A0141` — no es solo 4 dígitos numéricos como se asumió inicialmente en
el DDL), `codigo_provincia`, `provincia`, `codigo_canton`, `canton`, `ventas_totales`,
`ventas_nacionales`, `plazas_equiv`, `empleo_equiv`, `remuneraciones`, y muchas variantes
desagregadas (por sexo, rango de edad, trimestre IESS) no necesarias para el modelo actual.

**Hay un archivo hermano `EMPRESAS_periodo_2006_2011.zip`** — si se quisiera backfill histórico más
profundo en el futuro, ya está disponible sin descarga adicional.

## REEM — archivo `ESTABLECIMIENTOS_2023.csv` (establecimiento, no empresa)

Grano distinto: **unidad local/establecimiento**, no empresa. Trae `id_empresa`, `id_unidad_local`,
`codigo_clase` (mismo formato letra+4dígitos), `codigo_provincia`, `codigo_canton`, y variables
`_enesem` (plazas, remuneraciones, ventas) que **provienen de la encuesta ENESEM, no del registro
administrativo completo** — es decir, muchas filas tendrán estos campos económicos en blanco (solo
poblados para establecimientos efectivamente encuestados), a diferencia de `EMPRESAS_*.csv` que es
registro administrativo más completo.

**Decisión: usar `EMPRESAS_periodo_2012_2023.csv` (nivel empresa) como fuente de Tabla A**, no
`ESTABLECIMIENTOS`, porque tiene mejor cobertura de ventas/empleo (administrativo, no solo
encuesta) y porque el conteo de empresas activas por cantón×CIIU es la métrica que pide el plan
("número de negocios que operan ahí"). Nota para futuro: si se necesitara capturar presencia física
de sucursales de empresas con matriz en otro cantón, `ESTABLECIMIENTOS` sería el complemento — no
se descarta usarlo en una iteración posterior, pero no es necesario para el modelo actual.

## SRI — catastro: estructura NO uniforme entre archivos del mismo dataset

Sorpresa importante: dentro de la misma búsqueda `contribuyentes-activos-catastro` se descargaron
archivos con formatos y granularidad **distintos entre sí**:

| Archivo | Formato en disco | Columnas | Geografía | CIIU |
|---|---|---|---|---|
| `*_SRI_activos_2025.csv` (contribuyentes activos) | **tar.gz disfrazado de .csv** (hay que destarear+desgzipear, no es CSV plano) | `DFC_ANIO_PK, DFC_DESCRIPCION_MES, CODIGO_OPERA_FAMILIA, DESCRIPCION_FAMILIA, CODIGO_OPERA_TIPO, DESCRIPCION_TIPO, CODIGO_OPERA_SUBTIPO, DESCRIPCION_SUBTIPO, DESCRIPCION_PROVINCIA, DESCRIPCION_CANTON, DESCRIPCION_PARROQUIA, TOTAL` | **Provincia + cantón + parroquia** (más granular de lo asumido en Fase 0 para este archivo específico) | Solo **letra de sección** (`CODIGO_OPERA_FAMILIA`, ej. "G", "Q") — mucho más agregado que REEM (clase 4 dígitos) |
| `*_sri_inscripciones_{año}.csv` / `*_SRI_Cierres_{año}.csv` | Texto plano `latin1`, separador `\|` | `DFC_ANIO_PK, DFC_DESCRIPCION_MES, CODIGO_OPERA_FAMILIA, DESCRIPCION_FAMILIA, DESCRIPCION_PROVINCIA, TOTAL` | Solo **provincia** (coincide con el supuesto original de Fase 0) | Solo letra de sección |

**Implicaciones:**
1. El parser de ingesta/normalización debe **detectar el formato por archivo** (algunos son
   tar.gz, otros texto plano), no asumir uno uniforme para todo "SRI catastro".
2. La clasificación sectorial de SRI catastro es **mucho más agregada que REEM** (solo sección,
   ~21 categorías A-U) — el cruce SRI↔REEM al nivel de `codigo_clase` completo (visto en
   [[Verificacion_CIIU_compatibilidad]]) **no aplica a estos archivos de catastro**, que solo
   permiten cruzar a nivel de sección (1 letra). Sí aplica potencialmente a otros datasets SRI
   (recaudación, F104) que no se han inspeccionado a este nivel de detalle todavía — pendiente.
3. El archivo de "activos" resultó tener geografía cantonal/parroquial, mejor de lo esperado —
   pero "inscripciones"/"cierres" siguen siendo solo provinciales. Esto es específico por tipo de
   archivo dentro del mismo dataset SRI, no una propiedad uniforme de "SRI catastro" en general.

## Corrección al esquema físico (`sql/001_schema.sql`)
El DDL original definía `codigo_ciiu_4d VARCHAR(4)` asumiendo un código puramente numérico de 4
dígitos. El dato real de REEM es **letra + 4 dígitos (5 caracteres, ej. `A0141`)**. Se corrige a
`codigo_ciiu VARCHAR(5)` (ver migración `sql/002_fix_codigo_ciiu.sql`). El campo de sección SRI
(`CODIGO_OPERA_FAMILIA`, 1 letra) se homologa contra el primer carácter de `codigo_ciiu`.

## SRI — Recaudación de impuestos

Texto plano, separador `|`, decimales con **coma** (formato latinoamericano: `83,3100` = 83.31,
hay que reemplazar `,` por `.` antes de castear a numérico).

Columnas: `ANIO, MES, GRUPO_IMPUESTO, SUBGRUPO_IMPUESTO, IMPUESTO, GRAN_CONTRIBUYENTE,
CODIGO_OPERA_FAMILIA, TIPO_CONTRIBUYENTE, PROVINCIA, CANTON, VALOR_RECAUDADO`.

**Hallazgo importante: SÍ llega a CANTÓN**, no solo provincia como asumía el plan original y la
matriz de compatibilidad de Fase 0. CIIU solo a nivel de sección (`CODIGO_OPERA_FAMILIA`, 1 letra),
igual que catastro.

## SRI — Ventas y compras declaradas (Formulario 104)

Texto plano, separador `|`, decimales con coma, mismo tratamiento que recaudación.

Columnas: `AÑO, MES, CODIGO_SECTOR_N1, PROVINCIA, CANTON, VENTAS_NETAS_TARIFA_12,
VENTAS_NETAS_TARIFA_0, EXPORTACIONES, COMPRAS_NETAS_TARIFA_12, COMPRAS_NETAS_TARIFA_0,
IMPORTACIONES, COMPRAS_RISE, TOTAL_COMPRAS, TOTAL_VENTAS`.

**También llega a CANTÓN.** `CODIGO_SECTOR_N1` = CIIU a nivel de sección (1 letra), mismo patrón
que los demás datasets SRI.

Nota: la búsqueda `ventas_compras` también trajo diccionarios (`SRI_Vehiculos_DD.xlsx`,
`SRI_Vehiculos_PM.xlsx`) de un dataset relacionado sobre vehículos, pero **sin CSV de datos real
descargado** — son metadatos sueltos sin contenido, no representan un problema de alcance.

## CONCLUSIÓN GENERAL — revisa la Matriz de compatibilidad de Fase 0

La Fase 0 (verificación desde documentación/portal, sin abrir los archivos reales) concluyó que
"SRI = provincia únicamente, salvo comprobantes electrónicos". **Al inspeccionar los archivos reales
esto resultó ser incorrecto para la mayoría de datasets SRI activos en el pipeline:**

| Dataset SRI | Geografía real confirmada | CIIU real confirmado |
|---|---|---|
| Catastro — activos | Provincia + cantón + parroquia | Solo sección (1 letra) |
| Catastro — inscripciones / cierres | Solo provincia | Solo sección (1 letra) |
| Recaudación | **Provincia + cantón** | Solo sección (1 letra) |
| Ventas/Compras F104 | **Provincia + cantón** | Solo sección (1 letra) |
| Comprobantes CEL | Provincia + cantón + parroquia (ver [[Verificacion_geografia_comprobantes_SRI]]) | No inspeccionado a nivel de columna todavía, asumir sección salvo verificación |

**Es decir: 4 de 5 datasets SRI SÍ llegan a cantón.** Solo inscripciones/cierres quedan en
provincia. La limitación real de SRI no es la geografía (mejor de lo esperado) sino la
**clasificación sectorial gruesa (solo ~21 secciones CIIU, 1 letra)** — mucho más agregada que el
nivel de clase (4 dígitos) de REEM. Esto invierte la conclusión metodológica original: SRI ya no es
solo "validación provincial", puede aportar densidad/dinamismo a nivel cantonal — pero con
resolución sectorial gruesa, mientras REEM tiene resolución sectorial fina pero solo anual.
Actualizar [[Matriz_compatibilidad_fuentes]] en consecuencia.

## SRI — Comprobantes electrónicos (CEL): la ingesta original trajo el archivo equivocado para 2021-2024

Al inspeccionar los CSV reales se descubrió que la búsqueda `comprobantes-emitidos-cel` capturó,
para 2021-2023, un recurso llamado **`SRI_emisores_cel_{año}`** (variante resumida: columnas
`ANIO_CERTIFICACION|MES_CERTIFICACION|MAR_PERSONA_SOCIEDAD|DES_PROVINCIA|DES_CANTON|DES_PARROQUIA|
DES_ACTIVIDAD_ECONOMICA|NO_EMISORES` — **sin código CIIU**, solo descripción de texto libre, y
cuenta "número de emisores" en vez de "número de comprobantes"), en vez del recurso correcto
**`SRI_comprobantes_cel_{año}`** (o `COMPROBANTES_CEL_{año}` para 2024+), que sí trae:
`ANIO_EMISION|MES_EMISION|PROVINCIA_CONTRIBUYENTE|ACTIVIDAD_ECONOMICA_PRINCIPAL|
CANTON_CONTRIBUYENTE|PARROQUIA_CONTRIBUYENTE|SUM_TOTAL|COD_OPE_TIPO_DOCUMENTO_ADM|
TIPO_CONTRIBUYENTE`.

**Corregido manualmente** (2026-07-03): se descargaron directamente los 4 archivos correctos
faltantes desde las URLs reales confirmadas vía API CKAN (`package_search`):
- 2021: `https://descargas.sri.gob.ec/download/datosAbiertos/SRI_comprobantes_cel_2021.zip` (60 MB)
- 2022: `.../SRI_comprobantes_cel_2022.zip` (76 MB)
- 2023: `.../SRI_comprobantes_cel_2023.zip` (119 MB)
- 2024: `.../COMPROBANTES_CEL_2024.zip` (123 MB, nombre distinto al patrón de años anteriores)
- 2025: ya estaba correcto (`COMPROBANTES_CEL_2025.csv`, en realidad un ZIP renombrado).

**Nota técnica:** el host `descargas.sri.gob.ec` solo responde por **HTTPS**, no por HTTP simple
(`http://` da connection refused en el puerto 80) — usar siempre `https://` al construir URLs de
descarga de este host, aunque el CKAN `resource.url` a veces lo liste como `http://`.

Los archivos `SRI_emisores_cel_*` ya descargados NO se borran (no están mal por sí mismos, son un
dataset real del SRI, solo no es el que necesitamos para `actividad_transaccional_cantonal`) —
quedan como dataset secundario sin uso activo en el pipeline por ahora.

**Implicación para `02_ingesta_sri.py`:** el matching actual por `busqueda="comprobantes-emitidos-cel"`
combinado con "tomar todos los resources del paquete" es demasiado permisivo cuando un paquete tiene
múltiples recursos de datos con propósitos distintos (no solo un recurso de datos + documentación).
Pendiente de decidir si se ajusta el script de ingesta para filtrar por nombre de recurso
(`SRI_comprobantes_cel_*` / `COMPROBANTES_CEL_*`) en la próxima corrida completa, o si se deja como
está y se documenta el criterio de selección manual como se hizo aquí.

## SRI — catastro-activos: faltaban 4 de 5 años (detectado por el usuario en Metabase, 2026-07-03)

Al explorar `sri_catastro_activos` en Metabase se notó que solo había datos de 2025. Diagnóstico:
la ingesta original (Fase 1) nunca descargó el recurso CSV real `sri_activos_{año}.csv` para
2021-2024 — solo capturó diccionarios/metodología y datasets incidentales (inscripciones/cierres)
bajo el mismo prefijo de búsqueda. Se confirmó vía API CKAN que el recurso **sí existe** para los 5
años (`http://descargas.sri.gob.ec/download/datosAbiertos/sri_activos_{año}.csv`, requiere HTTPS
igual que otros hosts del SRI) y se descargaron manualmente los 4 archivos faltantes.

**Otra inconsistencia de formato**: 2021-2024 son texto plano latin1 (igual que
inscripciones/cierres), mientras que 2025 es tar.gz disfrazado de `.csv`. El normalizador tuvo que
ajustarse para detectar el formato por archivo en vez de asumir uno fijo — mismo patrón de
inconsistencia ya visto en comprobantes CEL (ver arriba).

**Patrón general a tener en cuenta para futuras actualizaciones del pipeline:** el buscador CKAN
(`package_search`) no garantiza que todos los recursos esperados de un dataset se descarguen
correctamente solo por buscar el nombre del dataset — conviene, en una iteración futura de
`02_ingesta_sri.py`, verificar explícitamente que el recurso de **datos** (no solo documentación)
de cada año esperado efectivamente se descargó, comparando contra la lista de años en alcance, en
vez de asumir éxito solo porque el script no lanzó error.

## Pendiente antes de escribir el normalizador definitivo
- Diseñar la función de homologación CIIU sección↔clase: dado que SRI (salvo posibles excepciones)
  solo tiene sección, el cruce real posible es `catalogo_ciiu.codigo_seccion = SRI.codigo_seccion`,
  no a nivel de clase. Cualquier análisis que cruce REEM×SRI debe agregarse a nivel de sección para
  ser válido, o mantenerse por separado si se quiere conservar el detalle de clase de REEM.
- `ACTIVIDAD_ECONOMICA_PRINCIPAL` en el CSV de comprobantes CEL — confirmar si trae código CIIU o
  solo texto (no se llegó a inspeccionar la fila completa por límite de longitud en la terminal),
  antes de escribir el parser definitivo.

## Ver también
- [[Esquema_conceptual]]
- [[Verificacion_CIIU_compatibilidad]]
- [[Plan_ejecucion_fases]] — Fase 2
