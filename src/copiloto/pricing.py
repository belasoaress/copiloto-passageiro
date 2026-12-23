"""Custo por chamada a partir da tabela de preços versionada."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import yaml

MILHAO = 1_000_000


@dataclass(frozen=True)
class Uso:
    entrada: int
    saida: int


class Precos:
    def __init__(self, caminho: Path):
        self._t = yaml.safe_load(caminho.read_text(encoding="utf-8"))

    def modelo(self, modelo: str, uso: Uso) -> float:
        # Modelo sem preço levanta KeyError de propósito: custo zero falso furaria o teto.
        p = self._t["modelos"][modelo]
        return (uso.entrada * p["entrada"] + uso.saida * p["saida"]) / MILHAO

    def busca(self, rerank: str | None = None) -> float:
        """Consulta ao índice e rerank. O embedding da pergunta (dezenas de tokens) fica fora."""
        valor = self._t["s3vectors"]["consultas_por_milhao"] / MILHAO
        if rerank:
            p = self._t["rerank"][rerank]
            valor += p["consultas_por_busca"] * p["por_1000_consultas"] / 1000
        return valor

    def em_reais(self, usd: float) -> float:
        return usd * self._t["cambio"]["brl_por_usd"]


class SemCusto:
    """Preços da versão no próprio computador: não há cobrança por chamada."""

    def modelo(self, modelo: str, uso: Uso) -> float:
        return 0.0

    def busca(self, rerank: str | None = None) -> float:
        return 0.0

    def em_reais(self, usd: float) -> float:
        return 0.0
