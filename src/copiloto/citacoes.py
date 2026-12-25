"""Confere, por programa, se o número `[n]` aponta para o artigo escrito ao lado dele.

A IA às vezes escreve o artigo certo com o número de outro trecho. O artigo escrito é o que a
pessoa vai conferir, e por isso é ele que manda: o número é que muda. Isto não prova que o texto
do artigo sustenta a frase.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from copiloto.retrieve import Trecho

NAO_LIDA = "[?]"
_PARTE = r"(?:(?:§§? ?\d+[ºo]?|par[áa]grafo [úu]nico|(?:inciso )?[IVXLC]+|item \d+), ?)?"
_NORMA = (
    r"(?:Resolu[çc][ãa]o(?: da)?(?: ANAC)?(?: n[ºo°.]*)? ?(?P<res>\d+)"
    r"|(?P<cba>C[óo]digo Brasileiro de Aeron[áa]utica|CBA\b|Lei(?: n[ºo°.]*)? ?7\.565)"
    r"|(?P<montreal>Conven[çc][ãa]o de Montreal))"
)
# O artigo só vale colado ao número: mais adiante na frase ele já pode ser outra citação.
CITACAO = re.compile(
    rf"\[(?P<n>\d+)\](?P<ao_lado> ?\(?{_PARTE}(?:{_NORMA}[^,;\[\]\n]{{0,40}},? ?)?"
    r"art(?:igo|\.) ?(?P<artigo>\d+)(?: ?[ºo°])?(?P<letra>-[A-Z]\b)?)?",
    re.IGNORECASE,
)

# Como cada norma aparece escrita dentro do texto de outra.
_NOME_NO_TEXTO = {
    "res": lambda norma: rf"(?<!\d){norma[3:]}(?!\d)",
    "cba": lambda _: r"7\.565|C[óo]digo Brasileiro de Aeron[áa]utica",
    "mon": lambda _: r"Montreal",
}


@dataclass(frozen=True)
class Conferencia:
    texto: str
    # Pares (número escrito pela IA, número certo).
    corrigidas: list[tuple[int, int]] = field(default_factory=list)
    # O que a IA citou sem ter lido.
    nao_lidas: list[str] = field(default_factory=list)


def conferir(texto: str, trechos: list[Trecho]) -> Conferencia:
    """Troca o número só quando há um único trecho com aquele artigo; na dúvida, não mexe."""
    corrigidas: list[tuple[int, int]] = []
    nao_lidas: list[str] = []

    def trocar(achado: re.Match) -> str:
        n, ao_lado = int(achado["n"]), achado["ao_lado"]
        existe = 1 <= n <= len(trechos)
        if not ao_lado:
            if existe:
                return achado[0]
            nao_lidas.append(achado[0])
            return NAO_LIDA
        artigo = f"art{achado['artigo']}{(achado['letra'] or '').upper()}"
        norma = _norma(achado)
        certos = [
            i for i, t in enumerate(trechos, 1) if t.artigo == artigo and norma in (None, t.doc_id)
        ]
        if n in certos:
            return achado[0]
        if len(certos) == 1:
            corrigidas.append((n, certos[0]))
            return f"[{certos[0]}]{ao_lado}"
        # Resolução que altera outra traz o artigo dela por dentro: a citação tem apoio.
        if certos or (existe and _menciona(trechos[n - 1], artigo, norma, achado)):
            return achado[0]
        nao_lidas.append(ao_lado.strip(" ("))
        return NAO_LIDA + ao_lado

    return Conferencia(CITACAO.sub(trocar, texto), corrigidas, nao_lidas)


def _norma(achado: re.Match) -> str | None:
    if achado["res"]:
        return f"res{achado['res']}"
    return next((nome for nome in ("cba", "montreal") if achado[nome]), None)


def _menciona(trecho: Trecho, artigo: str, norma: str | None, achado: re.Match) -> bool:
    # O título do próprio artigo não conta: o art. 14 da 280 não apoia "Resolução 400, art. 14".
    if trecho.artigo == artigo:
        return False
    if (
        norma
        and norma != trecho.doc_id
        and not re.search(_NOME_NO_TEXTO[norma[:3]](norma), trecho.texto)
    ):
        return False
    letra = re.escape(achado["letra"]) if achado["letra"] else r"(?!-[A-Z]\b)"
    padrao = rf"\barts?\. ?{achado['artigo']}(?!\d)(?: ?[ºo°])?{letra}"
    return bool(re.search(padrao, trecho.texto, re.IGNORECASE))
