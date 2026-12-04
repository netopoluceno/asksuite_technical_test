import json
import pandas as pd
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent

BRONZE_DIR = ROOT_DIR / "data" / "bronze"
SILVER_DIR = ROOT_DIR / "data" / "silver"


# -------

def load_nps():

    with open(
        BRONZE_DIR / "nps.json",
        encoding="utf-8"
    ) as file:

        payload = json.load(file)

    return pd.DataFrame(payload["data"])


def transform_nps(df_raw):

    df_nps = df_raw.copy()

    # Remover duplicidades exatas
    df_nps = df_nps.drop_duplicates(
        keep="first"
    ).copy()

    # Validar a chave de resposta
    if (
        df_nps["response_id"].isna().any() or
        df_nps["response_id"].duplicated().any()
    ):
        raise ValueError(
            "Existem response_id ausentes ou duplicados."
        )

    # Normalizar os perfis
    df_nps["userRole"] = (
        df_nps["userRole"]
        .str.split()
        .str.join(" ")
        .str.lower()
    )

    # Normalizar as datas
    df_nps["date"] = pd.to_datetime(
        df_nps["date"],
        format="ISO8601",
        errors="coerce",
        utc=True
    ).dt.tz_localize(None).dt.normalize()

    # Validar as datas
    df_nps["is_date_valid"] = (
        df_nps["date"].notna()
    )

    # Converter as notas para número
    df_nps["score"] = pd.to_numeric(
        df_nps["score"],
        errors="coerce"
    )

    # Validar as notas
    df_nps["is_score_valid"] = (
        df_nps["score"].notna() &
        df_nps["score"].between(0, 10) &
        (df_nps["score"] % 1 == 0)
    )

    return df_nps

if __name__ == "__main__":

    df_raw = load_nps()

    df_nps = transform_nps(df_raw)

    print("\n===# TRATAMENTO NPS #===")

    print("Registros originais:", len(df_raw))

    print(
        "Duplicidades removidas:",
        len(df_raw) - len(df_nps)
    )

    print("Respostas únicas:", len(df_nps))

    print(
        "Clientes distintos:",
        df_nps["account_id"].nunique()
    )

    print("\n===# PERFIS DE USUÁRIOS #===")

    print("Categorias originais:", df_raw["userRole"].nunique())

    print("Categorias tratadas:", df_nps["userRole"].nunique())

    print(df_nps["userRole"].value_counts())

    print("\n===# QUALIDADE DAS DATAS #===")

    print("Datas válidas:", df_nps["is_date_valid"].sum())

    print("Datas inválidas:", (~df_nps["is_date_valid"]).sum())

    print("Primeira resposta:", df_nps["date"].min())

    print("Última resposta:", df_nps["date"].max())

    print("\n===# QUALIDADE DAS NOTAS #===")

    print("Notas válidas:", df_nps["is_score_valid"].sum())

    print("Notas inválidas:", (~df_nps["is_score_valid"]).sum())

    # Exportar camada Silver

    SILVER_DIR.mkdir(parents=True, exist_ok=True)

    df_nps.to_excel(
        SILVER_DIR / "nps_transformed.xlsx",
        index=False
    )

    print("\nArquivo exportado com sucesso!")