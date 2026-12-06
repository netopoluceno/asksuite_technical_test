PRIMARY_COLOR = "#F97316"
SECONDARY_COLOR = "#344B65"

SUCCESS_COLOR = "#32966B"
WARNING_COLOR = "#DAAC45"
DANGER_COLOR = "#DC5252"
NEUTRAL_COLOR = "#909090"


MARKET_COLORS = {
    "BR": PRIMARY_COLOR,
    "EMEA": SECONDARY_COLOR,
    "LATAM": "#8B6CB7"
}

import pandas as pd

def format_number(value, decimals=2):

    if pd.isna(value):
        return "N/D"

    return (
        f"{value:,.{decimals}f}"
        .replace(",", "_")
        .replace(".", ",")
        .replace("_", ".")
    )


def format_usd(value):

    if pd.isna(value):
        return "N/D"

    return f"US$ {format_number(value)}"


def format_pct(value, decimals=2):

    if pd.isna(value):
        return "N/D"

    return f"{format_number(value, decimals)}%"


STAGE_LABELS = {
    "qualificacao": "Qualificação",
    "apresentacao": "Apresentação",
    "proposta": "Proposta",
    "negociacao": "Negociação",
    "fechamento": "Fechamento"
}


DEAL_TYPE_LABELS = {
    "new": "Novo negócio",
    "upsell": "Upsell"
}


def format_money_chart(fig):

    fig.update_layout(
        separators=",."
    )

    fig.update_yaxes(
        tickprefix="US$ "
    )

    fig.update_traces(
        hovertemplate=(
            "%{x}<br>"
            "Forecast: US$ %{y:,.2f}"
            "<extra>%{fullData.name}</extra>"
        )
    )

    return fig


def format_table(df, labels, formats=None):

    display_df = df[list(labels)].copy()

    display_formats = {}

    for column, label in labels.items():

        if column.endswith("_usd"):
            display_formats[label] = format_usd

        elif column.endswith("_pct"):
            display_formats[label] = format_pct

    if formats:
        for column, formatter in formats.items():
            display_formats[labels[column]] = formatter

    display_df = display_df.rename(columns=labels)

    return display_df.style.format(
        display_formats,
        na_rep="N/D"
    )