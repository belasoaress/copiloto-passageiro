"""Baixa as normas listadas em fontes.yaml e grava o hash de cada uma em manifest.csv.

Uso: python corpus/fetch.py [--so-manifesto] [--conferir]
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import http.client
import shutil
import subprocess
import sys
import urllib.request
from pathlib import Path

import yaml

AQUI = Path(__file__).resolve().parent
RAW = AQUI / "raw"
MANIFESTO = AQUI / "manifest.csv"
CAMPOS = ["doc_id", "titulo", "url", "acessado_em", "sha256", "vigente_em", "base_legal", "obs"]
BASE_LEGAL = "Lei 9.610/1998, art. 8º, IV"
AGENTE = "copiloto-passageiro/0.1 (projeto de estudo)"
TAMANHO_MINIMO = 10_000


class FalhaNoDownload(RuntimeError):
    pass


def ler_fontes() -> list[dict]:
    return yaml.safe_load((AQUI / "fontes.yaml").read_text(encoding="utf-8"))["fontes"]


def baixar(url: str) -> bytes:
    """Tenta urllib e, se a conexão cair, o curl do sistema.

    No Windows, os sites da ANAC e do Planalto derrubam a conexão do Python, mas aceitam a do
    curl nativo. A conferência do certificado fica ligada nos dois casos.
    """
    try:
        pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})
        with urllib.request.urlopen(pedido, timeout=60) as resposta:
            return resposta.read()
    except (OSError, http.client.HTTPException) as erro:
        nativo = Path("C:/Windows/System32/curl.exe")
        curl = str(nativo) if nativo.exists() else shutil.which("curl")
        if not curl:
            raise
        print(f"  urllib falhou ({erro}); tentando curl", file=sys.stderr)
        saida = subprocess.run(
            # O Planalto derruba conexões de vez em quando: tenta de novo, com pausa.
            [curl, "-fsSL", "--http1.1", "-m", "40", "--retry", "3", "--retry-delay", "3"]
            + ["--retry-all-errors", "-A", AGENTE, url],
            capture_output=True,
        )
        if saida.returncode:
            raise FalhaNoDownload(f"{url}: curl saiu com {saida.returncode}") from erro
        return saida.stdout


def ler_manifesto() -> dict[str, dict]:
    if not MANIFESTO.exists():
        return {}
    with MANIFESTO.open(encoding="utf-8", newline="") as arq:
        return {linha["doc_id"]: linha for linha in csv.DictReader(arq)}


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--so-manifesto", action="store_true", help="usa os arquivos já baixados")
    ap.add_argument("--conferir", action="store_true", help="baixa e compara, sem gravar")
    args = ap.parse_args()

    if args.so_manifesto and args.conferir:
        ap.error("use --so-manifesto ou --conferir, não os dois")
    RAW.mkdir(exist_ok=True)
    antigo = ler_manifesto()
    linhas, mudou, sem_resposta = [], [], []
    for fonte in ler_fontes():
        doc = fonte["doc_id"]
        destino = RAW / f"{doc}.html"
        if args.so_manifesto:
            conteudo = destino.read_bytes()
        else:
            print(f"baixando {doc}")
            try:
                conteudo = baixar(fonte["url"])
                if len(conteudo) < TAMANHO_MINIMO:
                    raise FalhaNoDownload(f"{doc}: só {len(conteudo)} bytes, pequeno demais")
            except FalhaNoDownload as erro:
                if not args.conferir:
                    raise SystemExit(f"não deu para baixar {erro}") from erro
                print(f"  NÃO CONFERIDA: {erro}", file=sys.stderr)
                sem_resposta.append(doc)
                continue
        sha = hashlib.sha256(conteudo).hexdigest()
        anterior = antigo.get(doc, {})
        if (anterior or args.conferir) and anterior.get("sha256") != sha:
            mudou.append(doc)
        if not (args.so_manifesto or args.conferir):
            destino.write_bytes(conteudo)
        mesma = anterior.get("sha256") == sha
        linhas.append(
            {
                "doc_id": doc,
                "titulo": fonte["titulo"],
                "url": fonte["url"],
                "acessado_em": anterior["acessado_em"] if mesma else dt.date.today().isoformat(),
                "sha256": sha,
                "vigente_em": fonte["vigente_em"],
                "base_legal": BASE_LEGAL,
                "obs": fonte["obs"],
            }
        )
    if mudou:
        print("Hash diferente do manifesto:", ", ".join(mudou))
        print("Releia a norma antes de rodar a avaliação: a regra pode ter mudado.")
    if args.conferir:
        print(f"{len(linhas)} normas conferidas, {len(mudou)} mudaram")
        if sem_resposta:
            print("Sem resposta do site, tente de novo:", ", ".join(sem_resposta))
        return 1 if mudou or sem_resposta else 0
    with MANIFESTO.open("w", encoding="utf-8", newline="") as arq:
        w = csv.DictWriter(arq, CAMPOS, lineterminator="\n")
        w.writeheader()
        w.writerows(linhas)
    print(f"{len(linhas)} normas no manifesto")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
