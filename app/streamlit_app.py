"""Dashboard exploratorio: matriz de cuadrantes, ranking de oportunidades y mapa cantonal."""
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from pipeline.common.config import PROJECT_ROOT, postgres_dsn
from pipeline.common.db import get_connection

NOMBRE_GEOJSON = "cantones_ecuador_2024_simplificado.geojson"


def buscar_geojson() -> Path | None:
    raiz = PROJECT_ROOT / "data" / "external" / "cartografia_cantonal"
    candidatos = sorted(raiz.glob(f"*/{NOMBRE_GEOJSON}"), reverse=True)
    return candidatos[0] if candidatos else None

st.set_page_config(page_title="INEC-SRI-BI — Exploración", layout="wide")


@st.cache_data(ttl=600)
def cargar_df(consulta: str, params: tuple = ()) -> pd.DataFrame:
    return pd.read_sql(consulta, postgres_dsn(), params=params)


@st.cache_data(ttl=3600)
def cargar_geojson() -> dict:
    ruta = buscar_geojson()
    if ruta is None:
        st.error(
            "Falta la cartografía cantonal. Ejecute "
            "`python pipeline/00_preparar_cartografia.py` para prepararla."
        )
        return {"type": "FeatureCollection", "features": []}
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


@st.cache_data(ttl=3600)
def anios_disponibles() -> list[int]:
    df = cargar_df("SELECT DISTINCT anio FROM inec_sri_bi.metricas_mercado_local ORDER BY anio")
    return df["anio"].tolist()


@st.cache_data(ttl=3600)
def secciones_disponibles() -> pd.DataFrame:
    return cargar_df(
        "SELECT codigo_seccion, descripcion FROM inec_sri_bi.catalogo_ciiu_seccion ORDER BY codigo_seccion"
    )


@st.cache_data(ttl=3600)
def provincias_disponibles() -> list[str]:
    df = cargar_df("SELECT DISTINCT provincia FROM inec_sri_bi.catalogo_geografia ORDER BY provincia")
    return df["provincia"].tolist()


@st.cache_data(ttl=3600)
def cantones_disponibles() -> pd.DataFrame:
    return cargar_df(
        """SELECT codigo_provincia, codigo_canton, canton, provincia
           FROM inec_sri_bi.catalogo_geografia
           ORDER BY provincia, canton"""
    )


st.title("INEC + SRI — Exploración de mercado (Nivel 1)")

anios = anios_disponibles()
anio_default = 2024 if 2024 in anios else anios[-1]

with st.sidebar:
    st.header("Filtros")
    anio = st.selectbox("Año", anios, index=anios.index(anio_default))
    excluir_regulados = st.checkbox("Excluir sectores regulados", value=True)

(
    tab_guia,
    tab_cuadrantes,
    tab_ranking,
    tab_detalle,
    tab_comparar,
    tab_mapa,
    tab_evolucion,
    tab_actividad,
    tab_actualizacion,
) = st.tabs(
    [
        "Guía rápida",
        "Matriz de cuadrantes",
        "Ranking de oportunidades",
        "Cantón en detalle",
        "Comparar cantones",
        "Mapa cantonal",
        "Evolución mensual (SRI)",
        "Actividad en detalle",
        "Actualización de datos",
    ]
)

COLOR_CUADRANTE = {"desatendido": "#2ca02c", "saturado": "#d62728", "otro": "#7f7f7f"}
EJES_RADAR = [
    "Tamaño de mercado (log)",
    "Baja competencia",
    "Crecimiento (CAGR ajustado)",
    "Crecimiento poblacional",
]
COLUMNAS_RADAR = [
    "z_log_ventas",
    "z_densidad_inversa",
    "z_cagr_empresas_ajustado",
    "z_crecimiento_poblacional",
]

MENSAJE_SCORE_NO_DISPONIBLE = (
    "No hay datos de score disponibles para esta selección — 2025 es provisional y REEM "
    "todavía no publica cifras de ventas, por lo que el score no se puede calcular para ese año."
)


with tab_guia:
    st.header("Guía rápida")
    st.subheader("Qué es cada cosa")
    st.markdown(
        """
        - **Sección CIIU:** categoría económica gruesa identificada por una letra de A a U.
        - **Cuadrante:** compara cada cantón × actividad con la mediana del mismo año. Es
          **desatendido** cuando tiene ventas sobre la mediana, densidad bajo la mediana y crece;
          **saturado** cuando ventas y densidad superan la mediana y la actividad está plana o
          decrece; las demás combinaciones son **otro**.
        - **Score v1 y v2:** v1 es el indicador histórico; v2 mejora la comparabilidad usando
          ventas logarítmicas, tendencia multianual ajustada y crecimiento poblacional. La pestaña
          **Ranking de oportunidades** documenta sus componentes completos.
        - **Densidad de negocios:** empresas activas por cada 1.000 habitantes.
        """
    )

    composicion_nacional_2024 = cargar_df(
        """SELECT tipo_contribuyente,
                  100.0 * SUM(numero_empresas_activas)
                    / NULLIF(SUM(SUM(numero_empresas_activas)) OVER (), 0) AS porcentaje
           FROM inec_sri_bi.mercado_local_tipo_contribuyente
           WHERE anio = 2024
           GROUP BY tipo_contribuyente"""
    )
    porcentajes_tipo = dict(
        zip(
            composicion_nacional_2024["tipo_contribuyente"],
            composicion_nacional_2024["porcentaje"],
        )
    )
    porcentaje_pn = float(porcentajes_tipo.get("PERSONAS NATURALES", 0))
    porcentaje_sociedades = float(porcentajes_tipo.get("SOCIEDADES", 0))
    st.subheader("Qué significa empresa activa")
    st.markdown(
        f"""Cuando esta app dice **empresa activa** se refiere al universo REEM del INEC, que
        incluye tanto personas naturales (trabajadores independientes, emprendimientos bajo
        RISE/RIMPE) como sociedades (compañías registradas formalmente). A nivel nacional,
        aproximadamente **{porcentaje_pn:.1f}%** son personas naturales y
        **{porcentaje_sociedades:.1f}%** son sociedades (dato REEM 2024)."""
    )

    st.subheader("Ejemplo real, paso a paso")
    ejemplo = cargar_df(
        """
        SELECT r.anio, g.canton, g.provincia, ct.descripcion AS actividad,
               ROUND(r.score_v2, 2) AS score_v2, ROUND(r.z_log_ventas, 2) AS z_log_ventas,
               ROUND(r.z_densidad_inversa, 2) AS z_densidad_inversa,
               ROUND(r.z_cagr_empresas_ajustado, 2) AS z_cagr_empresas_ajustado,
               ROUND(r.z_crecimiento_poblacional, 2) AS z_crecimiento_poblacional,
               r.cuadrante
        FROM inec_sri_bi.ranking_oportunidades r
        JOIN inec_sri_bi.catalogo_geografia g USING (codigo_provincia, codigo_canton)
        JOIN inec_sri_bi.catalogo_ciiu ct USING (codigo_ciiu)
        WHERE r.score_v2 IS NOT NULL
          AND r.anio = (SELECT MAX(anio) FROM inec_sri_bi.ranking_oportunidades WHERE score_v2 IS NOT NULL)
        ORDER BY r.score_v2 DESC LIMIT 1
        """
    )
    if ejemplo.empty:
        st.info("No hay filas con score v2 para construir el ejemplo.")
    else:
        e = ejemplo.iloc[0]
        st.markdown(
            f"""La primera oportunidad de **{int(e['anio'])}** es **{e['actividad']}** en
            **{e['canton']} ({e['provincia']})**, con score v2 **{e['score_v2']}** y cuadrante
            **{e['cuadrante']}**. Su tamaño de mercado logarítmico estandarizado es
            **{e['z_log_ventas']}**; **{e['z_densidad_inversa']}** mide la baja competencia;
            **{e['z_cagr_empresas_ajustado']}** resume el crecimiento empresarial ajustado por
            muestra; y **{e['z_crecimiento_poblacional']}** compara el crecimiento de población.
            Los valores z positivos están sobre el promedio nacional del año y los negativos,
            por debajo."""
        )

    st.subheader("Qué pestaña usar")
    st.table(
        pd.DataFrame(
            [
                ("¿Qué sectores están desatendidos en todo el país?", "Matriz de cuadrantes"),
                ("¿Cuáles son las mejores oportunidades ordenadas por score?", "Ranking de oportunidades"),
                ("¿Qué le conviene a MI cantón específico?", "Cantón en detalle"),
                ("¿Cómo se compara mi cantón con otro?", "Comparar cantones"),
                ("¿Dónde geográficamente hay más actividad de tal sector?", "Mapa cantonal"),
                ("¿Este crecimiento es estacional o sostenido mes a mes?", "Evolución mensual"),
            ],
            columns=["Pregunta", "Pestaña"],
        )
    )

