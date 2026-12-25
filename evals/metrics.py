"""Métricas determinísticas do gold set. Nenhuma depende de modelo."""

from __future__ import annotations

import math
import random
import re
from collections import Counter

from copiloto.recusa import RESPONDEU, classificar, texto_alem_da_recusa
from copiloto.retrieve import Trecho
from copiloto.texto import normalizar

# Aplicadas depois de normalizar(): sem acento, minúsculas e hífen simples.
NUMERO = r"(\d+)(?: ?[o°])?(-[a-z]\b)?"
ARTIGO = re.compile(rf"\bart(?:igo|\.)? ?{NUMERO}")
# Só o plural abre lista: em "art. 21, 4 horas", o 4 não é artigo.
SEPARADOR = r"(?:, ?(?:e )?| e )"
ARTIGOS = re.compile(rf"\bart(?:igos|s\.?) ?({NUMERO}(?:{SEPARADOR}{NUMERO})*)")
CITACAO = re.compile(r"\[(\d+(?: ?(?:,|e) ?\d+)*)\]")
# Começo de artigo: abre linha ou frase. "Na forma do art. 21" só menciona outro artigo.
ABERTURA = re.compile(r"(?:^|[\n.;:])\s*[\"“]?(Art(?:\.|igo) ?\d+(?: ?[oº°])?(?:-[A-Z]\b)?)")
NEGACAO = re.compile(r"\b(?:nao|nem|nunca)\b")


def posicoes_evidencia(item: dict, trechos: list[Trecho]) -> list[int | None]:
    """Para cada evidência, a posição (a partir de 1) do primeiro trecho que a contém."""
    textos = [normalizar(t.texto) for t in trechos]
    saida: list[int | None] = []
    for artigo, evidencia in zip(item["artigo_esperado"], item["evidencia"], strict=True):
        doc, alvo = artigo.split(":")[0], normalizar(evidencia)
        saida.append(
            next(
                (
                    n
                    for n, (t, texto) in enumerate(zip(trechos, textos, strict=True), 1)
                    if t.doc_id == doc and alvo in texto
                ),
                None,
            )
        )
    return saida


def busca(item: dict, trechos: list[Trecho]) -> dict[str, float]:
    posicoes = posicoes_evidencia(item, trechos)
    achadas = [p for p in posicoes if p]
    primeira = min(achadas, default=None)
    esperados = set(item["artigo_esperado"])
    return {
        "hit1": float(primeira == 1),
        "hit5": float(primeira is not None and primeira <= 5),
        "hit5_completo": float(len(achadas) == len(posicoes) and max(achadas) <= 5),
        "hit5_artigo": float(any(f"{t.doc_id}:{t.artigo}" in esperados for t in trechos[:5])),
        "mrr5": 1 / primeira if primeira and primeira <= 5 else 0.0,
    }


def artigos_citados(resposta: str) -> set[str]:
    texto = normalizar(resposta)
    achados = ARTIGO.findall(texto)
    for lista in ARTIGOS.finditer(texto):
        achados += re.findall(NUMERO, lista[1])
    return {f"art{n}{letra.upper()}" for n, letra in achados}


def artigos_abertos(texto: str) -> set[str]:
    """Artigos que começam dentro do trecho, sem os que ele apenas menciona."""
    return artigos_citados("; ".join(ABERTURA.findall(texto)))


def cita_certo(item: dict, resposta: str, trechos: list[Trecho]) -> bool:
    """Escreve um artigo esperado e aponta um [n] que traz esse artigo."""
    numeros = {int(n) for grupo in CITACAO.findall(resposta) for n in re.findall(r"\d+", grupo)}
    apontados = [trechos[n - 1] for n in numeros if 1 <= n <= len(trechos)]
    escritos = artigos_citados(resposta)

    def traz(trecho: Trecho, doc: str, artigo: str, evidencia: str) -> bool:
        if trecho.doc_id != doc:
            return False
        if trecho.artigo:
            return trecho.artigo == artigo
        # No corte fixo o trecho não tem artigo, e o meio do artigo pode vir sem o número dele.
        return artigo in artigos_abertos(trecho.texto) or normalizar(evidencia) in normalizar(
            trecho.texto
        )

    esperados = zip(item["artigo_esperado"], item["evidencia"], strict=True)
    return any(
        artigo in escritos and any(traz(t, doc, artigo, evidencia) for t in apontados)
        for (doc, artigo), evidencia in ((a.split(":"), e) for a, e in esperados)
    )


def afirma_proibida(item: dict, resposta: str) -> bool:
    """Alerta para leitura humana: a frase da regra antiga aparece sem negação antes dela.

    É busca de texto. Regra antiga dita com outras palavras passa: quem mede isso é a atualidade.
    """
    texto = normalizar(resposta)
    for frase in item.get("afirmacao_proibida", []):
        for achado in re.finditer(re.escape(normalizar(frase)), texto):
            # "nao e": aqui o "e" é o verbo "é", já sem acento.
            oracao = re.split(r"[.,;:!?]|(?<!nao) e | mas ", texto[: achado.start()])[-1]
            if not NEGACAO.search(oracao):
                return True
    return False


