"""Teste da viagem no tempo: a mesma IA e as mesmas perguntas, trocando só a versão da norma.

  python evals/viagem.py          monta o corpus antigo, mede as três versões e grava os resultados

- `sem`: a IA responde só com o que sabe;
- `antes`: consulta a Resolução 400 como estava no site da ANAC em 18/02/2026 (cópia do Internet
  Archive), sem as resoluções de 2026;
- `agora`: consulta o corpus atual.
Mesma busca, instrução e triagem da tela. Sem nuvem e sem custo.
"""

from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from copiloto import generate, local, retrieve  # noqa: E402
from corpus.versoes import corpus_antigo, sem_selo  # noqa: E402

GOLD = RAIZ / "evals/gold/gold_v6_viagem.jsonl"


def main() -> None:
    cfg = yaml.safe_load((RAIZ / "configs.yaml").read_text(encoding="utf-8"))["local"]
    ia = local.escolher_busca(local.escolher_modelo(cfg, "gemma12"), "ampla")
    itens = [json.loads(li) for li in GOLD.read_text(encoding="utf-8").splitlines()]
    atual = retrieve.carregar_corpus(RAIZ / "corpus/txt", "artigo")
    corpora = {"agora": atual, "antes": corpus_antigo(atual)}
    base = RAIZ / f"evals/results/{dt.datetime.now(dt.UTC):%Y%m%dT%H%M%SZ}-viagem"
    with (
        local.servidores(ia, RAIZ),
        base.with_suffix(".jsonl").open("w", encoding="utf-8", buffering=1) as saida,
    ):
        modelo = local.ModeloLocal(ia["gerador"])
        triagem = local.Triagem(modelo)
        buscadores = {
            nome: local.montar_buscador("ampla", c, ia, RAIZ / ".cache", 5)
            for nome, c in corpora.items()
        }
        sozinha = generate.PROMPT_SEM_BUSCA.read_text(encoding="utf-8")
        com_norma = generate.PROMPT_EXCECOES.read_text(encoding="utf-8")
        for versao in ("sem", "antes", "agora"):
            for item in itens:
                t0 = time.perf_counter()
                pergunta = item["pergunta"]
                trechos = None
                if versao != "sem":
                    trechos = sem_selo(buscadores[versao].buscar(pergunta))
                r = modelo.conversar(
                    sozinha if trechos is None else com_norma,
                    generate.montar_mensagem(pergunta, trechos),
                )
                texto = r.texto if trechos is None else triagem.conferir(pergunta, r.texto)
                linha = {
                    "id": item["id"],
                    "versao": versao,
                    "resposta": texto,
                    "resposta_antes_da_triagem": r.texto,
                    "parada": r.motivo_parada,
                    "trechos": [f"{t.doc_id}:{t.artigo}" for t in trechos or []],
                    "segundos": round(time.perf_counter() - t0, 1),
                }
                print(json.dumps(linha, ensure_ascii=False), file=saida)
                print(versao, item["id"], linha["segundos"], flush=True)


if __name__ == "__main__":
    main()
