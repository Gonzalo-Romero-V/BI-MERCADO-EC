---
tipo: dominio
---

# Objetivo del entorno

Construir una base de datos unificada, consultable y versionada que permita, para cualquier combinación de **sector económico (CIIU) × ubicación geográfica × tiempo**, responder:

1. ¿Cuántos negocios operan ahí? ¿Está creciendo o decreciendo ese número?
2. ¿Cuánto se factura en ese sector/zona? ¿Cómo se distribuye (pocos negocios grandes vs. muchos pequeños)?
3. ¿Qué tan formal/informal es el sector (proxy de barrera de entrada real vs. aparente)?
4. ¿Dónde hay combinaciones de alto tamaño de mercado + baja densidad de competencia + tendencia de crecimiento? (candidatos a "desatendidos")
5. ¿Dónde hay combinaciones de mercado estancado + alta densidad? (candidatos a "saturados", descartar)

Este entorno **no dice qué vender** — dice dónde mirar primero con evidencia, reemplazando la heurística de "le fue bien al vecino".

**Alcance de esta fase (Nivel 1):** solo fuentes estructurales públicas ([[INEC_REEM]] + [[SRI_Datasets_Abiertos]]). Google Trends, Places y redes sociales quedan fuera deliberadamente hasta que este backbone esté validado.

## Ver también
- [[Metricas_derivadas]] — cómo se operacionalizan estas preguntas
- [[Metodologia_dominios]] — cómo se identifican los cuadrantes "desatendido"/"saturado"
- [[Limitaciones]]
