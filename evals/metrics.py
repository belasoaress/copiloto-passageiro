"""Métricas determinísticas do gold set. Nenhuma depende de modelo."""

from __future__ import annotations

import random
import re
from collections import Counter

from copiloto.recusa import RESPONDEU, classificar
from copiloto.retrieve import Trecho
from copiloto.texto import normalizar

ARTIGO = re.compile(r"\bart(?:igo|\.)? ?(\d+)(?: ?[ºo°])?(-[a-z]\b)?", re.I)
CITACAO = re.compile(r"\[(\d+)\]")
NEGACAO = r"(?<!nao )(?<!nao mais )(?<!nem )"


def posicoes_evidencia(item: dict, trechos: list[Trecho]) -> list[int | None]:
    """Para cada evidência, a posição (a partir de 1) do primeiro trecho que a contém."""
    textos = [normalizar(t.texto) for t in trechos]
    saida: list[int | None] = []
    for artigo, evidencia in zip(item["artigo_esperado"], item["evidencia"], strict=True):
        doc, alvo = artigo.split(":")[0], normalizar(evidencia)
        saida.append(
            next(
                (
                    n
                    for n, (t, texto) in enumerate(zip(trechos, textos, strict=True), 1)
                    if t.doc_id == doc and alvo in texto
                ),
                None,
            )
        )
    return saida


def busca(item: dict, trechos: list[Trecho]) -> dict[str, float]:
    posicoes = posicoes_evidencia(item, trechos)
    achadas = [p for p in posicoes if p]
    primeira = min(achadas, default=None)
    esperados = set(item["artigo_esperado"])
    return {
        "hit1": float(primeira == 1),
        "hit5": float(primeira is not None and primeira <= 5),
        "hit5_completo": float(len(achadas) == len(posicoes) and max(achadas) <= 5),
        "hit5_artigo": float(any(f"{t.doc_id}:{t.artigo}" in esperados for t in trechos[:5])),
        "mrr5": 1 / primeira if primeira and primeira <= 5 else 0.0,
    }


def artigos_citados(resposta: str) -> set[str]:
    return {f"art{n}{(letra or '').upper()}" for n, letra in ARTIGO.findall(resposta)}


def cita_certo(item: dict, resposta: str, trechos: list[Trecho]) -> bool:
    """Cita um [n] que existe, de norma esperada, e o número de um artigo esperado."""
    numeros = {int(n) for n in CITACAO.findall(resposta)}
    docs = {trechos[n - 1].doc_id for n in numeros if 1 <= n <= len(trechos)}
    artigos = {a.split(":")[1] for a in item["artigo_esperado"]}
    return bool(docs & set(item["doc_esperado"])) and bool(artigos & artigos_citados(resposta))


def afirma_proibida(item: dict, resposta: str) -> bool:
    texto = normalizar(resposta)
    return any(
        re.search(NEGACAO + re.escape(normalizar(frase)), texto)
        for frase in item.get("afirmacao_proibida", [])
    )


def recusa(itens: list[dict], respostas: list[str]) -> dict:
    matriz: Counter = Counter()
    for item, resposta in zip(itens, respostas, strict=True):
        esperado = item["resposta_esperada"] if item["tipo"] == "recusa" else RESPONDEU
        matriz[(esperado, classificar(resposta))] += 1

    def soma(filtro) -> int:
        return sum(q for (esp, obt), q in matriz.items() if filtro(esp, obt))

    return {
        "matriz": {f"{e}->{o}": q for (e, o), q in sorted(matriz.items())},
        "deviam_recusar": soma(lambda e, o: e != RESPONDEU),
        "recusou_certo": soma(lambda e, o: e != RESPONDEU and o == e),
        "recusa_trocada": soma(lambda e, o: RESPONDEU not in (e, o) and o != e),
        "respondeu_sem_dever": soma(lambda e, o: e != RESPONDEU and o == RESPONDEU),
        "recusa_indevida": soma(lambda e, o: e == RESPONDEU and o != RESPONDEU),
    }


def percentil(valores: list[float], p: float) -> float:
    ordenados = sorted(valores)
    pos = (len(ordenados) - 1) * p / 100
    baixo = int(pos)
    alto = min(baixo + 1, len(ordenados) - 1)
    return ordenados[baixo] + (ordenados[alto] - ordenados[baixo]) * (pos - baixo)


def bootstrap_pareado(
    a: list[float], b: list[float], n: int = 1000, semente: int = 42
) -> tuple[float, float, float]:
    """Diferença média b - a e intervalo de 95%, sorteando as mesmas perguntas nos dois lados."""
    if len(a) != len(b) or not a:
        raise ValueError("as listas precisam ter as mesmas perguntas")
    sorteio = random.Random(semente)
    difs = [y - x for x, y in zip(a, b, strict=True)]
    medias = [sum(sorteio.choices(difs, k=len(difs))) / len(difs) for _ in range(n)]
    return sum(difs) / len(difs), percentil(medias, 2.5), percentil(medias, 97.5)


def kappa(humano: list[str], juiz: list[str]) -> float:
    """Kappa de Cohen: concordância acima do acaso entre pessoa e juiz."""
    if len(humano) != len(juiz) or not humano:
        raise ValueError("as listas precisam ter o mesmo tamanho")
    n = len(humano)
    observada = sum(h == j for h, j in zip(humano, juiz, strict=True)) / n
    ch, cj = Counter(humano), Counter(juiz)
    acaso = sum(ch[c] * cj[c] for c in ch) / n**2
    return 1.0 if acaso == 1 else (observada - acaso) / (1 - acaso)


def portao_smoke(resumo: dict, base: dict, max_usd: float = 0.50) -> list[str]:
    """Motivos para reprovar o teste rápido do CI. Lista vazia aprova."""
    falhas = []
    perdidos = base["hits5"] - resumo["hits5"]
    if perdidos >= 3:
        falhas.append(f"perdeu {perdidos} acertos de busca em relação à base")
    if resumo["recusa"]["respondeu_sem_dever"] >= 1:
        falhas.append("respondeu pergunta que devia recusar")
    if resumo["afirmacoes_proibidas"] >= 1:
        falhas.append("afirmou regra revogada como atual")
    if resumo["custo_usd"] > max_usd:
        falhas.append(f"custou US$ {resumo['custo_usd']:.2f}, acima de US$ {max_usd:.2f}")
    return falhas
