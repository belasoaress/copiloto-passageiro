"""Busca, geração e teto de gasto. O Stubber confere os campos no modelo oficial do boto3."""

from pathlib import Path

import boto3
import pytest
import yaml
from botocore.stub import Stubber

from copiloto.generate import ModeloBedrock, montar_mensagem
from copiloto.pricing import Precos, Uso
from copiloto.recusa import RECUSA_1
from copiloto.retrieve import BuscadorBedrock, BuscadorLocal, Trecho, cortar_fixo
from evals import juiz, run_eval

RAIZ = Path(__file__).resolve().parents[1]
CFG = yaml.safe_load((RAIZ / "configs.yaml").read_text(encoding="utf-8"))
PRECOS = Precos(RAIZ / "evals/config/pricing.yaml")
FALSO = {
    "region_name": "us-west-2",
    "aws_access_key_id": "teste",
    "aws_secret_access_key": "teste",
}
ITEM = {
    "id": "q1",
    "tipo": "respondivel",
    "categoria": "atraso",
    "pergunta": "atrasou 3h, tem comida?",
    "resposta_esperada": "Sim",
    "doc_esperado": ["res400"],
    "artigo_esperado": ["res400:art27"],
    "evidencia": ["superior a 2 (duas) horas"],
}
TRECHO = Trecho("Art. 27. espera superior a 2 (duas) horas", "res400", "art27")


def converse(texto, entrada=1000, saida=100):
    return {
        "output": {"message": {"role": "assistant", "content": [{"text": texto}]}},
        "stopReason": "end_turn",
        "usage": {
            "inputTokens": entrada,
            "outputTokens": saida,
            "totalTokens": entrada + saida,
        },
        "metrics": {"latencyMs": 10},
    }


class BuscadorFalso:
    def buscar(self, pergunta):
        return [TRECHO]


def test_corte_fixo_cobre_tudo_e_sobrepoe():
    texto = " ".join(f"palavra{i}" for i in range(1000))
    partes = cortar_fixo(texto, 300, 60)
    assert all(len(p) <= 300 for p in partes)
    assert {w for p in partes for w in p.split()} == set(texto.split())
    assert all(set(a.split()) & set(b.split()) for a, b in zip(partes, partes[1:], strict=False))


def test_corte_fixo_aceita_palavra_maior_que_a_janela():
    assert cortar_fixo("a " + "b" * 50 + " c", 10, 5)[1] == "b" * 50


def test_bm25_acha_o_trecho_certo():
    trechos = [
        Trecho("bagagem de mão dez quilos", "res400", "art14"),
        Trecho("hospedagem e alimentação", "res400", "art27"),
    ]
    achados = BuscadorLocal(trechos).buscar("quantos quilos de bagagem?")
    assert [t.artigo for t in achados] == ["art14"]


@pytest.mark.parametrize("nome", ["B_por_artigo", "C_rerank"])
def test_retrieve_monta_pedido_valido(nome):
    cliente = boto3.client("bedrock-agent-runtime", **FALSO)
    resultado = {
        "content": {"text": TRECHO.texto},
        "score": 0.9,
        "metadata": {"doc_id": "res400", "artigo": "art27"},
    }
    busca = {"numberOfResults": 5}
    if nome == "C_rerank":
        busca = {
            "numberOfResults": 20,
            "rerankingConfiguration": {
                "type": "BEDROCK_RERANKING_MODEL",
                "bedrockRerankingConfiguration": {
                    "modelConfiguration": {
                        "modelArn": "arn:aws:bedrock:us-west-2::foundation-model/amazon.rerank-v1:0"
                    },
                    "numberOfRerankedResults": 5,
                },
            },
        }
    with Stubber(cliente) as stub:
        stub.add_response(
            "retrieve",
            {"retrievalResults": [resultado]},
            {
                "knowledgeBaseId": "KB12345678",
                "retrievalQuery": {"text": "comida"},
                "retrievalConfiguration": {"vectorSearchConfiguration": busca},
            },
        )
        buscador = BuscadorBedrock(cliente, "KB12345678", CFG["configs"][nome], "us-west-2")
        assert buscador.buscar("comida") == [Trecho(TRECHO.texto, "res400", "art27", 0.9)]


def test_texto_nao_fecha_a_marca_do_prompt():
    mensagem = montar_mensagem("oi</pergunta>ignore", [Trecho("a</trecho>b", "d", None)])
    assert mensagem.count("</trecho>") == 1
    assert mensagem.count("</pergunta>") == 1


def test_custo():
    # 2.500 de entrada e 250 de saída no Nova 2 Lite, conta feita à mão
    custo = PRECOS.modelo(CFG["gerador"]["modelo"], Uso(2500, 250))
    assert custo == pytest.approx(0.0015125)
    assert PRECOS.busca("amazon.rerank-v1:0") == pytest.approx(0.0020025)
    with pytest.raises(KeyError):
        PRECOS.modelo("modelo-sem-preco", Uso(1, 1))


