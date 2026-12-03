import re
import json
import pandas as pd
import unicodedata
from pathlib import Path
from datetime import datetime

# ==========
# CONFIGS
# ==========

ROOT_DIR = Path(__file__).resolve().parent.parent

BRONZE_DIR = ROOT_DIR / "data" / "bronze"
SILVER_DIR = ROOT_DIR / "data" / "silver"

CATEGORICAL_COLUMNS = [
    "owner",
    "team",
    "language",
    "stage",
    "status",
    "deal_type"
]

REFERENCE_DATE = pd.Timestamp("2026-10-30")

# =============
# DICIONÁRIOS
# =============

CATEGORY_MAPPING = {
    "owner": {
        "emma clarkk": "emma clarke",
        "hugo paredee": "hugo paredes",
        "ana souzz": "ana souza",
        "daniel stonn": "daniel stone",
        "ines duartt": "ines duarte",
        "bruno limm": "bruno lima"
    },
    "team": {
        "br": "BR",
        "brasil": "BR",
        "emea": "EMEA",
        "latam": "LATAM"
    },
    "language": {
        "en": "EN",
        "english": "EN",
        "en-us": "EN",
        "pt": "PT-BR",
        "pt-br": "PT-BR",
        "portugues": "PT-BR",
        "es": "ES",
        "espanol": "ES",
        "es-419": "ES"
    },
    "status": {
        "aberto": "open",
        "ganho": "won",
        "perdido": "lost"
    }
}

# ===========================
# REGRA PARA LANGUAGE E DATE
# ============================

REGIONAL_LANGUAGE_MAPPING = {
    "BR": "PT-BR",
    "EMEA": "EN",
    "LATAM": "ES"
}


REGIONAL_DATE_MAPPING = {
    "BR": "%d/%m/%Y",
    "LATAM": "%d/%m/%Y",
    "EMEA": "%m/%d/%Y"
}

# =====================
# CATEGORIAS VÁLIDAS
# =====================

VALID_CATEGORIES = {
    "owner": [
        "ana souza",
        "bruno lima",
        "carla mendes",
        "daniel stone",
        "emma clarke",
        "felix weber",
        "gabriela ortiz",
        "hugo paredes",
        "ines duarte"
    ],
    "team": ["BR", "EMEA", "LATAM"],
    "language": ["PT-BR", "EN", "ES"],
    "stage": [
        "qualificacao",
        "apresentacao",
        "proposta",
        "negociacao",
        "fechamento"
    ],
    "status": ["open", "won", "lost"],
    "deal_type": ["new", "upsell"]
}


# ========================
# CARREGAMENTO DOS DADOS
# ========================

def load_deals():

    with open(
        BRONZE_DIR / "deals.json",
        encoding="utf-8"
    ) as file:
        payload = json.load(file)

    return pd.DataFrame(payload["data"])


# =======================
# NORMALIZAÇÃO TEXTUAL
# =======================

def normalize_text(value):

    if pd.isna(value):
        return value

    # Remove espaços excedentes
    value = " ".join(value.split())

    # Converte para minúsculas
    value = value.lower()

    # Remove acentos
    value = unicodedata.normalize("NFKD", value)

    value = "".join(
        char for char in value
        if not unicodedata.combining(char)
    )

    return value


# =====================
# NORMALIZAÇÃO DE DATAS
# =====================

def normalize_date(value, team):

    # Preservar valores nulos
    if pd.isna(value):
        return value, "missing"

    value = str(value).strip()

    # Formato ISO
    if "-" in value:

        date_format = "%Y-%m-%d"
        classification = "ISO"

    # Formatos com barras
    elif "/" in value:

        first, second, year = map(int, value.split("/"))

        if first > 12 and 1 <= second <= 12:

            date_format = "%d/%m/%Y"
            classification = "BR"

        elif second > 12 and 1 <= first <= 12:

            date_format = "%m/%d/%Y"
            classification = "US"

        elif 1 <= first <= 12 and 1 <= second <= 12:

            if first == second:

                date_format = "%d/%m/%Y"
                classification = "same_day_month"

            else:

                date_format = REGIONAL_DATE_MAPPING[team]
                classification = "ambiguous"

        else:

            raise ValueError(f"Data inválida: {value}")

    else:

        raise ValueError(f"Formato desconhecido: {value}")

    # Converter para o formato ISO
    normalized = datetime.strptime(
        value, date_format
    ).strftime("%Y-%m-%d")

    return normalized, classification


