import pandas as pd
from pathlib import Path


ROOT_DIR = Path(__file__).resolve().parent.parent

SILVER_DIR = ROOT_DIR / "data" / "silver"
GOLD_DIR = ROOT_DIR / "data" / "gold"


STAGE_PROBABILITY = {
    "qualificacao": 0.10,
    "apresentacao": 0.30,
    "proposta": 0.50,
    "negociacao": 0.70,
    "fechamento": 0.90
}

# ----------

def load_deals():

    return pd.read_excel(
        SILVER_DIR / "deals_transformed_preview.xlsx"
    )


def summarize_forecast(df, group_columns):

    summary = df.groupby(
        group_columns,
        dropna=False
    ).agg(
        open_deals=("deal_id", "count"),

        eligible_deals=("is_forecast_eligible", "sum"),

        calculable_deals=("forecast_original_usd", "count"),

        pipeline_original_usd=(
            "value",
            lambda x: x.sum(min_count=1)
        ),

        pipeline_eligible_usd=(
            "pipeline_eligible_usd", "sum"
        ),

        forecast_original_usd=(
            "forecast_original_usd",
            lambda x: x.sum(min_count=1)
        ),

        forecast_eligible_usd=(
            "forecast_eligible_usd", "sum"
        )

    ).reset_index()

    summary["forecast_impact_usd"] = (
        summary["forecast_original_usd"] -
        summary["forecast_eligible_usd"]
    )

    return summary


def build_forecast_bridge(df, rules):

    remaining = df.copy()

    results = []

    # Registrar cenário inicial
    results.append({
        "rule": "cenario_inicial",
        "removed_deals": 0,
        "remaining_deals": len(remaining),
        "unknown_value_removed": 0,
        "unknown_forecast_removed": 0,
        "pipeline_impact_usd": 0,
        "forecast_impact_usd": 0,
        "pipeline_remaining_usd": remaining["value"].sum(),
        "forecast_remaining_usd": remaining["forecast_original_usd"].sum()
    })

    # Aplicar as regras sequencialmente
    for rule, flag in rules:

        removed = remaining.loc[
            remaining[flag]
        ].copy()

        remaining = remaining.loc[
            ~remaining[flag]
        ].copy()

        results.append({
            "rule": rule,
            "removed_deals": len(removed),
            "remaining_deals": len(remaining),

            "unknown_value_removed":
                removed["value"].isna().sum(),

            "unknown_forecast_removed":
                removed["forecast_original_usd"].isna().sum(),

            "pipeline_impact_usd":
                -removed["value"].sum(),

            "forecast_impact_usd":
                -removed["forecast_original_usd"].sum(),

            "pipeline_remaining_usd":
                remaining["value"].sum(),

            "forecast_remaining_usd":
                remaining["forecast_original_usd"].sum()
        })

    return pd.DataFrame(results)


# ----------

