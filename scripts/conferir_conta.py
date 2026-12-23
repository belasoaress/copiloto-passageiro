"""Confere a conta antes do primeiro deploy. Só lê: não cria nada e não gasta.

Uso: python scripts/conferir_conta.py

Ver que o modelo está liberado não prova que a chamada funciona. Quem prova é a primeira medição
pequena, depois do crédito.
"""

from __future__ import annotations

import sys
from pathlib import Path

import boto3
import yaml
from botocore.exceptions import BotoCoreError, ClientError

RAIZ = Path(__file__).resolve().parents[1]
EMBEDDING = "amazon.titan-embed-text-v2:0"
LIBERADO = {
    "authorizationStatus": "AUTHORIZED",
    "entitlementAvailability": "AVAILABLE",
    "regionAvailability": "AVAILABLE",
}


def conferir(sts, bedrock, cfg: dict) -> list[str]:
    """Problemas encontrados. Lista vazia quer dizer que dá para seguir."""
    problemas = []
    if sts.get_caller_identity()["Arn"].endswith(":root"):
        problemas.append("login root: entre com um papel IAM comum")
    perfis = [cfg["gerador"]["modelo"], cfg["juiz"]["modelo"]]
    reranks = {c["rerank"] for c in cfg["configs"].values() if "rerank" in c}
    for modelo in [*(p.removeprefix("us.") for p in perfis), EMBEDDING, *sorted(reranks)]:
        try:
            estado = bedrock.get_foundation_model_availability(modelId=modelo)
        except (ClientError, BotoCoreError) as erro:
            problemas.append(f"{modelo}: não deu para conferir ({erro})")
            continue
        ruins = [f"{c}={estado.get(c)}" for c, bom in LIBERADO.items() if estado.get(c) != bom]
        if ruins:
            problemas.append(f"{modelo}: {', '.join(ruins)}")
    for perfil in perfis:
        try:
            bedrock.get_inference_profile(inferenceProfileIdentifier=perfil)
        except (ClientError, BotoCoreError) as erro:
            problemas.append(f"perfil {perfil}: não deu para conferir ({erro})")
    return problemas


def main() -> int:
    cfg = yaml.safe_load((RAIZ / "configs.yaml").read_text(encoding="utf-8"))
    try:
        problemas = conferir(
            boto3.client("sts", region_name=cfg["regiao"]),
            boto3.client("bedrock", region_name=cfg["regiao"]),
            cfg,
        )
    except (ClientError, BotoCoreError) as erro:
        raise SystemExit(f"sem acesso à conta, entre com o papel de trabalho: {erro}") from erro
    for p in problemas:
        print(f"PROBLEMA: {p}", file=sys.stderr)
    print("Confira à mão em Billing > Credits: o crédito aparece, cobre Bedrock e S3, não venceu.")
    print("Sem crédito visível, não faça o deploy.")
    return 1 if problemas else 0


if __name__ == "__main__":
    raise SystemExit(main())
