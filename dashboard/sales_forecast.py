import streamlit as st
import pandas as pd
import plotly.express as px

from pathlib import Path
from src.forecast_deals import summarize_forecast
from src.gold_loader import load_gold, show_gold_status

from src.dashboard_style import (
    PRIMARY_COLOR,
    MARKET_COLORS,
    format_usd,
    format_pct,
    STAGE_LABELS,
    DEAL_TYPE_LABELS,
    format_money_chart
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
    default=deal_types,
    format_func=lambda value: DEAL_TYPE_LABELS.get(
        value, value
    )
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
    format_usd(forecast_eligible)
)

col2.metric(
    "Pipeline elegível",
    format_usd(pipeline_eligible)
)

col3.metric(
    "Negócios elegíveis",
    len(df_eligible)
)

col4.metric(
    "Elegibilidade",
    format_pct(eligible_pct)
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

    fig_stage.update_xaxes(
        tickmode="array",
        tickvals=stage_order,
        ticktext=[
            STAGE_LABELS[stage]
            for stage in stage_order
        ]
    )

    st.plotly_chart(format_money_chart(fig_stage))

    top_stage = df_by_stage.loc[
        df_by_stage["forecast_eligible_usd"].idxmax()
    ]

    top_team = df_by_team.loc[
        df_by_team["forecast_eligible_usd"].idxmax()
    ]

    stage_share = (
        top_stage["forecast_eligible_usd"]
        / forecast_eligible * 100
    )

    if forecast_eligible > 0:

        st.info(
            f"**Concentração do forecast:** "
            f"a etapa de "
            f"{STAGE_LABELS.get(top_stage['stage_group'], top_stage['stage_group'])} "
            f"representa {format_pct(stage_share)} "
            f"do forecast elegível. "
            f"O mercado com maior previsão é "
            f"{top_team['team']}, com "
            f"{format_usd(top_team['forecast_eligible_usd'])}."
        )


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

        st.plotly_chart(format_money_chart(fig_team))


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

        st.plotly_chart(format_money_chart(fig_month))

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
    format_usd(pipeline_original)
)

col2.metric(
    "Forecast original",
    format_usd(forecast_original)
)

col3.metric(
    "Impacto no forecast",
    format_usd(forecast_impact)
)

if pd.notna(forecast_original) and forecast_original > 0:

    impact_pct = (
        forecast_impact / forecast_original * 100
    )

    if forecast_impact > 0:

        st.warning(
            f"**Qualidade do pipeline:** "
            f"as regras de elegibilidade reduziram "
            f"o forecast original em "
            f"{format_usd(forecast_impact)} "
            f"({format_pct(impact_pct)}). "
            f"Recomenda-se revisar as oportunidades "
            f"não elegíveis antes de utilizá-las "
            f"no planejamento comercial."
        )

    elif forecast_impact < 0:

        st.info(
            "A aplicação das regras aumentou o forecast "
            "neste recorte. A exclusão de valores negativos "
            "pode produzir esse efeito."
        )

    else:

        st.info(
            "Não houve impacto financeiro líquido "
            "das regras de elegibilidade neste recorte."
        )


st.caption(
    "Valores originais considerados após a deduplicação, "
    "antes da aplicação das regras de elegibilidade."
)


# Detalhamento
with st.expander("Detalhamento dos negócios elegíveis"):

    df_details = df_eligible[[
        "deal_id",
        "owner",
        "team",
        "deal_type",
        "stage",
        "close_date",
        "value",
        "probability",
        "forecast_eligible_usd"
    ]].copy()

    df_details["stage"] = (
        df_details["stage"].replace(STAGE_LABELS)
    )

    df_details["deal_type"] = (
        df_details["deal_type"].replace(DEAL_TYPE_LABELS)
    )

    df_details["close_date"] = pd.to_datetime(
        df_details["close_date"],
        errors="coerce"
    )

    df_details = df_details.rename(columns={
        "deal_id": "ID",
        "owner": "Responsável",
        "team": "Mercado",
        "deal_type": "Tipo de negócio",
        "stage": "Etapa",
        "close_date": "Fechamento previsto",
        "value": "Valor do negócio",
        "probability": "Probabilidade",
        "forecast_eligible_usd": "Forecast ponderado"
    })

    st.dataframe(
        df_details.style.format({
            "Valor do negócio": format_usd,
            "Forecast ponderado": format_usd,
            "Probabilidade": "{:.0%}",
            "Fechamento previsto": "{:%d/%m/%Y}"
        }, na_rep="N/D"),
        hide_index=True
    )