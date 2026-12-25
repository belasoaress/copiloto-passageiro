"""Qual redação de cada artigo valia em cada data. Quem escolhe é este código, não a IA.

A redação antiga vem da página da Resolução 400 guardada pelo Internet Archive em 18/02/2026. As
datas estão em `vigencias.csv`, tiradas das próprias resoluções. Antes de 18/02/2026 não há cópia
conferida, e por isso não há resposta.
"""

from __future__ import annotations

import csv
import datetime as dt
import difflib
import hashlib
import re
import urllib.request
from dataclasses import replace
from pathlib import Path

from copiloto.retrieve import Trecho
from copiloto.texto import decodificar, html_para_linhas
from corpus.split_artigos import cortar

RAIZ = Path(__file__).resolve().parents[1]
URL = (
    "https://web.archive.org/web/20260218161403id_/https://www.anac.gov.br/assuntos/legislacao/"
    "legislacao-1/resolucoes/resolucoes-2016/resolucao-no-400-13-12-2016"
)
SHA256 = "3b73d658cb16be022b28f10b2cb156465f0abbfc293e1458e7bb4bf67364719f"
ANTIGA = RAIZ / ".cache/antiga/res400-20260218.html"
DIA_DA_COPIA = dt.date(2026, 2, 18)
DE_2026 = {"res800", "res807", "res813", "res819"}
# Repetem o que já aparece na Resolução 400: a mudança é mostrada no artigo dela.
SO_ALTERAM = {"res813", "res819"}
SELO = re.compile(r" · texto compilado consultado em \d\d/\d\d/\d{4}")
NOTA = re.compile(r" ?\((?:Redação dada|Incluíd|Revogad|Transformad|Alterad)[^()]*\)")
ROTULO = re.compile(r"(?:Art\. ?\S+|§ ?\d+\S*|Parágrafo único|[IVXLC]+ ?-|[a-z]\))")
PARECIDAS = 0.6


def _artigos_antigos() -> dict[str, str]:
    if not ANTIGA.exists():
        try:
            with urllib.request.urlopen(URL, timeout=90) as saida:
                pagina = saida.read()
        except OSError as erro:
            raise SystemExit(f"não consegui baixar a Resolução 400 antiga: {erro}") from erro
    else:
        pagina = ANTIGA.read_bytes()
    if hashlib.sha256(pagina).hexdigest() != SHA256:
        raise SystemExit(f"a Resolução 400 antiga não é a página esperada: {ANTIGA} ou {URL}")
    if not ANTIGA.exists():
        ANTIGA.parent.mkdir(parents=True, exist_ok=True)
        ANTIGA.write_bytes(pagina)
    return {p.id: p.texto for p in cortar(html_para_linhas(decodificar(pagina)))}


def _com_corpo(t: Trecho, corpo: str) -> Trecho:
    topo = t.texto.split("\n\n", 1)[0]
    return replace(t, texto=f"{topo}\n\n{corpo}\n")


def corpus_antigo(atual: list[Trecho]) -> list[Trecho]:
    """O corpus atual sem as normas de 2026 e com a Resolução 400 antiga no lugar da nova."""
    antigos = _artigos_antigos()
    saida = []
    for t in atual:
        if t.doc_id in DE_2026 or (t.doc_id == "res400" and t.artigo not in antigos):
            continue
        saida.append(_com_corpo(t, antigos[t.artigo]) if t.doc_id == "res400" else t)
    return saida


def sem_selo(trechos: list[Trecho]) -> list[Trecho]:
    """A data de consulta sai das duas versões: só o texto da regra pode mudar a resposta."""
    return [replace(t, texto=SELO.sub("", t.texto)) for t in trechos]


