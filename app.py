import streamlit as st

from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title="RevOps Analytics",
    page_icon="📊",
    layout="wide"
)

st.logo(
    str(BASE_DIR / "assets" / "asksuite_logo.png"),
    size="large"
)

st.sidebar.caption("Revenue Operations | Teste técnico")

pages = [
    st.Page(
        "dashboard/sales_forecast.py",
        title="Sales Forecast",
        icon=":material/monitoring:",
        default=True
    ),
    st.Page(
        "dashboard/nps.py",
        title="Customer Satisfaction",
        icon=":material/forum:"
    ),
    st.Page(
        "dashboard/customer_health.py",
        title="Customer Health",
        icon=":material/monitor_heart:"
    ),
    st.Page(
        "dashboard/revenue_risk.py",
        title="Revenue Risk",
        icon=":material/warning:"
    )
]


navigation = st.navigation(pages)

navigation.run()