# INEC + SRI — Entorno de exploración de datos de mercado (Nivel 1, Ecuador)

Base de datos analítica y app de exploración para responder, por combinación **sector económico
(CIIU) × cantón × tiempo**: cuántos negocios operan, cuánto facturan, qué tan formal/informal es el
sector, y dónde hay combinaciones de mercado grande + baja competencia + crecimiento (candidatos
"desatendidos") vs. mercado grande + alta competencia + estancado ("saturados").

Fuentes: **REEM/DIEE (INEC)** — registro administrativo de empresas 2021-2025 — y **SRI**
(catastro, recaudación, F104, comprobantes electrónicos) 2021-2026. Especificación completa del
alcance en [`context/plan_entorno_exploracion_datos_nivel1.md`](context/plan_entorno_exploracion_datos_nivel1.md).

**La base de conocimiento del proyecto (dominio, fuentes, decisiones de arquitectura, hallazgos,
limitaciones) vive en `docs/` como vault de Obsidian — empezar por
[`docs/00_Index/Index.md`](docs/00_Index/Index.md).**

## Requisitos

- Python 3.11
- Docker Desktop (Postgres + Metabase corren en contenedores)
- ~10 GB de espacio libre en disco (los datos crudos de REEM pesan ~4.5 GB, cartografía ~700 MB)

## Puesta en marcha desde cero

```bash
git clone <url-del-repo>
cd INEC_SRI_BI

python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # Linux/Mac
pip install -r requirements.txt

cp .env.example .env
# Si ya tenés un Postgres nativo en el puerto 5432, cambiá POSTGRES_PORT en .env (ej. a 5433)
# antes de levantar los contenedores, para no chocar con él.

docker compose up -d           # levanta Postgres (con el esquema de sql/ aplicado automáticamente
                                # en el primer arranque) y Metabase
```

Corré el pipeline completo (descarga + normaliza + calcula métricas, en orden):

```bash
python pipeline/main.py
```

Esto puede tardar **20-40 minutos** la primera vez (REEM son ~4.5 GB, SRI ~1.5 GB, más la
cartografía ~700 MB si no existe todavía). Cada paso es también ejecutable individualmente
(`python pipeline/0N_paso.py`) si preferís correrlos de a uno.

Levantá la app de exploración:

```bash
streamlit run app/streamlit_app.py
```

Abrí `http://localhost:8501`. La primera pestaña ("Guía rápida") explica cómo interpretar cada
vista.

### Metabase (opcional, para exploración ad-hoc con SQL/UI)

`http://localhost:3000` — primer ingreso pide crear una cuenta de administrador (elegís vos el
email/contraseña) y conectar la base de datos:

| Campo | Valor |
|---|---|
| Tipo | PostgreSQL |
| Servidor | `postgres` (nombre del servicio Docker, no `localhost`) |
| Puerto | `5432` (puerto interno del contenedor, no el de `.env`) |
| Base de datos | el valor de `POSTGRES_DB` en `.env` |
| Usuario / Contraseña | los valores de `.env` |

## Estructura del repositorio

```
context/     Documento de especificación original del proyecto (Nivel 1)
docs/        Vault de Obsidian — dominio, fuentes, decisiones, hallazgos, estado de ejecución
pipeline/    Scripts numerados 0N_paso.py + main.py que corre todo en orden
sql/         Migraciones del esquema Postgres, numeradas, aplicadas en orden por Docker
app/         App Streamlit de exploración (9 pestañas)
data/        Datos crudos y procesados (NO versionado en git, ver "Datos" abajo)
```

## Datos: por qué no están en git

`data/` está en `.gitignore` — los archivos crudos pesan varios GB y son descargables de nuevo en
cualquier momento corriendo el pipeline. Lo que persiste en git es **el código que los reproduce**,
no los archivos en sí. Cada script de ingesta guarda un `manifest.jsonl` con la URL de origen, fecha
de descarga y hash SHA-256 de cada archivo, para trazabilidad.

## Actualizar los datos más adelante

La pestaña **"Actualización de datos"** de la app tiene:
- Estado de cada fuente (🟡 provisional / 🟢 consolidado), verificado contra los portales oficiales.
- Alertas de calidad automáticas (ventas en cero, años faltantes, inconsistencias entre tablas).
- Botón para verificar si hay actualizaciones disponibles (rápido, solo consulta, no descarga).
- Botón para relanzar el pipeline completo en segundo plano.

También podés correr `python pipeline/main.py` manualmente en cualquier momento — es seguro
re-ejecutarlo, los scripts son idempotentes (usan `TRUNCATE`+recarga o `ON CONFLICT` según la
tabla).

## Limitaciones conocidas

Ver [`docs/01_Dominio/Limitaciones.md`](docs/01_Dominio/Limitaciones.md) para el detalle completo
(excluye economía informal, REEM 2025 sin cifras de ventas todavía por ser provisional, sección
CIIU "T" ausente, ~12% de recaudación SRI sin geografía resuelta, clustering de sectores sesgado
hacia agricultura — pendiente de refinar). Todas las limitaciones se descubrieron construyendo el
propio pipeline y quedaron documentadas explícitamente en vez de ocultarse.

## Rol de Codex CLI en este proyecto

La mayoría de los scripts de `pipeline/` y `app/` fueron implementados por Codex CLI (OpenAI) a
partir de especificaciones detalladas, con Claude Code como arquitecto/evaluador. El historial de
decisiones y correcciones está documentado en [`docs/06_Estado_Ejecucion/Bitacora.md`](docs/06_Estado_Ejecucion/Bitacora.md).
