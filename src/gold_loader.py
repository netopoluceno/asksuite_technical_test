import os
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile

import requests
import pandas as pd
import streamlit as st

from dotenv import load_dotenv


BASE_DIR = Path(__file__).resolve().parents[1]
GOLD_DIR = BASE_DIR / "data" / "gold"

load_dotenv(BASE_DIR / ".env")


@st.cache_data(ttl=300, show_spinner=False)
def download_gold():

    repo = os.getenv("GITHUB_REPO")
    token = os.getenv("GITHUB_ARTIFACT_TOKEN")

    if not repo or not token:
        raise RuntimeError("Credenciais do GitHub não configuradas.")

    base_url = f"https://api.github.com/repos/{repo}"

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json"
    }

    # Localiza a última execução bem-sucedida
    response = requests.get(
        f"{base_url}/actions/workflows/revops_pipeline.yml/runs",
        headers=headers,
        params={
            "status": "success",
            "branch": "main",
            "per_page": 1
        },
        timeout=30
    )

    response.raise_for_status()

    runs = response.json()["workflow_runs"]

    if not runs:
        raise RuntimeError("Nenhuma execução bem-sucedida encontrada.")

    run_id = runs[0]["id"]

    # Localiza os artifacts da execução
    response = requests.get(
        f"{base_url}/actions/runs/{run_id}/artifacts",
        headers=headers,
        timeout=30
    )

    response.raise_for_status()

    artifacts = response.json()["artifacts"]

    artifact = next(
        (
            item for item in artifacts
            if item["name"] == "revops-gold"
            and not item["expired"]
        ),
        None
    )

    if artifact is None:
        raise RuntimeError("Artifact revops-gold não encontrado.")

    # Download do arquivo ZIP
    response = requests.get(
        f"{base_url}/actions/artifacts/{artifact['id']}/zip",
        headers=headers,
        timeout=60
    )

    response.raise_for_status()

    return response.content, artifact["created_at"]


def load_gold(filename, sheet_name):

    source = os.getenv("GOLD_SOURCE", "local")

    if source == "local":
        return pd.read_excel(
            GOLD_DIR / filename,
            sheet_name=sheet_name
        )

    if source != "github":
        raise ValueError("Fonte Gold inválida.")

    zip_content, _ = download_gold()

    with ZipFile(BytesIO(zip_content)) as archive:

        with archive.open(filename) as file:

            return pd.read_excel(
                BytesIO(file.read()),
                sheet_name=sheet_name
            )

def show_gold_status():

    source = os.getenv("GOLD_SOURCE", "local")

    if source == "github":

        _, created_at = download_gold()

        updated_at = (
            pd.Timestamp(created_at)
            .tz_convert("America/Sao_Paulo")
        )

        st.sidebar.caption(
            "Fonte: GitHub Actions"
        )

        st.sidebar.caption(
            "Dados atualizados em: "
            + updated_at.strftime("%d/%m/%Y às %H:%M")
            + " (BRT)"
        )

        st.sidebar.caption(
            "Atualização programada: semanal"
        )

    else:

        st.sidebar.caption("Fonte: arquivos Gold locais")