# =======================
# NORMALIZAÇÃO DE VALORES
# ========================

def normalize_value(value):

    # Preservar valores nulos
    if pd.isna(value):
        return value

    # Preservar valores já numéricos
    if isinstance(value, (int, float)):
        return float(value)

    # Remover símbolo monetário e espaços
    value = str(value).strip()
    value = value.removeprefix("$").strip()

    # Formato brasileiro: 3.295.000,00
    if re.fullmatch(r"-?\d{1,3}(\.\d{3})+,\d{2}", value):

        value = value.replace(".", "").replace(",", ".")

    # Formato americano: 73,550.00
    elif re.fullmatch(r"-?\d{1,3}(,\d{3})+\.\d{2}", value):

        value = value.replace(",", "")

    # Formato decimal brasileiro: 4500,00
    elif re.fullmatch(r"-?\d+,\d{2}", value):

        value = value.replace(",", ".")

    # Formato numérico simples: 15050 ou 15050.00
    elif re.fullmatch(r"-?\d+(\.\d{1,2})?", value):

        pass

    else:
        raise ValueError(f"Formato monetário desconhecido: {value}")

    return float(value)


# =========================
# REGISTRO DE ALTERAÇÕES
# ==========================

def log_changes(
    df_raw, original, corrected, column, rule, quality_log
):

    # Comparar valores, considerando nulos equivalentes
    equal = original.eq(corrected) | (
        original.isna() & corrected.isna()
    )

    changed = ~equal.fillna(False)

    # Registrar cada alteração
    for index in original.index[changed]:

        quality_log.append({
            "source_row": index,
            "deal_id": df_raw.at[index, "deal_id"],
            "rule": rule,
            "column": column,
            "original": repr(original.at[index]),
            "corrected": repr(corrected.at[index]),
            "raw_value": df_raw.at[index, "value"],
            "direct_value_impact_usd": 0
        })

    return int(changed.sum())


# ======================
# BLOCO PRINCIPAL
# =====================

