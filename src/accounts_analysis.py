import pandas as pd

from pathlib import Path
from scipy.stats import pointbiserialr


ROOT_DIR = Path(__file__).resolve().parent.parent

SILVER_DIR = ROOT_DIR / "data" / "silver"
GOLD_DIR = ROOT_DIR / "data" / "gold"

FEATURES = [
    "average_score",
    "num_atividades",
    "acoes_bot"
]

TARGETS = [
    "is_churned",
    "has_upsell"
]


def load_data():

    df_accounts = pd.read_excel(
        SILVER_DIR / "accounts_transformed.xlsx"
    )

    df_nps = pd.read_excel(
        SILVER_DIR / "nps_transformed.xlsx"
    )

    return df_accounts, df_nps


def summarize_nps_by_account(df_nps):

    df_valid = df_nps.loc[
        df_nps["is_score_valid"] &
        df_nps["is_date_valid"]
    ].copy()

    summary = df_valid.groupby(
        "account_id"
    ).agg(
        average_score=("score", "mean"),
        nps_responses=("response_id", "count")
    ).reset_index()

    return summary


def build_accounts_dataset(df_accounts, df_nps):

    df_nps_summary = summarize_nps_by_account(df_nps)

    df_analysis = df_accounts.merge(
        df_nps_summary,
        on="account_id",
        how="left",
        validate="one_to_one"
    )

    return df_analysis


def calculate_correlations(df):

    results = []

    for target in TARGETS:

        for feature in FEATURES:

            # Selecionar observações válidas
            sample = df[
                [feature, target]
            ].dropna()

            # Verificar se existe variação suficiente
            if (
                sample[feature].nunique() < 2 or
                sample[target].nunique() < 2
            ):

                correlation = float("nan")
                p_value = float("nan")

            else:

                correlation, p_value = pointbiserialr(
                    sample[target].astype(int),
                    sample[feature]
                )

            results.append({
                "feature": feature,
                "target": target,
                "sample_size": len(sample),
                "excluded_accounts": len(df) - len(sample),
                "positive_cases": sample[target].sum(),
                "correlation": correlation,
                "p_value": p_value
            })

    return pd.DataFrame(results)


def analyze_by_range(df):

    results = []

    for feature in FEATURES:

        sample = df.loc[
            df[feature].notna()
        ].copy()

        q1 = sample[feature].quantile(0.25)
        q3 = sample[feature].quantile(0.75)

        # Classificar os clientes

        sample["range"] = "medium"

        sample.loc[
            sample[feature] <= q1,
            "range"
        ] = "low"

        sample.loc[
            sample[feature] > q3,
            "range"
        ] = "high"

        # Consolidar os indicadores por faixa

        summary = sample.groupby(
            "range"
        ).agg(
            accounts=("account_id", "count"),
            feature_min=(feature, "min"),
            feature_max=(feature, "max"),
            feature_mean=(feature, "mean"),
            churned_accounts=("is_churned", "sum"),
            upsell_accounts=("has_upsell", "sum"),
            churn_pct=("is_churned", "mean"),
            upsell_pct=("has_upsell", "mean")
        ).reset_index()

        summary["churn_pct"] *= 100
        summary["upsell_pct"] *= 100

        summary.insert(0, "feature", feature)

        summary["q1"] = q1
        summary["q3"] = q3

        results.append(summary)

    return pd.concat(
        results,
        ignore_index=True
    )

def analyze_correlations_by_market(df):

    results = []

    for market, sample in df.groupby("market"):

        correlations = calculate_correlations(
            sample
        )

        correlations.insert(
            0, "market", market
        )

        results.append(correlations)

    return pd.concat(
        results,
        ignore_index=True
    )

def summarize_by_market(df):

    summary = df.groupby(
        "market"
    ).agg(
        accounts=("account_id", "count"),

        average_score=("average_score", "mean"),

        average_activities=("num_atividades", "mean"),

        average_bot_actions=("acoes_bot", "mean"),

        churned_accounts=("is_churned", "sum"),

        upsell_accounts=("has_upsell", "sum"),

        churn_pct=("is_churned", "mean"),

        upsell_pct=("has_upsell", "mean")

    ).reset_index()

    summary["churn_pct"] *= 100
    summary["upsell_pct"] *= 100

    return summary

if __name__ == "__main__":

    df_accounts, df_nps = load_data()

    df_analysis = build_accounts_dataset(
        df_accounts,
        df_nps
    )

    print("\n===# BASE ANALÍTICA #===")

    print("Clientes carregados:", len(df_accounts))

    print("Clientes após relacionamento:", len(df_analysis))

    print(
        "Clientes com NPS:",
        df_analysis["average_score"].notna().sum()
    )

    print(
        "Clientes sem NPS:",
        df_analysis["average_score"].isna().sum()
    )

    print(
        "Clientes churned:",
        df_analysis["is_churned"].sum()
    )

    print(
        "Clientes com upsell:",
        df_analysis["has_upsell"].sum()
    )

    print("\n===# ESTATÍSTICAS DESCRITIVAS #===")

    print(
        df_analysis[
            FEATURES + ["nps_responses"]
        ].describe().round(2)
    )

    # Calcular as correlações

    df_correlations = calculate_correlations(
        df_analysis
    )

    print("\n===# CORRELAÇÕES #===")

    print(
        df_correlations.round(6)
        .to_string(index=False)
    )

    # Análise por faixas

    df_by_range = analyze_by_range(
        df_analysis
    )

    print("\n===# ANÁLISE POR FAIXAS #===")

    print(
        df_by_range.round(2)
        .to_string(index=False)
    )

    # Resumo por mercado

    df_by_market = summarize_by_market(
        df_analysis
    )

    print("\n===# RESUMO POR MERCADO #===")

    print(
        df_by_market.round(2)
        .to_string(index=False)
    )

    # Correlações por mercado

    df_market_correlations = (
        analyze_correlations_by_market(
            df_analysis
        )
    )

    print("\n===# CORRELAÇÕES POR MERCADO #===")

    print(
        df_market_correlations.round(6)
        .to_string(index=False)
    )

    # Correlação entre indicadores de saúde

    df_feature_correlations = (
        df_analysis[FEATURES]
        .corr(method="pearson")
    )

    print("\n===# CORRELAÇÃO ENTRE INDICADORES #===")

    print(df_feature_correlations.round(3))

    # Avaliação complementar de significância

    df_correlations["p_value_bonferroni"] = (
        df_correlations["p_value"] * len(df_correlations)
    ).clip(upper=1)

    df_correlations["significant_adjusted"] = (
        df_correlations["p_value_bonferroni"] < 0.05
    )

    # Exportar camada Gold

    GOLD_DIR.mkdir(parents=True, exist_ok=True)

    output_file = GOLD_DIR / "accounts_analysis.xlsx"

    with pd.ExcelWriter(output_file) as writer:

        df_analysis.to_excel(
            writer, sheet_name="Accounts", index=False
        )

        df_correlations.to_excel(
            writer, sheet_name="Correlations", index=False
        )

        df_by_range.to_excel(
            writer, sheet_name="By Range", index=False
        )

        df_by_market.to_excel(
            writer, sheet_name="By Market", index=False
        )

        df_market_correlations.to_excel(
            writer, sheet_name="Market Correlations", index=False
        )

        df_feature_correlations.to_excel(
            writer, sheet_name="Feature Correlations"
        )

    print("\n===# EXPORTAÇÃO GOLD #===")
    print("Arquivo exportado com sucesso!")
    print(output_file)