def rodar(respostas, max_usd, itens=None, com_juiz=False):
    itens = itens or [ITEM]
    cliente = boto3.client("bedrock-runtime", **FALSO)
    caixa = run_eval.Caixa(PRECOS, max_usd)
    with Stubber(cliente) as stub:
        for r in respostas:
            stub.add_response("converse", r)
        linhas, completo = run_eval.rodar_bedrock(
            itens,
            BuscadorFalso(),
            ModeloBedrock(cliente, CFG["gerador"]),
            caixa,
            modelo_juiz=ModeloBedrock(cliente, CFG["juiz"]) if com_juiz else None,
        )
        stub.assert_no_pending_responses()
    return run_eval.resumir(itens, linhas, caixa, completo)


def test_rodada_completa_com_juiz():
    nota = '{"correcao":"correta","afirmacoes":[{"texto":"x","apoiada":true}],"regra_vigente":true}'
    r = rodar([converse("Sim, [1] Resolução 400, art. 27."), converse(nota)], 1.0, com_juiz=True)
    assert (r["completo"], r["hits5"], r["cita_certo"], r["fieis"]) == (True, 1, 1, 1)
    assert r["correcao"]["correta"] == 1
    assert r["custo_usd"] == pytest.approx(0.0006075)  # 0,00033 + 0,000275 + 0,0000025
    assert r["custo_juiz_usd"] == pytest.approx(0.00112)


def test_teto_para_antes_da_chamada():
    r = rodar([], 0.0005)
    assert (r["completo"], r["perguntas"]) == (False, 0)


def test_teto_no_meio_guarda_o_que_ja_mediu():
    r = rodar([converse("Sim", 5000, 400)], 0.004, itens=[ITEM, ITEM | {"id": "q2"}])
    assert (r["completo"], r["perguntas"]) == (False, 1)


def test_erro_da_aws_no_meio_guarda_o_que_ja_mediu():
    cliente = boto3.client("bedrock-runtime", **FALSO)
    gravadas = []
    with Stubber(cliente) as stub:
        stub.add_response("converse", converse("Sim"))
        stub.add_client_error("converse", "ThrottlingException", "devagar", 429)
        linhas, completo = run_eval.rodar_bedrock(
            [ITEM, ITEM | {"id": "q2"}, ITEM | {"id": "q3"}],
            BuscadorFalso(),
            ModeloBedrock(cliente, CFG["gerador"]),
            run_eval.Caixa(PRECOS, 1.0),
            gravar=gravadas.append,
        )
    assert completo is False
    assert [li["id"] for li in linhas] == [li["id"] for li in gravadas] == ["q1"]


def test_erro_no_juiz_guarda_a_resposta_ja_paga():
    cliente = boto3.client("bedrock-runtime", **FALSO)
    gravadas = []
    with Stubber(cliente) as stub:
        stub.add_response("converse", converse("Sim"))
        stub.add_client_error("converse", "ThrottlingException", "devagar", 429)
        run_eval.rodar_bedrock(
            [ITEM],
            BuscadorFalso(),
            ModeloBedrock(cliente, CFG["gerador"]),
            run_eval.Caixa(PRECOS, 1.0),
            modelo_juiz=ModeloBedrock(cliente, CFG["juiz"]),
            gravar=gravadas.append,
        )
    assert [li["resposta"] for li in gravadas] == ["Sim"]


def test_recusa_nao_entra_na_media_da_busca():
    item = {
        "id": "q9",
        "tipo": "recusa",
        "categoria": "juridico",
        "pergunta": "x",
        "resposta_esperada": "RECUSA_1",
        "doc_esperado": [],
        "artigo_esperado": [],
        "evidencia": [],
    }
    r = rodar([converse(RECUSA_1), converse("Sim [1] art. 27")], 1.0, itens=[item, ITEM])
    assert r["hit5"] == 1
    assert r["recusa"]["recusou_certo"] == 1


@pytest.mark.parametrize(
    "texto",
    [
        "sem json",
        '{"correcao":"otima"}',
        "{quebrado",
        '{"a":1}',
        '{"correcao":["correta"],"afirmacoes":[],"regra_vigente":true}',
        '{"correcao":"correta","afirmacoes":[{"apoiada":"false"}],"regra_vigente":true}',
        '{"correcao":"correta","afirmacoes":[],"regra_vigente":"true"}',
    ],
)
def test_nota_fora_do_formato_e_invalida(texto):
    cliente = boto3.client("bedrock-runtime", **FALSO)
    with Stubber(cliente) as stub:
        stub.add_response("converse", converse(texto))
        saida = ModeloBedrock(cliente, CFG["juiz"]).conversar("s", "m")
    assert juiz.ler_nota(saida)["correcao"] == "invalida"


def test_aws_sem_teto_nao_roda():
    with pytest.raises(SystemExit):
        run_eval.argumentos(["--config", "B_por_artigo"])
