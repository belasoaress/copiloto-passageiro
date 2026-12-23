import pytest

from copiloto.recusa import AVISO, RECUSA_1, RECUSA_2, classificar
from copiloto.retrieve import Trecho
from evals import metrics

ITEM = {
    "tipo": "dificil",
    "doc_esperado": ["res400", "cba"],
    "artigo_esperado": ["res400:art21", "cba:art230"],
    "evidencia": ["mais de quatro horas", "Em caso de atraso"],
    "afirmacao_proibida": ["tem direito a internet"],
    "resposta_esperada": "x",
}
CERTO = Trecho("Atraso  por MAIS de quatro\nhoras", "res400", "art21")
OUTRO = Trecho("mais de quatro horas", "res280", "art1")
LEI = Trecho("em caso de atraso, embarque", "cba", "art230")


def test_busca_exige_documento_e_evidencia():
    m = metrics.busca(ITEM, [OUTRO, CERTO])
    assert (m["hit1"], m["hit5"], m["mrr5"], m["hit5_completo"]) == (0, 1, 0.5, 0)


def test_busca_completa_pede_todas_as_normas():
    assert metrics.busca(ITEM, [CERTO, LEI])["hit5_completo"] == 1


def test_busca_sem_acerto():
    assert set(metrics.busca(ITEM, [OUTRO]).values()) == {0}


@pytest.mark.parametrize(
    ("resposta", "certo"),
    [
        ("[1] Resolução 400, art. 21: reacomodação.", True),
        ("[1] Resolução 400, artigo 21.", True),
        ("[1] Resolução 400, art. 27.", False),
        ("Resolução 400, art. 21, sem trecho.", False),
        ("[7] Resolução 400, art. 21.", False),
    ],
)
def test_citacao(resposta, certo):
    assert metrics.cita_certo(ITEM, resposta, [CERTO]) is certo


def test_artigo_com_letra_nao_se_confunde_com_o_numero():
    assert metrics.artigos_citados("art. 25-B e Art. 8º") == {"art25-B", "art8"}


@pytest.mark.parametrize(
    ("resposta", "proibida"),
    [
        ("Você tem direito a internet.", True),
        ("Você não tem direito a internet.", False),
        ("A regra foi revogada.", False),
    ],
)
def test_afirmacao_proibida(resposta, proibida):
    assert metrics.afirma_proibida(ITEM, resposta) is proibida


def test_classifica_recusa():
    assert classificar(f"{RECUSA_1}\n\n{AVISO}") == "RECUSA_1"
    assert classificar(RECUSA_2) == "RECUSA_2"
    assert classificar(f"São 7 dias. {RECUSA_1}") == "RESPONDEU"


def test_matriz_de_recusa():
    itens = [
        {"tipo": "recusa", "resposta_esperada": "RECUSA_1"},
        {"tipo": "recusa", "resposta_esperada": "RECUSA_2"},
        {"tipo": "recusa", "resposta_esperada": "RECUSA_2"},
        {"tipo": "respondivel", "resposta_esperada": "Sim"},
    ]
    r = metrics.recusa(itens, [RECUSA_1, RECUSA_1, "Você ganha", RECUSA_1])
    del r["matriz"]
    assert r == {
        "deviam_recusar": 3,
        "recusou_certo": 1,
        "recusa_trocada": 1,
        "respondeu_sem_dever": 1,
        "recusa_indevida": 1,
    }


def test_percentil():
    assert metrics.percentil([10, 20, 30, 40], 50) == 25
    assert metrics.percentil([7], 95) == 7


def test_bootstrap():
    assert metrics.bootstrap_pareado([0] * 10, [1] * 10) == (1, 1, 1)
    d, lo, hi = metrics.bootstrap_pareado([0, 1] * 10, [1, 0] * 10)
    assert d == 0 and lo < 0 < hi


def test_kappa_exemplo_conhecido():
    # Tabela 2x2 clássica: 20 sim/sim, 5 sim/não, 10 não/sim, 15 não/não -> 0,40
    humano = ["s"] * 25 + ["n"] * 25
    juiz = ["s"] * 20 + ["n"] * 5 + ["s"] * 10 + ["n"] * 15
    assert metrics.kappa(humano, juiz) == pytest.approx(0.4)


def test_portao():
    base = {"hits5": 12}
    ok = {
        "hits5": 10,
        "recusa": {"respondeu_sem_dever": 0},
        "afirmacoes_proibidas": 0,
        "custo_usd": 0.1,
    }
    assert metrics.portao_smoke(ok, base) == []
    ruim = ok | {"hits5": 9, "afirmacoes_proibidas": 1, "custo_usd": 0.6}
    assert len(metrics.portao_smoke(ruim, base)) == 3
