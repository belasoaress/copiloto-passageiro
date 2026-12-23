"""Busca de trechos: local (BM25, sem custo) e Bedrock Knowledge Bases."""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from copiloto.texto import normalizar

# Aproximação de 300 tokens a ~4 caracteres por token; o Bedrock usa o tokenizador dele.
TAMANHO_FIXO = 1200
SOBREPOSICAO = 240


@dataclass(frozen=True)
class Trecho:
    texto: str
    doc_id: str
    artigo: str | None
    score: float = 0.0


class Buscador(Protocol):
    def buscar(self, pergunta: str) -> list[Trecho]: ...


def cortar_fixo(
    texto: str, tamanho: int = TAMANHO_FIXO, sobreposicao: int = SOBREPOSICAO
) -> list[str]:
    """Janelas de tamanho fixo que não partem palavra ao meio."""
    palavras = texto.split(" ")
    pedacos, inicio = [], 0
    while inicio < len(palavras):
        fim, total = inicio, 0
        while fim < len(palavras) and (total + len(palavras[fim]) + 1 <= tamanho or fim == inicio):
            total += len(palavras[fim]) + 1
            fim += 1
        pedacos.append(" ".join(palavras[inicio:fim]))
        if fim == len(palavras):
            break
        volta, novo = 0, fim
        while novo > inicio + 1 and volta + len(palavras[novo - 1]) + 1 <= sobreposicao:
            novo -= 1
            volta += len(palavras[novo]) + 1
        inicio = novo
    return pedacos


def carregar_corpus(pasta_txt: Path, corte: str) -> list[Trecho]:
    pasta = pasta_txt / {"fixo": "inteiro"}.get(corte, "artigos")
    trechos = []
    for arq in sorted(pasta.glob("*.md")):
        meta = json.loads(arq.with_name(arq.name + ".metadata.json").read_text(encoding="utf-8"))
        meta = meta["metadataAttributes"]
        texto = arq.read_text(encoding="utf-8")
        if corte == "artigo_sem_topo":
            texto = texto.split("\n\n", 1)[1]
        partes = cortar_fixo(texto) if corte == "fixo" else [texto]
        trechos += [Trecho(p, meta["doc_id"], meta.get("artigo")) for p in partes]
    if not trechos:
        raise FileNotFoundError(f"{pasta} vazia: rode corpus/fetch.py e corpus/split_artigos.py")
    return trechos


def _termos(texto: str) -> list[str]:
    return re.findall(r"\w+", normalizar(texto))


class BuscadorLocal:
    """BM25. Serve para testar o pipeline e o corte sem AWS; não prevê o resultado do Titan."""

    def __init__(self, trechos: list[Trecho], top_k: int = 5, k1: float = 1.5, b: float = 0.75):
        self.trechos, self.top_k, self.k1, self.b = trechos, top_k, k1, b
        self._freq = [Counter(_termos(t.texto)) for t in trechos]
        self._tam = [f.total() for f in self._freq]
        self._media = sum(self._tam) / len(self._tam)
        presenca = Counter(termo for f in self._freq for termo in f)
        n = len(trechos)
        self._idf = {t: math.log(1 + (n - q + 0.5) / (q + 0.5)) for t, q in presenca.items()}

    def buscar(self, pergunta: str) -> list[Trecho]:
        termos = set(_termos(pergunta))
        notas = []
        for i, freq in enumerate(self._freq):
            norma = self.k1 * (1 - self.b + self.b * self._tam[i] / self._media)
            nota = sum(
                self._idf[t] * freq[t] * (self.k1 + 1) / (freq[t] + norma)
                for t in termos
                if t in freq
            )
            notas.append((nota, i))
        notas.sort(key=lambda x: (-x[0], x[1]))
        return [
            Trecho(self.trechos[i].texto, self.trechos[i].doc_id, self.trechos[i].artigo, nota)
            for nota, i in notas[: self.top_k]
            if nota > 0
        ]


class BuscadorBedrock:
    def __init__(self, cliente, kb_id: str, config: dict, regiao: str):
        self._cliente, self._kb_id = cliente, kb_id
        self._top_k = config["top_k"]
        busca: dict = {"numberOfResults": config.get("top_k_busca", self._top_k)}
        if modelo := config.get("rerank"):
            busca["rerankingConfiguration"] = {
                "type": "BEDROCK_RERANKING_MODEL",
                "bedrockRerankingConfiguration": {
                    "modelConfiguration": {
                        "modelArn": f"arn:aws:bedrock:{regiao}::foundation-model/{modelo}"
                    },
                    "numberOfRerankedResults": self._top_k,
                },
            }
        self._busca = busca

    def buscar(self, pergunta: str) -> list[Trecho]:
        saida = self._cliente.retrieve(
            knowledgeBaseId=self._kb_id,
            retrievalQuery={"text": pergunta},
            retrievalConfiguration={"vectorSearchConfiguration": self._busca},
        )
        return [
            Trecho(
                r["content"]["text"],
                str(r.get("metadata", {}).get("doc_id", "")),
                r.get("metadata", {}).get("artigo"),
                r.get("score", 0.0),
            )
            for r in saida["retrievalResults"][: self._top_k]
        ]
