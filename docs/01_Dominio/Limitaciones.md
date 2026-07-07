---
tipo: dominio
---

# Limitaciones a declarar explícitamente en cualquier hallazgo

- **Excluye economía informal.** Sectores donde la informalidad es estructural (ej. minería artesanal individual, comercio ambulante) van a aparecer sub-representados o directamente invisibles en [[INEC_REEM|REEM]] y parcialmente en [[SRI_Datasets_Abiertos|SRI]]. Esto es una limitación conocida, no un error del análisis.
- **Rezago de publicación.** El dato más reciente y definitivo de REEM corresponde a 2024, no al año en curso. Las decisiones se apoyan en la mejor foto disponible, no en tiempo real.
- **Asimetría geográfica** entre REEM (cantonal) y SRI (mayormente provincial) — cualquier hallazgo a nivel cantonal que dependa de SRI debe marcarse como menos confiable que uno que dependa solo de REEM. Ver [[Matriz_compatibilidad_fuentes]].
- **Residuo de geografía sin homologar en SRI-recaudación (~12%).** Tras corregir los problemas de encoding/alias más importantes (Fase 2, 2026-07-03), `sri_recaudacion` conserva ~388,363 filas (de 3.15M) sin poder mapearse a un cantón conocido de `catalogo_geografia` — no se investigó la causa exacta por rendimientos decrecientes. Cualquier análisis de recaudación a nivel cantonal debe considerar esta subestimación potencial. Los demás datasets SRI quedaron con descarte <1%.
- **Sección CIIU "T" ausente en `catalogo_ciiu_seccion`.** De las 21 secciones estándar CIIU4 (A-U), REEM solo registró actividad en 20 — falta la sección T ("Actividades de los hogares como empleadores; actividades no diferenciadas de los hogares como productores de bienes y servicios para uso propio"), plausible dado que ese tipo de actividad (ej. empleo doméstico directo) rara vez se registra como "empresa" formal. No se confirmó exhaustivamente que sea una ausencia genuina de los datos vs. un artefacto de procesamiento — si en el futuro se necesita analizar ese sector, verificar primero.
- **Correlación no es causalidad.** Un cuadrante "desatendido" en los datos es una hipótesis a validar en campo (Nivel 2/3, fuera de este entorno), no una garantía de que el negocio funcionará.

## Ver también
- [[Objetivo_del_entorno]]
- [[Metodologia_dominios]]
