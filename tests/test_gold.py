"""O gold set precisa ser coerente e ter evidência literal na norma."""

import json
from collections import Counter
from pathlib import Path

import pytest

from copiloto.texto import normalizar

RAIZ = Path(__file__).resolve().parents[1]
ITENS = [
    json.loads(li)
    for li in (RAIZ / "evals/gold/gold_v1.jsonl").read_text(encoding="utf-8").splitlines()
]
ARTIGOS = RAIZ / "corpus/txt/artigos"


def test_composicao():
    assert len({i["id"] for i in ITENS}) == 50
    assert Counter(i["tipo"] for i in ITENS) == {"respondivel": 30, "recusa": 10, "dificil": 10}
    assert Counter(i["split"] for i in ITENS) == {"dev": 15, "teste": 35}
    dificeis = Counter(i["categoria"] for i in ITENS if i["tipo"] == "dificil")
    assert dificeis == {"mudou_2026": 4, "cruzada": 3, "termo_exato": 2, "confusao_numerica": 1}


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
