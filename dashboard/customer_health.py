import streamlit as st
import pandas as pd
import plotly.express as px

from pathlib import Path

from src.accounts_analysis import (
    calculate_correlations,
    analyze_by_range,
    summarize_by_market
)

from src.dashboard_style import (
    format_pct,
    format_number,
    format_table
)

from src.gold_loader import load_gold, show_gold_status


ROOT_DIR = Path(__file__).resolve().parent.parent
GOLD_DIR = ROOT_DIR / "data" / "gold"


FEATURE_LABELS = {
    "average_score": "Satisfação média",
    "num_atividades": "Número de atividades",
    "acoes_bot": "Ações do bot"
}

TARGET_LABELS = {
    "is_churned": "Churn",
    "has_upsell": "Upsell"
}


st.title("Customer Health")

st.caption(
    "Satisfação, adoção, retenção e expansão da base de clientes"
)


# Carregamento
#df = pd.read_excel(
#    GOLD_DIR / "accounts_analysis.xlsx",
#    sheet_name="Accounts"
#)
df = load_gold(
    "accounts_analysis.xlsx",
    sheet_name="Accounts"
)

show_gold_status()

# Filtros
st.sidebar.header("Filtros")

markets = sorted(df["market"].dropna().unique())

selected_markets = st.sidebar.multiselect(
    "Mercado",
    options=markets,
    default=markets
)


df_filtered = df.loc[
    df["market"].isin(selected_markets)
].copy()


if df_filtered.empty:

    st.warning("Nenhum cliente para os filtros selecionados.")

    st.stop()


# Indicadores gerais
total_accounts = len(df_filtered)

churned_accounts = int(
    df_filtered["is_churned"].sum()
)

active_accounts = (
    total_accounts - churned_accounts
)

upsell_accounts = int(
    df_filtered["has_upsell"].sum()
)

churn_pct = (
    churned_accounts / total_accounts * 100
)

upsell_pct = (
    upsell_accounts / total_accounts * 100
)


col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "Clientes",
    total_accounts,
    border=True
)

col2.metric(
    "Clientes ativos",
    active_accounts,
    border=True
)

col3.metric(
    "Clientes cancelados (% da base)",
    format_pct(churn_pct),
    border=True
)

col4.metric(
    "Clientes com upsell (% da base)",
    format_pct(upsell_pct),
    border=True
)


# Análise por faixas
st.divider()

st.subheader("Churn e upsell por faixa de utilização ou satisfação")

selected_feature = st.selectbox(
    "Indicador analisado",
    options=list(FEATURE_LABELS),
    format_func=lambda x: FEATURE_LABELS[x],
    index=2
)


df_ranges = analyze_by_range(
    df_filtered
)

# Limites da mesma população usada no gráfico.
thresholds = df_ranges[["feature", "q1", "q3"]].drop_duplicates().copy()
thresholds["Indicador"] = thresholds["feature"].map(FEATURE_LABELS)
thresholds["Baixa"] = thresholds["q1"].map(lambda x: f"≤ {format_number(x)}")
thresholds["Média"] = [
    f"> {format_number(q1)} até {format_number(q3)}"
    for q1, q3 in zip(thresholds["q1"], thresholds["q3"])
]
thresholds["Alta"] = thresholds["q3"].map(lambda x: f"> {format_number(x)}")

df_ranges = df_ranges.loc[
    df_ranges["feature"] == selected_feature
].copy()

df_ranges["range"] = df_ranges["range"].map({
    "low": "Baixa",
    "medium": "Média",
    "high": "Alta"
})


fig_ranges = px.bar(
    df_ranges,
    x="range",
    y=["churn_pct", "upsell_pct"],
    barmode="group",
    text_auto=".2f",
    hover_data=[
        "accounts",
        "feature_min",
        "feature_max"
    ],
    category_orders={
        "range": ["Baixa", "Média", "Alta"]
    },
    color_discrete_map={
        "churn_pct": "#DC5252",
        "upsell_pct": "#32966B"
    },
    labels={
        "range": "Faixa",
        "value": "Percentual de clientes",
        "variable": "Indicador"
    }
)

fig_ranges.for_each_trace(
    lambda trace: trace.update(
        name={
            "churn_pct": "Churn",
            "upsell_pct": "Upsell"
        }.get(trace.name, trace.name)
    )
)

fig_ranges.update_yaxes(
    range=[0, 100],
    ticksuffix="%"
)

fig_ranges.update_layout(separators=",.")
fig_ranges.update_traces(texttemplate="%{y:.2f}%")
st.plotly_chart(fig_ranges)

ranges = df_ranges.set_index("range")

if {"Baixa", "Alta"}.issubset(ranges.index):

    low = ranges.loc["Baixa"]

    high = ranges.loc["Alta"]

    st.info(
        f"**Saúde da base — {FEATURE_LABELS[selected_feature]}:** "
        f"clientes na faixa baixa "
        f"({int(low['accounts'])} clientes) apresentam "
        f"{format_pct(low['churn_pct'])} de churn "
        f"e {format_pct(low['upsell_pct'])} de upsell. "
        f"Na faixa alta ({int(high['accounts'])} clientes), "
        f"esses percentuais são de "
        f"{format_pct(high['churn_pct'])} e "
        f"{format_pct(high['upsell_pct'])}, respectivamente."
    )

    st.caption(
        "As diferenças representam associações observadas "
        "na amostra, não relações de causa e efeito."
    )

st.caption(
    "As faixas são relativas à população selecionada, não metas de utilização. "
    "Churn e upsell representam a proporção de clientes de cada faixa."
)

