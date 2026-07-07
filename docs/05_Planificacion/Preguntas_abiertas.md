---
tipo: planificacion
---

# Preguntas abiertas que el proceso de ejecución debe responder

Del plan original, sección 9 — actualizado a medida que la investigación de Fase 0 avanza.

1. **¿Existe API funcional en `datosabiertos.gob.ec` y en ANDA-INEC, o todo es descarga manual?**
   ✅ Respondida: **ambas tienen API funcional.** Ver [[Verificacion_API_CKAN_datosabiertos]] y [[Verificacion_ANDA_INEC_REEM]].

2. **¿Coinciden las versiones/niveles de CIIU entre INEC y SRI sin necesidad de mapeo manual adicional?**
   ⏳ En verificación — ver [[Verificacion_CIIU_compatibilidad]].

3. **¿El dataset de comprobantes electrónicos del SRI es cantonal o provincial?**
   ✅ Respondida: **cantonal y parroquial**, confirmado con alta certeza (lectura directa del CSV). Sube de prioridad respecto al plan original. Ver [[Verificacion_geografia_comprobantes_SRI]]. Salvedad: reporta domicilio fiscal del contribuyente, no necesariamente punto de venta — verificar diccionario oficial `SRI_CEL_DD.xlsx` antes de usarlo para siting fino.

4. **¿Qué tan grande es la brecha entre el universo REEM (empresas) y el universo SRI (contribuyentes) por sector — y qué tan estable es esa brecha entre sectores?**
   No respondible sin datos descargados — se calcula en Fase 3 como "Proxy de informalidad" ([[Metricas_derivadas]]). Pendiente de ejecución de pipeline, no de investigación previa.

## Preguntas nuevas que surgieron durante la verificación
- El SRI usa **3 hosts de descarga distintos** (`www.datosabiertos.gob.ec`, `descargas.sri.gob.ec`, `www.sri.gob.ec`) y **naming de slugs inconsistente año a año** — el script de ingesta debe resolver recursos vía `package_search`, no por convención de nombre adivinada.
- La serie REEM/DIEE en ANDA es más larga de lo asumido (2011-2025, no 2012-2021) — hay que decidir si se ingiere toda o se acota igual que el plan original (2012 en adelante) por consistencia con la intención inicial del documento.
