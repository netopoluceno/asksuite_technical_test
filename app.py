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
        icon="📈",
        default=True
    ),
    st.Page(
        "dashboard/nps.py",
        title="Customer Satisfaction",
        icon="💬"
    ),
    st.Page(
        "dashboard/customer_health.py",
        title="Customer Health",
        icon="❤️"
    ),
    st.Page(
        "dashboard/revenue_risk.py",
        title="Revenue Risk",
        icon="⚠️"
    )
]


navigation = st.navigation(pages)

navigation.run()