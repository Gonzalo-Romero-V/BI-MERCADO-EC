---
tipo: investigacion
fecha: 2026-07-03
estado: confirmado
---

# Verificación — Acceso programático a REEM/DIEE (ANDA-INEC)

## Conclusión
**Totalmente automatizable, no exclusivamente manual.** ANDA corre sobre software NADA/IHSN (Banco Mundial / PARIS21) y expone una API REST real y funcional.

## Endpoint confirmado
```
GET https://anda.inec.gob.ec/anda5/index.php/api/catalog/search?ps=100&sk=<keyword>
```
- HTTP 200, `Content-Type: application/json`.
- Ejemplo: `sk=DIEE` devuelve entradas como `{"id":"939","idno":"ECU-INEC-DECON-DIEE-2021-v1.5","title":"Directorio de Empresas y Establecimientos 2021", "url":"https://anda.inec.gob.ec/anda5/index.php/catalog/939"}`.
- El parámetro de búsqueda funcional es **`sk=`**, no `q=` (este último se ignora).
- **Detalle importante de ruta:** la base cambió de `/anda/` a `/anda5/`. Rutas viejas tipo `anda.inec.gob.ec/anda/index.php/catalog/939` dan 404. Usar siempre `/anda5/`.
- Cada entrada de catálogo expone también metadatos DDI/XML y RDF: `/catalog/ddi/{id}`, `/catalog/rdf/{id}`.

## Serie histórica disponible (más larga de lo asumido en el plan original: 2011-2025, no solo 2012-2021)

| Año | ID catálogo | idno |
|---|---|---|
| 2011 | 496 | DIEE-2011 |
| 2012 | 512 | DIEE-2012 |
| 2013 | 513 | DIEE-2013 |
| 2014 | 514 | DIEE-2014 |
| 2015 | 533 | DIEE-2015 |
| 2016 | 588 | DIEE-2016 |
| 2017 | 672 | DIEE-2017 |
| 2018 | 757 | DIEE-2018 |
| 2019 | 808 | DIEE-2019 |
| 2020 | 874 | DIEE-2020 |
| 2021 | 939 | DIEE-2021 |
| 2022 | 1028 | REEM-2022 (renombre DIEE → REEM) |
| 2023 | 1103 | REEM-2023 |
| 2024 | 1312 | REEM-2024 |
| 2025 | 1314 | REEM-2025 (provisional) |

## Acceso a microdatos
Catálogo 939 (DIEE 2021) inspeccionado directamente: **"Acceso libre/directo"**. Botón "Obtener microdatos" con descarga directa, solo requiere aceptar una declaración de confidencialidad — **sin flujo de aprobación ni espera**. Patrón consistente en toda la serie REEM/DIEE.

## Portal alternativo (ecuadorencifras.gob.ec)
Solo expone el año más reciente (2025, provisional) vía enlaces `<a href>` directos a ZIP, ej.:
```
.../Registro_Empresas_Establecimientos/2025/Semestre_I/DATOS_ABIERTOS_REEM_2025.zip
```
**No hardcodear esta URL** — el segmento año/semestre cambia en cada publicación. Preferir el año corriente vía ANDA una vez publicado ahí, o re-derivar la URL en tiempo de ejecución si se usa este portal como respaldo.

## Endpoint exacto de descarga del microdato (segunda verificación, más profunda)
La API REST **no expone metadata/recursos por id individual** — `api/catalog/{id}` y `api/catalog/{id}/resources` devuelven **HTTP 400**. El API solo sirve para el buscador (`api/catalog/search`).

**Flujo real confirmado (scripteable, sin navegador, probado con `Invoke-WebRequest` contra catálogo 939 = DIEE 2021):**
1. `GET https://anda.inec.gob.ec/anda5/index.php/catalog/{id}/get-microdata` (con cookie de sesión) → HTML con un formulario con `<input type="hidden" name="ncsrf" value="...">`.
2. `POST` a la misma URL, misma sesión/cookie, body `{ncsrf: <token>, accept: "Aceptar"}` → la respuesta HTML revela enlaces `<a href>` adicionales que **no aparecen antes de aceptar** los términos de confidencialidad — estos son los recursos de microdato real.
3. `GET https://anda.inec.gob.ec/anda5/index.php/catalog/{id}/download/{resource_id}` → descarga el archivo (`Content-Disposition: attachment`).

**Hallazgo clave:** el paso 3 (descarga en sí) **no requiere sesión ni token** — un `HEAD` limpio sin cookies contra un `resource_id` ya conocido responde 200. El CSRF/aceptar-términos solo protege el *descubrimiento* del `resource_id`, no la descarga en sí. Antes de aceptar, `related-materials` solo lista documentación/metodología (PDFs), no el dato crudo.

**Ejemplo real, catálogo 939 (DIEE 2021), 3 recursos de microdato:**
- `download/19755` → `ESTABLECIMIENTOS_2021.zip` (19.3 MB)
- `download/19756` → `EMPRESAS2021_periodo_2006_2011.zip` (58.4 MB)
- `download/19757` → `EMPRESAS2021_periodo_2012_2021.zip` (290 MB)

