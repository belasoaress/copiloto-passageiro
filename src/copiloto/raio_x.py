"""Raio-X da busca: em que posição cada artigo ficou para uma pergunta. Só números e nomes."""

from __future__ import annotations

import re

from copiloto.retrieve import Trecho


def chave(t: Trecho) -> str:
    return f"{t.doc_id}:{t.artigo}"


def _nomes(t: Trecho) -> tuple[str, str]:
    """O topo "Norma · Capítulo · Art. 5 · texto compilado ..." vira norma e artigo."""
    partes = t.texto.partition("\n\n")[0].split(" · ")
    if "consultado em" in partes[-1]:
        partes.pop()
    return partes[0], partes[-1]


def _na_ordem_da_norma(t: Trecho) -> tuple:
    achado = re.fullmatch(r"(\D*?)(\d*)(-[A-Z])?", t.artigo or "")
    nome, numero, letra = achado.groups() if achado else (t.artigo, "", "")
    return nome.startswith("anexo"), nome, int(numero or 0), letra or ""


def lugares(corpus: list[Trecho], docs: list[str]) -> list[dict]:
    """Um lugar por artigo, com as normas na ordem de `docs`."""
    normas = []
    for doc in docs:
        artigos = sorted((t for t in corpus if t.doc_id == doc), key=_na_ordem_da_norma)
        if artigos:
            nomes = [[_nomes(t)[1], chave(t)] for t in artigos]
            normas.append({"norma": _nomes(artigos[0])[0], "artigos": nomes})
    return normas


def posicoes(ordem: list[Trecho]) -> dict[str, int]:
    """Fica de fora o artigo que a busca não achou ou que não valia na data."""
    return {chave(t): n for n, t in enumerate(ordem, 1)}
