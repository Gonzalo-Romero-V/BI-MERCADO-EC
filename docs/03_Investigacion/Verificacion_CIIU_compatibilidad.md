---
tipo: investigacion
fecha: 2026-07-03
estado: confirmado_certeza_moderada
---

# Verificación — Compatibilidad de versión/nivel CIIU entre REEM y SRI

## Conclusión
**Cruzable con mapeo simple (truncar al mismo prefijo), no cruce directo automático, no mapeo manual complejo.** Certeza: **moderada** — basada en síntesis de fuentes secundarias, no en lectura directa de los PDF/XLSX primarios (fallaron por ser escaneados/binarios). Recomendado verificar contra los diccionarios reales una vez descargados en Fase 1.

## REEM (INEC)
- Usa **CIIU Rev. 4** (adaptación nacional ecuatoriana, "CIIU4.0"/"4.1"), publicado hasta **nivel de clase (4 dígitos)** — el nivel más profundo del estándar internacional ISIC/CIIU4 (Sección-letra, División-2 dígitos, Grupo-3 dígitos, Clase-4 dígitos).
- Adoptado desde ~2012 (actualización CIIU4.0 por INEC).
- Fuente: boletín técnico REEM 2024 y catálogos de variables DIEE en ANDA.

## SRI
- Usa CIIU4 también, pero en una extensión **mucho más granular, específica de Ecuador: "versión 4.0, séptimo nivel"** (vigente desde 29-jun-2015), produciendo códigos como `G471101`, `A016309` — es decir, la clase estándar de 4 dígitos **más 3 dígitos adicionales** (subclase/actividad específica del SRI).
- Aplica a catastro RUC (Contribuyentes Activos, Inscripciones/Suspensiones) y aparentemente a Recaudación y F104.
- **Advertencia de transición:** la fecha límite para usar códigos legacy **CIIU3** en facturación electrónica fue el 31-ago-2025. Esto implica que **registros históricos del SRI previos a esa fecha pueden mezclar CIIU3 y CIIU4/extendido** para contribuyentes que no actualizaron su actividad registrada — aunque CIIU4 es nominalmente el estándar desde 2015.

## Tabla de homologación
No se encontró una tabla de cruce oficial INEC↔SRI independiente. **Sí existe** una tabla oficial de correspondencias **CIIU3 ↔ CIIU4** publicada por INEC en `aplicaciones2.ecuadorencifras.gob.ec/SIN/ciiu4.php` (archivo `ciiu.xlsx`) — utilizable para reconciliar los registros SRI legacy en CIIU3 antes de cualquier cruce.

## Regla operativa propuesta para `catalogo_ciiu`
1. Truncar el código SRI (7 dígitos/caracteres) a los primeros 4 → debería alinear con el código de clase REEM (4 dígitos). Esto es una truncación simple, no un mapeo complejo, **siempre que** los registros SRI en CIIU3 legacy se excluyan o se homologuen primero vía la tabla oficial CIIU3↔CIIU4.
2. **Pendiente de verificación con datos reales:** abrir `Boletin_REEM_2024.pdf` y los diccionarios `SRI_Activos_DD.xlsx` / `SRI_Inscripciones_DD.xlsx` una vez descargados en Fase 1, para confirmar el spec exacto de dígitos antes de construir el join en producción. **No dar esto por sentado en el código de normalización sin ese chequeo.**

## Ver también
- [[Esquema_conceptual]] — tabla `catalogo_ciiu`
- [[Matriz_compatibilidad_fuentes]]
- [[Plan_ejecucion_fases]] — Fase 2 (Normalización)
