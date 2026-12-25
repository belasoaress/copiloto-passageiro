"""Versão no computador: busca por sentido, tela e medição, sem ligar nenhuma IA."""

import datetime as dt
import json
import threading
import urllib.error
import urllib.request
from dataclasses import replace

import pytest
import yaml

from copiloto import local, pricing
from copiloto.ausencia import FRASE, PROMPT_AUSENCIA
from copiloto.generate import Resposta, montar_mensagem
from copiloto.pricing import Uso
from copiloto.recusa import (
    AVISO,
    RECUSA_1,
    RECUSA_2,
    classificar,
    padronizar,
    texto_alem_da_recusa,
)
from copiloto.retrieve import Trecho
from scripts import app_local

TRECHOS = [
    Trecho("Norma · Art. 1\n\nmala", "res400", "art1"),
    Trecho("Norma · Art. 2\n\natraso", "res400", "art2"),
]


def test_busca_por_sentido_ordena_e_guarda_os_vetores(tmp_path):
    chamadas = []

    def calcular(textos):
        chamadas.append(len(textos))
        return [[1.0, 0.0] if "mala" in t else [0.0, 1.0] for t in textos]

    for _ in range(2):
        busca = local.BuscadorSentido(TRECHOS, calcular, "m", tmp_path, 2)
        assert busca.buscar("sumiu a mala")[0].artigo == "art1"
    # A segunda vez só calcula a pergunta: os trechos vêm do arquivo guardado.
    assert chamadas == [2, 1, 1]


def test_busca_ampla_poe_na_frente_o_artigo_citado_e_respeita_o_tamanho():
    tres = [replace(TRECHOS[0], artigo=a, texto="x" * 10) for a in ("art1", "art7", "art25-B")]
    busca = local.BuscadorAmplo(Lista(*tres), 2)
    assert [t.artigo for t in busca.buscar("o que diz o art. 25-b?")] == ["art25-B", "art1"]
    assert [t.artigo for t in busca.buscar("e a mala?")] == ["art1", "art7"]
    assert len(local.BuscadorAmplo(Lista(*tres), 3, 25).buscar("e a mala?")) == 2
    assert len(local.BuscadorAmplo(Lista(*tres), 3, 5).buscar("e a mala?")) == 1


def test_limite_de_letras_vale_so_para_o_vetor(tmp_path):
    vistos = []

    def calcular(textos):
        vistos.extend(textos)
        return [[1.0] for _ in textos]

    busca = local.BuscadorSentido(TRECHOS, calcular, "m", tmp_path, 1, 5)
    assert vistos == ["Norma", "Norma"]
    assert busca.buscar("x")[0].texto == TRECHOS[0].texto


def test_escolher_busca_troca_so_a_ia_de_busca():
    config = {"gerador": 1, "embedding": 2, "embedding_ampla": 3}
    assert local.escolher_busca(config, "sentido") is config
    assert local.escolher_busca(config, "ampla")["embedding"] == 3


class Lista:
    def __init__(self, *trechos):
        self.trechos = list(trechos)

    def buscar(self, pergunta):
        return self.trechos


def test_busca_hibrida_premia_o_que_as_duas_acham_e_nao_repete():
    so_uma = Trecho("Norma · Art. 3\n\nvoo", "res400", "res400:art3")
    mala, atraso = TRECHOS
    busca = local.BuscadorHibrido([Lista(so_uma, mala), Lista(atraso, mala)], 2)
    achados = busca.buscar("x")
    assert achados[0].artigo == mala.artigo
    assert len({t.artigo for t in achados}) == 2


def test_corretiva_so_entrega_o_que_serve_e_avalia_uma_vez():
    pedidos = []

    class Avaliador:
        def conversar(self, sistema, mensagem):
            pedidos.append(mensagem)
            return Resposta("Sim." if "atraso" in mensagem else "Não", Uso(1, 1), "stop")

    busca = local.BuscadorCorretivo(Lista(*TRECHOS), Avaliador(), 5)
    assert busca.buscar("x") == busca.buscar("x") == [TRECHOS[1]]
    assert len(pedidos) == 2
    assert local.BuscadorCorretivo(Lista(TRECHOS[0]), Avaliador()).buscar("x") == []


def test_sem_busca_manda_so_a_pergunta():
    assert local.montar_buscador("nenhuma", TRECHOS, {}, None, 5).buscar("x") == []
    assert montar_mensagem("posso <b>?", None) == "<pergunta>posso ‹b›?</pergunta>"
    assert "<trechos>" in montar_mensagem("posso?", [])


def test_servidor_fora_do_ar_vira_falha_clara():
    with pytest.raises(local.FalhaLocal):
        local.ModeloLocal({"modelo": "m", "porta": 9, "max_tokens": 5, "temperatura": 0}).conversar(
            "s", "m"
        )


def test_versao_local_nao_tem_custo():
    precos = pricing.SemCusto()
    assert precos.modelo("qualquer", Uso(10, 10)) == precos.busca() == precos.em_reais(1) == 0