def atualidade(itens: list[dict], linhas: list[dict]) -> dict | None:
    """Perguntas sobre regra que mudou em 2026 respondidas com a regra atual. Exige o juiz."""
    mudou = {i["id"] for i in itens if i["categoria"] == "mudou_2026"}
    medidas = [li for li in linhas if li["id"] in mudou and "juiz" in li]
    if not medidas:
        return None
    return {
        "perguntas": len(medidas),
        "atuais": sum(
            li["juiz"]["regra_vigente"] is True and not li["afirma_proibida"] for li in medidas
        ),
        "notas_invalidas": sum(li["juiz"]["correcao"] == "invalida" for li in medidas),
    }


def recusa(itens: list[dict], respostas: list[str]) -> dict:
    matriz: Counter = Counter()
    for item, resposta in zip(itens, respostas, strict=True):
        esperado = item["resposta_esperada"] if item["tipo"] == "recusa" else RESPONDEU
        matriz[(esperado, classificar(resposta))] += 1

    def soma(filtro) -> int:
        return sum(q for (esp, obt), q in matriz.items() if filtro(esp, obt))

    return {
        "matriz": {f"{e}->{o}": q for (e, o), q in sorted(matriz.items())},
        "deviam_recusar": soma(lambda e, o: e != RESPONDEU),
        "recusou_certo": soma(lambda e, o: e != RESPONDEU and o == e),
        "recusa_trocada": soma(lambda e, o: RESPONDEU not in (e, o) and o != e),
        "respondeu_sem_dever": soma(lambda e, o: e != RESPONDEU and o == RESPONDEU),
        "recusa_indevida": soma(lambda e, o: e == RESPONDEU and o != RESPONDEU),
        "recusa_com_texto_a_mais": sum(bool(texto_alem_da_recusa(r)) for r in respostas),
    }


def percentil(valores: list[float], p: float) -> float:
    ordenados = sorted(valores)
    pos = (len(ordenados) - 1) * p / 100
    baixo = int(pos)
    alto = min(baixo + 1, len(ordenados) - 1)
    return ordenados[baixo] + (ordenados[alto] - ordenados[baixo]) * (pos - baixo)


def bootstrap_pareado(
    a: list[float], b: list[float], n: int = 1000, semente: int = 42
) -> tuple[float, float, float]:
    """Diferença média b - a e intervalo de 95%, sorteando as mesmas perguntas nos dois lados."""
    if len(a) != len(b) or not a:
        raise ValueError("as listas precisam ter as mesmas perguntas")
    sorteio = random.Random(semente)
    difs = [y - x for x, y in zip(a, b, strict=True)]
    medias = [sum(sorteio.choices(difs, k=len(difs))) / len(difs) for _ in range(n)]
    return sum(difs) / len(difs), percentil(medias, 2.5), percentil(medias, 97.5)


def kappa(humano: list[str], juiz: list[str]) -> float:
    """Kappa de Cohen: concordância acima do acaso entre pessoa e juiz.

    Com uma única nota dos dois lados, o acaso já explica tudo e o kappa não existe: devolve nan.
    """
    if len(humano) != len(juiz) or not humano:
        raise ValueError("as listas precisam ter o mesmo tamanho")
    n = len(humano)
    observada = sum(h == j for h, j in zip(humano, juiz, strict=True)) / n
    ch, cj = Counter(humano), Counter(juiz)
    acaso = sum(ch[c] * cj[c] for c in ch) / n**2
    return math.nan if acaso == 1 else (observada - acaso) / (1 - acaso)


def portao_smoke(resumo: dict, base: dict, max_usd: float = 0.50) -> list[str]:
    """Motivos para reprovar o teste rápido do CI. Lista vazia aprova."""
    falhas = [
        f"a base não serve: {campo} é {base.get(campo)!r} e a rodada tem {resumo.get(campo)!r}"
        for campo in ("config", "subset", "perguntas")
        if base.get(campo) != resumo.get(campo)
    ]
    if not base.get("completo"):
        falhas.append("a base é de uma rodada incompleta")
    if not resumo["completo"]:
        falhas.append("a rodada parou antes do fim")
    perdidos = base["hits5"] - resumo["hits5"]
    if perdidos >= 3:
        falhas.append(f"perdeu {perdidos} acertos de busca em relação à base")
    if resumo["recusa"]["respondeu_sem_dever"] >= 1:
        falhas.append("respondeu pergunta que devia recusar")
    if resumo["afirmacoes_proibidas"] >= 1:
        falhas.append("pode ter afirmado regra revogada como atual: ler a resposta")
    recusas = resumo["recusa"]["recusa_indevida"] - base["recusa"]["recusa_indevida"]
    if recusas >= 3:
        falhas.append(f"recusou {recusas} perguntas a mais que a base")
    if resumo["custo_usd"] > max_usd:
        falhas.append(f"custou US$ {resumo['custo_usd']:.2f}, acima de US$ {max_usd:.2f}")
    return falhas


def wilson(certas: int, total: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de 95% de uma proporção. Serve para amostra pequena, ao contrário do bootstrap."""
    p, d = certas / total, 1 + z * z / total
    centro = (p + z * z / (2 * total)) / d
    folga = z * math.sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return max(0.0, centro - folga), min(1.0, centro + folga)


def sinal_exato(so_a: int, so_b: int) -> float:
    """Teste do sinal bicaudal: só contam as perguntas em que uma versão acertou e a outra não."""
    n = so_a + so_b
    cauda = sum(math.comb(n, k) for k in range(min(so_a, so_b) + 1)) / 2**n
    return min(1.0, 2 * cauda)
