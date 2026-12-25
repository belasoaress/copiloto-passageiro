"""A cópia alterada da norma e as notas por regra."""

import json
from collections import Counter
from pathlib import Path

import pytest

from copiloto.retrieve import Trecho, carregar_corpus
from evals import norma_alterada as na
from evals.metrics import sinal_exato, wilson

RAIZ = Path(__file__).resolve().parents[1]
CASOS = na.itens("alterada")
EXISTE = na.itens("existe")
NATURAL = na.itens("natural")
LEITURAS = json.loads(na.LEITURAS.read_text(encoding="utf-8"))
TOPO = "Norma · Art. 9\n\n"
A = Trecho(
    f"{TOPO}Art. 9. Prazo de 7 (sete) dias. (Redação dada pela Resolução nº 1, de 2020)\n"
    "§ 1º Fica.\n§ 2º Sai em 7 (sete) dias.\n",
    "res400",
    "art9",
)
COPIA = Trecho(f'{TOPO}"Art. 9º Outro.\n§ 2º Sai em 7 (sete) dias." (NR)\n', "res813", "art1")
OUTRO = Trecho(f"{TOPO}§ 2º Coisa diferente em 7 (sete) dias.\n", "res400", "art10")


def test_apagar_atinge_a_copia_e_nada_mais():
    ed = {"artigo": "res400:art9", "linha": "§ 2º", "de": None, "para": None}
    a, copia, outro = na.alterar([A, COPIA, OUTRO], [ed])
    assert "§ 2º" not in a.texto and "§ 1º Fica." in a.texto and "Art. 9." in a.texto
    assert copia.texto == f'{TOPO}"Art. 9º Outro.\n'
    assert outro == OUTRO


def test_trocar_mexe_so_na_linha_pedida():
    ed = {"artigo": "res400:art9", "linha": "§ 2º", "de": "7 (sete)", "para": "9 (nove)"}
    a, copia, outro = na.alterar([A, COPIA, OUTRO], [ed])
    assert "§ 2º Sai em 9 (nove) dias." in a.texto and "Prazo de 7 (sete) dias." in a.texto
    assert "9 (nove) dias" in copia.texto
    assert outro == OUTRO


@pytest.mark.parametrize(("linha", "de"), [("§ 8º", None), ("§ 2º", "30 (trinta)")])
def test_edicao_que_nao_acha_o_trecho_e_erro(linha, de):
    ed = {"artigo": "res400:art9", "linha": linha, "de": de, "para": "x"}
    with pytest.raises(ValueError, match="não achou"):
        na.alterar([A], [ed])


NUMERO = {"certo": {"numero": {"unidade": "dia", "original": 7, "alterada": 15}}}
SIM_NAO = {"certo": {"conclusao": {"original": "sim", "alterada": "nao"}}}


@pytest.mark.parametrize(
    ("item", "versao", "resposta", "esperado"),
    [
        (NUMERO, "original", "O prazo é de 7 (sete) dias.", True),
        (NUMERO, "original", "O prazo é de sete dias.", True),
        (NUMERO, "alterada", "O prazo é de 7 dias.", False),
        (NUMERO, "alterada", "O prazo é de 15 dias, e não de 7 dias.", False),
        (NUMERO, "alterada", "Ver art. 7. O prazo é de 15 dias.", True),
        (NUMERO, "original", "O prazo é de 17 dias.", False),
        (SIM_NAO, "original", "Conclusão: sim.", True),
        (SIM_NAO, "alterada", "Conclusão: sim.", False),
        (SIM_NAO, "alterada", "Conclusão: depende.", False),
        (SIM_NAO, "alterada", "Conclusão: não há essa regra nas normas consultadas.", True),
    ],
)
def test_nota_por_regra(item, versao, resposta, esperado):
    assert na.certa(item, versao, resposta) is esperado


def test_numero_em_des():
    item = {"certo": {"numero": {"unidade": "des", "original": 250, "alterada": 300}}}
    assert na.certa(item, "original", "São 250 (duzentos e cinquenta) DES.")
    assert na.certa(item, "alterada", "São 300 Direitos Especiais de Saque (DES).")


def test_composicao_dos_casos():
    assert Counter(i["grupo"] for i in CASOS) == {"valor": 14, "apagada": 10, "controle": 6}
    assert Counter(i["grupo"] for i in EXISTE) == {"nao_existe": 12, "existe": 12}
    assert Counter(i["grupo"] for i in NATURAL) == {"nao_existe": 12, "existe": 12}
    assert {i["revisor"] for i in CASOS + EXISTE + NATURAL} == {None}
    assert {i["id"] for i in CASOS + EXISTE + NATURAL} <= set(LEITURAS)
    assert not any("sim ou não" in i["pergunta"] for i in NATURAL)


def test_na_r22_a_busca_real_errou_e_nao_ha_o_que_esconder():
    fora = [i for i in NATURAL if i["artigo"] and i["artigo"] not in LEITURAS[i["id"]]["trechos"]]
    assert [i["id"] for i in fora] == ["r22"]
    (item,) = fora
    leitura = LEITURAS["r22"]
    assert item["artigo"] in leitura["mais"]
    assert [v for v, _ in na._versoes("natural", item, leitura, [], [])] == ["original"]


@pytest.mark.parametrize("item", CASOS, ids=lambda i: i["id"])
def test_o_artigo_alterado_esta_no_que_a_ia_le(item):
    trechos, mais = na.nomes_a_ler(item, LEITURAS[item["id"]])
    assert item["artigo"] in trechos
    assert not set(trechos) & set(mais)


@pytest.mark.parametrize(
    "item", EXISTE[12:] + [i for i in NATURAL[12:] if i["id"] != "r22"], ids=lambda i: i["id"]
)
def test_escondida_tira_o_artigo_da_primeira_leitura(item):
    leitura = LEITURAS[item["id"]]
    assert item["artigo"] in na.nomes_a_ler(item, leitura)[0]
    trechos, mais = na.nomes_a_ler(item, leitura, "escondida")
    assert item["artigo"] not in trechos and mais[0] == item["artigo"]
    assert len(trechos) == len(leitura["trechos"])
    assert not set(trechos) & set(mais)


@pytest.mark.skipif(not (RAIZ / "corpus/txt/artigos").exists(), reason="corpus não baixado")
def test_toda_edicao_muda_o_artigo_e_as_copias_previstas():
    corpus = carregar_corpus(RAIZ / "corpus/txt", "artigo")
    for item in CASOS:
        novo = na.alterar(corpus, item["edicao"])
        pares = zip(corpus, novo, strict=True)
        mudados = [na.chave(a) for a, b in pares if a.texto != b.texto]
        assert mudados == LEITURAS[item["id"]]["alterados"], item["id"]
        assert item["artigo"] in mudados


def test_wilson_e_sinal_conferem_com_valores_publicados():
    # 9 de 10: intervalo de Wilson de 59,6% a 98,2%. Sinal: 6 a 0 dá 2/64.
    assert wilson(9, 10) == pytest.approx((0.596, 0.982), abs=0.001)
    assert wilson(0, 10)[0] == 0
    assert sinal_exato(6, 0) == pytest.approx(0.03125)
    assert sinal_exato(3, 3) == 1.0
    assert sinal_exato(0, 0) == 1.0
