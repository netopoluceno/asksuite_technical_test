import os
import requests
import pandas as pd

from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_URL = os.getenv("API_BASE_URL")
USER = os.getenv("API_USER")
PASSWORD = os.getenv("API_PASSWORD")

ROOT_DIR = Path(__file__).resolve().parent.parent
BRONZE_DIR = ROOT_DIR / "data" / "bronze"
BRONZE_DIR.mkdir(parents=True, exist_ok=True)

def fetch_endpoint(endpoint):

    url = f"{BASE_URL.rstrip('/')}/{endpoint}"

    response = requests.get(
        url,
        auth=(USER, PASSWORD),
        timeout=30
    )

    response.raise_for_status()

    payload = response.json()

    if payload["count"] != len(payload["data"]):
        raise ValueError(
            f"Inconsistência na quantidade de registros: {endpoint}"
        )

    return response, payload

def extract_data(endpoint):

    response, payload = fetch_endpoint(endpoint)

    # Salvar JSON original
    json_path = BRONZE_DIR / f"{endpoint}.json"

    json_path.write_bytes(response.content)

    # Converter para estrutura tabular
    df = pd.DataFrame(payload["data"])

    # Salvar Excel
    excel_path = BRONZE_DIR / f"{endpoint}.xlsx"

    df.to_excel(excel_path, index=False)

    print(f"[OK] {endpoint}: {len(df)} registros extraídos.")

    return df

if __name__ == "__main__":

    deals = extract_data("deals")
    nps = extract_data("nps")
    accounts = extract_data("accounts")

    print("Deals:", deals.shape)
    print("NPS:", nps.shape)
    print("Accounts:", accounts.shape)