with tab_cuadrantes:
    with st.expander("¿Cómo se define cada cuadrante?", expanded=False):
        st.markdown(
            """
            Cada combinación **cantón × actividad × año** se compara contra la **mediana de ese
            mismo año** (no un umbral fijo, para no mezclar escalas de años distintos):
            - 🟢 **Desatendido** = ventas por encima de la mediana (mercado grande) **+** densidad
              de negocios por debajo de la mediana (poca competencia relativa) **+** creciendo
              (empresas activas subiendo vs. el año anterior).
            - 🔴 **Saturado** = ventas altas **+** densidad alta **+** plano o en declive.
            - ⚪ **Otro** = cualquier otra combinación. Sin clasificar si falta el dato de densidad
              (sin población) o de tendencia (primer año de la serie).
            """
        )

    secciones_df = secciones_disponibles()
    nombres_seccion = dict(zip(secciones_df["codigo_seccion"], secciones_df["descripcion"]))
    secciones_elegidas = st.multiselect(
        "Secciones CIIU (categoría económica gruesa: A, B, C... 20 en total)",
        options=secciones_df["codigo_seccion"],
        default=list(secciones_df["codigo_seccion"]),
        format_func=lambda c: f"{c} — {nombres_seccion[c]}",
    )

    filtro_secciones = tuple(secciones_elegidas) or tuple(secciones_df["codigo_seccion"])
    df_cuad = cargar_df(
        """
        SELECT g.canton, mc.ventas_totales, mc.densidad_negocios, mc.cuadrante,
               ml.numero_empresas_activas, ct.descripcion AS actividad
        FROM inec_sri_bi.matriz_cuadrantes mc
        JOIN inec_sri_bi.catalogo_ciiu ct ON ct.codigo_ciiu = mc.codigo_ciiu
        JOIN inec_sri_bi.catalogo_geografia g
          ON g.codigo_provincia = mc.codigo_provincia AND g.codigo_canton = mc.codigo_canton
        JOIN inec_sri_bi.mercado_local ml
          ON ml.codigo_provincia = mc.codigo_provincia AND ml.codigo_canton = mc.codigo_canton
         AND ml.codigo_ciiu = mc.codigo_ciiu AND ml.anio = mc.anio
        WHERE mc.anio = %s AND ct.codigo_seccion = ANY(%s)
        """,
        params=(anio, list(filtro_secciones)),
    )
    df_cuad = df_cuad.rename(columns={"canton": "cantón"})
    df_cuad["ventas_totales_log"] = df_cuad["ventas_totales"].fillna(0) + 1

    fig = px.scatter(
        df_cuad.dropna(subset=["densidad_negocios"]),
        x="ventas_totales_log",
        y="densidad_negocios",
        color="cuadrante",
        color_discrete_map=COLOR_CUADRANTE,
        size="numero_empresas_activas",
        hover_data=["cantón", "actividad"],
        log_x=True,
        labels={"ventas_totales_log": "Ventas totales (log)", "densidad_negocios": "Negocios por 1000 hab."},
        height=600,
    )
    st.plotly_chart(fig, use_container_width=True)

    st.dataframe(
        df_cuad["cuadrante"].value_counts(dropna=False).rename_axis("cuadrante").reset_index(name="combinaciones"),
        use_container_width=True,
    )