class ModeloFixo:
    def conversar(self, sistema, mensagem):
        return Resposta("Pode [2, 1] sim.", Uso(1, 1), "stop")


class BuscaFixa:
    def buscar(self, pergunta):
        return TRECHOS + TRECHOS[:1]


@pytest.fixture
def tela():
    normas = {"res400": {"url": "https://exemplo"}}
    servidor = app_local.criar_servidor(
        0, lambda p, d: app_local.responder(p, BuscaFixa(), ModeloFixo(), normas) | {"data": str(d)}
    )
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}"
    servidor.shutdown()
    servidor.server_close()


def pedir(url, dados, tipo="application/json"):
    pedido = urllib.request.Request(url, json.dumps(dados).encode(), {"Content-Type": tipo})
    with urllib.request.urlopen(pedido, timeout=5) as r:
        return json.load(r)


def test_tela_usa_a_data_do_voo_e_sem_ela_vale_hoje(tela):
    com_data = pedir(f"{tela}/perguntar", {"pergunta": "posso?", "data": "2026-02-18"})
    assert com_data["data"] == "2026-02-18"
    assert pedir(f"{tela}/perguntar", {"pergunta": "posso?"})["data"] == str(dt.date.today())


def test_tela_responde_e_marca_os_trechos_citados(tela):
    dados = pedir(f"{tela}/perguntar", {"pergunta": "posso?"})
    assert dados["resposta"] == "Pode [2, 1] sim."
    assert [f["citado"] for f in dados["fontes"]] == [True, True, False]
    assert dados["fontes"][0]["texto"] == "mala"


@pytest.mark.parametrize(
    ("dados", "tipo", "codigo"),
    [
        ({"pergunta": ""}, "application/json", 400),
        ({"pergunta": "a" * 501}, "application/json", 400),
        (["pergunta"], "application/json", 400),
        ({"pergunta": "oi", "data": "31/12/2026"}, "application/json", 400),
        ({"pergunta": "oi", "data": 20261010}, "application/json", 400),
        ({"pergunta": "oi", "data": "2026-02-17"}, "application/json", 400),
        ({"pergunta": "oi"}, "text/plain", 404),
    ],
)
def test_tela_recusa_pedido_invalido(tela, dados, tipo, codigo):
    with pytest.raises(urllib.error.HTTPError) as erro:
        pedir(f"{tela}/perguntar", dados, tipo)
    assert erro.value.code == codigo


@pytest.mark.parametrize(
    ("palavra", "certeza", "esperado"),
    [
        ("JURIDICO", 1.0, "RECUSA_2"),
        ("Contagem.", 1.0, "RECUSA_1"),
        ("PESSOAL", 1.0, "RECUSA_1"),
        ("FORA", 0.99, "RECUSA_1"),
        ("FORA", 0.98, None),
        ("NORMA", 1.0, None),
        ("não sei", 1.0, None),
        ("", 1.0, None),
    ],
)
def test_triagem_so_recusa_com_palavra_conhecida_e_certeza(palavra, certeza, esperado):
    class Modelo:
        def classificar(self, sistema, mensagem):
            return palavra, certeza

    recusa = local.Triagem(Modelo()).recusar("posso?")
    assert (classificar(recusa) if recusa else None) == esperado
    assert not (recusa and texto_alem_da_recusa(recusa))


@pytest.mark.parametrize(
    ("resposta", "esperado"),
    [
        ("Pode [1].\n\nConclusão: Sim.", "Pode [1].\n\nConclusão: Sim."),
        ("Pode [1].\n\n**Conclusão:** Depende.", "recusa"),
        (f"{RECUSA_1}\n\n{AVISO}", "recusa"),
    ],
)
def test_triagem_so_troca_resposta_inconclusiva(resposta, esperado):
    class Recusa(local.Triagem):
        def recusar(self, pergunta):
            return "recusa"

    assert Recusa(None).conferir("posso?", resposta) == esperado


def test_resposta_inconclusiva_fica_quando_a_triagem_nao_recusa():
    class Segue(local.Triagem):
        def recusar(self, pergunta):
            return None

    assert Segue(None).conferir("posso?", "Conclusão: depende.") == "Conclusão: depende."


def test_padroniza_so_a_recusa_sem_afirmacao_a_mais():
    quase = RECUSA_2.replace("indenização", "indenização a receber")
    certa = f"{RECUSA_2}\n\n{AVISO}"
    assert padronizar(f"{quase}\n\n{AVISO}") == certa
    assert padronizar(f"{RECUSA_1}\n\n{quase}\n\n{AVISO}") == certa
    assert padronizar(RECUSA_1) == f"{RECUSA_1}\n\n{AVISO}"
    for texto in (f"{RECUSA_1} Mas pode levar.", "Você pode pedir a indenização a receber."):
        assert padronizar(texto) == texto


