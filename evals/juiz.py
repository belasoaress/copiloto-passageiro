"""Juiz automático: correção e fidelidade. Só vale depois de calibrado (kappa >= 0,6)."""

from __future__ import annotations

import json
import re
from pathlib import Path

from copiloto.generate import Resposta, montar_mensagem
from copiloto.retrieve import Trecho

PROMPT = Path(__file__).parent / "judge" / "prompt_juiz_v1.md"
NOTAS = {"correta", "parcial", "errada"}


def montar(item: dict, resposta: str, trechos: list[Trecho]) -> str:
    return (
        f"{montar_mensagem(item['pergunta'], trechos)}\n\n"
        f"<resposta_esperada>{item['resposta_esperada']}</resposta_esperada>\n\n"
        f"<resposta>{resposta.replace('<', '‹').replace('>', '›')}</resposta>"
    )


def ler_nota(saida: Resposta) -> dict:
    """Nota fora do formato vira 'invalida' e é contada à parte, nunca chutada."""
    achado = re.search(r"\{.*\}", saida.texto, re.S)
    try:
        nota = json.loads(achado[0]) if achado else {}
        afirmacoes = [bool(a["apoiada"]) for a in nota.get("afirmacoes", [])]
    except (json.JSONDecodeError, KeyError, TypeError, AttributeError):
        nota, afirmacoes = {}, []
    if nota.get("correcao") not in NOTAS:
        return {"correcao": "invalida", "fiel": None, "regra_vigente": None}
    return {
        "correcao": nota["correcao"],
        "fiel": all(afirmacoes) if afirmacoes else None,
        "regra_vigente": nota.get("regra_vigente"),
    }
