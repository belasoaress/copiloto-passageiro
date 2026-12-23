"""Deixa o S3 igual ao corpus local e sincroniza a Knowledge Base. Usa a AWS e gera custo.

Uso: python scripts/ingest.py --config B_por_artigo --bucket NOME --kb ID --data-source ID \
         --max-usd 0.05
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

import boto3
import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ / "src")]

from copiloto.pricing import Precos, Uso  # noqa: E402

PASTAS = {"fixo": "inteiro", "artigo": "artigos"}
EMBEDDING = "amazon.titan-embed-text-v2:0"
ESPERA_MAXIMA_S = 1800


def listar(pasta: Path) -> list[Path]:
    arquivos = sorted(pasta.iterdir()) if pasta.is_dir() else []
    if not arquivos:
        raise SystemExit("corpus vazio: rode corpus/fetch.py e corpus/split_artigos.py")
    return arquivos


def pior_custo(arquivos: list[Path], precos: Precos) -> float:
    """Embedding do corpus inteiro, com 2 caracteres por token e 25% a mais pela sobreposição."""
    caracteres = sum(len(a.read_text(encoding="utf-8")) for a in arquivos if a.suffix == ".md")
    return precos.modelo(EMBEDDING, Uso(int(caracteres / 2 * 1.25), 0))


def espelhar(s3, bucket: str, pasta: str, arquivos: list[Path]) -> list[str]:
    """Envia os arquivos e apaga do S3 os que saíram do corpus. Devolve as chaves apagadas.

    Sem apagar, uma norma retirada continuaria respondendo com o texto antigo.
    """
    for arq in arquivos:
        s3.put_object(Bucket=bucket, Key=f"{pasta}/{arq.name}", Body=arq.read_bytes())
    atuais = {f"{pasta}/{a.name}" for a in arquivos}
    paginas = s3.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=f"{pasta}/")
    velhas = [o["Key"] for p in paginas for o in p.get("Contents", []) if o["Key"] not in atuais]
    for chave in velhas:
        s3.delete_object(Bucket=bucket, Key=chave)
    return velhas


def sincronizar(agente, kb: str, fonte: str, pausa_s: float = 10) -> bool:
    alvo = {"knowledgeBaseId": kb, "dataSourceId": fonte}
    job = agente.start_ingestion_job(**alvo)["ingestionJob"]
    limite = time.monotonic() + ESPERA_MAXIMA_S
    while job["status"] not in ("COMPLETE", "FAILED", "STOPPED"):
        if time.monotonic() > limite:
            raise SystemExit(f"a ingestão passou de {ESPERA_MAXIMA_S} s: {job['status']}")
        time.sleep(pausa_s)
        job = agente.get_ingestion_job(**alvo, ingestionJobId=job["ingestionJobId"])["ingestionJob"]
    print(job["status"], job.get("statistics", {}))
    for motivo in job.get("failureReasons", []):
        print(f"  {motivo}", file=sys.stderr)
    falhas = job.get("statistics", {}).get("numberOfDocumentsFailed", 0)
    return job["status"] == "COMPLETE" and not falhas


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    for nome in ("--config", "--bucket", "--kb", "--data-source"):
        ap.add_argument(nome, required=True)
    ap.add_argument("--max-usd", type=float, required=True, help="não começa se puder passar disto")
    args = ap.parse_args()
    cfg = yaml.safe_load((RAIZ / "configs.yaml").read_text(encoding="utf-8"))
    config = cfg["configs"].get(args.config, {})
    if "kb_env" not in config:
        raise SystemExit(f"{args.config} não tem Knowledge Base")
    pasta = PASTAS[config["corte_local"]]
    arquivos = listar(RAIZ / "corpus/txt" / pasta)

    pior = pior_custo(arquivos, Precos(RAIZ / "evals/config/pricing.yaml"))
    print(f"pior caso do embedding: US$ {pior:.4f}")
    # "not <=" barra também o nan, que passaria por qualquer ">".
    if not pior <= args.max_usd:
        raise SystemExit(f"passa do teto de US$ {args.max_usd:.4f}: nada foi enviado")

    s3 = boto3.client("s3", region_name=cfg["regiao"])
    apagadas = espelhar(s3, args.bucket, pasta, arquivos)
    print(f"{len(arquivos)} arquivos enviados para {pasta}/, {len(apagadas)} antigos apagados")
    agente = boto3.client("bedrock-agent", region_name=cfg["regiao"])
    return 0 if sincronizar(agente, args.kb, args.data_source) else 1


if __name__ == "__main__":
    raise SystemExit(main())
