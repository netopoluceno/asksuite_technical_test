import streamlit as st
import pandas as pd
import plotly.express as px

from pathlib import Path
from src.gold_loader import load_gold, show_gold_status

from src.integrated_forecast import (
    summarize_risk,
    summarize_integrated_forecast
)

from src.dashboard_style import (
    PRIMARY_COLOR,
    SECONDARY_COLOR
)


#ROOT_DIR = Path(__file__).resolve().parent.parent
#GOLD_DIR = ROOT_DIR / "data" / "gold"


RISK_LABELS = {
    "churned": "Cliente cancelado",
    "at_risk": "Com sinais de risco",
    "no_signal": "Sem sinais identificados",
    "unknown": "Dados insuficientes"
}

RISK_COLORS = {
    "Cliente cancelado": "#DC5252",
    "Com sinais de risco": "#DAAC45",
    "Sem sinais identificados": "#32966B",
    "Dados insuficientes": "#909090"
}


st.title("Revenue Risk")

st.caption(
    "Impacto da saúde dos clientes sobre o forecast | USD"
)


# Carregamento dos dados
#file_path = GOLD_DIR / "integrated_forecast.xlsx"

#df = pd.read_excel(
#    file_path,
#    sheet_name="integrated_forecast"
#)

#df_upsell = pd.read_excel(
#    file_path,
#    sheet_name="upsell_risk"
#)
df = load_gold(
    "integrated_forecast.xlsx",
    sheet_name="integrated_forecast"
)

df_upsell = load_gold(
    "integrated_forecast.xlsx",
    sheet_name="upsell_risk"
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


df_filtered = df.loc[
    df["team"].isin(selected_teams)
].copy()

df_upsell_filtered = df_upsell.loc[
    df_upsell["team"].isin(selected_teams)
].copy()


if df_filtered.empty:

    st.warning("Nenhum negócio para os filtros selecionados.")

    st.stop()


# Indicadores financeiros
forecast_eligible = (
    df_filtered["forecast_eligible_usd"].sum()
)

forecast_adjusted = (
    df_filtered["forecast_adjusted_usd"].sum()
)

health_impact = (
    forecast_eligible - forecast_adjusted
)

health_reduction_pct = (
    health_impact / forecast_eligible * 100
    if forecast_eligible > 0
    else None
)


# Exposição do forecast de upsell
upsell_eligible = (
    df_upsell_filtered["forecast_eligible_usd"].sum()
)

risk_mask = df_upsell_filtered["risk_status"].isin([
    "churned",
    "at_risk"
])

upsell_at_risk = (
    df_upsell_filtered.loc[
        risk_mask,
        "forecast_eligible_usd"
    ].sum()
)

risk_pct = (
    upsell_at_risk / upsell_eligible * 100
    if upsell_eligible > 0
    else None
)


col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Forecast elegível",
    f"US$ {forecast_eligible:,.2f}"
)

col2.metric(
    "Forecast ajustado",
    f"US$ {forecast_adjusted:,.2f}"
)

col3.metric(
    "Redução pela saúde",
    f"{health_reduction_pct:.2f}%"
    if health_reduction_pct is not None
    else "N/A"
)

col4.metric(
    "Upsell exposto a riscos",
    f"{risk_pct:.2f}%"
    if risk_pct is not None
    else "N/A"
)


# Forecast por mercado
st.subheader("Impacto da saúde no forecast por mercado")

df_by_team = summarize_integrated_forecast(
    df_filtered,
    ["team"]
)

fig_team = px.bar(
    df_by_team,
    x="team",
    y=[
        "eligible_forecast_usd",
        "adjusted_forecast_usd"
    ],
    barmode="group",
    text_auto=".2s",
    color_discrete_sequence=[
        PRIMARY_COLOR,
        SECONDARY_COLOR
    ],
    labels={
        "team": "Mercado",
        "value": "Forecast (USD)",
        "variable": "Cenário"
    }
)

fig_team.for_each_trace(
    lambda trace: trace.update(
        name={
            "eligible_forecast_usd": "Elegível",
            "adjusted_forecast_usd": "Ajustado"
        }.get(trace.name, trace.name)
    )
)

