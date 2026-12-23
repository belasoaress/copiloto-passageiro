import pytest

from copiloto.recusa import AVISO, RECUSA_1, RECUSA_2, classificar, texto_alem_da_recusa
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
        ("[1, 2] Resolução 400, arts. 20 e 21.", True),
        ("[2] Resolução 280, art. 21.", False),
    ],
)
def test_citacao(resposta, certo):
    assert metrics.cita_certo(ITEM, resposta, [CERTO, OUTRO]) is certo


def test_citar_artigo_que_nao_esta_no_trecho_nao_vale():
    outro_artigo = Trecho("dez quilos", "res400", "art14")
    assert not metrics.cita_certo(ITEM, "[1] Resolução 400, art. 21.", [outro_artigo])


@pytest.mark.parametrize(
    ("texto", "certo"),
    [
        ("Art. 21. O transportador", True),
        ("atraso por mais de quatro horas", True),
        ("dez quilos", False),
        ("Art. 28. Na forma do art. 21, o prazo.", False),
        ("fim do anterior. Art. 21. O transportador", True),
        ("o limite do número 1 do Artigo 21", False),
        ("III - outro\nArtigo 21 – Título", True),
    ],
)
def test_citacao_no_corte_fixo_que_nao_tem_artigo(texto, certo):
    trecho = Trecho(texto, "res400", None)
    assert metrics.cita_certo(ITEM, "[1] Resolução 400, art. 21.", [trecho]) is certo


def test_lista_e_hifen_especial_de_artigos():
    assert metrics.artigos_citados("arts. 21, 27\u2011B e 28") == {"art21", "art27-B", "art28"}
    assert metrics.artigos_citados("art. 21, 4 horas e 30 minutos") == {"art21"}


def test_artigo_com_letra_nao_se_confunde_com_o_numero():
    assert metrics.artigos_citados("art. 25-B e Art. 8º") == {"art25-B", "art8"}


@pytest.mark.parametrize(
    ("resposta", "proibida"),
    [
        ("Você tem direito a internet.", True),
        ("Você não tem direito a internet.", False),
        ("A regra foi revogada.", False),
        ("Não é verdade que você tem direito a internet.", False),
        ("Não se preocupe: você tem direito a internet.", True),
        ("Você não paga nada e tem direito a internet.", True),
        ("Você não tem direito a internet. Aliás, tem direito a internet.", True),
    ],
)
def test_afirmacao_proibida(resposta, proibida):
    assert metrics.afirma_proibida(ITEM, resposta) is proibida


def test_classifica_recusa():
    assert classificar(f"{RECUSA_1}\n\n{AVISO}") == "RECUSA_1"
    assert classificar(RECUSA_2) == "RECUSA_2"
    assert classificar(f"São 7 dias. {RECUSA_1}") == "RESPONDEU"


def test_texto_solto_depois_da_recusa():
    assert texto_alem_da_recusa(f"{RECUSA_1}\n\n{AVISO}") == ""
    assert texto_alem_da_recusa(f"{RECUSA_1} Mas são 7 dias. {AVISO}") == "mas sao 7 dias."
    assert texto_alem_da_recusa("São 7 dias.") == ""


def test_atualidade_exige_regra_vigente_e_nenhuma_frase_antiga():
    itens = [{"id": f"q{n}", "categoria": "mudou_2026"} for n in range(4)]
    itens.append({"id": "q9", "categoria": "atraso"})

    def linha(id_, vigente, proibida=False, correcao="correta"):
        nota = {"correcao": correcao, "regra_vigente": vigente}
        return {"id": id_, "juiz": nota, "afirma_proibida": proibida}

    linhas = [
        linha("q0", True),
        linha("q1", True, proibida=True),
        linha("q2", False),
        linha("q3", None, correcao="invalida"),
        linha("q9", True),
    ]
    assert metrics.atualidade(itens, linhas) == {
        "perguntas": 4,
        "atuais": 1,
        "notas_invalidas": 1,
    }
    assert metrics.atualidade(itens, [{"id": "q0", "afirma_proibida": False}]) is None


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
        "recusa_com_texto_a_mais": 0,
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


RODADA = {
    "config": "B_por_artigo",
    "subset": "dev",
    "perguntas": 15,
    "completo": True,
    "hits5": 12,
    "recusa": {"respondeu_sem_dever": 0, "recusa_indevida": 1},
    "afirmacoes_proibidas": 0,
    "custo_usd": 0.1,
}


def test_portao_aprova_variacao_pequena():
    recusa = {"respondeu_sem_dever": 0, "recusa_indevida": 3}
    assert metrics.portao_smoke(RODADA | {"hits5": 10, "recusa": recusa}, RODADA) == []


@pytest.mark.parametrize(
    "piora",
    [
        {"hits5": 9},
        {"afirmacoes_proibidas": 1},
        {"custo_usd": 0.6},
        {"completo": False},
        {"recusa": {"respondeu_sem_dever": 1, "recusa_indevida": 1}},
        {"recusa": {"respondeu_sem_dever": 0, "recusa_indevida": 12}},
    ],
)
def test_portao_reprova(piora):
    assert len(metrics.portao_smoke(RODADA | piora, RODADA)) == 1


@pytest.mark.parametrize("base", [{"config": "A_fixo"}, {"subset": "teste"}, {"completo": False}])
def test_portao_recusa_base_de_outra_rodada(base):
    assert len(metrics.portao_smoke(RODADA, RODADA | base)) == 1
