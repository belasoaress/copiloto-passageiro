"""Envia o corpus ao S3 e sincroniza a Knowledge Base. Usa a AWS e gera custo (centavos).

Uso: python scripts/ingest.py --config B_por_artigo --bucket NOME --kb ID --data-source ID
"""

from __future__ import annotations

import argparse
import time
from pathlib import Path

import boto3
import yaml

RAIZ = Path(__file__).resolve().parents[1]
PASTAS = {"fixo": "inteiro", "artigo": "artigos"}
ESPERA_MAXIMA_S = 1800


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    for nome in ("--config", "--bucket", "--kb", "--data-source"):
        ap.add_argument(nome, required=True)
    args = ap.parse_args()
    cfg = yaml.safe_load((RAIZ / "configs.yaml").read_text(encoding="utf-8"))
    pasta = PASTAS[cfg["configs"][args.config]["corte_local"]]

    s3 = boto3.client("s3", region_name=cfg["regiao"])
    arquivos = sorted((RAIZ / "corpus/txt" / pasta).iterdir())
    if not arquivos:
        raise SystemExit("corpus vazio: rode corpus/fetch.py e corpus/split_artigos.py")
    for arq in arquivos:
        s3.upload_file(str(arq), args.bucket, f"{pasta}/{arq.name}")
    print(f"{len(arquivos)} arquivos enviados para {pasta}/")

    agente = boto3.client("bedrock-agent", region_name=cfg["regiao"])
    alvo = {"knowledgeBaseId": args.kb, "dataSourceId": args.data_source}
    job = agente.start_ingestion_job(**alvo)["ingestionJob"]
    limite = time.monotonic() + ESPERA_MAXIMA_S
    while job["status"] not in ("COMPLETE", "FAILED", "STOPPED"):
        if time.monotonic() > limite:
            raise SystemExit(f"a ingestão passou de {ESPERA_MAXIMA_S} s: {job['status']}")
        time.sleep(10)
        job = agente.get_ingestion_job(**alvo, ingestionJobId=job["ingestionJobId"])["ingestionJob"]
    print(job["status"], job.get("statistics", {}))
    falhas = job.get("statistics", {}).get("numberOfDocumentsFailed", 0)
    return 0 if job["status"] == "COMPLETE" and not falhas else 1


if __name__ == "__main__":
    raise SystemExit(main())
