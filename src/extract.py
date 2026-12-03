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

def extract_data(endpoint):

    url = f"{BASE_URL}/{endpoint}"

    response = requests.get(
        url,
        auth=(USER, PASSWORD),
        timeout=30
    )

    response.raise_for_status()
    payload = response.json()

    #Validação da quantidade de registros
    if payload["count"] != len(payload["data"]):
        raise ValueError(
            f"Inconsistência na quantidade de registros: {endpoint}"
        )

    #Armazenamento dos dados brutos
    file_path = BRONZE_DIR / f"{endpoint}.json"
    file_path.write_bytes(response.content)

    print(f"[OK] {endpoint}: {payload['count']} registros extraídos.")

    df = pd.DataFrame(payload["data"])

    return df

if __name__ == "__main__":

    deals = extract_data("deals")
    nps = extract_data("nps")
    accounts = extract_data("accounts")

    print("Deals:", deals.shape)
    print("NPS:", nps.shape)
    print("Accounts:", accounts.shape)