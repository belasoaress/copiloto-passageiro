"""As duas frases fixas de recusa e a classificação da resposta."""

from __future__ import annotations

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
