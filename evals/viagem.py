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
import hashlib
import json
import re
import sys
import time
import urllib.request
from dataclasses import replace
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from copiloto import generate, local, retrieve  # noqa: E402
from copiloto.texto import decodificar, html_para_linhas  # noqa: E402
from corpus.split_artigos import cortar  # noqa: E402

GOLD = RAIZ / "evals/gold/gold_v6_viagem.jsonl"
URL = (
    "https://web.archive.org/web/20260218161403id_/https://www.anac.gov.br/assuntos/legislacao/"
    "legislacao-1/resolucoes/resolucoes-2016/resolucao-no-400-13-12-2016"
)
SHA256 = "3b73d658cb16be022b28f10b2cb156465f0abbfc293e1458e7bb4bf67364719f"
ANTIGA = RAIZ / ".cache/antiga/res400-20260218.html"
DE_2026 = {"res800", "res807", "res813", "res819"}
SELO = re.compile(r" · texto compilado consultado em \d\d/\d\d/\d{4}")


def corpus_antigo(atual: list[retrieve.Trecho]) -> list[retrieve.Trecho]:
    """O corpus atual sem as normas de 2026 e com a Resolução 400 antiga no lugar da nova."""
    if not ANTIGA.exists():
        ANTIGA.parent.mkdir(parents=True, exist_ok=True)
        with urllib.request.urlopen(URL, timeout=90) as saida:
            ANTIGA.write_bytes(saida.read())
    pagina = ANTIGA.read_bytes()
    if hashlib.sha256(pagina).hexdigest() != SHA256:
        raise SystemExit(f"{ANTIGA} não é a página esperada")
    antigos = {p.id: p.texto for p in cortar(html_para_linhas(decodificar(pagina)))}
    saida = []
    for t in atual:
        if t.doc_id in DE_2026 or (t.doc_id == "res400" and t.artigo not in antigos):
            continue
        if t.doc_id == "res400":
            topo = t.texto.split("\n\n", 1)[0]
            t = replace(t, texto=f"{topo}\n\n{antigos[t.artigo]}\n")
        saida.append(t)
    return saida


def sem_selo(trechos: list[retrieve.Trecho]) -> list[retrieve.Trecho]:
    """A data de consulta sai das duas versões: só o texto da regra pode mudar a resposta."""
    return [replace(t, texto=SELO.sub("", t.texto)) for t in trechos]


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
