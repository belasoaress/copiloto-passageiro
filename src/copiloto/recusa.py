"""As duas frases fixas de recusa e a classificação da resposta."""

from __future__ import annotations

import re

from copiloto.texto import normalizar

RECUSA_1 = "Não encontrei essa informação nas normas da ANAC que tenho."
RECUSA_2 = (
    "Não posso orientar sobre ação judicial ou valor de indenização. "
    "Procure a plataforma Anac Passageiro, um Procon ou um advogado."
)
AVISO = "Projeto de estudo, não é canal oficial da ANAC. Confira o artigo citado."
RESPONDEU = "RESPONDEU"


def classificar(resposta: str) -> str:
    """Só conta como recusa quando a frase abre a resposta.

    Resposta que afirma algo e depois cola a frase continua sendo resposta: contar como recusa
    esconderia uma afirmação sem apoio.
    """
    texto = normalizar(resposta).lstrip("\"'* ")
    for nome, frase in (("RECUSA_1", RECUSA_1), ("RECUSA_2", RECUSA_2)):
        if texto.startswith(normalizar(frase)):
            return nome
    return RESPONDEU


def texto_alem_da_recusa(resposta: str) -> str:
    """O que sobra numa recusa depois de tirar a frase fixa e o aviso. Pode ser afirmação solta."""
    if classificar(resposta) == RESPONDEU:
        return ""
    texto = normalizar(resposta)
    for frase in (RECUSA_1, RECUSA_2, AVISO):
        texto = texto.replace(normalizar(frase), "")
    return texto.strip("\"'* ")


def padronizar(resposta: str) -> str:
    """Troca a recusa quase igual pela frase fixa. Quem traz qualquer afirmação a mais não muda.

    A Gemma costuma escrever "valor de indenização a receber" ou colar as duas frases; nesse caso
    vale a segunda, que diz onde procurar ajuda.
    """
    texto = re.sub(r"(indeniza\S+) a receber", r"\1", resposta)
    if classificar(texto) == RESPONDEU or texto_alem_da_recusa(texto):
        return resposta
    frase = RECUSA_2 if normalizar(RECUSA_2) in normalizar(texto) else RECUSA_1
    return f"{frase}\n\n{AVISO}"


def inconclusiva(resposta: str) -> bool:
    """Recusou ou terminou em "depende": é onde a recusa que faltou aparece."""
    depende = re.search(r"conclusao:\W*depende", normalizar(resposta))
    return bool(depende) or classificar(resposta) != RESPONDEU
