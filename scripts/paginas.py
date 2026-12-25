"""Monta uma página da tela em um arquivo só, sem buscar nada na internet."""

from __future__ import annotations

import json
import re
from pathlib import Path

TELA = Path(__file__).with_name("tela")
PARTES = ("base.css", "figuras.html", "base.js")


def em_json(dados) -> str:
    """O "<" escapado impede que um texto feche a tag <script> onde os dados ficam."""
    return json.dumps(dados, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")


def pagina(nome: str, **trocas: str) -> str:
    """Troca cada `{{marca}}` uma vez só: o que entra nunca é lido como marca."""
    trocas |= {p: (TELA / p).read_text(encoding="utf-8").rstrip() for p in PARTES}
    texto = (TELA / nome).read_text(encoding="utf-8")
    return re.sub(r"\{\{([\w.]+)\}\}", lambda m: trocas[m[1]], texto)
