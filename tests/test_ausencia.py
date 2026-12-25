"""A regra que não existe: como a resposta é lida e quando a segunda leitura acontece."""

import pytest

from copiloto import ausencia
from copiloto.generate import Resposta
from copiloto.pricing import Uso
from copiloto.recusa import RECUSA_1
from copiloto.retrieve import Trecho

NEGATIVA = "Os trechos tratam de bagagem.\nConclusão: não há essa regra nas normas consultadas."


@pytest.mark.parametrize(
    ("resposta", "esperado"),
    [
        ("A regra é X.\n\nConclusão: Sim, pode.", "sim"),
        ("**Conclusão:** Não. O prazo passou.", "nao"),
        ("Conclusão: depende do voo.", "depende"),
        (NEGATIVA, "nao"),
        (f"{RECUSA_1}\n\nAviso.", "nao"),
        ("Conclusão: a norma não prevê isso.", "nao"),
        ("Conclusão: simples assim.", None),
        ("Conclusão: o prazo é de 7 dias.", None),
        ("Sim, pode.", None),
    ],
)
def test_conclusao(resposta, esperado):
    assert ausencia.conclusao(resposta) == esperado


def artigos(*nomes, texto="texto"):
    return [Trecho(f"{texto} {n}", "res400", n) for n in nomes]


def test_proximos_nao_repete_o_que_ja_foi_lido_e_mistura_as_duas_buscas():
    ordem = artigos(*(f"art{n}" for n in range(1, 30)))
    ordem[25] = Trecho("violão na cabine", "res400", "art26")
    saida = [t.artigo for t in ausencia.proximos("posso levar violão?", ordem[:3], ordem)]
    assert saida[:2] == ["art4", "art26"]
    assert len(saida) == len(set(saida)) == ausencia.MAIS_ARTIGOS
    assert not {"art1", "art2", "art3"} & set(saida)


def test_proximos_sem_mais_nada_para_ler():
    ordem = artigos("art1", "art2")
    assert ausencia.proximos("algo", ordem, ordem) == []


class Modelo:
    def __init__(self, *respostas):
        self.respostas, self.pedidos = list(respostas), []

    def conversar(self, sistema, mensagem):
        self.pedidos.append(mensagem)
        return Resposta(self.respostas.pop(0), Uso(1, 1), "stop")


def test_so_le_mais_quando_a_primeira_leitura_nao_achou():
    modelo = Modelo("A regra.\nConclusão: sim.")
    leitura = ausencia.ler(modelo, "p", artigos("art1"), lambda: pytest.fail("não devia ler mais"))
    assert not leitura.ausente
    assert len(modelo.pedidos) == 1


def test_a_segunda_leitura_corrige_a_negativa():
    modelo = Modelo(NEGATIVA, "A regra está no art. 9.\nConclusão: sim.")
    leitura = ausencia.ler(modelo, "p", artigos("art1"), lambda: artigos("art9"))
    assert (leitura.ausente, leitura.texto) == (False, "A regra está no art. 9.\nConclusão: sim.")
    # As citações da resposta apontam para os trechos da segunda leitura.
    assert [t.artigo for t in leitura.trechos] == ["art9"]
    assert "art9" in modelo.pedidos[1] and "art1" not in modelo.pedidos[1]


def test_nao_encontrei_tambem_abre_a_segunda_leitura():
    modelo = Modelo(RECUSA_1, "A regra está no art. 9.\nConclusão: sim.")
    leitura = ausencia.ler(
        modelo, "p", artigos("art1"), lambda: artigos("art9"), recusar=lambda p: None
    )
    assert (leitura.ausente, [t.artigo for t in leitura.trechos]) == (False, ["art9"])


def test_pergunta_que_deve_ser_recusada_nao_gasta_a_segunda_leitura():
    modelo = Modelo(RECUSA_1)
    leitura = ausencia.ler(
        modelo, "p", artigos("art1"), lambda: pytest.fail("não devia ler mais"), lambda p: "Recusa."
    )
    assert (leitura.ausente, leitura.texto) == (False, "Recusa.")


@pytest.mark.parametrize("segunda", [NEGATIVA, RECUSA_1, "Conclusão: depende do caso."])
def test_a_negativa_fica_quando_a_segunda_leitura_nao_acha(segunda):
    modelo = Modelo(NEGATIVA, segunda)
    leitura = ausencia.ler(modelo, "p", artigos("art1"), lambda: artigos("art9"))
    assert (leitura.ausente, leitura.texto) == (True, NEGATIVA)
    assert [t.artigo for t in leitura.lidos] == ["art1", "art9"]