with st.expander("Como são definidas as faixas?"):
    st.markdown(
        "Ordenamos os clientes por cada indicador. Q1 (percentil 25) e "
        "Q3 (percentil 75) delimitam as faixas baixa, média e alta. "
        "Os cortes são recalculados conforme os filtros; empates podem "
        "alterar a quantidade de clientes por faixa. Valores arredondados "
        "para exibição."
    )
    st.dataframe(
        thresholds[["Indicador", "Baixa", "Média", "Alta"]],
        hide_index=True
    )
    st.caption(
        "No Revenue Risk, os limites de risco são os quartis da base global, "
        "independentemente do mercado selecionado."
    )


# Correlações
st.divider()
st.subheader("Correlação com churn e upsell")

st.markdown("""
**Como interpretar:** valores negativos indicam associação inversa;
valores positivos indicam associação direta. Quanto mais próximo de
−1 ou +1, mais intensa é a associação linear. Um valor próximo de zero
indica pouca associação linear. O coeficiente não é uma probabilidade.
""")

df_correlations = calculate_correlations(
    df_filtered
)

df_correlations["indicator"] = (
    df_correlations["feature"].map(FEATURE_LABELS)
)

df_correlations["outcome"] = (
    df_correlations["target"].map(TARGET_LABELS)
)


fig_correlation = px.bar(
    df_correlations,
    x="indicator",
    y="correlation",
    color="outcome",
    barmode="group",
    text_auto=".3f",
    hover_data=["sample_size"],
    color_discrete_map={
        "Churn": "#DC5252",
        "Upsell": "#32966B"
    },
    labels={
        "indicator": "Indicador",
        "correlation": "Correlação",
        "outcome": "Resultado"
    }
)

fig_correlation.update_yaxes(
    range=[-1, 1]
)

fig_correlation.update_layout(separators=",.")
st.plotly_chart(fig_correlation)

valid_correlations = df_correlations.dropna(subset=["correlation"]).copy()

if not valid_correlations.empty:
    valid_correlations["magnitude"] = valid_correlations["correlation"].abs()
    insights = []

    for outcome, group in valid_correlations.groupby("outcome"):
        strongest = group.loc[group["magnitude"].idxmax()]
        direction = (
            "inversa" if strongest["correlation"] < 0
            else "direta" if strongest["correlation"] > 0
            else "nula"
        )
        insights.append(
            f"{strongest['indicator']} apresenta a maior associação "
            f"linear com {outcome.lower()} no recorte ({direction}, "
            f"r = {format_number(strongest['correlation'], 3)})."
        )

    st.info("**Leitura do recorte:** " + " ".join(insights))

st.caption(
    "Método: correlação ponto-bisserial. "
    "Associação estatística não implica causalidade."
)


# Análise por mercado
st.divider()

st.subheader("Comparativo por mercado")

st.caption(
    "Percentuais sobre todos os clientes da base Accounts em cada mercado, "
    "não sobre as respostas de NPS. Upsell indica presença de pelo menos "
    "um plano adicional ao Base; churn indica status cancelado."
)

df_markets = summarize_by_market(
    df_filtered
)

fig_markets = px.bar(
    df_markets,
    x="market",
    y=["churn_pct", "upsell_pct"],
    barmode="group",
    text_auto=".2f",
    hover_data=["accounts", "churned_accounts", "upsell_accounts"],
    color_discrete_map={
        "churn_pct": "#DC5252",
        "upsell_pct": "#32966B"
    },
    labels={
        "market": "Mercado",
        "value": "Percentual de clientes",
        "variable": "Indicador"
    }
)

fig_markets.for_each_trace(
    lambda trace: trace.update(
        name={
            "churn_pct": "Clientes cancelados",
            "upsell_pct": "Clientes com planos adicionais"
        }.get(trace.name, trace.name)
    )
)

fig_markets.update_yaxes(
    range=[0, 100],
    ticksuffix="%"
)

fig_markets.update_layout(separators=",.")
fig_markets.update_traces(texttemplate="%{y:.2f}%")
st.plotly_chart(fig_markets)

st.dataframe(
    format_table(
        df_markets,
        labels={
            "market": "Mercado",
            "accounts": "Clientes",
            "churned_accounts": "Cancelados",
            "upsell_accounts": "Com planos adicionais",
            "churn_pct": "Cancelados (% da base)",
            "upsell_pct": "Com planos adicionais (% da base)"
        }
    ),
    hide_index=True
)


# Detalhamento estatístico
with st.expander("Resultados estatísticos"):

    df_correlations["p_value_bonferroni"] = (
        df_correlations["p_value"] *
        len(df_correlations)
    ).clip(upper=1)

    st.dataframe(
        format_table(
            df_correlations,
            labels={
                "indicator": "Indicador",
                "outcome": "Resultado",
                "sample_size": "Amostra",
                "excluded_accounts": "Clientes excluídos",
                "correlation": "Correlação (r)",
                "p_value": "P-valor",
                "p_value_bonferroni": "P-valor ajustado"
            },
            formats={
                "correlation": lambda x: format_number(x, 3),
                "p_value": lambda x: format_number(x, 6),
                "p_value_bonferroni": lambda x: format_number(x, 6)
            }
        ),
        hide_index=True
    )


# Metodologia
with st.expander("Metodologia e limitações"):

    st.markdown("""
    - Unidade de análise: cliente.
    - Churn: clientes com status churned.
    - Upsell: contratação de pelo menos um plano além do Base.
    - Satisfação: média das notas válidas por cliente.
    - Correlação: método ponto-bisserial.
    - Faixas de análise: primeiro e terceiro quartis.
    - Clientes sem dados válidos são excluídos do cálculo
      da respectiva correlação.
    - A janela temporal dos indicadores de utilização
      não foi confirmada pela fonte.
    - Correlação não implica causalidade.
    - Os percentuais representam a composição da base
      observada, não taxas de conversão ou churn mensal.
    """)