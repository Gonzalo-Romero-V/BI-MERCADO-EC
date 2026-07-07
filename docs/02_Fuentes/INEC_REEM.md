---
tipo: fuente
institucion: INEC
estado_acceso: confirmado_api_anda
---

# INEC — Registro Estadístico de Empresas (REEM, ex-DIEE)

| Campo | Detalle |
|---|---|
| **Qué es** | Registro estadístico basado en registros administrativos (SRI + IESS + encuestas INEC) de todas las unidades económicas activas del país. Es el dataset más completo de estructura empresarial ecuatoriana. |
| **Nombre exacto** | Hasta 2021: *Directorio de Empresas y Establecimientos (DIEE)*. Desde 2023: *Registro Estadístico de Empresas (REEM)* — mismo objeto, nombre actualizado. |
| **Cobertura temporal** | Serie anual continua confirmada **2011-2025** en ANDA (más larga de lo asumido inicialmente); 2025 en versión provisional, 2024 es la última definitiva. |
| **Desagregación geográfica** | **Nacional, provincial y cantonal.** Este es el nivel que hace viable el análisis de "dónde poner la tienda". |
| **Desagregación sectorial** | Actividad económica según CIIU, permite drill-down por rama. Ver [[Matriz_compatibilidad_fuentes]] y [[Verificacion_CIIU_compatibilidad]]. |
| **Variables principales** | RUC, razón social, nombre comercial, tipo de unidad legal, forma institucional, número de establecimientos, provincia/cantón/parroquia, dirección, actividad económica (CIIU), tamaño de empresa (estrato), ventas, personal ocupado/afiliado (plazas de empleo IESS), fecha de inicio y cese de actividades. |
| **Universo cubierto** | Sector formal: sociedades y personas naturales obligadas o no a llevar contabilidad, más instituciones educativas públicas/fiscomisionales. **No cubre economía informal.** |
| **Formato de entrega** | CSV / Excel / SPSS, con diccionario de variables incluido. |
| **Acceso** | **Confirmado: API REST funcional** vía ANDA-INEC (`anda.inec.gob.ec/anda5/index.php/api/catalog/search`), acceso libre/directo sin aprobación, cubre 2011-2025. Portal `ecuadorencifras.gob.ec/directoriodeempresas/` solo expone el año más reciente vía ZIP (URL no estable, no hardcodear). Ver [[Verificacion_ANDA_INEC_REEM]]. |
| **Nota de calidad** | Dato "duro" (no auto-reportado por encuesta), pero con rezago de publicación. |

## Rol en el modelo de datos
Fuente primaria de la Tabla A `mercado_local` (grano cantón × CIIU × año). Ver [[Esquema_conceptual]].

## Ver también
- [[SRI_Datasets_Abiertos]]
- [[Matriz_compatibilidad_fuentes]]
- [[Verificacion_ANDA_INEC_REEM]]
