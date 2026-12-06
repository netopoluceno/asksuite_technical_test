import logging
import subprocess
import sys
import time
import os

from pathlib import Path
from datetime import datetime


BASE_DIR = Path(__file__).resolve().parent
SRC_DIR = BASE_DIR / "src"
LOG_DIR = BASE_DIR / "logs"


PIPELINE_STEPS = [
    "extract.py",
    "transform_deals.py",
    "transform_nps.py",
    "transform_accounts.py",
    "forecast_deals.py",
    "nps_analysis.py",
    "accounts_analysis.py",
    "integrated_forecast.py"
]


def setup_logging():

    LOG_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    log_path = LOG_DIR / f"pipeline_{timestamp}.log"

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
        handlers=[
            logging.FileHandler(log_path, encoding="utf-8"),
            logging.StreamHandler(sys.stdout)
        ],
        force=True
    )

    return log_path


def validate_outputs(start_timestamp):

    gold_dir = BASE_DIR / "data" / "gold"

    expected_files = [
        "deals_forecast.xlsx",
        "nps_analysis.xlsx",
        "accounts_analysis.xlsx",
        "integrated_forecast.xlsx"
    ]

    logging.info("===# VALIDAÇÃO DAS SAÍDAS #===")

    for filename in expected_files:

        file_path = gold_dir / filename

        if not file_path.exists():
            logging.error(f"Arquivo ausente: {filename}")
            return False

        if file_path.stat().st_size == 0:
            logging.error(f"Arquivo vazio: {filename}")
            return False

        if file_path.stat().st_mtime < start_timestamp:
            logging.error(f"Arquivo não atualizado: {filename}")
            return False

        logging.info(f"[OK] {filename}")

    return True


def run_pipeline():

    log_path = setup_logging()

    pipeline_start = time.perf_counter()
    start_timestamp = time.time()

    logging.info("===# INÍCIO DO PIPELINE REVOPS #===")

    for index, script in enumerate(PIPELINE_STEPS, start=1):

        script_path = SRC_DIR / script
        step_start = time.perf_counter()

        logging.info(
            f"[{index}/{len(PIPELINE_STEPS)}] Executando {script}"
        )

        result = subprocess.run(
            [sys.executable, "-u", str(script_path)],
            cwd=BASE_DIR,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env={
                **os.environ,
                "PYTHONIOENCODING": "utf-8"
            }
        )

        if result.stdout:
            logging.info(f"\n{result.stdout.strip()}")

        if result.returncode != 0:
            logging.error(f"Falha na execução de {script}")
            logging.error(f"Código de saída: {result.returncode}")
            logging.error("Pipeline interrompido.")

            return 1

        elapsed = time.perf_counter() - step_start

        logging.info(
            f"[OK] {script} concluído em {elapsed:.2f}s"
        )

    if not validate_outputs(start_timestamp):
        logging.error("Falha na validação das saídas.")
        return 1

    total_elapsed = time.perf_counter() - pipeline_start

    logging.info("===# RESUMO DA EXECUÇÃO #===")
    logging.info(f"Etapas concluídas: {len(PIPELINE_STEPS)}")
    logging.info(f"Tempo total: {total_elapsed:.2f}s")
    logging.info("Pipeline executado com sucesso!")
    logging.info(f"Log disponível em: {log_path}")

    return 0


if __name__ == "__main__":
    sys.exit(run_pipeline())