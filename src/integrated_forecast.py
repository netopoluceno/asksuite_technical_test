import pandas as pd
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent

GOLD_DIR = ROOT_DIR / "data" / "gold"


def load_data():

    df_deals = pd.read_excel(
        GOLD_DIR / "deals_forecast.xlsx",
        sheet_name="Deals"
    )

    df_accounts = pd.read_excel(
        GOLD_DIR / "accounts_analysis.xlsx",
        sheet_name="Accounts"
    )

    return df_deals, df_accounts


def build_upsell_dataset(df_deals, df_accounts):

    df_upsell = df_deals.loc[
        (df_deals["deal_type"] == "upsell") &
        (df_deals["status"] == "open")
    ].copy()

    account_columns = [
        "account_id",
        "name",
        "market",
        "planos",
        "mrr",
        "status",
        "churn_date",
        "is_churned",
        "has_upsell",
        "additional_plans_count",
        "average_score",
        "nps_responses",
        "num_atividades",
        "acoes_bot"
    ]

    df_health = df_accounts[account_columns].rename(
        columns={
            "status": "account_status",
            "name": "account_name"
        }
    )

    df_upsell = df_upsell.merge(
        df_health,
        on="account_id",
        how="left",
        validate="many_to_one",
        indicator=True
    )

    return df_upsell


def identify_risk_signals(df_upsell, df_accounts):

    df = df_upsell.copy()

    # Limites calculados sobre toda a base

    score_q1 = df_accounts["average_score"].quantile(0.25)

    activities_q1 = df_accounts["num_atividades"].quantile(0.25)

    bot_q1 = df_accounts["acoes_bot"].quantile(0.25)

    # Sinais individuais de risco

    df["risk_churn"] = df["is_churned"].eq(True)

    df["risk_low_score"] = (
        df["average_score"] <= score_q1
    )

    df["risk_low_activities"] = (
        df["num_atividades"] <= activities_q1
    )

    df["risk_low_bot_actions"] = (
        df["acoes_bot"] <= bot_q1
    )

    risk_columns = [
        "risk_churn",
        "risk_low_score",
        "risk_low_activities",
        "risk_low_bot_actions"
    ]

    # Quantidade de sinais identificados

    df["risk_signals_count"] = (
        df[risk_columns].sum(axis=1)
    )

    # Verificar disponibilidade dos dados

    health_columns = [
        "is_churned",
        "average_score",
        "num_atividades",
        "acoes_bot"
    ]

    df["health_data_complete"] = (
        df[health_columns].notna().all(axis=1) &
        df["_merge"].eq("both")
    )

    # Classificação preliminar

    df["risk_status"] = "no_signal"

    df.loc[
        ~df["health_data_complete"],
        "risk_status"
    ] = "unknown"

    df.loc[
        df["risk_signals_count"] > 0,
        "risk_status"
    ] = "at_risk"

    df.loc[
        df["risk_churn"],
        "risk_status"
    ] = "churned"

    return df


def summarize_risk(df):

    summary = df.groupby(
        "risk_status"
    ).agg(
        deals=("deal_id", "count"),

        accounts=("account_id", "nunique"),

        eligible_deals=("is_forecast_eligible", "sum"),

        original_forecast_usd=(
            "forecast_original_usd",
            lambda x: x.sum(min_count=1)
        ),

        eligible_forecast_usd=(
            "forecast_eligible_usd", "sum"
        )

    ).reset_index()

    total_eligible = df["forecast_eligible_usd"].sum()

    if total_eligible > 0:

        summary["eligible_forecast_share_pct"] = (
            summary["eligible_forecast_usd"] /
            total_eligible * 100
        )

    else:

        summary["eligible_forecast_share_pct"] = float("nan")

    return summary


def adjust_upsell_forecast(df_upsell):

    df = df_upsell.copy()

    # Premissas gerenciais de ajuste
    df["health_factor"] = 1.00

    # Baixa satisfação
    df.loc[
        df["risk_low_score"],
        "health_factor"
    ] = 0.90

    # Baixa adoção
    df.loc[
        df["risk_low_activities"] |
        df["risk_low_bot_actions"],
        "health_factor"
    ] = 0.75

    # Dados insuficientes
    df.loc[
        ~df["health_data_complete"],
        "health_factor"
    ] = 0.00

    # Clientes cancelados
    df.loc[
        df["risk_churn"],
        "health_factor"
    ] = 0.00

    # Forecast ajustado
    df["forecast_adjusted_usd"] = (
        df["forecast_eligible_usd"] *
        df["health_factor"]
    )

    # Impacto financeiro da saúde
    df["health_adjustment_usd"] = (
        df["forecast_eligible_usd"] -
        df["forecast_adjusted_usd"]
    )

    return df


def build_integrated_forecast(df_deals, df_upsell):

    adjustment_columns = [
        "deal_id",
        "health_factor",
        "risk_status",
        "forecast_adjusted_usd",
        "health_adjustment_usd"
    ]

    df = df_deals.merge(
        df_upsell[adjustment_columns],
        on="deal_id",
        how="left",
        validate="one_to_one"
    )

    new_mask = df["deal_type"].eq("new")

    # New Business não recebe ajuste de saúde

    df.loc[new_mask, "health_factor"] = 1.00

    df.loc[new_mask, "risk_status"] = "not_applicable"

    df.loc[new_mask, "forecast_adjusted_usd"] = (
        df.loc[new_mask, "forecast_eligible_usd"]
    )

    df.loc[new_mask, "health_adjustment_usd"] = 0.00

    return df