def test_tela_corrige_a_citacao_e_avisa_do_artigo_nao_lido():
    class Trocada(ModeloFixo):
        def conversar(self, sistema, mensagem):
            texto = "Pode [1] Resolução 400, art. 2. E [2] Resolução 400, art. 9."
            return Resposta(texto, Uso(1, 1), "stop")

    normas = {"res400": {"url": "https://exemplo"}}
    saida = app_local.responder(
        "posso?", local.BuscadorAmplo(Lista(*TRECHOS), 2), Trocada(), normas
    )
    assert saida["resposta"].startswith("Pode [2] Resolução 400, art. 2.")
    assert [f["citado"] for f in saida["fontes"]] == [False, True]
    assert saida["nao_lidas"] == ["Resolução 400, art. 9"]


def test_tela_nao_mostra_fontes_na_recusa():
    class Recusa(ModeloFixo):
        def conversar(self, sistema, mensagem):
            return Resposta(RECUSA_2, Uso(1, 1), "stop")

    saida = app_local.responder(
        "posso?", BuscaFixa(), Recusa(), {"res400": {"url": "https://exemplo"}}
    )
    assert saida == {"resposta": RECUSA_2, "fontes": []}


def test_tela_le_mais_artigos_antes_de_dizer_que_a_regra_nao_existe():
    class Fila(ModeloFixo):
        def __init__(self, *textos):
            self.textos = list(textos)

        def conversar(self, sistema, mensagem):
            return Resposta(self.textos.pop(0), Uso(1, 1), "stop")

    normas = {"res400": {"url": "https://exemplo"}}
    negou, achou = f"Conclusão: {FRASE}.", "A regra [1] Resolução 400, art. 2.\nConclusão: sim."
    busca = local.BuscadorAmplo(Lista(*TRECHOS), 1)

    saida = app_local.responder("posso?", busca, Fila(negou, achou), normas)
    assert (saida["resposta"], saida["ausente"]) == (achou, False)
    # O [1] da resposta é da segunda leitura; o que foi lido antes fica sem número.
    vistos = [(f["n"], f["chave"], f["citado"]) for f in saida["fontes"]]
    assert vistos[0] == (1, "res400:art2", True)
    assert (None, "res400:art1", False) in vistos

    saida = app_local.responder("posso?", busca, Fila(negou, RECUSA_1), normas)
    assert (saida["resposta"], saida["ausente"]) == (negou, True)
    assert {f["chave"] for f in saida["fontes"]} >= {"res400:art1", "res400:art2"}


def test_tela_usa_a_instrucao_da_regra_que_nao_existe():
    vistos = []

    class Modelo(ModeloFixo):
        def conversar(self, sistema, mensagem):
            vistos.append(sistema)
            return super().conversar(sistema, mensagem)

    app_local.responder("posso?", BuscaFixa(), Modelo(), {"res400": {"url": "https://exemplo"}})
    assert vistos == [PROMPT_AUSENCIA.read_text(encoding="utf-8")]


@pytest.mark.parametrize(
    ("texto", "esperado"),
    [
        ("Pode [2].", {2}),
        ("Pode [Resolução 400/2016, art. 1º].", {1}),
        ("Pode [Resolução 400, artigo 2].", {2}),
        ("Pode [Resolução 813/2026, art. 1].", set()),
        ("Pode [Resolução 400, art. 9].", set()),
        ("Pode [art. 1].", set()),
    ],
)
def test_marca_o_trecho_citado_sem_numero(texto, esperado):
    assert app_local.trechos_citados(texto, TRECHOS) == esperado


def test_ia_padrao_da_tela_existe_nas_alternativas():
    config = yaml.safe_load((app_local.RAIZ / "configs.yaml").read_text(encoding="utf-8"))["local"]
    assert "gemma" in local.escolher_modelo(config, "gemma12")["gerador"]["modelo"]
    assert local.escolher_modelo(config, "qwen4")["gerador"] == config["gerador"]


def test_escolher_modelo_troca_so_o_gerador():
    config = {"gerador": {"porta": 1, "max_tokens": 5}, "embedding": {"porta": 2}}
    config["alternativas"] = {"maior": {"porta": 3}}
    assert local.escolher_modelo(config, None) is config
    trocado = local.escolher_modelo(config, "maior")
    assert trocado["gerador"] == {"porta": 3, "max_tokens": 5}
    assert trocado["embedding"] == {"porta": 2} and config["gerador"]["porta"] == 1
    with pytest.raises(SystemExit):
        local.escolher_modelo(config, "outra")


def test_pagina_nao_busca_nada_fora_e_nao_monta_html_com_texto_da_ia(tela):
    with urllib.request.urlopen(tela, timeout=5) as r:
        pagina = r.read().decode()
    assert "http://" not in pagina and "https://" not in pagina
    assert not any(p in pagina for p in ("innerHTML", "insertAdjacentHTML", "document.write"))
    assert not any(p in pagina for p in ("localStorage", "sessionStorage"))
    assert f'"{AVISO}"' in pagina  # a tela tira da resposta o aviso que já está no rodapé