with tab_ranking:
    with st.expander("¿Cómo se calcula el score y qué grano tiene esta tabla?", expanded=False):
        st.markdown(
            """
            **Cada fila es una combinación específica de cantón × actividad económica** — el
            filtro de "Provincia" de abajo solo acota la vista, el dato completo sigue siendo a
            nivel de cantón, no un promedio provincial.

            **Score v2 (recomendado)** combina ventas en escala logarítmica, CAGR de empresas de
            tres años ajustado por el tamaño de la muestra, baja densidad de competencia y
            crecimiento poblacional. **Score v1 (histórico)** suma `z_ventas`,
            `z_densidad_inversa` y `z_crecimiento`; se conserva para referencia y comparación.
            Los componentes permanecen visibles para que el resultado sea auditable.
            """
        )

    version_score = st.radio(
        "Versión del score",
        ["Score v2 (recomendado)", "Score v1 (original, referencia histórica)"],
        horizontal=True,
    )
    usar_score_v2 = version_score.startswith("Score v2")
    if usar_score_v2:
        st.caption(
            "Score v2 usa ventas en escala logarítmica (reduce el efecto de Guayaquil/Quito "
            "dominando por tamaño), CAGR de 3 años en vez de un solo año (más robusto a saltos "
            "aislados), amortiguado si el universo nacional de esa actividad es chico, y suma el "
            "crecimiento poblacional del cantón. Solo disponible 2021-2024 (2025 es provisional, "
            "sin tendencia multianual calculable)."
        )

    provincias = ["Todas"] + provincias_disponibles()
    provincia_elegida = st.selectbox("Filtrar por provincia (no cambia el grano del dato, solo acota la vista)", provincias)
    n_filas = st.slider("Filas a mostrar", min_value=20, max_value=200, value=50, step=10)

    campo_score = "r.score_v2" if usar_score_v2 else "r.score_compuesto"
    condiciones = ["r.anio = %s", f"{campo_score} IS NOT NULL"]
    params: list = [anio]
    if excluir_regulados:
        condiciones.append("NOT r.es_sector_regulado")
    if provincia_elegida != "Todas":
        condiciones.append("g.provincia = %s")
        params.append(provincia_elegida)

    columnas_score = (
        "ROUND(r.z_log_ventas, 2) AS z_log_ventas, "
        "ROUND(r.z_densidad_inversa, 2) AS z_densidad_inversa, "
        "ROUND(r.z_cagr_empresas_ajustado, 2) AS z_cagr_empresas_ajustado, "
        "ROUND(r.z_crecimiento_poblacional, 2) AS z_crecimiento_poblacional, "
        "ROUND(r.peso_muestra, 2) AS peso_muestra, r.clasificacion_tendencia, "
        "ROUND(r.score_v2, 2) AS score"
        if usar_score_v2
        else
        "ROUND(r.z_ventas, 2) AS z_ventas, ROUND(r.z_densidad_inversa, 2) AS z_densidad_inversa, "
        "ROUND(r.z_crecimiento, 2) AS z_crecimiento, ROUND(r.score_compuesto, 2) AS score"
    )
    consulta_ranking = f"""
        SELECT g.provincia, g.canton AS cantón, ct.descripcion AS actividad,
               {columnas_score}, r.cuadrante,
               r.empresas_nacional_clase_anio AS empresas_nacional
        FROM inec_sri_bi.ranking_oportunidades r
        JOIN inec_sri_bi.catalogo_geografia g
          ON g.codigo_provincia = r.codigo_provincia AND g.codigo_canton = r.codigo_canton
        JOIN inec_sri_bi.catalogo_ciiu ct ON ct.codigo_ciiu = r.codigo_ciiu
        WHERE {' AND '.join(condiciones)}
        ORDER BY {campo_score} DESC
        LIMIT {int(n_filas)}
    """
    df_ranking = cargar_df(consulta_ranking, params=tuple(params))
    if df_ranking.empty:
        st.info(MENSAJE_SCORE_NO_DISPONIBLE)
    else:
        st.dataframe(df_ranking, use_container_width=True, hide_index=True)

