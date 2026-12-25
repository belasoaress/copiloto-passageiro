"""Passa a conferência de citações nas respostas gravadas e conta o que ela mudaria.

  python evals/citacoes.py evals/results/RODADA.jsonl [...]

Não chama IA. Serve para ver, antes de mexer na regra, se ela troca citação que já estava certa.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from copiloto import citacoes, retrieve  # noqa: E402
from copiloto.recusa import RESPONDEU, classificar  # noqa: E402


def main(rodadas: list[str]) -> None:
    corpus = {
        f"{t.doc_id}:{t.artigo}": t for t in retrieve.carregar_corpus(RAIZ / "corpus/txt", "artigo")
    }
    respostas = lidas = corrigidas = nao_lidas = 0
    for li in (li for r in rodadas for li in Path(r).read_text(encoding="utf-8").splitlines()):
        linha = json.loads(li)
        if not linha["trechos"] or classificar(linha["resposta"]) != RESPONDEU:
            continue
        trechos = [
            retrieve.Trecho(**t) if isinstance(t, dict) else corpus[t] for t in linha["trechos"]
        ]
        feita = citacoes.conferir(linha["resposta"], trechos)
        respostas += 1
        lidas += len(citacoes.CITACAO.findall(linha["resposta"]))
        corrigidas += len(feita.corrigidas)
        nao_lidas += len(feita.nao_lidas)
        if feita.corrigidas or feita.nao_lidas:
            print(linha["id"], feita.corrigidas, feita.nao_lidas)
    print(
        f"{respostas} respostas, {lidas} citações: {corrigidas} corrigidas, {nao_lidas} não lidas"
    )


if __name__ == "__main__":
    main(sys.argv[1:])
