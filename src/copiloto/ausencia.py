"""Quando a norma não traz a regra: como a IA declara isso e a segunda leitura antes de aceitar.

O pior erro é dizer que um direito não existe porque a busca não trouxe o artigo. Por isso quem
decide ler mais artigos é este código, e não a IA.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from copiloto import generate
from copiloto.local import LETRAS_MAX
from copiloto.recusa import RESPONDEU, classificar
from copiloto.retrieve import BuscadorLocal, Trecho
from copiloto.texto import normalizar

PROMPT_AUSENCIA = generate.PROMPT.with_name("sistema_v3.md")
FRASE = "não há essa regra nas normas consultadas"
MAIS_ARTIGOS = 8


def ausente(resposta: str) -> bool:
    return normalizar(FRASE) in normalizar(resposta)


def conclusao(resposta: str) -> str | None:
    """`sim`, `nao`, `depende`, ou `None` quando não dá para ler por regra."""
    if ausente(resposta) or classificar(resposta) == "RECUSA_1":
        return "nao"
    achado = re.search(r"conclusao:\W*([^\n]*)", normalizar(resposta))
    if not achado:
        return None
    frase = achado[1]
    if inicio := re.match(r"(sim|nao|depende)\b", frase):
        return inicio[1]
    return "nao" if re.search(r"\bnao (ha|preve|trata|traz|existe|encontrei)\b", frase) else None


def proximos(pergunta: str, lidos: list[Trecho], ordem: list[Trecho]) -> list[Trecho]:
    """Os artigos mais prováveis entre os não lidos: um pelo sentido, um pelas palavras."""
    ja = {(t.doc_id, t.artigo) for t in lidos}
    sobram = [t for t in ordem if (t.doc_id, t.artigo) not in ja]
    por_palavra = BuscadorLocal(sobram, MAIS_ARTIGOS).buscar(pergunta) if sobram else []
    fila = [t for par in zip(sobram, por_palavra, strict=False) for t in par]
    fila += sobram[len(por_palavra) :]
    saida, letras = [], 0
    for t in fila:
        if (t.doc_id, t.artigo) in ja:
            continue
        letras += len(t.texto)
        if len(saida) == MAIS_ARTIGOS or (saida and letras > LETRAS_MAX):
            break
        ja.add((t.doc_id, t.artigo))
        saida.append(t)
    return saida


def nao_achou(resposta: str) -> bool:
    """As duas formas de dizer que a regra não apareceu. A segunda também pode ser recusa."""
    return ausente(resposta) or classificar(resposta) == "RECUSA_1"


@dataclass(frozen=True)
class Leitura:
    texto: str
    trechos: list[Trecho]
    ausente: bool = False
    # Tudo o que foi lido, também quando a segunda leitura não mudou a resposta.
    lidos: list[Trecho] = field(default_factory=list)
    primeira: str = ""
    segunda: str = ""


def ler(modelo, pergunta: str, trechos: list[Trecho], mais, recusar=None) -> Leitura:
    """`mais` é uma função sem argumentos: só roda se a primeira leitura não achou a regra.

    `recusar` recebe a pergunta e devolve a recusa pronta, ou `None`. Evita ler mais 8 artigos
    quando a pergunta nem é para responder, como a que pede estatística.
    """
    sistema = PROMPT_AUSENCIA.read_text(encoding="utf-8")

    def perguntar(partes: list[Trecho]) -> str:
        return modelo.conversar(sistema, generate.montar_mensagem(pergunta, partes)).texto

    primeira = perguntar(trechos)
    if not nao_achou(primeira):
        return Leitura(primeira, trechos, False, trechos, primeira)
    if recusar and classificar(primeira) != RESPONDEU and (recusa := recusar(pergunta)):
        return Leitura(recusa, trechos, False, trechos, primeira)
    outros = mais()
    segunda = perguntar(outros) if outros else ""
    lidos = [*trechos, *outros]
    achou = classificar(segunda) == RESPONDEU and conclusao(segunda) in ("sim", "nao")
    if achou and not nao_achou(segunda):
        return Leitura(segunda, outros, False, lidos, primeira, segunda)
    return Leitura(primeira, trechos, True, lidos, primeira, segunda)
