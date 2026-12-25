"""Conferência do `[n]` contra o artigo escrito ao lado."""

import pytest

from copiloto.citacoes import conferir
from copiloto.retrieve import Trecho

TRECHOS = [
    Trecho("Norma · Art. 26\n\nArt. 26. Vale o art. 27-A.", "res400", "art26"),
    Trecho("Norma · Art. 27\n\nArt. 27. Comida.", "res400", "art27"),
    Trecho("Norma · Art. 27\n\nArt. 27. Outra coisa.", "res280", "art27"),
    Trecho("Norma · Art. 229\n\nArt. 229. Bilhete.", "cba", "art229"),
    Trecho("Norma · Art. 1\n\nA Resolução 400 muda: Art. 29. Prazo.", "res813", "art1"),
]


@pytest.mark.parametrize(
    ("antes", "depois"),
    [
        ("Sim [1] Resolução 400, art. 27, II.", "Sim [2] Resolução 400, art. 27, II."),
        (
            "Sim [229] Código Brasileiro de Aeronáutica (Lei nº 7.565/1986), art. 229.",
            "Sim [4] Código Brasileiro de Aeronáutica (Lei nº 7.565/1986), art. 229.",
        ),
        (
            "Sim [9] Resolução ANAC nº 280/2013, art. 27.",
            "Sim [3] Resolução ANAC nº 280/2013, art. 27.",
        ),
        ("Sim [2] Art. 229.", "Sim [4] Art. 229."),
        ("Sim [1] § 1º, Lei 7.565/1986, art. 229.", "Sim [4] § 1º, Lei 7.565/1986, art. 229."),
    ],
)
def test_corrige_o_numero_quando_ha_um_so_trecho_com_o_artigo(antes, depois):
    feita = conferir(antes, TRECHOS)
    assert feita.texto == depois
    assert len(feita.corrigidas) == 1 and not feita.nao_lidas


@pytest.mark.parametrize(
    "texto",
    [
        "Sim [2] Resolução 400, art. 27, II.",
        "Sim [1] Art. 27.",  # duas normas têm o artigo 27: não dá para saber qual
        "Sim [5] Resolução 400, art. 29.",  # a 813 traz o artigo 29 da 400 por dentro
        "Sim [1] Resolução 400, art. 27-A.",
        "Sim [2]. O art. 229 é outro assunto.",
        "Sim [1, 2].",
        "Sim.",
    ],
)
def test_nao_mexe_no_que_esta_certo_ou_em_duvida(texto):
    feita = conferir(texto, TRECHOS)
    assert feita.texto == texto
    assert not feita.corrigidas and not feita.nao_lidas


@pytest.mark.parametrize(
    "citacao",
    [
        "Resolução 280, art. 26",  # o trecho 1 é o art. 26 da 400
        "Resolução 280, art. 29",  # a 813 cita o art. 29 da 400, e não o da 280
        "Código Brasileiro de Aeronáutica, art. 26",
    ],
)
def test_mesmo_numero_de_artigo_em_outra_norma_e_apontado(citacao):
    n = 5 if "29" in citacao else 1
    feita = conferir(f"Sim [{n}] {citacao}.", TRECHOS)
    assert feita.texto == f"Sim [?] {citacao}."
    assert feita.nao_lidas == [citacao]


def test_artigo_que_a_ia_nao_leu_perde_o_numero_e_e_apontado():
    feita = conferir("Sim [2] Resolução 400, art. 99. Pode [8].", TRECHOS)
    assert feita.texto == "Sim [?] Resolução 400, art. 99. Pode [?]."
    assert feita.nao_lidas == ["Resolução 400, art. 99", "[8]"]
