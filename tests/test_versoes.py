"""A data do voo escolhe a redação. Roda sem IA."""

import datetime as dt

import pytest

from copiloto import local
from copiloto.generate import Resposta
from copiloto.pricing import Uso
from copiloto.retrieve import Trecho, carregar_corpus
from corpus import versoes as vs
from scripts import app_local
from tests.test_gold import ARTIGOS

D = dt.date.fromisoformat
ATUAIS = [
    Trecho("Res. 400 · Art. 1\n\nArt. 1 Fica igual.\n", "res400", "art1"),
    Trecho(
        "Res. 400 · Art. 2\n\nArt. 2 Hotel no Brasil. (Redação dada pela X)\n", "res400", "art2"
    ),
    Trecho("Res. 400 · Art. 2-A\n\nArt. 2-A Novo.\n", "res400", "art2-A"),
    Trecho("Res. 813 · Art. 1\n\nArt. 1 Altera.\n", "res813", "art1"),
]
TABELA = [
    {"doc_id": "res400", "artigo": a, "desde": "2026-10-26", "por": "res813"}
    for a in ("art2", "art2-A")
] + [{"doc_id": "res813", "artigo": "*", "desde": "2026-10-26", "por": "res813"}]
V = vs.Versoes(ATUAIS, TABELA, {"art1": "Art. 1 fica  igual.", "art2": "Art. 2 Hotel e telefone."})


def test_um_dia_antes_vale_a_antiga_e_no_dia_vale_a_nova():
    antes, no_dia = V.em(D("2026-10-25")), V.em(D("2026-10-26"))
    assert [(t.doc_id, t.artigo) for t in antes] == [("res400", "art1"), ("res400", "art2")]
    assert "telefone" in antes[1].texto and "Res. 400 · Art. 2" in antes[1].texto
    assert no_dia == ATUAIS


def test_mudanca_tira_as_anotacoes_e_diz_quando_o_artigo_e_novo():
    assert V.mudanca("res400", "art1") is None
    assert V.mudanca("res813", "art1") is None
    assert V.mudanca("res400", "art2-A") == {"desde": "2026-10-26", "por": "res813", "linhas": []}
    texto = str(V.mudanca("res400", "art2")["linhas"])
    assert "telefone" in texto and "Brasil" in texto and "Redação dada" not in texto


@pytest.mark.parametrize(
    ("antes", "agora", "esperado"),
    [
        ("I - mala;", "I - mala; e", []),
        ("I - mala.", "I - mala.\nII - bolsa.", [[["entrou", "II - bolsa."]]]),
        ("I - mala.\nII - bolsa.", "I - mala.", [[["saiu", "II - bolsa."]]]),
        ("I - mala.", "I - (Revogado pela Resolução nº 1)", [[["saiu", "I - mala."]]]),
        (
            "§ 1º O voo sai em até 2 horas.",
            "§ 1º O voo sai em até 4 horas.",
            [
                [
                    ["igual", "§ 1º O voo sai em até"],
                    ["saiu", " 2"],
                    ["entrou", " 4"],
                    ["igual", " horas."],
                ]
            ],
        ),
        (
            "Art. 1 Avisar logo.",
            "Art. 1 Informar tudo por escrito.",
            [[["saiu", "Art. 1 Avisar logo."]], [["entrou", "Art. 1 Informar tudo por escrito."]]],
        ),
    ],
)
def test_comparar_mostra_so_o_que_mudou(antes, agora, esperado):
    assert vs.comparar(antes, agora) == esperado


def test_busca_por_data_nao_recalcula_os_vetores(tmp_path, monkeypatch):
    chamadas = []

    def calcular(textos):
        chamadas.append(len(textos))
        return [[1.0 if "Hotel" in t or "Query" in t else 0.5] for t in textos]

    monkeypatch.setattr(local, "embedding", lambda _: calcular)
    config = {"embedding": {"modelo": "m", "top_k": 2}}
    na_data = local.buscador_por_data("ampla", V, config, tmp_path, 5)
    assert chamadas == [4, 1]
    achados = {d: na_data(D(d)).buscar("hotel?") for d in ("2026-10-25", "2026-10-26")}
    assert "telefone" in achados["2026-10-25"][0].texto
    assert "Brasil" in achados["2026-10-26"][0].texto
    assert all(len(a) == 2 for a in achados.values())
    assert set(chamadas[2:]) == {1}


