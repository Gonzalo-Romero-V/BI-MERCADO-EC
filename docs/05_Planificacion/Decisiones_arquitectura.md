---
tipo: planificacion
estado: confirmado
---

# Decisiones de arquitectura técnica

El plan original deja el diseño de implementación (lenguaje, librerías, estructura) "a criterio de la ejecución técnica". Este documento registra esas decisiones y su razonamiento. Marcadas como **confirmadas** o **propuestas pendientes de validar con el usuario**.

## Lenguaje y entorno
**Confirmado por contexto existente:** Python 3.11, entorno virtual en `venv/` (ya existía en el proyecto, vacío al iniciar).

## Motor de almacenamiento analítico
**Confirmado: PostgreSQL, vía Docker Compose.**

Evaluación pedida explícitamente por el usuario (que trabaja habitualmente con Postgres) sobre qué motor es más completo/estable/reproducible para análisis y visualización, no solo para el ETL:

| Criterio | DuckDB | PostgreSQL | SQLite |
|---|---|---|---|
| Rendimiento OLAP (agregaciones, HHI, clustering) | Excelente | Bueno con índices adecuados | Débil |
| Ecosistema de visualización/BI (Metabase, Superset, Grafana, PowerBI) | Conectores aún inmaduros | **Soporte nativo maduro en prácticamente todas las herramientas BI** | Limitado |
| Reproducibilidad del entorno | Alta (un archivo) | **Alta vía `docker-compose up` — versión fijada, esquema en migraciones versionadas en git** | Alta (un archivo) |
| Concurrencia (si `app/` crece a dashboard interno multi-consulta) | Limitada (single-writer) | **Nativa** | Muy limitada |
| Curva de aprendizaje / mantenimiento para el usuario | Nueva para el usuario | **Ya la conoce — cero fricción para debug directo con `psql`** | Conocida pero limitada |
| Volumen de datos esperado | — | Manejable de sobra: microdatos REEM de 5 años + catastros SRI están en el orden de cientos de miles a pocos millones de filas, muy por debajo del techo cómodo de Postgres | — |

**Nota de entorno:** la máquina del usuario ya tiene un Postgres nativo de Windows corriendo como servicio en el puerto 5432 por defecto. Para no interferir con él, el contenedor Docker de este proyecto mapea al **puerto 5433 del host** (`POSTGRES_PORT=5433` en `.env`), mientras el contenedor sigue escuchando internamente en 5432. No se tocó ni se detuvo el servicio nativo.

**Decisión: PostgreSQL corriendo en Docker (`docker-compose.yml` con versión de imagen fijada), esquema definido en scripts SQL de migración versionados en git.** Esto da reproducibilidad real (cualquiera reconstruye la base idéntica con un comando), aprovecha el conocimiento previo del usuario, y deja el camino abierto a conectar una herramienta de visualización (Metabase/Superset) directamente en Fase 5 sin cambiar de motor.

DuckDB queda descartado como pieza permanente del stack — no se justifica mantener dos motores. Puede reconsiderarse puntualmente solo como herramienta de conveniencia ad-hoc para explorar un CSV suelto antes de cargarlo, nunca como almacén de las tablas finales.

Los datos procesados finales (tablas A, B, C, catálogos) viven en Postgres. `data/processed/` se usa solo para artefactos intermedios de la transformación (ej. Parquet de paso entre normalización y carga) que no necesitan persistir más allá del re-run del pipeline.

## Versionado
**Confirmado por el usuario:**
- Código y documentación (`docs/`, `pipeline/`, `app/`, `sql/` de migraciones, `docker-compose.yml`) versionados con git.
- Datos crudos (`data/raw/`) versionados por **snapshot de carpeta fechada** (`data/raw/<fuente>/<AAAA-MM-DD>/`) más un manifest JSON con metadata de descarga (URL, fecha, hash) — excluidos de git por peso.
- Datos procesados intermedios (`data/processed/`) regenerables desde crudo + código — excluidos de git. Las tablas finales viven en Postgres, no en archivos sueltos.
- Credenciales de conexión a Postgres vía variables de entorno (`.env`, excluido de git; `.env.example` sí versionado).

## Librerías previstas
- `requests` — llamadas a las APIs CKAN y ANDA.
- `pandas` — transformación tabular.
- `psycopg[binary]` / `SQLAlchemy` — conexión y carga a PostgreSQL.
- `scikit-learn` — clustering (Fase 4).
- `python-dotenv` — carga de `.env` con credenciales de conexión.

## Alcance de datos — Fase 1
**Confirmado por el usuario: al menos los últimos 5 años**, no piloto de un solo período ni backfill histórico completo de entrada.
- REEM (INEC): años **2021-2025** (2025 provisional).
- SRI — catastro activos, inscripciones, suspensiones: años **2021-2025** (o el rango de 5 años más reciente disponible por dataset).
- SRI — recaudación e IVA/F104: últimos 5 años disponibles (~2021-2026 según publicación).
- SRI — comprobantes electrónicos (CEL): últimos 5 años disponibles.
- El backfill histórico más profundo (REEM hasta 2011, SRI hasta 2017) queda como extensión futura, no bloqueante para tener el entorno funcionando.

## Datasets fuera de alcance por ahora
`contribuyentes_especiales`, `catastro-empresas-fantasmas`, `sri_autorizados_oficio_fe` — detectados de forma incidental en la Fase 0, **diferidos** por decisión explícita del usuario. Quedan anotados en [[SRI_Datasets_Abiertos]] para evaluar en una fase posterior.

## Orquestación del pipeline
Confirmado por instrucción explícita del usuario: scripts numerados `0N_paso_del_pipeline.py` en `pipeline/`, con un `main.py` que ejecuta el pipeline completo en orden. Sin orquestador externo (Airflow/Prefect) — no se justifica para un pipeline de actualización periódica (anual/mensual) de un solo analista.

## Migraciones SQL
`sql/001_schema.sql` se monta como `docker-entrypoint-initdb.d` en `docker-compose.yml` — **solo se ejecuta automáticamente la primera vez que se crea el volumen de datos de Postgres** (contenedor/volumen nuevo). Cambios posteriores al esquema van en `sql/002_*.sql`, `003_*.sql`, etc., y se aplican manualmente (`psql` o script propio) contra una base ya inicializada — no hay herramienta de migraciones (Alembic/Flyway) en Nivel 1 por no estar justificada aún con un solo desarrollador.

## Rol de Codex vs Claude Code
Por instrucción del usuario: Claude Code actúa como arquitecto/ingeniero/evaluador (diseño, revisión, decisiones), Codex CLI como desarrollador para tareas mecánicas y de alto consumo de tokens (ej. escritura de parsers repetitivos, boilerplate de descarga por dataset).

## Ver también
- [[Plan_ejecucion_fases]]
- [[Esquema_conceptual]]
