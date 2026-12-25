"""Vitrine: um desafio com as respostas gravadas do teste da viagem no tempo. Não usa IA.

Uso: python scripts/vitrine.py      grava vitrine/index.html, que abre sozinho no navegador

O arquivo leva trechos das normas e fica fora do git. As notas são de outra IA.
"""

from __future__ import annotations

import csv
import hashlib
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(RAIZ), str(RAIZ / "src")]

from copiloto import raio_x, retrieve  # noqa: E402
from corpus import versoes as vs  # noqa: E402
from scripts.paginas import em_json, pagina  # noqa: E402

RESULTADOS = RAIZ / "evals/results"
RESPOSTAS = RESULTADOS / "20261225T040711Z-viagem.jsonl"
NOTAS = RESULTADOS / "20261225-viagem-notas-ia.csv"
RAIO_X = RESULTADOS / "raio-x-viagem.json"
GOLD = RAIZ / "evals/gold/gold_v6_viagem.jsonl"
SAIDA = RAIZ / "vitrine/index.html"
VERSOES = ("sem", "antes", "agora")
# As citações entregam quem leu a norma; no desafio elas só aparecem depois do palpite.
_NORMA = (
    r"(?:Resolução (?:ANAC nº )?\d+(?:/\d+)?|CDC"
    r"|Código Brasileiro de Aeronáutica \(Lei nº [\d./]+\))"
)
_ARTIGO = r"[Aa]rt\. \d+(?:-[A-Z]\b)?(?:, (?:§ \d+º|(?:inciso )?[IVX]+\b|parágrafo único))*"
_ANEXO = r"Anexo [IVX]+, item [IVX]+, alínea \w"
_REFERENCIA = rf"(?:{_NORMA}, {_ARTIGO}|{_ANEXO})(?:; (?:{_NORMA}, )?{_ARTIGO})*"
CITACAO = re.compile(
    rf" ?\[\d+(?: ?(?:,|e) ?\d+)*\]| ?\({_REFERENCIA}\)|,? ?{_REFERENCIA}|;(?: \[\d+\])? {_ARTIGO}"
)
# Muda só o embaralhamento: com este valor cada versão cai em cada letra 4 ou 5 vezes.
SAL = 76


def _linhas(arq: Path) -> list[dict]:
    return [json.loads(li) for li in arq.read_text(encoding="utf-8").splitlines()]


def sem_citacoes(texto: str) -> str:
    """Sai também a pontuação que sobra entre uma citação e o fim da frase."""
    texto = re.sub(r"[;,]+(?=\.)", "", CITACAO.sub("", texto))
    return re.sub(r"(?<=\.) ?\.(?=\s|$)", "", texto)


def ordem_cega(id_: str) -> list[str]:
    """Embaralha sempre do mesmo jeito, para a página não mudar a cada geração."""
    return sorted(VERSOES, key=lambda v: hashlib.sha256(f"{SAL}{id_}{v}".encode()).hexdigest())


def dados(versoes: vs.Versoes, normas: dict[str, dict]) -> dict | None:
    """As 14 perguntas em que a regra mudou. `None` se as respostas não estão neste computador."""
    if not all(a.exists() for a in (RESPOSTAS, NOTAS, RAIO_X)):
        return None
    respostas = {(r["id"], r["versao"]): r for r in _linhas(RESPOSTAS)}
    with NOTAS.open(encoding="utf-8", newline="") as arq:
        notas = {(n["id"], n["versao"]): n["nota_pela_atual"] for n in csv.DictReader(arq)}
    medido = json.loads(RAIO_X.read_text(encoding="utf-8"))
    if set(medido["artigos"]) != {raio_x.chave(t) for t in versoes.atuais}:
        return None  # as posições são de outro corpus: medir de novo com evals/raio_x.py
    perguntas = []
    for item in _linhas(GOLD):
        if item["grupo"] == "igual":
            continue
        id_, artigo = item["id"], item["agora"]["artigo"]
        opcoes = []
        for versao in ordem_cega(id_):
            r = respostas[id_, versao]
            opcoes.append(
                {
                    "versao": versao,
                    "cega": sem_citacoes(r["resposta"]),
                    "resposta": r["resposta"],
                    "trechos": r["trechos"],
                    "nota": notas[id_, versao],
                }
            )
        mudanca = versoes.mudanca(*artigo.split(":"))
        perguntas.append(
            {
                "id": id_,
                "pergunta": item["pergunta"],
                "opcoes": opcoes,
                "antes": item["antes"]["resposta"],
                "agora": item["agora"]["resposta"],
                "artigo": artigo,
                "mudanca": mudanca and mudanca | {"por": normas[mudanca["por"]]["titulo"]},
                "posicoes": medido["casos"][id_],
            }
        )
    return {"artigos": medido["artigos"], "leem": medido["leem"], "perguntas": perguntas}


def montar(versoes: vs.Versoes, normas: dict[str, dict], no_app: bool = False) -> str | None:
    conteudo = dados(versoes, normas)
    if not conteudo:
        return None
    return pagina(
        "vitrine.html",
        dados=em_json(conteudo),
        lugares=em_json(raio_x.lugares(versoes.atuais, list(normas))),
        lida=max(n["acessado_em"] for n in normas.values()),
        volta="" if no_app else "hidden",
    )


def main() -> None:
    with (RAIZ / "corpus/manifest.csv").open(encoding="utf-8", newline="") as arq:
        normas = {li["doc_id"]: li for li in csv.DictReader(arq)}
    versoes = vs.carregar(retrieve.carregar_corpus(RAIZ / "corpus/txt", "artigo"))
    texto = montar(versoes, normas)
    if not texto:
        raise SystemExit("faltam as respostas (evals/viagem.py) ou as posições (evals/raio_x.py)")
    SAIDA.parent.mkdir(exist_ok=True)
    SAIDA.write_text(texto, encoding="utf-8", newline="\n")
    print(f"Pronto: {SAIDA}")


if __name__ == "__main__":
    main()