with tab_detalle:
    cantones_detalle = cantones_disponibles()
    indices_detalle = list(cantones_detalle.index)
    idx_detalle = st.selectbox(
        "Cantón a analizar", indices_detalle,
        format_func=lambda i: f"{cantones_detalle.loc[i, 'canton']} ({cantones_detalle.loc[i, 'provincia']})",
        key="canton_detalle",
    )
    canton_detalle = cantones_detalle.loc[idx_detalle]
    codigos_detalle = (canton_detalle["codigo_provincia"], canton_detalle["codigo_canton"])
    kpis = cargar_df(
        """
        SELECT p.poblacion, d.cagr_poblacion, COALESCE(m.empresas, 0) AS empresas,
               COALESCE(m.ventas, 0) AS ventas
        FROM (SELECT %s::varchar codigo_provincia, %s::varchar codigo_canton) x
        LEFT JOIN inec_sri_bi.poblacion_cantonal p
          ON p.codigo_provincia=x.codigo_provincia AND p.codigo_canton=x.codigo_canton AND p.anio=%s
        LEFT JOIN inec_sri_bi.metricas_demograficas_cantonal d
          ON d.codigo_provincia=x.codigo_provincia AND d.codigo_canton=x.codigo_canton
        LEFT JOIN (SELECT codigo_provincia, codigo_canton,
                   SUM(numero_empresas_activas) empresas, SUM(ventas_totales) ventas
                   FROM inec_sri_bi.mercado_local WHERE anio=%s
                   GROUP BY codigo_provincia, codigo_canton) m
          ON m.codigo_provincia=x.codigo_provincia AND m.codigo_canton=x.codigo_canton
        """, params=(*codigos_detalle, anio, anio),
    ).iloc[0]
    cols_kpi = st.columns(4)
    cols_kpi[0].metric("Población", "Sin dato" if pd.isna(kpis["poblacion"]) else f"{int(kpis['poblacion']):,}")
    cols_kpi[1].metric("CAGR poblacional 2021–2024", "Sin dato" if pd.isna(kpis["cagr_poblacion"]) else f"{float(kpis['cagr_poblacion']):.2%}")
    cols_kpi[2].metric("Empresas activas", f"{int(kpis['empresas']):,}")
    cols_kpi[3].metric("Ventas totales", f"${float(kpis['ventas']) / 1_000_000:.1f}M")

    desglose_tipo = cargar_df(
        """SELECT tipo_contribuyente,
                  SUM(numero_empresas_activas) AS empresas,
                  SUM(ventas_totales) AS ventas
           FROM inec_sri_bi.mercado_local_tipo_contribuyente
           WHERE codigo_provincia=%s AND codigo_canton=%s AND anio=%s
           GROUP BY tipo_contribuyente
           ORDER BY tipo_contribuyente""",
        params=(*codigos_detalle, anio),
    )
    if desglose_tipo.empty:
        st.info("No hay desglose por tipo de contribuyente para este cantón y año.")
    else:
        col_tipo_empresas, col_tipo_ventas = st.columns(2)
        col_tipo_empresas.plotly_chart(
            px.bar(
                desglose_tipo,
                x="tipo_contribuyente",
                y="empresas",
                color="tipo_contribuyente",
                title="Empresas activas por tipo de contribuyente",
                labels={"tipo_contribuyente": "Tipo de contribuyente", "empresas": "Empresas"},
            ),
            use_container_width=True,
        )
        col_tipo_ventas.plotly_chart(
            px.bar(
                desglose_tipo,
                x="tipo_contribuyente",
                y="ventas",
                color="tipo_contribuyente",
                title="Ventas totales por tipo de contribuyente",
                labels={"tipo_contribuyente": "Tipo de contribuyente", "ventas": "Ventas (USD)"},
            ),
            use_container_width=True,
        )

    detalle_ranking = cargar_df(
        """SELECT ct.descripcion actividad, r.cuadrante, r.score_v2, r.score_compuesto,
                  r.z_log_ventas, r.z_densidad_inversa, r.z_cagr_empresas_ajustado,
                  r.z_crecimiento_poblacional
           FROM inec_sri_bi.ranking_oportunidades r
           JOIN inec_sri_bi.catalogo_ciiu ct USING (codigo_ciiu)
           WHERE r.codigo_provincia=%s AND r.codigo_canton=%s AND r.anio=%s""",
        params=(*codigos_detalle, anio),
    )
    if detalle_ranking.empty:
        st.info("No hay actividades de ranking para este cantón y año.")
    else:
        columnas_numericas_detalle = ["score_v2", "score_compuesto", *COLUMNAS_RADAR]
        detalle_ranking[columnas_numericas_detalle] = detalle_ranking[
            columnas_numericas_detalle
        ].apply(pd.to_numeric, errors="coerce")
        usar_v2_detalle = detalle_ranking["score_v2"].notna().any()
        campo_detalle = "score_v2" if usar_v2_detalle else "score_compuesto"
        if not usar_v2_detalle:
            if detalle_ranking["score_compuesto"].notna().any():
                st.caption("Score v2 no está disponible para este año; se muestra score v1 (score compuesto).")
            else:
                st.caption(
                    "Ni el score v1 ni v2 están disponibles para 2025: todavía no hay datos "
                    "de ventas. Consulta la pestaña 'Actualización de datos' para ver el estado de la fuente."
                )
        top15 = detalle_ranking.dropna(subset=[campo_detalle]).nlargest(15, campo_detalle).copy()
        if top15.empty:
            st.info(MENSAJE_SCORE_NO_DISPONIBLE)
        else:
            top15["actividad_corta"] = top15["actividad"].map(lambda x: x if len(x) <= 50 else x[:47] + "…")
            fig_top = px.bar(
                top15, x=campo_detalle, y="actividad_corta", color="cuadrante", orientation="h",
                color_discrete_map=COLOR_CUADRANTE,
                title=f"Top 15 actividades por {'score v2' if usar_v2_detalle else 'score v1'}",
                labels={campo_detalle: "Score", "actividad_corta": "Actividad"},
                hover_data={"actividad": True, "actividad_corta": False},
            )
            fig_top.update_yaxes(categoryorder="total ascending")
            st.plotly_chart(fig_top, use_container_width=True)
        medias = detalle_ranking[COLUMNAS_RADAR].mean()
        if medias.notna().any():
            valores = medias.fillna(0).tolist()
            fig_radar = go.Figure([
                go.Scatterpolar(r=valores + valores[:1], theta=EJES_RADAR + EJES_RADAR[:1], fill="toself", name=canton_detalle["canton"]),
                go.Scatterpolar(r=[0] * 5, theta=EJES_RADAR + EJES_RADAR[:1], mode="lines", line=dict(dash="dot", color="gray"), name="Promedio nacional"),
            ])
            fig_radar.update_layout(title="Perfil normalizado del cantón", polar=dict(radialaxis=dict(visible=True)))
            st.plotly_chart(fig_radar, use_container_width=True)
            st.caption("0 = promedio nacional para ese año.")
        else:
            st.info(MENSAJE_SCORE_NO_DISPONIBLE)

    composicion = cargar_df(
        """SELECT ct.codigo_seccion, s.descripcion, SUM(ml.ventas_totales) ventas
           FROM inec_sri_bi.mercado_local ml JOIN inec_sri_bi.catalogo_ciiu ct USING (codigo_ciiu)
           JOIN inec_sri_bi.catalogo_ciiu_seccion s USING (codigo_seccion)
           WHERE ml.codigo_provincia=%s AND ml.codigo_canton=%s AND ml.anio=%s
           GROUP BY ct.codigo_seccion, s.descripcion""", params=(*codigos_detalle, anio),
    )
    composicion = composicion[composicion["ventas"].fillna(0) > 0].copy()
    if composicion.empty:
        st.info("No hay ventas para mostrar la composición económica.")
    else:
        composicion["seccion"] = composicion["codigo_seccion"] + " — " + composicion["descripcion"].str.slice(0, 45)
        composicion.loc[composicion["ventas"] / composicion["ventas"].sum() < 0.03, "seccion"] = "Otros"
        composicion = composicion.groupby("seccion", as_index=False)["ventas"].sum()
        fig_pie = px.pie(composicion, names="seccion", values="ventas", title="Composición económica por ventas", hole=0.25)
        fig_pie.update_traces(textposition="inside", textinfo="percent+label")
        st.plotly_chart(fig_pie, use_container_width=True)