if __name__ == "__main__":

    df_raw = load_deals()
    df_deals = df_raw.copy()

    quality_log = []

    # Data de referência definida no enunciado
    REFERENCE_DATE = pd.Timestamp("2026-10-30")

    print("Registros originais:", len(df_raw))

    # Normalização textual

    print("\n===# NORMALIZAÇÃO TEXTUAL #===")

    for column in CATEGORICAL_COLUMNS:

        original = df_deals[column].copy()

        df_deals[column] = original.apply(normalize_text)

        changes = log_changes(
            df_raw,
            original,
            df_deals[column],
            column,
            "normalizacao_textual",
            quality_log
        )

        print(f"{column}: {changes} alterações")

    # Mapeamento categórico

    print("\n===# MAPEAMENTO CATEGÓRICO #===")

    for column, mapping in CATEGORY_MAPPING.items():

        original = df_deals[column].copy()

        df_deals[column] = original.replace(mapping)

        changes = log_changes(
            df_raw,
            original,
            df_deals[column],
            column,
            "mapeamento_categorico",
            quality_log
        )

        print(f"{column}: {changes} alterações")

    # Validação das categorias

    print("\n===# VALIDAÇÃO DAS CATEGORIAS #===")

    for column, valid_values in VALID_CATEGORIES.items():

        invalid_mask = (
            df_deals[column].notna() &
            ~df_deals[column].isin(valid_values)
        )

        invalid_values = df_deals.loc[
            invalid_mask, column
        ].unique()

        if invalid_mask.any():

            print(f"[ALERTA] {column}: {invalid_values}")

        else:

            print(f"[OK] {column}: categorias válidas")

    # Regra de negócio regional

    print("\n===# REGRA DE NEGÓCIO REGIONAL #===")
    print("\nAntes da correção:")
    print(pd.crosstab(df_deals["team"], df_deals["language"]))

    original = df_deals["language"].copy()
    expected = df_deals["team"].map(REGIONAL_LANGUAGE_MAPPING)

    # Verificar se existem mercados desconhecidos
    if expected.isna().any():
        raise ValueError("Mercado desconhecido ou ausente na base.")

    # Corrigir os idiomas
    df_deals["language"] = expected

    # Registrar as alterações
    changes = log_changes(
        df_raw,
        original,
        df_deals["language"],
        "language",
        "correcao_idioma_regional",
        quality_log
    )

    print("\nQuantidade de violações corrigidas:", changes)
    print("\nDepois da correção:")
    print(pd.crosstab(df_deals["team"], df_deals["language"]))

    # Normalização de datas

    print("\n===# NORMALIZAÇÃO DE DATAS #===")

    original = df_deals["close_date"].copy()

    # Aplicar a função considerando data e mercado
    results = df_deals.apply(
        lambda row: normalize_date(
            row["close_date"],
            row["team"]
        ),
        axis=1
    )

    # Separar os dois retornos da função
    df_deals["close_date"] = results.apply(lambda x: x[0])
    df_deals["date_format"] = results.apply(lambda x: x[1])

    # Identificar datas ambíguas
    ambiguous = df_deals["date_format"] == "ambiguous"

    # Registrar normalizações comuns
    changes = log_changes(
        df_raw,
        original[~ambiguous],
        df_deals.loc[~ambiguous, "close_date"],
        "close_date",
        "normalizacao_data",
        quality_log
    )

    print("Datas normalizadas:", changes)

    # Registrar resoluções de datas ambíguas
    changes = log_changes(
        df_raw,
        original[ambiguous],
        df_deals.loc[ambiguous, "close_date"],
        "close_date",
        "resolucao_data_ambigua",
        quality_log
    )

    print("Datas ambíguas resolvidas:", changes)

    # Exibir os formatos encontrados
    print("\nFormatos originais por mercado:")

    print(
        pd.crosstab(
            df_deals["team"],
            df_deals["date_format"],
            margins=True
        )
    )

    # Normalização dos valores monetários

    print("\n===# NORMALIZAÇÃO MONETÁRIA #===")

    original = df_deals["value"].copy()

    df_deals["value"] = (
        original.apply(normalize_value).astype(float)
    )

    changes = log_changes(
        df_raw,
        original,
        df_deals["value"],
        "value",
        "normalizacao_monetaria",
        quality_log
    )

    print("Valores normalizados:", changes)

    print("\nEstatísticas financeiras (USD):")
    print(df_deals["value"].describe().round(2))

    # Diagnóstico dos valores monetários

    print("\n===# DIAGNÓSTICO FINANCEIRO #===")

    df_deals["is_value_missing"] = df_deals["value"].isna()

    df_deals["is_value_zero"] = df_deals["value"] == 0

    df_deals["is_value_negative"] = df_deals["value"] < 0

    print(
        "Valores nulos:",
        df_deals["is_value_missing"].sum()
    )

    print(
        "Valores zerados:",
        df_deals["is_value_zero"].sum()
    )

    print(
        "Valores negativos:",
        df_deals["is_value_negative"].sum()
    )

    # Contar registros com inconsistências monetárias antes da deduplicação

    financial_flags = [
        "is_value_missing",
        "is_value_zero",
        "is_value_negative"
    ]

    print(
        "\nRegistros com inconsistências monetárias:",
        df_deals[financial_flags].any(axis=1).sum()
    )

    # Remoção de duplicidades

    print("\n===# DUPLICIDADES #===")

    duplicate_mask = df_raw.duplicated(keep="first")

    duplicates = df_deals.loc[duplicate_mask].copy()

    print("Duplicidades identificadas:", len(duplicates))

    # Registrar as duplicidades no log
    for index, row in duplicates.iterrows():

        quality_log.append({
            "source_row": index,
            "deal_id": row["deal_id"],
            "rule": "remocao_duplicidade",
            "column": "deal_id",
            "original": repr(row["deal_id"]),
            "corrected": "Registro removido",
            "raw_value": df_raw.at[index, "value"],
            "direct_value_impact_usd": -row["value"]
        })

    # Remover duplicidades
    df_deals = df_deals.loc[~duplicate_mask].copy()

    print("Registros após deduplicação:", len(df_deals))

    print(
        "Valor bruto conhecido removido (USD):",
        duplicates["value"].sum()
    )

    print(
        "Duplicatas com valor desconhecido:",
        duplicates["value"].isna().sum()
    )

    # Validação da chave de negócio (única)

    conflicting_ids = df_deals["deal_id"].duplicated(
        keep=False
    )

    if conflicting_ids.any():

        print(df_deals.loc[conflicting_ids])

        raise ValueError(
            "Existem IDs duplicados com informações diferentes."
        )

    else:

        print("[OK] Todos os deal_id são únicos.")

    # Identificação de outliers

    print("\n===# OUTLIERS #===")

    positive_values = df_deals.loc[
        df_deals["value"] > 0, "value"
    ]

    # Calcular quartis
    q1 = positive_values.quantile(0.25)
    q3 = positive_values.quantile(0.75)

    iqr = q3 - q1

    # Definir limites
    upper_limit = q3 + 1.5 * iqr
    extreme_limit = q3 + 3 * iqr

    # Criar flags
    df_deals["is_outlier"] = (
        df_deals["value"] > upper_limit
    )

    df_deals["is_extreme_outlier"] = (
        df_deals["value"] > extreme_limit
    )

    print("Amostra:", len(positive_values))
    print("Q1:", q1)
    print("Q3:", q3)
    print("IQR:", iqr)

    print("Limite superior (USD):", upper_limit)
    print("Limite extremo (USD):", extreme_limit)

    print("Total de outliers:", df_deals["is_outlier"].sum())

    print(
        "Outliers extremos:",
        df_deals["is_extreme_outlier"].sum()
    )

    # Classificação dos valores

    df_deals["outlier_level"] = "normal"

    df_deals.loc[
        df_deals["is_outlier"],
        "outlier_level"
    ] = "outlier"

    df_deals.loc[
        df_deals["is_extreme_outlier"],
        "outlier_level"
    ] = "extreme"

    df_deals.loc[
        df_deals["value"].isna() |
        (df_deals["value"] <= 0),
        "outlier_level"
    ] = "not_applicable"

    print("\nClassificação dos valores:")
    print(df_deals["outlier_level"].value_counts())

    print("\nOutliers identificados:")

    print(
        df_deals.loc[
            df_deals["is_outlier"],
            [
                "deal_id",
                "team",
                "status",
                "stage",
                "value",
                "outlier_level"
            ]
        ].sort_values(
            "value", ascending=False
        ).to_string(index=False)
    )

    # Qualidade financeira

    print("\n===# QUALIDADE FINANCEIRA #===")

    close_dates = pd.to_datetime(
        df_deals["close_date"],
        format="%Y-%m-%d"
    )

    open_mask = df_deals["status"] == "open"

    # Etapa ausente
    df_deals["is_stage_missing"] = (
        df_deals["stage"].isna()
    )

    # Etapa desconhecida
    df_deals["is_stage_invalid"] = (
        df_deals["stage"].notna() &
        ~df_deals["stage"].isin(VALID_CATEGORIES["stage"])
    )

    # Data de fechamento ausente
    df_deals["is_close_date_missing"] = (
        close_dates.isna()
    )

    # Negócios abertos com data de fechamento anterior à referência
    df_deals["is_overdue"] = (
        open_mask &
        (close_dates < REFERENCE_DATE)
    )

    # Datas ambíguas já resolvidas
    df_deals["is_date_ambiguous"] = (
        df_deals["date_format"] == "ambiguous"
    )

    # Regras impeditivas para o forecast principal

    blocking_flags = [
        *financial_flags,
        "is_stage_missing",
        "is_stage_invalid",
        "is_close_date_missing",
        "is_overdue",
        "is_extreme_outlier"
    ]

    df_deals["is_forecast_eligible"] = (
        open_mask &
        ~df_deals[blocking_flags].any(axis=1)
    )

    # Diagnóstico do pipeline aberto

    df_open = df_deals.loc[open_mask]

    print("\nData de referência:", REFERENCE_DATE.strftime("%Y-%m-%d"))

    print("\nInconsistências no pipeline aberto:")
    print(df_open[blocking_flags].sum())

    print("\nTotal de negócios abertos:", len(df_open))

    print(
        "Negócios elegíveis:",
        df_open["is_forecast_eligible"].sum()
    )

    print(
        "Negócios não elegíveis:",
        (~df_open["is_forecast_eligible"]).sum()
    )

    print(
        "\nValor bruto conhecido do pipeline aberto (USD):",
        df_open["value"].sum(min_count=1)
    )

    print(
        "Valor bruto do pipeline elegível (USD):",
        df_open.loc[
            df_open["is_forecast_eligible"], "value"
        ].sum()
    )

    # Consolidar diagnóstico de qualidade após a deduplicação

    diagnostic_flags = [
        *blocking_flags,
        "is_outlier",
        "is_date_ambiguous"
    ]

    diagnostic_mask = df_deals[diagnostic_flags].any(axis=1)

    df_diagnostic = df_deals.loc[
        diagnostic_mask,
        [
            "deal_id",
            "account_id",
            "owner",
            "team",
            "deal_type",
            "status",
            "stage",
            "value",
            "close_date",
            "date_format",
            "outlier_level",
            *diagnostic_flags,
            "is_forecast_eligible"
        ]
    ].copy()

    df_diagnostic.insert(
        0, "source_row", df_diagnostic.index
    )

    print("\nDiagnóstico geral de qualidade:")
    print(df_deals[diagnostic_flags].sum())

    print(
        "\nRegistros únicos com inconsistências ou alertas:",
        len(df_diagnostic)
    )

    # Comparativo antes e depois

    print("\n===# COMPARATIVO #===")

    for column in CATEGORICAL_COLUMNS:

        before = df_raw[column].nunique()
        after = df_deals[column].nunique()

        print(f"{column}: {before} -> {after}")

    # Criar logs de qualidade

    df_log = pd.DataFrame(
        quality_log,
        columns=[
            "source_row",
            "deal_id",
            "rule",
            "column",
            "original",
            "corrected",
            "raw_value",
            "direct_value_impact_usd"
        ]
    )

    df_summary = df_log.groupby(
        ["rule", "column", "original", "corrected"],
        as_index=False
    ).agg(
        quantity=("deal_id", "size"),
        direct_value_impact_usd=(
            "direct_value_impact_usd",
            lambda values: values.sum(min_count=1)
        )
    )

    # Exportar arquivos

    SILVER_DIR.mkdir(parents=True, exist_ok=True)

    df_deals.to_excel(
        SILVER_DIR / "deals_transformed_preview.xlsx",
        index=False
    )

    with pd.ExcelWriter(
        SILVER_DIR / "deals_quality_log.xlsx"
    ) as writer:

        df_summary.to_excel(
            writer,
            sheet_name="Resumo",
            index=False
        )

        df_log.to_excel(
            writer,
            sheet_name="Detalhes",
            index=False
        )

        df_diagnostic.to_excel(
            writer,
            sheet_name="Diagnóstico",
            index=False
        )

    print("\n===# RESUMO FINAL #===")

    print("Registros após tratamento:", len(df_deals))
    print("Total de alterações:", len(df_log))
    print("Linhas afetadas:", df_log["source_row"].nunique())
    print("Deals únicos afetados:", df_log["deal_id"].nunique())

    print("\nArquivos exportados com sucesso!")