**Implicación para el script de ingesta:** los `resource_id` NO son predecibles a partir del `catalog_id` — hay que scrapear el HTML de la respuesta del POST para extraerlos (requiere parser HTML, no solo regex sobre JSON). No es un endpoint REST limpio de un solo GET.

## CORRECCIÓN CRÍTICA (2026-07-03, tras primera ejecución real del pipeline): ANDA sirve datos incompletos para 2023-2025

Al ejecutar la ingesta real se detectó que el catálogo 2022 (id 1028) no devolvía enlaces de descarga. Investigación
manual (GET+POST directo, sin script) reveló la causa raíz real, mucho más grave que un simple bug de parsing:

**Para varios años, el recurso de microdato que ANDA describe explícitamente advierte: "Para efectos de
documentación la base de datos descrita solo cuenta con el 1% de muestra, la base de datos completa... puede
obtenerla en el siguiente enlace: www.ecuadorencifras.gob.ec/directoriodeempresas"** — es decir, ANDA no sirve
el dato completo para esos años, solo una muestra de documentación, y remite explícitamente a otro portal.

Verificación empírica por año (catálogo ANDA vs. archivo real en ecuadorencifras.gob.ec):

| Año | Catálogo ANDA | ¿Tiene aviso "1% muestra"? | Tamaño obtenido vía ANDA | Tamaño real (ecuadorencifras.gob.ec) | Estado |
|---|---|---|---|---|---|
| 2021 | 939 | No | ~367 MB (3 archivos: 19+58+290 MB) | (no verificado cruzado, pero sin aviso de muestra — se asume completo) | **OK, es el dato completo** |
| 2022 | 1028 | Sí, y **sin enlace de descarga funcional** | 0 (no descargable) | 595-625 MB | **Debe obtenerse solo de ecuadorencifras.gob.ec** |
| 2023 | 1103 | Sí, pero con enlace que sí descarga algo | **12.4 MB** | **528-770 MB** | **El archivo ya descargado es solo el 2% del tamaño real — inservible, hay que re-descargar de ecuadorencifras.gob.ec** |
| 2024 | 1312 | No aparece el aviso textual, pero... | 47.3 MB | 637-651 MB (bundle 2025/Semestre_I que incluye 2024 definitivo) | **Sospechosamente pequeño (7% del tamaño real) — tratar como sospechoso, re-descargar de ecuadorencifras.gob.ec** |
| 2025 | 1314 | No aparece el aviso textual, pero... | 72.2 MB | 637-651 MB (mismo bundle, provisional) | **Igual de sospechoso — re-descargar de ecuadorencifras.gob.ec** |

**Conclusión: NO confiar en el tamaño ni en la sola existencia de un enlace `/download/` de ANDA como señal de
que el dato es completo.** La única fuente confirmada como confiable para el dato completo, para TODOS los años
en alcance (2021-2025), es **`ecuadorencifras.gob.ec`**, vía dos mecanismos:
1. Página del año más reciente: `https://www.ecuadorencifras.gob.ec/directoriodeempresas/` — contiene el año
   definitivo más reciente + el año en curso provisional, bajo una carpeta `documentos/web-inec/.../{año_publicación}/Semestre_I/` (el año de la carpeta es el año de PUBLICACIÓN, no necesariamente el año de referencia — no asumir correspondencia 1 a 1).
2. Archivo histórico por año: `https://www.ecuadorencifras.gob.ec/informacion-de-anos-anteriores-directorio-de-empresas/`
   — lista enlaces a una página dedicada por año/versión (definitivo/semi-definitivo/provisional), con slugs
   estables tipo `registro-estadistico-de-empresas-2023-definitivo`, `directorio-de-empresas-2021`, etc., que
   a su vez contienen los enlaces reales a los ZIP/RAR de datos (`SPSS_REEM_{año}.zip`,
   `DATOS_ABIERTOS_REEM_{año}.zip`, más diccionario de variables, metodología, tabulados).

**Regla de verificación obligatoria para cualquier descarga de REEM:** después de descargar, comparar el tamaño
del archivo contra un umbral mínimo razonable (ej. >100 MB para el bundle principal de datos abiertos/SPSS de
un año con datos completos) y **fallar/advertir explícitamente si es sospechosamente pequeño**, en vez de
asumir éxito solo porque el HTTP status fue 200.

## Recomendación técnica para el pipeline (ACTUALIZADA)
Usar `ecuadorencifras.gob.ec` como fuente primaria para los 5 años en alcance (2021-2025), no ANDA. ANDA queda
como fuente secundaria/de respaldo solo para años donde no haya aviso de muestra reducida (confirmado así para
2021). Ver [[Decisiones_arquitectura]] para el cambio de estrategia aplicado tras este hallazgo.

## Recomendación técnica para el pipeline (histórica, superada por la corrección de arriba)
`01_ingesta_reem.py` debe: (1) enumerar catálogos por año vía `/anda5/index.php/api/catalog/search?sk=REEM` y `sk=DIEE` (cubre ambos nombres históricos), (2) resolver el/los recurso(s) descargables de cada catálogo, (3) descargar y registrar metadatos de versión/fecha. Es una API estable y versionada — preferible a depender del portal ecuadorencifras.gob.ec salvo como fallback del año más reciente antes de que aparezca en ANDA.

## Ver también
- [[INEC_REEM]]
- [[Plan_ejecucion_fases]]