def summarize_integrated_forecast(
    df, group_columns
):

    summary = df.groupby(
        group_columns
    ).agg(

        deals=("deal_id", "count"),

        eligible_deals=(
            "is_forecast_eligible", "sum"
        ),

        original_forecast_usd=(
            "forecast_original_usd",
            lambda x: x.sum(min_count=1)
        ),

        eligible_forecast_usd=(
            "forecast_eligible_usd", "sum"
        ),

        adjusted_forecast_usd=(
            "forecast_adjusted_usd", "sum"
        ),

        health_adjustment_usd=(
            "health_adjustment_usd", "sum"
        )

    ).reset_index()

    summary["health_reduction_pct"] = (
        summary["health_adjustment_usd"] /
        summary["eligible_forecast_usd"].replace(0, float("nan"))
        * 100
    )

    return summary


def export_integrated_forecast(
    df_integrated,
    df_upsell,
    df_risk_summary,
    df_by_team,
    df_by_type,
    df_by_team_type
):
    base_dir = Path(__file__).resolve().parent.parent
    output_path = base_dir / "data" / "gold" / "integrated_forecast.xlsx"

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    sheets = {
        "integrated_forecast": df_integrated,
        "upsell_risk": df_upsell,
        "risk_summary": df_risk_summary,
        "forecast_by_team": df_by_team,
        "forecast_by_type": df_by_type,
        "forecast_by_team_type": df_by_team_type
    }

    with pd.ExcelWriter(
        output_path,
        engine="openpyxl"
    ) as writer:

        for sheet_name, dataframe in sheets.items():
            dataframe.to_excel(
                writer,
                sheet_name=sheet_name,
                index=False
            )

    print("\n===# EXPORTAÇÃO GOLD #===")
    print("Arquivo exportado com sucesso!")
    print(output_path.resolve())


if __name__ == "__main__":

    df_deals, df_accounts = load_data()

    df_upsell = build_upsell_dataset(
        df_deals,
        df_accounts
    )

    print("\n===# RELACIONAMENTO DEALS X ACCOUNTS #===")

    print("Deals abertos de upsell:", len(df_upsell))

    print(
        "Clientes distintos:",
        df_upsell["account_id"].nunique()
    )

    print("\nRelacionamento entre as bases:")

    print(df_upsell["_merge"].value_counts())

    print("\n===# IDENTIFICAÇÃO DE RISCO #===")

    df_upsell = identify_risk_signals(
        df_upsell,
        df_accounts
    )

    risk_columns = [
        "risk_churn",
        "risk_low_score",
        "risk_low_activities",
        "risk_low_bot_actions"
    ]

    print("\nSinais de risco por oportunidade:")

    print(df_upsell[risk_columns].sum())

    print("\nClassificação preliminar:")

    print(df_upsell["risk_status"].value_counts())

    # Exposição financeira

    df_risk_summary = summarize_risk(df_upsell)

    print("\n===# EXPOSIÇÃO DO FORECAST #===")

    print(
        df_risk_summary.round(2)
        .to_string(index=False)
    )

    # Visão detalhada das oportunidades

    detail_columns = [
        "deal_id",
        "account_id",
        "team",
        "stage",
        "account_status",
        "average_score",
        "num_atividades",
        "acoes_bot",
        "risk_signals_count",
        "risk_status",
        "is_forecast_eligible",
        "forecast_original_usd",
        "forecast_eligible_usd"
    ]

    print("\n===# DETALHAMENTO DAS OPORTUNIDADES #===")

    print(
        df_upsell[detail_columns]
        .sort_values(
            "forecast_original_usd",
            ascending=False
        )
        .round(2)
        .to_string(index=False)
    )

    # Ajustar forecast de upsell

    df_upsell = adjust_upsell_forecast(
        df_upsell
    )

    # Consolidar New Business e Upsell

    df_integrated = build_integrated_forecast(
        df_deals,
        df_upsell
    )

    # Resumo por time

    df_by_team = summarize_integrated_forecast(
        df_integrated,
        ["team"]
    )

    # Resumo por tipo de negócio

    df_by_type = summarize_integrated_forecast(
        df_integrated,
        ["deal_type"]
    )

    # Resumo por time e tipo

    df_by_team_type = summarize_integrated_forecast(
        df_integrated,
        ["team", "deal_type"]
    )

    print("\n===# FORECAST AJUSTADO POR TIME #===")

    print(
        df_by_team.round(2)
        .to_string(index=False)
    )

    print("\n===# FORECAST AJUSTADO POR TIPO #===")

    print(
        df_by_type.round(2)
        .to_string(index=False)
    )

    print("\n===# FORECAST POR TIME E TIPO #===")

    print(
        df_by_team_type.round(2)
        .to_string(index=False)
    )

    print("\n===# FORECAST TOTAL #===")

    print(
        df_integrated[
            [
                "forecast_original_usd",
                "forecast_eligible_usd",
                "forecast_adjusted_usd",
                "health_adjustment_usd"
            ]
        ].sum().round(2)
    )

    export_integrated_forecast(
    df_integrated,
    df_upsell,
    df_risk_summary,
    df_by_team,
    df_by_type,
    df_by_team_type
    )