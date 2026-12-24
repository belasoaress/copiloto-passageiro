"""Geração da resposta com citação, pela API Converse do Bedrock."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from copiloto.pricing import Uso
from copiloto.retrieve import Trecho

PROMPT = Path(__file__).parent / "prompts" / "sistema_v1.md"
PROMPT_EXCECOES = PROMPT.with_name("sistema_v2.md")
PROMPT_SEM_BUSCA = PROMPT.with_name("sistema_sem_busca_v1.md")


@dataclass(frozen=True)
class Resposta:
    texto: str
    uso: Uso
    motivo_parada: str


def montar_mensagem(pergunta: str, trechos: list[Trecho] | None) -> str:
    """`None` é a versão sem busca: só a pergunta, sem o bloco de trechos."""

    def limpo(texto: str) -> str:
        # Impede que o texto feche a marca e passe a valer como instrução.
        return texto.replace("<", "‹").replace(">", "›")

    if trechos is None:
        return f"<pergunta>{limpo(pergunta)}</pergunta>"
    blocos = "\n".join(
        f'<trecho n="{n}">\n{limpo(t.texto)}\n</trecho>' for n, t in enumerate(trechos, 1)
    )
    return f"<trechos>\n{blocos}\n</trechos>\n\n<pergunta>{limpo(pergunta)}</pergunta>"


class ModeloBedrock:
    """Um modelo com parâmetros fixos. Usado pelo gerador e pelo juiz."""

    def __init__(self, cliente, config: dict):
        self._cliente = cliente
        self.modelo = config["modelo"]
        self.max_tokens = config["max_tokens"]
        self._inferencia = {"maxTokens": self.max_tokens, "temperature": config["temperatura"]}

    def conversar(self, sistema: str, mensagem: str) -> Resposta:
        saida = self._cliente.converse(
            modelId=self.modelo,
            system=[{"text": sistema}],
            messages=[{"role": "user", "content": [{"text": mensagem}]}],
            inferenceConfig=self._inferencia,
        )
        texto = "".join(b.get("text", "") for b in saida["output"]["message"]["content"])
        uso = Uso(saida["usage"]["inputTokens"], saida["usage"]["outputTokens"])
        return Resposta(texto.strip(), uso, saida["stopReason"])
