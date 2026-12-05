import pandas as pd
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent

SILVER_DIR = ROOT_DIR / "data" / "silver"
GOLD_DIR = ROOT_DIR / "data" / "gold"

#------------

def load_nps():

    return pd.read_excel(
        SILVER_DIR / "nps_transformed.xlsx"
    )

def prepare_nps(df):

    df = df.loc[
        df["is_score_valid"] &
        df["is_date_valid"]
    ].copy()

    df["date"] = pd.to_datetime(df["date"])

    # Dimensões temporais
    df["month"] = df["date"].dt.strftime("%Y-%m")

    df["quarter"] = (
        df["date"].dt.to_period("Q").astype(str)
    )

    # Classificação das respostas
    df["is_detractor"] = df["score"].between(0, 6)

    df["is_passive"] = df["score"].between(7, 8)

    df["is_promoter"] = df["score"].between(9, 10)

    return df

def summarize_nps(df, group_columns=None):

    df = df.copy()

    # Permitir o cálculo geral sem agrupamento específico
    if group_columns is None:

        df["scope"] = "overall"
        group_columns = ["scope"]

    summary = df.groupby(
        group_columns,
        dropna=False
    ).agg(

        responses=("response_id", "count"),

        accounts=("account_id", "nunique"),

        detractors=("is_detractor", "sum"),

        passives=("is_passive", "sum"),

        promoters=("is_promoter", "sum"),

        average_score=("score", "mean")

    ).reset_index()

    # Calcular as proporções

    summary["detractors_pct"] = (
        summary["detractors"] / summary["responses"] * 100
    )

    summary["passives_pct"] = (
        summary["passives"] / summary["responses"] * 100
    )

    summary["promoters_pct"] = (
        summary["promoters"] / summary["responses"] * 100
    )

    # Calcular o NPS

    summary["nps"] = (
        summary["promoters_pct"] -
        summary["detractors_pct"]
    )

    return summary


if __name__ == "__main__":

    df_nps = load_nps()

    df_valid = prepare_nps(df_nps)

    print("Respostas carregadas:", len(df_nps))
    print("Respostas válidas:", len(df_valid))

    # NPS geral
    df_summary = summarize_nps(df_valid)

    # NPS mensal
    df_by_month = summarize_nps(
        df_valid, ["month"]
    )

    # NPS trimestral
    df_by_quarter = summarize_nps(
        df_valid, ["quarter"]
    )

    # NPS por perfil de usuário
    df_by_role = summarize_nps(
        df_valid, ["userRole"]
    )

    # NPS mensal por perfil
    df_by_month_role = summarize_nps(
        df_valid, ["month", "userRole"]
    )

    # NPS trimestral por perfil
    df_by_quarter_role = summarize_nps(
        df_valid, ["quarter", "userRole"]
    )

    print("\n===# NPS GERAL #===")
    print(df_summary.round(2).to_string(index=False))

    print("\n===# NPS MENSAL #===")
    print(df_by_month.round(2).to_string(index=False))

    print("\n===# NPS TRIMESTRAL #===")
    print(df_by_quarter.round(2).to_string(index=False))

    print("\n===# NPS POR PERFIL #===")
    print(df_by_role.round(2).to_string(index=False))

    print("\n===# NPS MENSAL POR PERFIL #===")
    print(df_by_month_role.round(2).to_string(index=False))

    print("\n===# NPS TRIMESTRAL POR PERFIL #===")
    print(df_by_quarter_role.round(2).to_string(index=False))

    # Exportar camada Gold

    print("\n===# EXPORTAÇÃO GOLD #===")

    GOLD_DIR.mkdir(parents=True, exist_ok=True)

    output_file = GOLD_DIR / "nps_analysis.xlsx"

    with pd.ExcelWriter(output_file) as writer:

        df_valid.to_excel(
            writer,
            sheet_name="Responses",
            index=False
        )

        df_summary.to_excel(
            writer,
            sheet_name="Summary",
            index=False
        )

        df_by_month.to_excel(
            writer,
            sheet_name="By Month",
            index=False
        )

        df_by_quarter.to_excel(
            writer,
            sheet_name="By Quarter",
            index=False
        )

        df_by_role.to_excel(
            writer,
            sheet_name="By Role",
            index=False
        )

        df_by_month_role.to_excel(
            writer,
            sheet_name="By Month Role",
            index=False
        )

        df_by_quarter_role.to_excel(
            writer,
            sheet_name="By Quarter Role",
            index=False
        )

    print("Arquivo exportado com sucesso!")
    print(output_file)