with tab_comparar:
    cantones_comparar = cantones_disponibles()
    opciones_comparar = list(cantones_comparar.index)
    seleccion_comparar = st.multiselect(
        "Cantones a comparar (2 a 4)", opciones_comparar, default=opciones_comparar[:2],
        format_func=lambda i: f"{cantones_comparar.loc[i, 'canton']} ({cantones_comparar.loc[i, 'provincia']})",
        key="cantones_comparar",
    )
    if not 2 <= len(seleccion_comparar) <= 4:
        st.warning("Selecciona entre 2 y 4 cantones para generar la comparación.")
    else:
        elegidos = cantones_comparar.loc[seleccion_comparar]
        pares = tuple((r.codigo_provincia, r.codigo_canton) for r in elegidos.itertuples())
        comparacion = cargar_df(
            """SELECT ml.codigo_provincia, ml.codigo_canton, g.canton, g.provincia,
                      SUM(ml.numero_empresas_activas) empresas, SUM(ml.ventas_totales) ventas
               FROM inec_sri_bi.mercado_local ml JOIN inec_sri_bi.catalogo_geografia g USING (codigo_provincia, codigo_canton)
               WHERE ml.anio=%s AND (ml.codigo_provincia, ml.codigo_canton) IN %s
               GROUP BY ml.codigo_provincia, ml.codigo_canton, g.canton, g.provincia""",
            params=(anio, pares),
        )
        if comparacion.empty:
            st.info("No hay actividad para los cantones seleccionados en este año.")
        else:
            comparacion["etiqueta"] = comparacion["canton"] + " (" + comparacion["provincia"] + ")"
            col_emp, col_ventas = st.columns(2)
            col_emp.plotly_chart(px.bar(comparacion, x="etiqueta", y="empresas", color="etiqueta", barmode="group", title="Empresas activas totales", labels={"etiqueta": "Cantón", "empresas": "Empresas"}), use_container_width=True)
            col_ventas.plotly_chart(px.bar(comparacion, x="etiqueta", y="ventas", color="etiqueta", barmode="group", title="Ventas totales", labels={"etiqueta": "Cantón", "ventas": "Ventas (USD)"}), use_container_width=True)
        ranking_comp = cargar_df(
            """SELECT g.canton, g.provincia, ct.descripcion actividad, r.cuadrante,
                      r.score_v2, r.score_compuesto, r.z_log_ventas, r.z_densidad_inversa,
                      r.z_cagr_empresas_ajustado, r.z_crecimiento_poblacional
               FROM inec_sri_bi.ranking_oportunidades r
               JOIN inec_sri_bi.catalogo_geografia g USING (codigo_provincia, codigo_canton)
               JOIN inec_sri_bi.catalogo_ciiu ct USING (codigo_ciiu)
               WHERE r.anio=%s AND (r.codigo_provincia, r.codigo_canton) IN %s""",
            params=(anio, pares),
        )
        if ranking_comp.empty:
            st.info("No hay ranking para comparar estos cantones.")
        else:
            columnas_numericas_comp = ["score_v2", "score_compuesto", *COLUMNAS_RADAR]
            ranking_comp[columnas_numericas_comp] = ranking_comp[columnas_numericas_comp].apply(
                pd.to_numeric, errors="coerce"
            )
            ranking_comp["Cantón"] = ranking_comp["canton"] + " (" + ranking_comp["provincia"] + ")"
            fig_comp_radar = go.Figure()
            medias_comp = ranking_comp.groupby("Cantón")[COLUMNAS_RADAR].mean()
            if medias_comp.notna().to_numpy().any():
                for nombre, fila in medias_comp.iterrows():
                    valores = fila.fillna(0).tolist()
                    fig_comp_radar.add_trace(go.Scatterpolar(r=valores + valores[:1], theta=EJES_RADAR + EJES_RADAR[:1], fill="toself", opacity=0.55, name=nombre))
                fig_comp_radar.update_layout(title="Perfiles normalizados comparados", polar=dict(radialaxis=dict(visible=True)))
                st.plotly_chart(fig_comp_radar, use_container_width=True)
                st.caption("0 = promedio nacional para ese año.")
            else:
                st.info(MENSAJE_SCORE_NO_DISPONIBLE)
            usar_v2_comp = ranking_comp["score_v2"].notna().any()
            campo_comp = "score_v2" if usar_v2_comp else "score_compuesto"
            if not usar_v2_comp:
                if ranking_comp["score_compuesto"].notna().any():
                    st.caption("Score v2 no está disponible para este año; la tabla usa score v1.")
                else:
                    st.caption(
                        "Ni el score v1 ni v2 están disponibles para 2025: todavía no hay "
                        "datos de ventas; consulta 'Actualización de datos'."
                    )
            top5 = (ranking_comp.dropna(subset=[campo_comp]).sort_values(["Cantón", campo_comp], ascending=[True, False])
                    .groupby("Cantón", group_keys=False).head(5)
                    [["Cantón", "actividad", "cuadrante", campo_comp]]
                    .rename(columns={"actividad": "Actividad", "cuadrante": "Cuadrante", campo_comp: "Score"}))
            if top5.empty:
                st.info(MENSAJE_SCORE_NO_DISPONIBLE)
            else:
                st.subheader("Top 5 actividades por cantón")
                st.dataframe(top5, use_container_width=True, hide_index=True)


with tab_mapa:
    metrica = st.selectbox(
        "Métrica a mapear",
        ["Número de empresas activas", "Score promedio de oportunidad", "Combinaciones 'desatendido'"],
    )
    secciones_df_mapa = secciones_disponibles()
    nombres_seccion_mapa = dict(zip(secciones_df_mapa["codigo_seccion"], secciones_df_mapa["descripcion"]))
    seccion_mapa = st.selectbox(
        "Sección CIIU (opcional — categoría económica gruesa)",
        ["Todas"] + list(secciones_df_mapa["codigo_seccion"]),
        format_func=lambda c: "Todas las secciones" if c == "Todas" else f"{c} — {nombres_seccion_mapa[c]}",
    )

    if metrica == "Número de empresas activas":
        condiciones_m = ["ml.anio = %s"]
        params_m: list = [anio]
        join_ciiu = "JOIN inec_sri_bi.catalogo_ciiu ct ON ct.codigo_ciiu = ml.codigo_ciiu"
        if seccion_mapa != "Todas":
            condiciones_m.append("ct.codigo_seccion = %s")
            params_m.append(seccion_mapa)
        df_mapa = cargar_df(
            f"""
            SELECT ml.codigo_provincia, ml.codigo_canton, SUM(ml.numero_empresas_activas) AS valor
            FROM inec_sri_bi.mercado_local ml
            {join_ciiu}
            WHERE {' AND '.join(condiciones_m)}
            GROUP BY ml.codigo_provincia, ml.codigo_canton
            """,
            params=tuple(params_m),
        )
    elif metrica == "Score promedio de oportunidad":
        condiciones_m = ["r.anio = %s", "r.score_compuesto IS NOT NULL"]
        params_m = [anio]
        join_ciiu = "JOIN inec_sri_bi.catalogo_ciiu ct ON ct.codigo_ciiu = r.codigo_ciiu"
        if seccion_mapa != "Todas":
            condiciones_m.append("ct.codigo_seccion = %s")
            params_m.append(seccion_mapa)
        df_mapa = cargar_df(
            f"""
            SELECT r.codigo_provincia, r.codigo_canton, AVG(r.score_compuesto) AS valor
            FROM inec_sri_bi.ranking_oportunidades r
            {join_ciiu}
            WHERE {' AND '.join(condiciones_m)}
            GROUP BY r.codigo_provincia, r.codigo_canton
            """,
            params=tuple(params_m),
        )
    else:
        condiciones_m = ["mc.anio = %s", "mc.cuadrante = 'desatendido'"]
        params_m = [anio]
        join_ciiu = "JOIN inec_sri_bi.catalogo_ciiu ct ON ct.codigo_ciiu = mc.codigo_ciiu"
        if seccion_mapa != "Todas":
            condiciones_m.append("ct.codigo_seccion = %s")
            params_m.append(seccion_mapa)
        df_mapa = cargar_df(
            f"""
            SELECT mc.codigo_provincia, mc.codigo_canton, COUNT(*) AS valor
            FROM inec_sri_bi.matriz_cuadrantes mc
            {join_ciiu}
            WHERE {' AND '.join(condiciones_m)}
            GROUP BY mc.codigo_provincia, mc.codigo_canton
            """,
            params=tuple(params_m),
        )

    nombres_geo = cargar_df("SELECT codigo_provincia, codigo_canton, canton, provincia FROM inec_sri_bi.catalogo_geografia")
    df_mapa = df_mapa.merge(nombres_geo, on=["codigo_provincia", "codigo_canton"], how="left")
    df_mapa["valor_log"] = np.log1p(df_mapa["valor"].clip(lower=0))
    df_mapa["codigo_canton_ec"] = "EC" + df_mapa["codigo_canton"]
    geojson = cargar_geojson()

    fig_mapa = px.choropleth_mapbox(
        df_mapa,
        geojson=geojson,
        locations="codigo_canton_ec",
        featureidkey="properties.ADM2_PCODE",
        color="valor_log",
        color_continuous_scale="Viridis",
        mapbox_style="carto-positron",
        center={"lat": -1.5, "lon": -78.5},
        zoom=5.5,
        opacity=0.8,
        height=650,
        hover_name="canton",
        hover_data={"provincia": True, "valor": ":.2f", "valor_log": False, "codigo_canton_ec": False},
        labels={"valor": metrica, "provincia": "Provincia"},
    )
    fig_mapa.update_layout(
        margin={"r": 0, "t": 0, "l": 0, "b": 0},
        coloraxis_colorbar=dict(title="Escala log"),
    )
    st.plotly_chart(fig_mapa, use_container_width=True)
    st.caption(
        "El color usa escala logarítmica para que se distingan los cantones medianos/pequeños "
        "además de Quito y Guayaquil — el valor exacto real se ve al pasar el mouse."
    )
    st.caption(
        "Los cantones sin color no tienen actividad registrada para este filtro "
        "(no es lo mismo que error de datos)."
    )

