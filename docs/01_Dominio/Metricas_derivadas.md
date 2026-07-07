---
tipo: dominio
---

# Métricas derivadas a construir

A partir de las tablas [[Esquema_conceptual|A y B del modelo de datos]], calcular por combinación cantón×CIIU (o provincia×CIIU donde solo haya SRI):

1. **Densidad de negocios** = número_empresas_activas / población del cantón (requiere cruzar con censo poblacional INEC, dato adicional a incorporar en `data/external`).
2. **Ticket promedio del sector** = ventas_totales / número_empresas_activas.
3. **Tasa de crecimiento interanual** del número de empresas y de ventas (serie REEM 2012-2025).
4. **Tasa de renovación empresarial** = inscripciones_nuevas / suspensiones (SRI, mensual) — sectores con alta rotación son señal de barrera de entrada baja pero también de alta mortalidad.
5. **Índice de concentración geográfica** (tipo HHI simplificado) — para saber si un sector está disperso en muchos cantones o concentrado en 2-3 ciudades (afecta si el modelo de negocio escala geográficamente o no).
6. **Proxy de informalidad** = comparación entre universo SRI (contribuyentes) y universo REEM (empresas formales más estrictas) por sector — sectores con brecha grande sugieren mucha actividad informal no capturada, lo cual es riesgo y oportunidad a la vez.

## Ver también
- [[Objetivo_del_entorno]]
- [[Metodologia_dominios]]
- [[Esquema_conceptual]]
