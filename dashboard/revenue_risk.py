import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

from pathlib import Path
from src.gold_loader import load_gold, show_gold_status

from src.integrated_forecast import (
    summarize_risk,
    summarize_integrated_forecast
)

from src.dashboard_style import (
    PRIMARY_COLOR,
    SECONDARY_COLOR,
    format_usd,
    format_pct,
    format_number,
    format_money_chart,
    format_table,
    STAGE_LABELS,
    DEAL_TYPE_LABELS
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
    "Com sinais de risco": PRIMARY_COLOR,
    "Sem sinais identificados": SECONDARY_COLOR,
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


# Decomposição dos ajustes (apenas oportunidades elegíveis).
eligible_upsell = df_upsell_filtered.loc[
    df_upsell_filtered["is_forecast_eligible"]
].copy()

churned_mask = eligible_upsell["risk_status"].eq("churned")
churned_eligible = eligible_upsell.loc[churned_mask]
churned_forecast = churned_eligible["forecast_eligible_usd"].sum()

# Regras mutuamente exclusivas, na ordem de prioridade do pipeline.
incomplete_mask = (
    ~churned_mask & ~eligible_upsell["health_data_complete"]
)
low_usage_mask = (
    ~churned_mask & ~incomplete_mask &
    (eligible_upsell["risk_low_activities"] | eligible_upsell["risk_low_bot_actions"])
)
low_score_mask = (
    ~churned_mask & ~incomplete_mask & ~low_usage_mask &
    eligible_upsell["risk_low_score"]
)

# Indicadores gerenciais
st.subheader("Cenários de forecast")

col1, col2, col3 = st.columns(3)

col1.metric(
    "Forecast comercial",
    format_usd(forecast_eligible),
    border=True
)

col2.metric(
    "Sem upsell de cancelados",
    format_usd(forecast_eligible - churned_forecast),
    border=True
)

col3.metric(
    "Forecast conservador",
    format_usd(forecast_adjusted),
    border=True
)

col4, col5, col6 = st.columns(3)

col4.metric(
    "Impacto financeiro",
    format_usd(health_impact),
    border=True
)

col5.metric(
    "Redução do forecast",
    format_pct(health_reduction_pct),
    border=True
)

col6.metric(
    "Upsell exposto a riscos",
    format_pct(risk_pct),
    border=True
)


# Reconciliação visual
st.subheader("Impacto da saúde no forecast")

other_adjustments = health_impact - churned_forecast

fig_waterfall = go.Figure(
    go.Waterfall(
        orientation="v",
        measure=[
            "absolute",
            "relative",
            "relative",
            "total"
        ],
        x=[
            "Forecast comercial",
            "Clientes cancelados",
            "Outros ajustes de saúde",
            "Forecast conservador"
        ],
        y=[
            forecast_eligible,
            -churned_forecast,
            -other_adjustments,
            0
        ],
        text=[
            format_usd(forecast_eligible),
            f"- {format_usd(churned_forecast)}",
            f"- {format_usd(other_adjustments)}",
            format_usd(forecast_adjusted)
        ],
        textposition="outside",
        hovertemplate="%{x}<br>%{text}<extra></extra>",
        connector={
            "line": {
                "color": "#B8BDC7",
                "dash": "dot"
            }
        },
        increasing={
            "marker": {"color": PRIMARY_COLOR}
        },
        decreasing={
            "marker": {"color": "#DC5252"}
        },
        totals={
            "marker": {"color": SECONDARY_COLOR}
        }
    )
)

fig_waterfall.update_layout(
    height=320,
    showlegend=False,
    separators=",.",
    margin=dict(l=10, r=10, t=40, b=10)
)

fig_waterfall.update_yaxes(
    tickprefix="US$ ",
    rangemode="tozero"
)

st.plotly_chart(fig_waterfall)

st.caption(
    "O forecast conservador incorpora os ajustes por "
    "saúde dos clientes. Os fatores utilizados são "
    "premissas gerenciais, não probabilidades estatísticas."
)


# Insight gerencial
if upsell_eligible > 0:

    if upsell_at_risk > 0:

        st.warning(
            f"**Atenção:** {format_pct(risk_pct)} "
            f"do forecast elegível de upsell está exposto "
            f"a riscos ({format_usd(upsell_at_risk)}). "
            f"Priorize a revisão das "
            f"{len(churned_eligible)} oportunidades "
            f"associadas a clientes cancelados."
        )

    else:

        st.info(
            "Nenhuma exposição financeira identificada "
            "a clientes cancelados ou com sinais de risco "
            "neste recorte."
        )


# Detalhamento financeiro
with st.expander("Detalhamento da reconciliação financeira"):

    adjustment_rules = [
        ("Cliente cancelado", churned_mask, 0),
        ("Dados de saúde insuficientes", incomplete_mask, 0),
        ("Baixa utilização", low_usage_mask, 75),
        ("Baixa satisfação isolada", low_score_mask, 90)
    ]

    adjustment_rows = []

    for condition, mask, factor in adjustment_rules:

        affected = eligible_upsell.loc[mask]

        adjustment_rows.append({
            "condition": condition,
            "deals": len(affected),
            "eligible_usd": affected["forecast_eligible_usd"].sum(),
            "factor_pct": factor,
            "reduction_usd": affected["health_adjustment_usd"].sum()
        })

    df_adjustments = pd.DataFrame(adjustment_rows)

    st.dataframe(
        format_table(
            df_adjustments,
            labels={
                "condition": "Motivo do ajuste",
                "deals": "Upsells elegíveis",
                "eligible_usd": "Forecast exposto",
                "factor_pct": "Fator mantido",
                "reduction_usd": "Redução do forecast"
            }
        ),
        hide_index=True
    )

    st.caption(
        f"Redução total: {format_usd(health_impact)}. "
        "Cada oportunidade ajustada aparece em apenas "
        "uma regra, prevalecendo a mais conservadora."
    )
# Forecast por mercado
st.divider()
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


st.plotly_chart(format_money_chart(fig_team))


# Exposição financeira dos upsells
st.divider()

st.subheader("Exposição do forecast de upsell")

st.caption(
    "Exposição é a parcela do forecast elegível relacionada a clientes cancelados "
    "ou com sinais identificados de risco; não é perda de receita realizada. "
    "Ajustes por dados insuficientes são detalhados separadamente."
)

col1, col2, col3 = st.columns(3)

col1.metric(
    "Forecast elegível de upsell",
    format_usd(upsell_eligible)
)

col2.metric(
    "Forecast exposto a riscos",
    format_usd(upsell_at_risk)
)

col3.metric(
    "Forecast ajustado de upsell",
    format_usd(
        df_upsell_filtered["forecast_adjusted_usd"].sum()
    )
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

        fig_risk.update_layout(separators=",.")

        fig_risk.update_traces(
            hovertemplate=(
                "%{label}<br>"
                "Forecast: US$ %{value:,.2f}<br>"
                "Participação: %{percent:.2%}"
                "<extra></extra>"
            )
        )

        fig_risk.update_layout(
            annotations=[
                dict(
                    text=(
                        f"<b>{format_pct(risk_pct)}</b>"
                        "<br>Exposto a riscos"
                    ),
                    x=0.5,
                    y=0.5,
                    font=dict(size=16),
                    showarrow=False
                )
            ]
        )

        st.plotly_chart(fig_risk)

    else:

        st.info("Não existe forecast elegível de upsell neste recorte.")

    st.dataframe(
        format_table(
            df_risk,
            labels={
                "classification": "Classificação",
                "deals": "Negócios abertos",
                "eligible_deals": "Negócios elegíveis",
                "original_forecast_usd": "Forecast original",
                "eligible_forecast_usd": "Forecast elegível",
                "eligible_forecast_share_pct": "Participação"
            }
        ),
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

fig_type.update_xaxes(
    tickmode="array",
    tickvals=list(DEAL_TYPE_LABELS),
    ticktext=list(DEAL_TYPE_LABELS.values())
)

st.plotly_chart(format_money_chart(fig_type))


# Reconciliação financeira
with st.expander("Comparativo financeiro por mercado"):

    st.dataframe(
        format_table(
            df_by_team,
            labels={
                "team": "Mercado",
                "deals": "Negócios abertos",
                "eligible_deals": "Negócios elegíveis",
                "original_forecast_usd": "Forecast original",
                "eligible_forecast_usd": "Forecast elegível",
                "adjusted_forecast_usd": "Forecast ajustado",
                "health_adjustment_usd": "Impacto da saúde",
                "health_reduction_pct": "Redução (%)"
            }
        ),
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

df_priority_display = df_priority.sort_values(
    "forecast_eligible_usd", ascending=False
).copy()

df_priority_display["health_factor_pct"] = (
    df_priority_display["health_factor"] * 100
)

df_priority_display["stage"] = (
    df_priority_display["stage"].replace(STAGE_LABELS)
)

df_priority_display["risk_status"] = (
    df_priority_display["risk_status"].replace(RISK_LABELS)
)

st.dataframe(
    format_table(
        df_priority_display,
        labels={
            "deal_id": "Negócio",
            "account_id": "Cliente",
            "team": "Mercado",
            "owner": "Responsável",
            "stage": "Etapa",
            "risk_status": "Classificação de risco",
            "average_score": "Nota média",
            "num_atividades": "Atividades",
            "acoes_bot": "Ações do bot",
            "forecast_eligible_usd": "Forecast elegível",
            "health_factor_pct": "Fator mantido",
            "forecast_adjusted_usd": "Forecast ajustado",
            "health_adjustment_usd": "Impacto da saúde"
        },
        formats={
            "average_score": format_number
        }
    ),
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

    Em casos com múltiplas condições, aplica-se apenas o fator mais
    conservador. Clientes cancelados devem ser revisados comercialmente;
    eventuais reativações podem requerer reclassificação no CRM.

    A ausência de sinais não garante a conversão
    de uma oportunidade.
    """)