if __name__ == "__main__":

    df_deals = load_deals()

    print("Negócios carregados:", len(df_deals))

    # Selecionar somente negócios abertos

    df_open = df_deals.loc[
        df_deals["status"] == "open"
    ].copy()

    print("Negócios abertos:", len(df_open))

    # Atribuir probabilidades por etapa

    df_open["probability"] = (
        df_open["stage"].map(STAGE_PROBABILITY)
    )

    # Calcular forecast ponderado original

    df_open["forecast_original_usd"] = (
        df_open["value"] * df_open["probability"]
    )

    # Calcular forecast ponderado elegível

    df_open["forecast_eligible_usd"] = (
        df_open["forecast_original_usd"].where(
            df_open["is_forecast_eligible"]
        )
    )

    # Selecionar negócios elegíveis

    df_eligible = df_open.loc[
        df_open["is_forecast_eligible"]
    ]

    # Pipeline bruto

    pipeline_original = df_open["value"].sum(
        min_count=1
    )

    pipeline_eligible = df_eligible["value"].sum(
        min_count=1
    )

    # Forecast ponderado

    forecast_original = df_open[
        "forecast_original_usd"
    ].sum(min_count=1)

    forecast_eligible = df_open[
        "forecast_eligible_usd"
    ].sum(min_count=1)

    # Impacto líquido das decisões de elegibilidade

    forecast_impact = (
        forecast_original - forecast_eligible
    )

    forecast_impact_pct = (
        forecast_impact / forecast_original * 100
        if pd.notna(forecast_original)
        and forecast_original != 0
        else float("nan")
    )

    print("\n===# PIPELINE E FORECAST #===")

    print("Negócios abertos:", len(df_open))

    print("Negócios elegíveis:", len(df_eligible))

    print(
        "Negócios com forecast calculável:",
        df_open["forecast_original_usd"].notna().sum()
    )

    print(f"\nPipeline original (USD): {pipeline_original:,.2f}")

    print(f"Pipeline elegível (USD): {pipeline_eligible:,.2f}")

    print(f"\nForecast original (USD): {forecast_original:,.2f}")

    print(f"Forecast elegível (USD): {forecast_eligible:,.2f}")

    print(f"\nImpacto no forecast (USD): {forecast_impact:,.2f}")

    print(f"Impacto percentual: {forecast_impact_pct:.2f}%")


    # Preparar dimensões analíticas

    df_open["pipeline_eligible_usd"] = (
        df_open["value"].where(
            df_open["is_forecast_eligible"], 0
        )
    )

    close_dates = pd.to_datetime(
        df_open["close_date"],
        format="%Y-%m-%d"
    )

    df_open["close_month"] = (
        close_dates.dt.strftime("%Y-%m")
        .fillna("sem_data")
    )

    df_open["stage_group"] = (
        df_open["stage"].fillna("sem_etapa")
    )

        # Forecast por etapa

    df_by_stage = summarize_forecast(
        df_open, ["stage_group"]
    )

    # Forecast por time

    df_by_team = summarize_forecast(
        df_open, ["team"]
    )

    # Forecast por mês

    df_by_month = summarize_forecast(
        df_open, ["close_month"]
    )

    # Forecast por time e etapa

    df_by_team_stage = summarize_forecast(
        df_open, ["team", "stage_group"]
    )

    print("\n===# FORECAST POR ETAPA #===")
    print(df_by_stage.to_string(index=False))

    print("\n===# FORECAST POR TIME #===")
    print(df_by_team.to_string(index=False))

    print("\n===# FORECAST POR MÊS #===")
    print(df_by_month.to_string(index=False))

    print("\n===# FORECAST POR TIME E ETAPA #===")
    print(df_by_team_stage.to_string(index=False))

        # Recuperar duplicidades removidas na Silver

    df_quality_log = pd.read_excel(
        SILVER_DIR / "deals_quality_log.xlsx",
        sheet_name="Detalhes"
    )

    df_duplicate_log = df_quality_log.loc[
        df_quality_log["rule"] == "remocao_duplicidade",
        ["deal_id"]
    ]

    # Recuperar somente duplicidades de negócios abertos

    df_open_duplicates = df_open.merge(
        df_duplicate_log,
        on="deal_id",
        how="inner",
        validate="one_to_many"
    )

    print("\n===# IMPACTO DAS DUPLICIDADES #===")

    print(
        "Duplicatas de negócios abertos:",
        len(df_open_duplicates)
    )

    print(
        "Pipeline duplicado conhecido (USD):",
        df_open_duplicates["value"].sum()
    )

    print(
        "Forecast duplicado conhecido (USD):",
        df_open_duplicates["forecast_original_usd"].sum()
    )

    # Reconstruir cenário anterior à deduplicação

    df_before_dedup = pd.concat(
        [
            df_open.assign(is_duplicate=False),

            df_open_duplicates.assign(is_duplicate=True)
        ],
        ignore_index=True
    )

    print(
        "\nNegócios abertos antes da deduplicação:",
        len(df_before_dedup)
    )

    # Ordem de aplicação das regras

    bridge_rules = [
        ("duplicidades", "is_duplicate"),
        ("valor_nulo", "is_value_missing"),
        ("valor_zero", "is_value_zero"),
        ("valor_negativo", "is_value_negative"),
        ("etapa_ausente", "is_stage_missing"),
        ("etapa_invalida", "is_stage_invalid"),
        ("data_ausente", "is_close_date_missing"),
        ("vencidos", "is_overdue"),
        ("outliers_extremos", "is_extreme_outlier")
    ]

    # Construir reconciliação financeira

    df_bridge = build_forecast_bridge(
        df_before_dedup,
        bridge_rules
    )

    print("\n===# FORECAST BRIDGE #===")

    print(df_bridge.to_string(index=False))

    # Validar reconciliação financeira

    final_row = df_bridge.iloc[-1]

    assert final_row["remaining_deals"] == len(df_eligible)

    assert abs(
        final_row["pipeline_remaining_usd"] -
        pipeline_eligible
    ) < 0.01

    assert abs(
        final_row["forecast_remaining_usd"] -
        forecast_eligible
    ) < 0.01

    print("\n[OK] Reconciliação financeira validada.")

    # Consolidar indicadores gerais

    df_summary = pd.DataFrame([{
        "open_deals": len(df_open),

        "eligible_deals": len(df_eligible),

        "not_eligible_deals":
            len(df_open) - len(df_eligible),

        "calculable_deals":
            df_open["forecast_original_usd"].notna().sum(),

        "pipeline_original_usd": pipeline_original,

        "pipeline_eligible_usd": pipeline_eligible,

        "forecast_original_usd": forecast_original,

        "forecast_eligible_usd": forecast_eligible,

        "forecast_impact_usd": forecast_impact,

        "forecast_impact_pct": forecast_impact_pct
    }])

    # Exportar camada Gold

    print("\n===# EXPORTAÇÃO GOLD #===")

    GOLD_DIR.mkdir(parents=True, exist_ok=True)

    output_file = GOLD_DIR / "deals_forecast.xlsx"

    with pd.ExcelWriter(output_file) as writer:

        df_open.to_excel(
            writer,
            sheet_name="Deals",
            index=False
        )

        df_summary.to_excel(
            writer,
            sheet_name="Summary",
            index=False
        )

        df_by_stage.to_excel(
            writer,
            sheet_name="By Stage",
            index=False
        )

        df_by_team.to_excel(
            writer,
            sheet_name="By Team",
            index=False
        )

        df_by_month.to_excel(
            writer,
            sheet_name="By Month",
            index=False
        )

        df_by_team_stage.to_excel(
            writer,
            sheet_name="By Team Stage",
            index=False
        )

        df_bridge.to_excel(
            writer,
            sheet_name="Forecast Bridge",
            index=False
        )

    print("Arquivo exportado com sucesso!")
    print(output_file)