st.plotly_chart(fig_team)


# Exposição financeira dos upsells
st.divider()

st.subheader("Exposição do forecast de upsell")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Forecast elegível de upsell",
    f"US$ {upsell_eligible:,.2f}"
)

col2.metric(
    "Forecast exposto a riscos",
    f"US$ {upsell_at_risk:,.2f}"
)

col3.metric(
    "Forecast ajustado de upsell",
    f"US$ {df_upsell_filtered['forecast_adjusted_usd'].sum():,.2f}"
)


if not df_upsell_filtered.empty:

    df_risk = summarize_risk(
        df_upsell_filtered
    )

    df_risk["classification"] = (
        df_risk["risk_status"].map(RISK_LABELS)
    )

    if upsell_eligible > 0:

        fig_risk = px.pie(
            df_risk,
            names="classification",
            values="eligible_forecast_usd",
            color="classification",
            color_discrete_map=RISK_COLORS,
            hole=0.50,
            hover_data=["eligible_deals"]
        )

        fig_risk.update_traces(
            textinfo="percent+label"
        )

        st.plotly_chart(fig_risk)

    else:

        st.info("Não existe forecast elegível de upsell neste recorte.")

    st.dataframe(
        df_risk[[
            "classification",
            "deals",
            "eligible_deals",
            "original_forecast_usd",
            "eligible_forecast_usd",
            "eligible_forecast_share_pct"
        ]].round(2),
        hide_index=True
    )


# New Business x Upsell
st.divider()

st.subheader("Impacto por tipo de negócio")

df_by_type = summarize_integrated_forecast(
    df_filtered,
    ["deal_type"]
)

fig_type = px.bar(
    df_by_type,
    x="deal_type",
    y=[
        "eligible_forecast_usd",
        "adjusted_forecast_usd"
    ],
    barmode="group",
    text_auto=".2s",
    color_discrete_sequence=[
        PRIMARY_COLOR,
        SECONDARY_COLOR
    ],
    labels={
        "deal_type": "Tipo de negócio",
        "value": "Forecast (USD)",
        "variable": "Cenário"
    }
)

fig_type.for_each_trace(
    lambda trace: trace.update(
        name={
            "eligible_forecast_usd": "Elegível",
            "adjusted_forecast_usd": "Ajustado"
        }.get(trace.name, trace.name)
    )
)

st.plotly_chart(fig_type)


# Reconciliação financeira
with st.expander("Comparativo financeiro por mercado"):

    st.dataframe(
        df_by_team.round(2),
        hide_index=True
    )

    st.caption(
        "O forecast original é calculado após a deduplicação,"
        " antes das regras de elegibilidade."
    )


# Oportunidades prioritárias
st.divider()

st.subheader("Oportunidades de upsell para revisão")

df_priority = df_upsell_filtered.loc[
    df_upsell_filtered["is_forecast_eligible"] &
    df_upsell_filtered["risk_status"].isin([
        "churned",
        "at_risk",
        "unknown"
    ])
].copy()

df_priority = df_priority.sort_values(
    "forecast_eligible_usd",
    ascending=False
)

st.dataframe(
    df_priority[[
        "deal_id",
        "account_id",
        "team",
        "owner",
        "stage",
        "risk_status",
        "average_score",
        "num_atividades",
        "acoes_bot",
        "forecast_eligible_usd",
        "forecast_adjusted_usd",
        "health_adjustment_usd"
    ]].round(2),
    hide_index=True
)


# Metodologia
with st.expander("Premissas do forecast ajustado"):

    st.markdown("""
    O forecast ajustado representa um cenário
    conservador de planejamento.

    - Cliente cancelado: fator 0%.
    - Dados insuficientes: fator 0%.
    - Baixa utilização: fator 75%.
    - Baixa satisfação isolada: fator 90%.
    - Sem sinais de risco identificados: fator 100%.
    - New Business: fator 100%.

    Os limites de baixa satisfação e utilização são
    definidos pelo primeiro quartil da base global.

    Os fatores são premissas gerenciais, não
    probabilidades estimadas estatisticamente.

    A ausência de sinais não garante a conversão
    de uma oportunidade.
    """)