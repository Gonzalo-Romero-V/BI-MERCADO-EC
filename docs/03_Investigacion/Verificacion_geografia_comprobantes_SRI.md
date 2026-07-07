---
tipo: investigacion
fecha: 2026-07-03
estado: confirmado_alta_certeza
---

# Verificación — Granularidad geográfica de comprobantes electrónicos SRI

## Conclusión
**El dataset llega a nivel de CANTÓN y PARROQUIA**, no solo provincia. Confirmado con **alta certeza**: no es inferencia de la descripción textual del portal (que sugiere "provincia" de forma ambigua), sino lectura directa de las columnas del CSV real descargado y descomprimido.

## Dataset
- **Nombre:** "Comprobantes Emitidos CEL", SRI, en `datosabiertos.gob.ec`.
- **URL ejemplo (2024):** `https://www.datosabiertos.gob.ec/dataset/comprobantes-emitidos-cel-2024`
- **Descarga directa:** `https://descargas.sri.gob.ec/download/datosAbiertos/COMPROBANTES_CEL_2024.zip` (~122 MB comprimido, ~579 MB descomprimido).
- **Periodicidad:** publicación **anual** (un ZIP por año — 2017, 2021...2024 confirmados, probablemente serie completa). Dentro de cada archivo, grano **mensual** vía columna `MES_EMISION`.

## Columnas reales confirmadas
```
ANIO_EMISION  MES_EMISION  PROVINCIA_CONTRIBUYENTE  ACTIVIDAD_ECONOMICA_PRINCIPAL
CANTON_CONTRIBUYENTE  PARROQUIA_CONTRIBUYENTE  TOTAL_COMPROBANTES
TIPO_DOCUMENTO  TIPO_CONTRIBUYENTE
```
Ejemplo de fila real: `GUAYAS | GUAYAQUIL | GUAYAQUIL` (provincia/cantón/parroquia), actividad de producción audiovisual, 74 comprobantes.

## Matiz importante — domicilio fiscal, no punto de venta
La ubicación es la del **domicilio fiscal del contribuyente** (sufijo `_CONTRIBUYENTE` en las columnas), no necesariamente el establecimiento donde ocurre la transacción. Para negocios con un solo local esto es equivalente; para negocios con múltiples locales/sucursales, todo podría reportarse bajo el domicilio fiscal principal, subestimando la dispersión geográfica real de la actividad.
**Pendiente de confirmar:** revisar el diccionario de datos oficial (recurso `SRI_CEL_DD.xlsx`, mismo dataset) para la definición exacta — no se pudo leer su contenido vía fetch automático (solo descripción genérica). Recomendado abrirlo manualmente antes de usar esta fuente para decisiones de siting fino.

## Impacto en el plan (sección 6.4 del documento original)
El plan original decía: *"si es cantonal, sube de Nivel 2 a Nivel 1 en importancia porque cerraría la brecha geográfica descrita en la sección 2."* **Se confirma la condición: este dataset sube de prioridad.**

Actualiza la [[Matriz_compatibilidad_fuentes]]: ya no es cierto que "SRI = provincia únicamente" de forma categórica — comprobantes CEL es la excepción y permite validar/complementar REEM a nivel cantonal (con la salvedad del domicilio fiscal arriba señalada), además de aportar el nivel de parroquia, que REEM no tiene.

## Ver también
- [[SRI_Datasets_Abiertos]]
- [[Matriz_compatibilidad_fuentes]]
- [[Esquema_conceptual]]
