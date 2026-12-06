import streamlit as st
import pandas as pd
import plotly.express as px

from pathlib import Path
from src.forecast_deals import summarize_forecast
from src.gold_loader import load_gold, show_gold_status

from src.dashboard_style import (
    PRIMARY_COLOR,
    MARKET_COLORS
)

ROOT_DIR = Path(__file__).resolve().parent.parent
GOLD_DIR = ROOT_DIR / "data" / "gold"


st.title("Sales Forecast")

st.caption(
    "Data de referência: 30/10/2026 | Valores em USD"
)


# Carregamento dos dados
#df = pd.read_excel(
#    GOLD_DIR / "deals_forecast.xlsx",
#    sheet_name="Deals"
#)
df = load_gold(
    "deals_forecast.xlsx",
    sheet_name="Deals"
)

show_gold_status()

# Filtros
st.sidebar.header("Filtros")

teams = sorted(df["team"].dropna().unique())

selected_teams = st.sidebar.multiselect(
    "Mercado",
    options=teams,
    default=teams
)

deal_types = sorted(df["deal_type"].dropna().unique())

selected_types = st.sidebar.multiselect(
    "Tipo de negócio",
    options=deal_types,
    default=deal_types
)


df_filtered = df.loc[
    df["team"].isin(selected_teams) &
    df["deal_type"].isin(selected_types)
].copy()


if df_filtered.empty:
    st.warning("Nenhum negócio para os filtros selecionados.")
    st.stop()


# Seleção dos negócios elegíveis
df_eligible = df_filtered.loc[
    df_filtered["is_forecast_eligible"]
].copy()


# Indicadores
pipeline_eligible = df_eligible["value"].sum()

forecast_eligible = (
    df_eligible["forecast_eligible_usd"].sum()
)

eligible_pct = (
    len(df_eligible) / len(df_filtered) * 100
)


col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Forecast elegível",
    f"US$ {forecast_eligible:,.2f}"
)

col2.metric(
    "Pipeline elegível",
    f"US$ {pipeline_eligible:,.2f}"
)

col3.metric(
    "Negócios elegíveis",
    len(df_eligible)
)

col4.metric(
    "Elegibilidade",
    f"{eligible_pct:.2f}%"
)


if not df_eligible.empty:

    # Agregações
    df_by_stage = summarize_forecast(
        df_eligible, ["stage_group"]
    )

    df_by_team = summarize_forecast(
        df_eligible, ["team"]
    )

    df_by_month = summarize_forecast(
        df_eligible, ["close_month"]
    )

    df_by_team_stage = summarize_forecast(
        df_eligible, ["team", "stage_group"]
    )


    stage_order = [
        "qualificacao",
        "apresentacao",
        "proposta",
        "negociacao",
        "fechamento"
    ]


    # Forecast por etapa
    st.subheader("Forecast por etapa e mercado")

    fig_stage = px.bar(
        df_by_team_stage,
        x="stage_group",
        y="forecast_eligible_usd",
        color="team",
        color_discrete_map=MARKET_COLORS,
        barmode="group",
        category_orders={
            "stage_group": stage_order
        },
        labels={
            "stage_group": "Etapa comercial",
            "forecast_eligible_usd": "Forecast (USD)",
            "team": "Mercado"
        }
    )

    st.plotly_chart(fig_stage)


    col_left, col_right = st.columns(2)


    # Forecast por mercado
    with col_left:

        st.subheader("Forecast por mercado")

        fig_team = px.bar(
            df_by_team,
            x="team",
            y="forecast_eligible_usd",
            color="team",
            color_discrete_map=MARKET_COLORS,
            text_auto=".2s",
            labels={
                "team": "Mercado",
                "forecast_eligible_usd": "Forecast (USD)"
            }
        )

        st.plotly_chart(fig_team)


    # Forecast mensal
    with col_right:

        st.subheader("Forecast por mês")

        fig_month = px.bar(
            df_by_month.sort_values("close_month"),
            x="close_month",
            y="forecast_eligible_usd",
            text_auto=".2s",
            color_discrete_sequence=[PRIMARY_COLOR],
            labels={
                "close_month": "Mês de fechamento",
                "forecast_eligible_usd": "Forecast (USD)"
            }
        )

        st.plotly_chart(fig_month)

else:

    st.warning("Não existem negócios elegíveis neste recorte.")


# Impacto da qualidade dos dados
st.divider()

st.subheader("Impacto das regras de qualidade")

pipeline_original = df_filtered["value"].sum(min_count=1)

forecast_original = (
    df_filtered["forecast_original_usd"].sum(min_count=1)
)

forecast_impact = forecast_original - forecast_eligible


col1, col2, col3 = st.columns(3)

col1.metric(
    "Pipeline bruto conhecido",
    f"US$ {pipeline_original:,.2f}"
)

col2.metric(
    "Forecast original",
    f"US$ {forecast_original:,.2f}"
)

col3.metric(
    "Impacto no forecast",
    f"US$ {forecast_impact:,.2f}"
)


st.caption(
    "Valores originais considerados após a deduplicação, "
    "antes da aplicação das regras de elegibilidade."
)


# Detalhamento
with st.expander("Detalhamento dos negócios elegíveis"):

    st.dataframe(
        df_eligible[[
            "deal_id",
            "owner",
            "team",
            "deal_type",
            "stage",
            "close_date",
            "value",
            "probability",
            "forecast_eligible_usd"
        ]],
        hide_index=True
    )