class Versoes:
    """Cada artigo tem uma ou duas redações, com uma única data de troca entre elas."""

    def __init__(self, atuais: list[Trecho], tabela: list[dict], antigos: dict[str, str]):
        self.atuais = atuais
        self._tabela = {(li["doc_id"], li["artigo"]): li for li in tabela}
        mudaram = [t for t in atuais if t.doc_id == "res400" and self._linha(t)]
        self.antigos = [_com_corpo(t, antigos[t.artigo]) for t in mudaram if t.artigo in antigos]
        self._corpo_antigo = {(t.doc_id, t.artigo): t.texto for t in self.antigos}
        self.datas = sorted({dt.date.fromisoformat(li["desde"]) for li in tabela})

    def _linha(self, t: Trecho) -> dict | None:
        return self._tabela.get((t.doc_id, t.artigo)) or self._tabela.get((t.doc_id, "*"))

    def e_antigo(self, t: Trecho) -> bool:
        return self._corpo_antigo.get((t.doc_id, t.artigo)) == t.texto

    def vale(self, t: Trecho, data: dt.date) -> bool:
        linha = self._linha(t)
        if not linha:
            return True
        return (data >= dt.date.fromisoformat(linha["desde"])) != self.e_antigo(t)

    def em(self, data: dt.date) -> list[Trecho]:
        return [t for t in self.atuais + self.antigos if self.vale(t, data)]

    def tudo_atual(self, data: dt.date) -> bool:
        return data >= self.datas[-1]

    def mudanca(self, doc_id: str, artigo: str | None) -> dict | None:
        """O que mudou no artigo. Sem `linhas`, ele não existia antes da data."""
        (atual,) = [t for t in self.atuais if (t.doc_id, t.artigo) == (doc_id, artigo)]
        linha = self._linha(atual)
        if not linha or doc_id in SO_ALTERAM:
            return None
        antes = self._corpo_antigo.get((doc_id, artigo))
        linhas = comparar(antes, atual.texto) if antes else []
        return {"desde": linha["desde"], "por": linha["por"], "linhas": linhas}


def carregar(atuais: list[Trecho]) -> Versoes:
    with (RAIZ / "corpus/vigencias.csv").open(encoding="utf-8", newline="") as arq:
        return Versoes(atuais, list(csv.DictReader(arq)), _artigos_antigos())


def _limpas(texto: str) -> list[str]:
    corpo = texto.split("\n\n", 1)[-1]
    linhas = [NOTA.sub("", li).strip() for li in corpo.splitlines()]
    # "I -" sozinho é o que sobra de um inciso revogado.
    return [li for li in linhas if li and ROTULO.fullmatch(li) is None]


def _essencia(linha: str) -> str:
    """Trocar ponto por "; e" não é mudança de regra."""
    return re.sub(r"[;.,]?(?: e)?$", "", linha.strip())


def _rotulo(linha: str) -> str:
    achado = ROTULO.match(linha)
    rotulo = achado[0] if achado else ""
    return "§ 1º" if rotulo == "Parágrafo único" else rotulo


def _palavras(antes: str, agora: str) -> list[list[list[str]]]:
    """Uma linha com os trechos marcados, ou duas, quando a frase foi reescrita."""
    a, b = re.findall(r"\s*\S+", antes), re.findall(r"\s*\S+", agora)
    dif = difflib.SequenceMatcher(None, a, b, autojunk=False)
    if dif.ratio() < PARECIDAS:
        return [[["saiu", antes]], [["entrou", agora]]]
    partes = []
    for tipo, i1, i2, j1, j2 in dif.get_opcodes():
        if tipo == "equal":
            partes.append(["igual", "".join(b[j1:j2])])
            continue
        partes += [["saiu", "".join(a[i1:i2])]] if i2 > i1 else []
        partes += [["entrou", "".join(b[j1:j2])]] if j2 > j1 else []
    return [partes]


def comparar(antes: str, agora: str) -> list[list[list[str]]]:
    """Só as linhas que mudaram, cada uma em pedaços `igual`, `saiu` ou `entrou`."""
    a, b = _limpas(antes), _limpas(agora)
    dif = difflib.SequenceMatcher(
        None, [_essencia(x) for x in a], [_essencia(x) for x in b], autojunk=False
    )
    saida = []
    for tipo, i1, i2, j1, j2 in dif.get_opcodes():
        if tipo == "equal":
            continue
        velhas, novas = a[i1:i2], b[j1:j2]
        for nova in novas:
            par = next((v for v in velhas if _rotulo(v) and _rotulo(v) == _rotulo(nova)), None)
            if par is None:
                saida.append([["entrou", nova]])
                continue
            # O que caiu antes deste par aparece antes dele.
            corte = velhas.index(par)
            saida += [[["saiu", v]] for v in velhas[:corte]]
            velhas = velhas[corte + 1 :]
            saida += _palavras(par, nova)
        saida += [[["saiu", v]] for v in velhas]
    return saida
