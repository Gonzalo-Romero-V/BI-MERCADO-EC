---
tipo: fuente
institucion: SRI
estado_acceso: confirmado_api_ckan
---

# SRI — Datasets abiertos relevantes (portal `datosabiertos.gob.ec`)

El SRI publica varios datasets independientes en el portal de datos abiertos del gobierno (plataforma tipo CKAN — ver [[Verificacion_API_CKAN_datosabiertos]]).

| Dataset | Periodicidad | Desagregación | Qué aporta que REEM no da |
|---|---|---|---|
| **Catastro Tributario — Contribuyentes Activos** | Anual (paquetes 2022-2026 identificados) | Actividad económica × **provincia** | Número de contribuyentes activos por sector — permite cruzar con REEM para estimar la brecha entre "empresas" (más estricto) y "contribuyentes" (incluye personas naturales bajo RIMPE). |
| **Catastro Tributario — Inscripciones y Suspensiones** | Igual al anterior | Actividad × provincia | Proxy directo de **entrada y salida** de negocios por sector. |
| **Recaudación de impuestos** | **Mensual**, desde 2017 | Impuesto × provincia × actividad económica (CIIU) | Serie temporal de mayor resolución que REEM. |
| **Ventas y compras declaradas (Formulario 104)** | Mensual | Tarifa de IVA × provincia × actividad económica | Estimador de **facturación real mensual** por sector/provincia. |
| **Comprobantes electrónicos (CEL)** | Anual (grano mensual interno) | Actividad económica × **provincia × cantón × parroquia** (confirmado, domicilio fiscal del contribuyente) | Proxy de actividad transaccional real, **con granularidad cantonal** — sube de prioridad respecto al supuesto inicial. Ver [[Verificacion_geografia_comprobantes_SRI]]. |
| **Índice de Actividad Empresarial no Petrolera (IAENP)** | Serie de coyuntura | Agregado nacional/sectorial | Referencia macro de ciclo económico. |

**Acceso:** **Confirmado: API CKAN funcional**, pero solo en el host `www.datosabiertos.gob.ec` (con `www.` — el dominio raíz da 403). Los archivos reales se sirven desde 3 hosts distintos según dataset (`www.datosabiertos.gob.ec`, `descargas.sri.gob.ec`, `www.sri.gob.ec`). Ver detalle completo en [[Verificacion_API_CKAN_datosabiertos]].

## Datasets adicionales encontrados (no evaluados en profundidad)
Detectados de paso durante [[Verificacion_API_CKAN_datosabiertos]], fuera del alcance original del plan: `contribuyentes_especiales`, `catastro-empresas-fantasmas`, `sri_autorizados_oficio_fe_{año}`. Evaluar en fases posteriores si aportan valor (ej. "empresas fantasmas" podría ser señal de riesgo/calidad de datos en ciertos sectores).

## Rol en el modelo de datos
Fuente primaria de la Tabla B `dinamica_provincial` (grano provincia × CIIU × mes). Ver [[Esquema_conceptual]].

## Ver también
- [[INEC_REEM]]
- [[Matriz_compatibilidad_fuentes]]
