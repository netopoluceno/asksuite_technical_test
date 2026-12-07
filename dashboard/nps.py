import streamlit as st
import pandas as pd
import plotly.express as px

from datetime import datetime, timezone

from src.extract import fetch_endpoint
from src.transform_nps import transform_nps
from src.nps_analysis import prepare_nps, summarize_nps
from src.dashboard_style import (
    PRIMARY_COLOR,
    format_number
)


st.set_page_config(
    page_title="RevOps Analytics",
    page_icon="📊",
    layout="wide"
)


st.title("Customer Satisfaction")

st.caption(
    "Satisfação dos clientes e evolução do NPS"
)


# Consulta live à API
refresh = st.sidebar.button("Atualizar dados")

if "nps_data" not in st.session_state or refresh:

    try:

        with st.spinner("Consultando API..."):

            _, payload = fetch_endpoint("nps")

            df_raw = pd.DataFrame(payload["data"])

            df_transformed = transform_nps(df_raw)

            df_valid = prepare_nps(df_transformed)

            st.session_state["nps_data"] = df_valid

            st.session_state["last_update"] = (
                datetime.now(timezone.utc)
            )

    except Exception:

        st.session_state.pop("nps_data", None)

        st.error("Falha na consulta ou tratamento dos dados da API.")

        st.stop()


df = st.session_state["nps_data"].copy()


updated_at = (
    pd.Timestamp(st.session_state["last_update"])
    .tz_convert("America/Sao_Paulo")
)

st.sidebar.caption("Fonte: API /nps")

st.sidebar.caption(
    "Dados consultados em: "
    + updated_at.strftime("%d/%m/%Y às %H:%M")
    + " (BRT)"
)

st.sidebar.caption(
    "Atualização: consulta direta à API"
)


if df.empty:

    st.warning("Não existem respostas válidas disponíveis.")

    st.stop()


# Filtros
st.sidebar.header("Filtros")

date_range = st.sidebar.date_input(
    "Período",
    value=(
        df["date"].min().date(),
        df["date"].max().date()
    )
)

roles = sorted(df["userRole"].dropna().unique())

selected_roles = st.sidebar.multiselect(
    "Perfil do usuário",
    options=roles,
    default=roles,
    format_func=lambda value: value.title()
)

accounts = sorted(df["account_id"].dropna().unique())

selected_account = st.sidebar.selectbox(
    "Cliente",
    options=[None, *accounts],
    format_func=lambda value: "Todos os clientes" if value is None else str(value),
    help="Filtra pelo identificador do cliente."
)

granularity = st.sidebar.radio(
    "Agregação temporal",
    ["Mensal", "Trimestral"]
)


if len(date_range) != 2:

    st.info("Selecione as datas inicial e final.")

    st.stop()


# Aplicação dos filtros
df_filtered = df.loc[
    df["date"].between(
        pd.Timestamp(date_range[0]),
        pd.Timestamp(date_range[1])
    )
    & df["userRole"].isin(selected_roles)
].copy()


if selected_account is not None:
    df_filtered = df_filtered.loc[
        df_filtered["account_id"].eq(selected_account)
    ].copy()

if df_filtered.empty:

    st.warning("Nenhuma resposta para os filtros selecionados.")

    st.stop()


# Indicadores gerais
summary = summarize_nps(df_filtered).iloc[0]

col1, col2, col3, col4 = st.columns(4)

col1.metric(
    "NPS (pontos)",
    format_number(summary["nps"]),
    border=True
)

col2.metric(
    "Respostas válidas",
    int(summary["responses"]),
    border=True
)

col3.metric(
    "Clientes",
    int(summary["accounts"]),
    border=True
)

col4.metric(
    "Nota média",
    format_number(summary["average_score"]),
    border=True
)


# Evolução temporal
period_column = (
    "month" if granularity == "Mensal" else "quarter"
)

df_time = summarize_nps(
    df_filtered,
    [period_column]
)

st.subheader("Evolução do NPS")

fig_time = px.line(
    df_time,
    x=period_column,
    y="nps",
    color_discrete_sequence=[PRIMARY_COLOR],
    markers=True,
    hover_data=["responses"],
    labels={
        period_column: "Período",
        "nps": "NPS"
    }
)

fig_time.update_yaxes(range=[-100, 100])
fig_time.update_layout(separators=",.")
st.plotly_chart(fig_time)


# NPS por perfil
st.subheader("NPS por perfil de usuário")

df_roles = summarize_nps(
    df_filtered,
    ["userRole"]
)

df_roles["userRole"] = (
    df_roles["userRole"].str.title()
)

fig_roles = px.bar(
    df_roles.sort_values("nps"),
    x="userRole",
    y="nps",
    color="nps",
    text_auto=".2f",
    hover_data=["responses"],
    color_continuous_scale="RdYlGn",
    range_color=[-100, 100]
)

fig_roles.update_yaxes(range=[-100, 100])
fig_roles.update_layout(separators=",.")
st.plotly_chart(fig_roles)

if len(df_roles) > 1:

    lowest_role = df_roles.loc[
        df_roles["nps"].idxmin()
    ]

    message = (
        f"**Perfil prioritário:** "
        f"{lowest_role['userRole']} apresenta "
        f"o menor NPS do recorte, com "
        f"{format_number(lowest_role['nps'])} pontos "
        f"em {int(lowest_role['responses'])} respostas válidas. "
        f"Recomenda-se investigar as principais "
        f"fricções na experiência desse perfil."
    )

    if lowest_role["nps"] < 0:
        st.warning(message)
    else:
        st.info(message)

    st.caption(
        "Comparação descritiva. Considere o tamanho "
        "da amostra de cada perfil na interpretação."
    )


# Metodologia
with st.expander("Metodologia de cálculo"):

    st.markdown("""
    **NPS = % Promotores − % Detratores**

    - Detratores: notas de 0 a 6.
    - Neutros: notas 7 e 8.
    - Promotores: notas 9 e 10.
    - Duplicidades exatas removidas.
    - Respostas com notas ou datas inválidas desconsideradas.
    - Cálculo realizado sobre as respostas válidas.
    """)