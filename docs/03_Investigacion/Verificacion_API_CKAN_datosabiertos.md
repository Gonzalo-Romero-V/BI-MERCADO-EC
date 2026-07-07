---
tipo: investigacion
fecha: 2026-07-03
estado: confirmado
---

# Verificación — API CKAN de `datosabiertos.gob.ec`

## Conclusión
**Sí es viable automatizar la descarga vía API CKAN estándar.** Con una condición crítica de host.

## Hallazgo crítico: dominio sin `www` bloquea todo
- `datosabiertos.gob.ec` (sin `www`) devuelve **403 Forbidden** en todas las rutas, incluida la portada — probablemente WAF que bloquea tráfico no-browser. Además el TLS certificado servido en ese host es incorrecto (`*.presidencia.gob.ec`).
- `https://www.datosabiertos.gob.ec/...` (**con `www.`**) responde **200 OK** con JSON CKAN válido.
- **Regla operativa para el pipeline: usar siempre el host `www.datosabiertos.gob.ec`.**

## Evidencia
- `GET https://www.datosabiertos.gob.ec/api/3/action/package_list` → `{"success": true, "result": [...]}`
- `GET https://www.datosabiertos.gob.ec/api/3/action/package_search?q=sri` → `{"success": true, "result": {"count": 128, "results": [...]}}` con metadatos completos (`organization`, `resources`, `metadata_modified`, `update_frequency`).

## Datasets SRI localizados (organización `sri-servicio-de-rentas-internas`)
| Dataset (slug base) | Notas |
|---|---|
| `contribuyentes-activos-catastro-{año}` | 2023, 2024, 2025 confirmados. Recursos CSV + diccionario XLSX. |
| `inscripciones-catastro-{año}` | 2020, 2023, 2024 confirmados. |
| `suspensiones-catastro-{año}` | 2017, 2023, 2024 confirmados. |
| `recaudacion-de-impuestos-{año}` / `recaudacion-impuestos-{año}` | **Naming inconsistente entre años** (con y sin guion en "de"). 2017-2024 confirmados. |
| `ventas_compras-{año}` | Formulario 104. 2017-2026 confirmados. **Descarga real NO está en CKAN** — apunta a `www.sri.gob.ec/o/sri-portlet-biblioteca-alfresco-internet/descargar/{uuid}/sri_ventas_{año}.csv` (CMS Alfresco del SRI, host distinto). |
| `comprobantes-emitidos-cel-{año}` / `comprobantes_cel_{año}` | 2017-2026. Descarga: `https://descargas.sri.gob.ec/download/datosAbiertos/COMPROBANTES_CEL_{año}.zip` (otro host distinto de CKAN). **Geografía confirmada: provincia, no cantón** — ver [[Verificacion_geografia_comprobantes_SRI]]. |
| `serie-mensual-indice-de-actividad-empresarial-no-petrolera` / `serie-trimestral-...` | IAENP. |
| Otros vistos de paso | `contribuyentes_especiales`, `catastro-empresas-fantasmas`, `sri_autorizados_oficio_fe_{año}` — no evaluados en profundidad, revisar si son útiles en fases posteriores. |

## Limitaciones encontradas
1. **Tres hosts distintos** involucrados en el pipeline de descarga: `www.datosabiertos.gob.ec` (catálogo/API), `descargas.sri.gob.ec` (algunos ZIP), `www.sri.gob.ec` (CMS Alfresco para F104). El script de ingesta debe manejar los tres.
2. **Naming de slugs inconsistente año a año** — no confiar en construir el slug por convención simple; iterar vía `package_search?organization=sri-servicio-de-rentas-internas` y filtrar por año en el título/metadata, no por slug adivinado.
3. No se detectó autenticación ni rate limit explícito en las pruebas.

## Impacto en el plan
- Confirma que **Fase 1 (ingesta cruda)** puede automatizarse completamente para las fuentes SRI vía API CKAN + descarga directa de recursos.
- El script `01_ingesta_sri.py` debe: (1) consultar `package_search` por organización, (2) resolver la URL de recurso más reciente por dataset, (3) descargar respetando los 3 hosts posibles, (4) registrar `metadata_modified` para detectar actualizaciones futuras.

## Ver también
- [[SRI_Datasets_Abiertos]]
- [[Plan_ejecucion_fases]]
- [[Preguntas_abiertas]]
