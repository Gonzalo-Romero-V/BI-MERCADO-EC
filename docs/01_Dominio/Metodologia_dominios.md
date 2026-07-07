---
tipo: dominio
---

# Metodología para identificar dominios (clusters, saturación, desatención)

1. **Matriz de cuadrantes** por combinación cantón×CIIU: eje X = tamaño de mercado (ventas totales), eje Y = densidad de competencia (empresas por habitante). Cuadrante de interés: tamaño medio-alto + densidad baja + tendencia de crecimiento positiva = candidato "desatendido". Tamaño alto + densidad alta + crecimiento plano = "saturado", descartar.
2. **Clustering de sectores** (ej. k-means sobre variables normalizadas: crecimiento, ticket promedio, tasa de renovación, concentración geográfica) para agrupar actividades CIIU con perfiles económicos similares — esto ayuda a detectar dominios "no obvios" que se comportan como oportunidad aunque no lo parezcan a simple vista.
3. **Ranking compuesto** combinando las [[Metricas_derivadas|métricas]] en un score simple y documentado (no una caja negra) para ordenar combinaciones cantón×sector de mayor a menor atractivo, siempre dejando visible cada componente del score para poder cuestionarlo.

Corresponde a la **Fase 4 — Exploración** del [[Plan_ejecucion_fases|plan de ejecución]].

## Ver también
- [[Objetivo_del_entorno]]
- [[Limitaciones]]
