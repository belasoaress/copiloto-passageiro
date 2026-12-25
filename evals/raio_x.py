"""Mede em que posição cada artigo fica nas perguntas da viagem no tempo, em duas buscas.

  python evals/raio_x.py      precisa só da IA de busca; leva menos de 1 minuto

- `palavras`: compara as palavras da pergunta com as do artigo (BM25);
- `sentido`: a busca da tela, que compara o significado.
Usa o corpus atual. Grava só nomes de artigos e posições, sem texto de norma.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from copiloto import local, raio_x, retrieve  # noqa: E402

GOLD = RAIZ / "evals/gold/gold_v6_viagem.jsonl"
SAIDA = RAIZ / "evals/results/raio-x-viagem.json"


def main() -> None:
    cfg = yaml.safe_load((RAIZ / "configs.yaml").read_text(encoding="utf-8"))["local"]
    ia = local.escolher_busca(cfg, "ampla")
    corpus = retrieve.carregar_corpus(RAIZ / "corpus/txt", "artigo")
    artigos = [raio_x.chave(t) for t in corpus]
    itens = [json.loads(li) for li in GOLD.read_text(encoding="utf-8").splitlines()]
    casos = {}
    with local.servidores(ia, RAIZ, ("embedding",)):
        buscas = {
            "palavras": retrieve.BuscadorLocal(corpus, len(corpus)),
            "sentido": local.montar_buscador("ampla", corpus, ia, RAIZ / ".cache", 5).buscador,
        }
        for item in itens:
            casos[item["id"]] = {}
            for nome, busca in buscas.items():
                posicao = raio_x.posicoes(busca.buscar(item["pergunta"]))
                casos[item["id"]][nome] = [posicao.get(a) for a in artigos]
                print(item["id"], nome, posicao.get(item["agora"]["artigo"]), flush=True)
    saida = {"artigos": artigos, "leem": ia["embedding"]["top_k"], "casos": casos}
    SAIDA.write_text(json.dumps(saida) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