@pytest.mark.parametrize(("dia", "antiga"), [("2026-10-25", True), ("2026-10-26", False)])
def test_resposta_leva_a_mudanca_do_artigo_citado(dia, antiga):
    class Modelo:
        def conversar(self, sistema, mensagem):
            assert ("telefone" in mensagem) == antiga and ("Brasil" in mensagem) != antiga
            return Resposta("Hotel [2].", Uso(1, 1), "stop")

    class Busca:
        def buscar(self, pergunta):
            return V.em(D(dia))[:2]

    normas = {d: {"url": f"https://{d}", "titulo": d.upper()} for d in ("res400", "res813")}
    saida = app_local.responder("hotel?", Busca(), Modelo(), normas, None, V, D(dia))
    um, dois = saida["fontes"]
    assert "mudanca" not in um
    assert dois["citado"] and dois["mudanca"]["antiga"] is antiga
    assert dois["mudanca"]["por"] == "RES813"
    assert ("web.archive.org" in dois["url"]) is antiga


precisa = pytest.mark.skipif(
    not ARTIGOS.exists() or not vs.ANTIGA.exists(), reason="corpus não baixado"
)


@pytest.fixture(scope="module")
def reais():
    return vs.carregar(carregar_corpus(ARTIGOS.parent, "artigo"))


@precisa
def test_tabela_cobre_tudo_o_que_mudou_na_resolucao_400(reais):
    """Se a ANAC mudar outro artigo e o corpus for atualizado, este teste avisa."""
    antigo = {t.artigo: t for t in vs.corpus_antigo(reais.atuais) if t.doc_id == "res400"}
    for t in reais.atuais:
        if t.doc_id != "res400":
            continue
        # Os arts. 6 e 32 só tiveram correção de espaço e de ponto final.
        igual = t.artigo in antigo and (
            "".join(antigo[t.artigo].texto.split()).rstrip(".")
            == "".join(t.texto.split()).rstrip(".")
        )
        assert igual == (reais.mudanca("res400", t.artigo) is None), t.artigo


@precisa
@pytest.mark.parametrize(
    ("dia", "novos", "antigos", "normas"),
    [
        ("2026-02-18", "", "5 18 20 26 27", ""),
        ("2026-04-12", "", "5 18 20 26 27", ""),
        ("2026-04-13", "5 18", "20 26 27", "res800"),
        ("2026-07-07", "5 18", "20 26 27", "res800"),
        ("2026-07-08", "5 18", "20 26 27", "res800 res807"),
        ("2026-10-25", "5 18", "20 26 27", "res800 res807"),
        ("2026-10-26", "5 18 26 27 25-A 25-B 27-A 27-B", "20", "res800 res807 res813 res819"),
        ("2026-11-24", "5 18 26 27 25-A 25-B 27-A 27-B", "20", "res800 res807 res813 res819"),
        ("2026-11-25", "5 18 20 26 27 25-A 25-B 27-A 27-B", "", "res800 res807 res813 res819"),
    ],
)
def test_datas_reais(reais, dia, novos, antigos, normas):
    vale = reais.em(D(dia))
    mudaram = [t for t in vale if t.doc_id == "res400" and reais.mudanca("res400", t.artigo)]
    assert {t.artigo[3:] for t in mudaram if reais.e_antigo(t)} == set(antigos.split())
    assert {t.artigo[3:] for t in mudaram if not reais.e_antigo(t)} == set(novos.split())
    assert {t.doc_id for t in vale} & vs.DE_2026 == set(normas.split())
    chaves = [(t.doc_id, t.artigo) for t in vale]
    assert len(chaves) == len(set(chaves))
    assert reais.tudo_atual(D(dia)) == (vale == reais.atuais)