with tab_evolucion:
    cantones_df = cantones_disponibles()
    opciones_canton = list(cantones_df.index)
    canton_idx = st.selectbox(
        "Cantón",
        opciones_canton,
        format_func=lambda i: f"{cantones_df.loc[i, 'canton']} ({cantones_df.loc[i, 'provincia']})",
    )
    canton_elegido = cantones_df.loc[canton_idx]

    secciones_df_evolucion = secciones_disponibles()
    nombres_seccion_evolucion = dict(
        zip(secciones_df_evolucion["codigo_seccion"], secciones_df_evolucion["descripcion"])
    )
    seccion_evolucion = st.selectbox(
        "Sección CIIU",
        list(secciones_df_evolucion["codigo_seccion"]),
        format_func=lambda c: f"{c} — {nombres_seccion_evolucion[c]}",
    )
    metrica_evolucion = st.selectbox(
        "Métrica",
        ["Recaudación tributaria", "Ventas declaradas F104", "Contribuyentes activos"],
    )

    if metrica_evolucion == "Recaudación tributaria":
        tabla_sri, columna_valor, tiene_tipo = "sri_recaudacion", "valor_recaudado", True
    elif metrica_evolucion == "Ventas declaradas F104":
        tabla_sri, columna_valor, tiene_tipo = "sri_ventas_f104", "total_ventas", False
    else:
        tabla_sri, columna_valor, tiene_tipo = "sri_catastro_activos", "total_contribuyentes", True

    tipo_evolucion = "Todos"
    if tiene_tipo:
        tipo_evolucion = st.radio(
            "Tipo de contribuyente",
            ["Todos", "Personas naturales", "Sociedades"],
            horizontal=True,
        )
    else:
        st.caption("La fuente F104 no distingue tipo de contribuyente.")

    condiciones_tipo = ""
    params_evolucion = [
        canton_elegido["canton"],
        canton_elegido["codigo_provincia"],
        seccion_evolucion,
    ]
    if tipo_evolucion != "Todos":
        condiciones_tipo = " AND tipo_contribuyente = %s"
        params_evolucion.append(tipo_evolucion.upper())

    df_evolucion = cargar_df(
        f"""
        SELECT anio, mes, SUM({columna_valor}) AS valor
        FROM inec_sri_bi.{tabla_sri}
        WHERE canton = %s AND codigo_provincia = %s AND codigo_seccion = %s
          AND anio BETWEEN 2021 AND 2024
          {condiciones_tipo}
        GROUP BY anio, mes
        ORDER BY anio, mes
        """,
        params=tuple(params_evolucion),
    )

    if df_evolucion.empty:
        st.info("No hay datos para esta combinación de cantón y sección.")
    else:
        df_evolucion["fecha"] = pd.to_datetime(
            dict(year=df_evolucion["anio"], month=df_evolucion["mes"], day=1)
        )
        fig_evolucion = px.line(
            df_evolucion,
            x="fecha",
            y="valor",
            markers=True,
            labels={"fecha": "Mes", "valor": metrica_evolucion},
        )
        for inicio_anio in pd.date_range("2022-01-01", "2024-01-01", freq="YS"):
            fig_evolucion.add_vline(x=inicio_anio, line_dash="dot", line_color="gray")
        fig_evolucion.update_layout(hovermode="x unified")
        st.plotly_chart(fig_evolucion, use_container_width=True)


