import json
import re
import pandas as pd

from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent

BRONZE_DIR = ROOT_DIR / "data" / "bronze"
SILVER_DIR = ROOT_DIR / "data" / "silver"


def load_accounts():

    with open(
        BRONZE_DIR / "accounts.json",
        encoding="utf-8"
    ) as file:

        payload = json.load(file)

    return pd.DataFrame(payload["data"])


def normalize_plans(value):

    if pd.isna(value):
        return value

    # Separar os planos pelos delimitadores
    plans = re.split(r"[;,|]", value)

    # Normalizar os nomes
    plans = [
        " ".join(plan.split()).lower()
        for plan in plans
        if plan.strip()
    ]

    # Remover repetições e ordenar
    plans = sorted(set(plans))

    # Padronizar o delimitador
    return ";".join(plans)


def transform_accounts(df_raw):

    df_accounts = df_raw.copy()

    # Validar a chave de negócio
    if (
        df_accounts["account_id"].isna().any() or
        df_accounts["account_id"].duplicated().any()
    ):
        raise ValueError(
            "Existem account_id ausentes ou duplicados."
        )

    # Normalizar os planos
    df_accounts["planos"] = (
        df_accounts["planos"].apply(normalize_plans)
    )

    # Validar preenchimento dos planos
    if (
        df_accounts["planos"].isna().any() or
        df_accounts["planos"].eq("").any()
    ):
        raise ValueError(
            "Existem clientes sem informação de planos."
        )

    # Validar status
    if not df_accounts["status"].isin(
        ["active", "churned"]
    ).all():

        raise ValueError(
            "Existem status desconhecidos."
        )

    # Identificar churn
    df_accounts["is_churned"] = (
        df_accounts["status"] == "churned"
    )

    # Quantificar planos adicionais
    df_accounts["additional_plans_count"] = (
        df_accounts["planos"]
        .str.split(";")
        .apply(
            lambda plans: sum(
                plan != "base" for plan in plans
            )
        )
    )

    # Identificar upsell
    df_accounts["has_upsell"] = (
        df_accounts["additional_plans_count"] > 0
    )

    # Converter datas de churn
    df_accounts["churn_date"] = pd.to_datetime(
        df_accounts["churn_date"],
        format="ISO8601",
        errors="raise"
    )

    return df_accounts



if __name__ == "__main__":

    df_raw = load_accounts()

    df_accounts = transform_accounts(df_raw)

    print("\n===# TRATAMENTO ACCOUNTS #===")

    print("Registros originais:", len(df_raw))

    print("Registros tratados:", len(df_accounts))

    print(
        "Clientes únicos:",
        df_accounts["account_id"].nunique()
    )

    print("\n===# NORMALIZAÇÃO DOS PLANOS #===")

    print(
        "Combinações originais:",
        df_raw["planos"].nunique()
    )

    print(
        "Combinações normalizadas:",
        df_accounts["planos"].nunique()
    )

    print(df_accounts["planos"].value_counts())

    print("\n===# CHURN #===")

    print(
        "Clientes churned:",
        df_accounts["is_churned"].sum()
    )

    print(
        "Proporção de churned (%):",
        round(df_accounts["is_churned"].mean() * 100, 2)
    )

    print("\n===# UPSELL #===")

    print(
        "Clientes com upsell:",
        df_accounts["has_upsell"].sum()
    )

    print(
        "Proporção com upsell (%):",
        round(df_accounts["has_upsell"].mean() * 100, 2)
    )

    print("\nQuantidade de planos adicionais:")

    print(
        df_accounts["additional_plans_count"]
        .value_counts()
        .sort_index()
    )

    print("\n===# CHURN X UPSELL #===")

    print(
        pd.crosstab(
            df_accounts["is_churned"],
            df_accounts["has_upsell"],
            margins=True
        )
    )

    # Exportar camada Silver

    SILVER_DIR.mkdir(parents=True, exist_ok=True)

    df_accounts.to_excel(
        SILVER_DIR / "accounts_transformed.xlsx",
        index=False
    )

    print("\nArquivo exportado com sucesso!")