---
tipo: fuente
---

# Matriz de compatibilidad y limitación de cruce

**Crítico — leer antes de construir nada del pipeline.**

**ACTUALIZADO 2026-07-03 tras inspeccionar los archivos crudos reales** (no solo documentación/
portal) — ver [[Estructura_real_archivos_crudos]]. La conclusión metodológica original de esta
matriz (basada en la investigación de Fase 0 sin abrir los archivos) resultó **incorrecta en la
dimensión geográfica**: la mayoría de datasets SRI sí llegan a cantón. La limitación real de SRI
está en la **clasificación sectorial**, no en la geografía.

| Dimensión | REEM (INEC) | SRI (catastro/recaudación/F104/CEL) | Implicación |
|---|---|---|---|
| Geografía | Provincia + **cantón** | **4 de 5 datasets SRI llegan a cantón** (catastro-activos, recaudación, F104, comprobantes CEL — este último hasta parroquia). Solo catastro-inscripciones/cierres quedan en provincia. Confirmado empíricamente abriendo los archivos, no solo por su descripción. | El análisis de **siting a nivel de cantón** puede hacerse con REEM **y** con la mayoría de datasets SRI. La excepción real es inscripciones/cierres (dinamismo de entrada/salida), que solo sirve a nivel provincial. |
| Clasificación sectorial | CIIU a nivel de **clase (4 dígitos + letra de sección, ej. `A0141`)** | **Solo sección (1 letra, ~21 categorías)** en todos los datasets SRI inspeccionados — mucho más agregado de lo asumido. | **Esta es la limitación real de cruce, no la geografía.** Cualquier análisis que combine REEM×SRI debe agregarse a nivel de sección (1 letra) para ser válido; se pierde el detalle de clase de REEM en el cruce. Análisis sectoriales finos deben apoyarse solo en REEM. |
| Temporalidad | Anual | Mensual (recaudación, F104, catastro-activos) | SRI da mejor resolución temporal — útil para detectar estacionalidad o quiebres recientes que REEM no capturará hasta el próximo corte. |
| Universo | Formal, empresas y establecimientos con actividad registrada | Formal, contribuyentes con RUC (incluye personas naturales más pequeñas, RIMPE) | SRI probablemente captura un universo más amplio "hacia abajo". Cruce útil para estimar proporción de informalidad residual por sector (a nivel de sección, no de clase). |

**Conclusión metodológica (revisada):** REEM sigue siendo la fuente de mayor resolución sectorial
(clase CIIU) y con serie anual estable. SRI aporta **geografía cantonal comparable** más
**resolución temporal mensual**, pero con sectorización gruesa (sección). Un cruce REEM×SRI válido
debe hacerse a nivel **cantón × sección CIIU × año/mes**, no a nivel de clase. Para análisis
sectorial fino (clase CIIU), usar solo REEM.

## Ver también
- [[INEC_REEM]]
- [[SRI_Datasets_Abiertos]]
- [[Esquema_conceptual]]
- [[Limitaciones]]