with tab_actividad:
    secciones_df_actividad = secciones_disponibles()
    nombres_seccion_actividad = dict(
        zip(secciones_df_actividad["codigo_seccion"], secciones_df_actividad["descripcion"])
    )
    seccion_actividad = st.selectbox(
        "Sección CIIU",
        list(secciones_df_actividad["codigo_seccion"]),
        format_func=lambda c: f"{c} — {nombres_seccion_actividad[c]}",
        key="seccion_actividad_detalle",
    )
    clases_actividad = cargar_df(
        """SELECT codigo_ciiu, descripcion
           FROM inec_sri_bi.catalogo_ciiu
           WHERE codigo_seccion = %s
           ORDER BY codigo_ciiu""",
        params=(seccion_actividad,),
    )

    if clases_actividad.empty:
        st.info("No hay clases CIIU registradas para esta sección.")
    else:
        descripciones_actividad = dict(
            zip(clases_actividad["codigo_ciiu"], clases_actividad["descripcion"])
        )
        codigo_actividad = st.selectbox(
            "Clase CIIU",
            list(clases_actividad["codigo_ciiu"]),
            format_func=lambda c: (
                f"{c} — {descripciones_actividad[c]}"
                if len(descripciones_actividad[c]) <= 60
                else f"{c} — {descripciones_actividad[c][:57]}…"
            ),
            key="clase_actividad_detalle",
        )
        nombre_actividad = descripciones_actividad[codigo_actividad]

        kpis_actividad = cargar_df(
            """SELECT COALESCE(SUM(ml.numero_empresas_activas), 0) AS empresas,
                      COALESCE(SUM(ml.ventas_totales), 0) AS ventas,
                      COUNT(DISTINCT (ml.codigo_provincia, ml.codigo_canton)) AS cantones_directo,
                      MAX(mc.hhi_ventas) AS hhi_ventas,
                      MAX(mc.numero_cantones_activos) AS cantones_concentracion
               FROM inec_sri_bi.mercado_local ml
               LEFT JOIN inec_sri_bi.metricas_concentracion_sectorial mc
                 ON mc.codigo_ciiu = ml.codigo_ciiu AND mc.anio = ml.anio
               WHERE ml.codigo_ciiu = %s AND ml.anio = %s""",
            params=(codigo_actividad, anio),
        ).iloc[0]
        numero_cantones = (
            kpis_actividad["cantones_directo"]
            if pd.isna(kpis_actividad["cantones_concentracion"])
            else kpis_actividad["cantones_concentracion"]
        )
        cols_actividad = st.columns(4)
        cols_actividad[0].metric("Empresas activas (nacional)", f"{int(kpis_actividad['empresas']):,}")
        cols_actividad[1].metric("Ventas totales (nacional)", f"${float(kpis_actividad['ventas']) / 1_000_000:.1f}M")
        cols_actividad[2].metric(
            "HHI de ventas",
            "Sin dato" if pd.isna(kpis_actividad["hhi_ventas"]) else f"{float(kpis_actividad['hhi_ventas']):,.2f}",
        )
        cols_actividad[3].metric("Cantones con actividad", f"{int(numero_cantones):,}")

        ranking_actividad = cargar_df(
            """SELECT g.canton, g.provincia, r.cuadrante, r.score_v2, r.score_compuesto
               FROM inec_sri_bi.ranking_oportunidades r
               JOIN inec_sri_bi.catalogo_geografia g
                 ON g.codigo_provincia = r.codigo_provincia
                AND g.codigo_canton = r.codigo_canton
               WHERE r.codigo_ciiu = %s AND r.anio = %s""",
            params=(codigo_actividad, anio),
        )
        columnas_score_actividad = ["score_v2", "score_compuesto"]
        ranking_actividad[columnas_score_actividad] = ranking_actividad[
            columnas_score_actividad
        ].apply(pd.to_numeric, errors="coerce")
        usar_v2_actividad = (
            not ranking_actividad.empty and ranking_actividad["score_v2"].notna().any()
        )
        campo_score_actividad = "score_v2" if usar_v2_actividad else "score_compuesto"
        st.caption(
            "Ordenado por score v2."
            if usar_v2_actividad
            else (
                "Score v2 no está disponible para esta clase y año; se usa score v1 (score compuesto)."
                if ranking_actividad["score_compuesto"].notna().any()
                else "Ni el score v1 ni v2 están disponibles para 2025: todavía no hay datos de ventas; consulta 'Actualización de datos'."
            )
        )
        top_cantones_actividad = (
            ranking_actividad.dropna(subset=[campo_score_actividad])
            .nlargest(15, campo_score_actividad)
            .copy()
        )
        if top_cantones_actividad.empty:
            st.info(MENSAJE_SCORE_NO_DISPONIBLE)
        else:
            fig_ranking_actividad = px.bar(
                top_cantones_actividad,
                x=campo_score_actividad,
                y="canton",
                color="cuadrante",
                orientation="h",
                color_discrete_map=COLOR_CUADRANTE,
                title=f"Top 15 cantones para {codigo_actividad}",
                labels={campo_score_actividad: "Score", "canton": "Cantón"},
                hover_data={"provincia": True},
            )
            fig_ranking_actividad.update_yaxes(categoryorder="total ascending")
            st.plotly_chart(fig_ranking_actividad, use_container_width=True)

        mapa_actividad = cargar_df(
            """SELECT ml.codigo_provincia, ml.codigo_canton,
                      SUM(ml.numero_empresas_activas) AS valor
               FROM inec_sri_bi.mercado_local ml
               WHERE ml.codigo_ciiu = %s AND ml.anio = %s
               GROUP BY ml.codigo_provincia, ml.codigo_canton""",
            params=(codigo_actividad, anio),
        )
        nombres_geo_actividad = cargar_df(
            "SELECT codigo_provincia, codigo_canton, canton, provincia FROM inec_sri_bi.catalogo_geografia"
        )
        mapa_actividad = mapa_actividad.merge(
            nombres_geo_actividad, on=["codigo_provincia", "codigo_canton"], how="left"
        )
        mapa_actividad["valor_log"] = np.log1p(mapa_actividad["valor"].clip(lower=0))
        mapa_actividad["codigo_canton_ec"] = "EC" + mapa_actividad["codigo_canton"]
        fig_mapa_actividad = px.choropleth_mapbox(
            mapa_actividad,
            geojson=cargar_geojson(),
            locations="codigo_canton_ec",
            featureidkey="properties.ADM2_PCODE",
            color="valor_log",
            color_continuous_scale="Viridis",
            mapbox_style="carto-positron",
            center={"lat": -1.5, "lon": -78.5},
            zoom=5.5,
            opacity=0.8,
            height=650,
            hover_name="canton",
            hover_data={
                "provincia": True,
                "valor": ":,.0f",
                "valor_log": False,
                "codigo_canton_ec": False,
            },
            labels={"valor": "Empresas activas", "provincia": "Provincia"},
            title=f"Empresas activas por cantón — {nombre_actividad}",
        )
        fig_mapa_actividad.update_layout(
            margin={"r": 0, "t": 45, "l": 0, "b": 0},
            coloraxis_colorbar=dict(title="Escala log"),
        )
        st.plotly_chart(fig_mapa_actividad, use_container_width=True)
        st.caption(
            "El color usa escala logarítmica; el valor real de empresas activas se muestra al pasar el mouse."
        )

        tendencias_actividad = cargar_df(
            """SELECT clasificacion_tendencia, COUNT(*) AS cantones
               FROM inec_sri_bi.metricas_tendencia_cantonal
               WHERE codigo_ciiu = %s AND clasificacion_tendencia IS NOT NULL
               GROUP BY clasificacion_tendencia
               ORDER BY clasificacion_tendencia""",
            params=(codigo_actividad,),
        )
        if tendencias_actividad.empty:
            st.info("No hay datos de tendencia cantonal para esta actividad.")
        else:
            fig_tendencias_actividad = px.bar(
                tendencias_actividad,
                x="clasificacion_tendencia",
                y="cantones",
                title="Distribución de tendencia entre cantones",
                labels={"clasificacion_tendencia": "Tendencia", "cantones": "Cantones"},
            )
            st.plotly_chart(fig_tendencias_actividad, use_container_width=True)


