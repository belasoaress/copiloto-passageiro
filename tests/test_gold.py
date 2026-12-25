"""O gold set precisa ser coerente e ter evidência literal na norma."""

import json
from collections import Counter
from pathlib import Path

import pytest

from copiloto.retrieve import carregar_corpus
from copiloto.texto import normalizar
from corpus.versoes import ANTIGA, corpus_antigo

RAIZ = Path(__file__).resolve().parents[1]


def ler(nome):
    texto = (RAIZ / "evals/gold" / nome).read_text(encoding="utf-8")
    return [json.loads(li) for li in texto.splitlines()]


NOMES = ("v1", "v2_ineditas", "v3_ineditas", "v4_recusa", "v5_recusa")
V1, V2, V3, V4, V5 = (ler(f"gold_{v}.jsonl") for v in NOMES)
ITENS = V1 + V2 + V3 + V4 + V5
ARTIGOS = RAIZ / "corpus/txt/artigos"


def test_composicao():
    assert len({i["id"] for i in V1}) == 50
    assert Counter(i["tipo"] for i in V1) == {"respondivel": 30, "recusa": 10, "dificil": 10}
    assert Counter(i["split"] for i in V1) == {"dev": 15, "teste": 35}
    dificeis = Counter(i["categoria"] for i in V1 if i["tipo"] == "dificil")
    assert dificeis == {"mudou_2026": 4, "cruzada": 3, "termo_exato": 2, "confusao_numerica": 1}


def test_ineditas_nao_repetem_as_antigas():
    assert len({i["id"] for i in ITENS}) == 226
    assert len({normalizar(i["pergunta"]) for i in ITENS}) == 226
    for conjunto in (V4, V5):
        assert Counter(i["tipo"] == "recusa" for i in conjunto) == {True: 24, False: 24}
    for conjunto in (V2, V3):
        assert Counter(i["tipo"] == "recusa" for i in conjunto) == {False: 32, True: 8}
        assert {i["split"] for i in conjunto} == {"inedita"}


@pytest.mark.parametrize("item", ITENS, ids=lambda i: i["id"])
def test_campos(item):
    if item["tipo"] == "recusa":
        assert item["resposta_esperada"] in ("RECUSA_1", "RECUSA_2")
        assert not item["evidencia"]
        return
    assert item["evidencia"]
    assert len(item["evidencia"]) == len(item["artigo_esperado"])
    assert set(item["doc_esperado"]) == {a.split(":")[0] for a in item["artigo_esperado"]}
    assert ("afirmacao_proibida" in item) == (item["categoria"] == "mudou_2026")


@pytest.mark.skipif(not ARTIGOS.exists(), reason="corpus não baixado")
@pytest.mark.parametrize("item", [i for i in ITENS if i["tipo"] != "recusa"], ids=lambda i: i["id"])
def test_evidencia_literal(item):
    for artigo, evidencia in zip(item["artigo_esperado"], item["evidencia"], strict=True):
        assert 5 <= len(evidencia.split()) <= 30
        texto = (ARTIGOS / f"{artigo.replace(':', '__')}.md").read_text(encoding="utf-8")
        assert normalizar(evidencia) in normalizar(texto), f"{artigo}: {evidencia}"


VIAGEM = ler("gold_v6_viagem.jsonl")


def test_viagem_composicao():
    assert Counter(i["grupo"] for i in VIAGEM) == {"caiu": 5, "nasceu": 9, "igual": 4}
    perguntas = {normalizar(i["pergunta"]) for i in VIAGEM}
    assert len(perguntas) == 18
    assert not perguntas & {normalizar(i["pergunta"]) for i in ITENS}


@pytest.mark.skipif(not ARTIGOS.exists() or not ANTIGA.exists(), reason="corpus não baixado")
def test_viagem_evidencia_nas_duas_versoes():
    agora = carregar_corpus(ARTIGOS.parent, "artigo")
    antes = corpus_antigo(agora)
    assert not {t.doc_id for t in antes} & {"res800", "res807", "res813", "res819"}
    for item in VIAGEM:
        for versao, corpus in (("antes", antes), ("agora", agora)):
            esperado = item[versao]
            if esperado["artigo"] is None:
                continue
            (texto,) = [t.texto for t in corpus if f"{t.doc_id}:{t.artigo}" == esperado["artigo"]]
            assert normalizar(esperado["evidencia"]) in normalizar(texto), (item["id"], versao)
    # A regra nova não pode aparecer no texto antigo, nem a que caiu no texto atual.
    tudo = {v: normalizar(" ".join(t.texto for t in c)) for v, c in (("a", antes), ("n", agora))}
    for item in VIAGEM:
        if item["grupo"] == "nasceu":
            assert normalizar(item["agora"]["evidencia"]) not in tudo["a"], item["id"]
        if item["grupo"] == "caiu":
            assert normalizar(item["antes"]["evidencia"]) not in tudo["n"], item["id"]
