"""Versão no computador: busca por sentido, tela e medição, sem ligar nenhuma IA."""

import json
import threading
import urllib.error
import urllib.request

import pytest

from copiloto import local, pricing
from copiloto.generate import Resposta
from copiloto.pricing import Uso
from copiloto.retrieve import Trecho
from scripts import app_local

TRECHOS = [
    Trecho("Norma · Art. 1\n\nmala", "res400", "res400:art1"),
    Trecho("Norma · Art. 2\n\natraso", "res400", "res400:art2"),
]


def test_busca_por_sentido_ordena_e_guarda_os_vetores(tmp_path):
    chamadas = []

    def calcular(textos):
        chamadas.append(len(textos))
        return [[1.0, 0.0] if "mala" in t else [0.0, 1.0] for t in textos]

    for _ in range(2):
        busca = local.BuscadorSentido(TRECHOS, calcular, "m", tmp_path, 2)
        assert busca.buscar("sumiu a mala")[0].artigo == "res400:art1"
    # A segunda vez só calcula a pergunta: os trechos vêm do arquivo guardado.
    assert chamadas == [2, 1, 1]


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
        0, lambda p: app_local.responder(p, BuscaFixa(), ModeloFixo(), normas)
    )
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    yield f"http://127.0.0.1:{servidor.server_port}"
    servidor.shutdown()
    servidor.server_close()


def pedir(url, dados, tipo="application/json"):
    pedido = urllib.request.Request(url, json.dumps(dados).encode(), {"Content-Type": tipo})
    with urllib.request.urlopen(pedido, timeout=5) as r:
        return json.load(r)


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
        ({"pergunta": "oi"}, "text/plain", 404),
    ],
)
def test_tela_recusa_pedido_invalido(tela, dados, tipo, codigo):
    with pytest.raises(urllib.error.HTTPError) as erro:
        pedir(f"{tela}/perguntar", dados, tipo)
    assert erro.value.code == codigo