with tab_actualizacion:
    st.header("Actualización de datos")

    def consultar_actualizacion(consulta: str) -> pd.DataFrame:
        """Consulta sin caché para reflejar procesos externos."""
        return pd.read_sql(consulta, postgres_dsn())

    def formatear_fechas(df: pd.DataFrame, columnas: list[str]) -> pd.DataFrame:
        resultado = df.copy()
        for columna in columnas:
            if columna in resultado:
                resultado[columna] = pd.to_datetime(resultado[columna]).dt.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )
        return resultado

    st.subheader("Estado de las fuentes")
    fuentes = consultar_actualizacion(
        """SELECT fuente, periodo, estado, url_origen, fecha_verificacion,
                  fecha_ultimo_cambio_estado, notas
           FROM inec_sri_bi.estado_fuentes
           ORDER BY fuente, periodo"""
    )
    badges_estado = {
        "provisional": "🟡 Provisional",
        "consolidado": "🟢 Consolidado",
        "desconocido": "⚪ Desconocido",
    }
    fuentes.insert(2, "Estado visual", fuentes["estado"].map(badges_estado).fillna(fuentes["estado"]))
    fuentes = formatear_fechas(
        fuentes, ["fecha_verificacion", "fecha_ultimo_cambio_estado"]
    )
    st.dataframe(fuentes, use_container_width=True, hide_index=True)

    st.subheader("Alertas de calidad")
    alertas = consultar_actualizacion(
        """SELECT fecha_deteccion, severidad, fuente, periodo, descripcion
           FROM inec_sri_bi.alertas_calidad
           WHERE resuelta = FALSE
           ORDER BY CASE severidad
                      WHEN 'critica' THEN 1
                      WHEN 'advertencia' THEN 2
                      ELSE 3
                    END,
                    fecha_deteccion DESC"""
    )
    if alertas.empty:
        st.success("Sin alertas de calidad pendientes.")
    else:
        badges_severidad = {
            "critica": "🔴 Crítica",
            "advertencia": "🟠 Advertencia",
            "info": "🔵 Info",
        }
        alertas.insert(
            1,
            "Severidad visual",
            alertas["severidad"].map(badges_severidad).fillna(alertas["severidad"]),
        )
        alertas = formatear_fechas(alertas, ["fecha_deteccion"])
        st.dataframe(alertas, use_container_width=True, hide_index=True)

    st.subheader("Verificar actualizaciones disponibles")
    ultima_verificacion = st.session_state.get("ultima_verificacion_fuentes")
    if ultima_verificacion:
        with st.expander("Salida completa de la verificación", expanded=True):
            st.code(ultima_verificacion["salida"])
        if ultima_verificacion["correcta"]:
            st.success("Verificación completada; las tablas muestran los datos actualizados.")
        else:
            st.error(ultima_verificacion["mensaje"])
    if st.button("Verificar actualizaciones disponibles"):
        script_verificacion = PROJECT_ROOT / "pipeline" / "13_verificar_estado_fuentes.py"
        with st.spinner("Verificando fuentes..."):
            try:
                verificacion = subprocess.run(
                    [sys.executable, str(script_verificacion)],
                    cwd=str(PROJECT_ROOT),
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                salida = verificacion.stdout
                if verificacion.stderr:
                    salida += "\n[stderr]\n" + verificacion.stderr
                st.session_state["ultima_verificacion_fuentes"] = {
                    "salida": salida or "(El script no produjo salida)",
                    "correcta": verificacion.returncode == 0,
                    "mensaje": f"La verificación terminó con código {verificacion.returncode}.",
                }
                st.cache_data.clear()
                st.rerun()
            except subprocess.TimeoutExpired as exc:
                st.session_state["ultima_verificacion_fuentes"] = {
                    "salida": exc.stdout or "(Sin salida parcial)",
                    "correcta": False,
                    "mensaje": "La verificación superó el límite de 120 segundos.",
                }
                st.rerun()

    st.subheader("Actualizar datos ahora")
    ejecucion_activa = consultar_actualizacion(
        """SELECT id, inicio
           FROM inec_sri_bi.registro_ejecucion_pipeline
           WHERE resultado = 'en_progreso' AND paso = 'main.py'
           ORDER BY inicio DESC LIMIT 1"""
    )
    carpeta_logs = PROJECT_ROOT / "data" / "processed" / "_logs"
    if not ejecucion_activa.empty:
        inicio = pd.Timestamp(ejecucion_activa.iloc[0]["inicio"])
        if inicio.tzinfo is None:
            inicio = inicio.tz_localize("UTC")
        minutos = max(0, int((pd.Timestamp.now(tz="UTC") - inicio).total_seconds() // 60))
        inicio_legible = inicio.strftime("%Y-%m-%d %H:%M:%S %Z")
        st.warning(
            f"Ya hay una actualización en curso, iniciada a las {inicio_legible} "
            f"(hace {minutos} minutos). Espera a que termine antes de lanzar otra."
        )
        st.button("🔄 Refrescar estado")
        logs = sorted(carpeta_logs.glob("actualizacion_*.log"), key=lambda ruta: ruta.stat().st_mtime)
        if logs:
            with st.expander("Ver progreso (últimas líneas del log)"):
                ultimas_lineas = logs[-1].read_text(encoding="utf-8", errors="replace").splitlines()[-50:]
                st.code("\n".join(ultimas_lineas) or "(El log aún está vacío)")
    elif st.button("Actualizar datos ahora"):
        carpeta_logs.mkdir(parents=True, exist_ok=True)
        with get_connection() as conn:
            registro_id = conn.execute(
                """INSERT INTO registro_ejecucion_pipeline (paso, resultado)
                   VALUES ('main.py', 'en_progreso') RETURNING id"""
            ).fetchone()[0]
            conn.commit()
        marca_tiempo = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        ruta_log = carpeta_logs / f"actualizacion_{marca_tiempo}.log"
        entorno = os.environ.copy()
        entorno["PIPELINE_MAIN_REGISTRO_ID"] = str(registro_id)
        with ruta_log.open("w", encoding="utf-8") as archivo_log:
            subprocess.Popen(
                [sys.executable, str(PROJECT_ROOT / "pipeline" / "main.py")],
                cwd=str(PROJECT_ROOT),
                creationflags=(
                    subprocess.CREATE_NEW_PROCESS_GROUP if sys.platform == "win32" else 0
                ),
                stdout=archivo_log,
                stderr=subprocess.STDOUT,
                env=entorno,
            )
        st.info(
            "Actualización lanzada en segundo plano. Podés seguir usando la app; volvé a "
            "esta pestaña más tarde para ver el progreso."
        )

    st.subheader("Historial de ejecuciones")
    historial = consultar_actualizacion(
        """SELECT paso, inicio, fin, resultado,
                  LEFT(COALESCE(resumen, ''), 200) AS resumen
           FROM inec_sri_bi.registro_ejecucion_pipeline
           ORDER BY inicio DESC LIMIT 20"""
    )
    historial = formatear_fechas(historial, ["inicio", "fin"])
    st.dataframe(historial, use_container_width=True, hide_index=True)
