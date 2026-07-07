---
tipo: modelo_datos
estado: conceptual
---

# Modelo de datos objetivo (esquema conceptual)

Tabla maestra a nivel **(cantón, clase CIIU, año)** para REEM (Tabla A), más un conjunto de tablas
mensuales por dataset fuente de SRI (mayoría a grano cantón × sección CIIU × mes, ver más abajo —
revisado 2026-07-03 tras inspeccionar los archivos reales, ya no es una única "Tabla B provincial").

## Tabla A — `mercado_local` (grano: cantón × CIIU × año, fuente [[INEC_REEM|REEM]])
- provincia, cantón
- código_ciiu (formato real: letra+4dígitos, ej. `A0141` — ver [[Estructura_real_archivos_crudos]]), descripción_actividad
- número_empresas_activas
- ventas_totales
- personal_ocupado
- año

## Modelo SRI (revisado 2026-07-03) — una tabla por dataset fuente, no una tabla B única

Al inspeccionar los archivos reales ([[Estructura_real_archivos_crudos]]) se confirmó que: (1) SRI
solo reporta CIIU a nivel de **sección** (1 letra), nunca clase; (2) la mayoría de datasets SRI
(catastro-activos, recaudación, F104, CEL) **sí llegan a cantón**, no solo provincia — solo
catastro-inscripciones/suspensiones quedan en provincia. Forzar todo esto en una sola "Tabla B
provincial" habría sido incorrecto. Se optó por **una tabla por dataset fuente** (cada uno con sus
columnas propias), en vez de una unificación prematura — más simple de construir y de igual forma
consultable via joins por cantón/sección/período. Ver `sql/004_tablas_sri_por_dataset.sql`.

### `dinamica_provincial` (grano: provincia × sección CIIU × mes) — SOLO inscripciones y suspensiones
Los únicos datasets SRI confirmados como estrictamente provinciales.
- provincia, código_seccion, año, mes, inscripciones_nuevas, suspensiones

### `sri_catastro_activos` (grano: cantón × parroquia × sección CIIU × mes × tipo_contribuyente)
- provincia, cantón, parroquia, código_seccion, año, mes, tipo_contribuyente, total_contribuyentes

### `sri_recaudacion` (grano: cantón × sección CIIU × mes × grupo_impuesto × tipo_contribuyente)
- provincia, cantón, código_seccion, año, mes, grupo_impuesto, tipo_contribuyente, valor_recaudado

### `sri_ventas_f104` (grano: cantón × sección CIIU × mes)
- provincia, cantón, código_seccion, año, mes, ventas/compras por tarifa IVA, exportaciones, importaciones, totales

### `actividad_transaccional_cantonal` (grano: cantón × parroquia × mes × tipo_documento × tipo_contribuyente) — SOLO comprobantes CEL
**Corregido de nuevo**: el CSV real de CEL trae la actividad económica como **texto libre**
(`ACTIVIDAD_ECONOMICA_PRINCIPAL`), sin código CIIU. `codigo_seccion` queda **nullable** (se puede
poblar más adelante con un matcher de texto contra `catalogo_ciiu`, no bloqueante para Fase 2) y se
agregó `descripcion_actividad_texto` para conservar el dato tal cual viene.

## Tabla de referencia — `catalogo_ciiu`
Códigos CIIU de REEM a nivel de clase (letra+4dígitos, ej. `A0141`).

## Tabla de referencia — `catalogo_ciiu_seccion`
21 secciones CIIU (1 letra cada una) — nivel real que reportan todos los datasets SRI. El cruce
REEM×SRI solo es válido a este nivel (sección), no al nivel de clase de `catalogo_ciiu`. Ver
[[Matriz_compatibilidad_fuentes]].

**Salvedad de interpretación:** la ubicación es el domicilio fiscal del contribuyente emisor, no necesariamente el punto de venta — documentado en [[Verificacion_geografia_comprobantes_SRI]], a confirmar contra el diccionario oficial `SRI_CEL_DD.xlsx` antes de usarla para siting fino.

## Tabla de referencia — `catalogo_geografia`
Homologación de nombres de provincia/cantón contra el catálogo oficial de división político-administrativa del INEC (Fase 2 de [[Plan_ejecucion_fases]]).

## Estado
Esquema conceptual confirmado. Implementación física: PostgreSQL, DDL versionado en `sql/`. Ver [[Decisiones_arquitectura]].

## Ver también
- [[Matriz_compatibilidad_fuentes]]
- [[Metricas_derivadas]]
