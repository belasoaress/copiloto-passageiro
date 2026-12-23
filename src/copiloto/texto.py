"""Limpeza de HTML e normalização de texto, usadas no corpus e nas métricas."""

from __future__ import annotations

import re
import unicodedata

from bs4 import BeautifulSoup

BLOCOS = ["p", "div", "br", "h1", "h2", "h3", "h4", "h5", "li", "tr", "table", "center"]
ASPAS = str.maketrans(
    {"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-", "‐": "-", "‑": "-"}
)


def decodificar(conteudo: bytes) -> str:
    """ANAC publica em UTF-8; as páginas antigas do Planalto, em Windows-1252."""
    try:
        return conteudo.decode("utf-8")
    except UnicodeDecodeError:
        return conteudo.decode("cp1252", errors="replace")


def html_para_linhas(html: str) -> list[str]:
    # Quebra de linha no HTML vale espaço: só as tags de bloco separam parágrafos.
    sopa = BeautifulSoup(re.sub(r"\s+", " ", html), "html.parser")
    for tag in sopa(["script", "style", "head"]):
        tag.decompose()
    raiz = sopa.find(id="content-core") or sopa
    for tag in raiz.find_all(BLOCOS):
        tag.insert_before("\n")
        tag.insert_after("\n")
    for tag in raiz.find_all("td"):
        tag.insert_after(" | ")
    linhas = (re.sub(r"[ \t\xa0]+", " ", li).strip(" |") for li in raiz.get_text().split("\n"))
    return [li for li in linhas if li]


def normalizar(texto: str) -> str:
    """Minúsculas, sem acento e com espaços simples: compara evidência sem falso negativo."""
    texto = unicodedata.normalize("NFKD", texto.translate(ASPAS)).lower()
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto).strip()
