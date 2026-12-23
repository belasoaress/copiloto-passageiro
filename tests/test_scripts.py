"""Comandos que mexem com a AWS ou com a rede, testados com respostas falsas."""

import csv
import http.client
import io
import subprocess

import boto3
import pytest
import yaml
from botocore.exceptions import NoCredentialsError
from botocore.stub import Stubber

from copiloto.pricing import Precos
from corpus import fetch
from evals import calibrar, portao, run_eval
from scripts import conferir_conta, ingest
from tests.test_pipeline import CFG, FALSO, RAIZ


def test_ingestao_apaga_do_s3_o_que_saiu_do_corpus(tmp_path):
    (tmp_path / "novo.md").write_text("texto", encoding="utf-8")
    s3 = boto3.client("s3", **FALSO)
    with Stubber(s3) as stub:
        stub.add_response("put_object", {})
        chaves = [{"Key": "artigos/novo.md"}, {"Key": "artigos/velho.md"}]
        stub.add_response("list_objects_v2", {"Contents": chaves, "IsTruncated": False})
        stub.add_response("delete_object", {}, {"Bucket": "b", "Key": "artigos/velho.md"})
        apagadas = ingest.espelhar(s3, "b", "artigos", ingest.listar(tmp_path))
        stub.assert_no_pending_responses()
    assert apagadas == ["artigos/velho.md"]


def test_ingestao_sem_corpus_explica(tmp_path):
    with pytest.raises(SystemExit, match="corpus vazio"):
        ingest.listar(tmp_path / "nao_existe")


def test_pior_custo_da_ingestao(tmp_path):
    (tmp_path / "a.md").write_text("x" * 1_600_000, encoding="utf-8")
    precos = Precos(RAIZ / "evals/config/pricing.yaml")
    assert ingest.pior_custo([tmp_path / "a.md"], precos) == pytest.approx(0.02)


@pytest.mark.parametrize(
    ("status", "falhas", "ok"),
    [("COMPLETE", 0, True), ("COMPLETE", 1, False), ("FAILED", 0, False)],
)
def test_ingestao_mostra_o_motivo_da_falha(status, falhas, ok, capsys):
    agente = boto3.client("bedrock-agent", **FALSO)
    job = {
        "knowledgeBaseId": "KB12345678",
        "dataSourceId": "DS12345678",
        "ingestionJobId": "JOB1234567",
        "status": "STARTING",
        "startedAt": "2026-12-23T00:00:00Z",
        "updatedAt": "2026-12-23T00:00:00Z",
    }
    fim = {
        "status": status,
        "failureReasons": ["motivo da AWS"],
        "statistics": {"numberOfDocumentsFailed": falhas},
    }
    with Stubber(agente) as stub:
        stub.add_response("start_ingestion_job", {"ingestionJob": job})
        stub.add_response("get_ingestion_job", {"ingestionJob": job | fim})
        assert ingest.sincronizar(agente, "KB12345678", "DS12345678", pausa_s=0) is ok
    assert "motivo da AWS" in capsys.readouterr().err


def conferir(arn, regiao="AVAILABLE"):
    sts, bedrock = boto3.client("sts", **FALSO), boto3.client("bedrock", **FALSO)
    with Stubber(sts) as s, Stubber(bedrock) as b:
        s.add_response("get_caller_identity", {"Arn": arn})
        for _ in range(4):
            estado = {
                "modelId": "m",
                "agreementAvailability": {"status": "AVAILABLE"},
                "authorizationStatus": "AUTHORIZED",
                "entitlementAvailability": "AVAILABLE",
                "regionAvailability": regiao,
            }
            b.add_response("get_foundation_model_availability", estado)
        b.add_client_error("get_inference_profile", "AccessDeniedException")
        perfil = {
            "inferenceProfileName": "n",
            "inferenceProfileArn": "arn:aws:bedrock:us-west-2:123456789012:inference-profile/us.x",
            "models": [{}],
            "inferenceProfileId": "us.x",
            "status": "ACTIVE",
            "type": "SYSTEM_DEFINED",
        }
        b.add_response("get_inference_profile", perfil)
        return conferir_conta.conferir(sts, bedrock, CFG)


def test_conta_com_perfil_negado_nao_passa():
    problemas = conferir("arn:aws:sts::123456789012:assumed-role/dev/eu")
    assert len(problemas) == 1
    assert "perfil us.amazon.nova-2-lite" in problemas[0]


def test_conta_root_ou_modelo_fora_da_regiao_nao_passa():
    problemas = conferir("arn:aws:iam::123456789012:root", regiao="NOT_AVAILABLE")
    assert "root" in problemas[0]
    assert len(problemas) == 6


@pytest.mark.parametrize(("no_site", "codigo"), [(b"a" * 20_000, 0), (b"b" * 20_000, 1)])
def test_conferir_baixa_e_nao_grava(tmp_path, monkeypatch, no_site, codigo):
    monkeypatch.setattr(fetch, "RAW", tmp_path / "raw")
    monkeypatch.setattr(fetch, "MANIFESTO", tmp_path / "manifest.csv")
    fonte = yaml.safe_load((RAIZ / "corpus/fontes.yaml").read_text(encoding="utf-8"))["fontes"][0]
    monkeypatch.setattr(fetch, "ler_fontes", lambda: [fonte])
    monkeypatch.setattr(fetch, "baixar", lambda url: b"a" * 20_000)
    monkeypatch.setattr("sys.argv", ["fetch.py"])
    assert fetch.main() == 0
    antes = (tmp_path / "manifest.csv").read_bytes()

    monkeypatch.setattr(fetch, "baixar", lambda url: no_site)
    monkeypatch.setattr("sys.argv", ["fetch.py", "--conferir"])
    assert fetch.main() == codigo
    assert (tmp_path / "manifest.csv").read_bytes() == antes
    assert (tmp_path / "raw" / f"{fonte['doc_id']}.html").read_bytes() == b"a" * 20_000


def test_conferir_segue_quando_um_site_cai(monkeypatch, capsys):
    def baixar(url):
        raise fetch.FalhaNoDownload(url)

    monkeypatch.setattr(fetch, "baixar", baixar)
    monkeypatch.setattr("sys.argv", ["fetch.py", "--conferir"])
    assert fetch.main() == 1
    saida = capsys.readouterr()
    assert saida.err.count("NÃO CONFERIDA") == len(fetch.ler_fontes())
    assert "0 normas conferidas" in saida.out


@pytest.mark.parametrize("cai", [b"curto", http.client.IncompleteRead(b"")])
def test_conferir_segue_com_resposta_ruim(monkeypatch, capsys, cai):
    class Resposta(io.BytesIO):
        def read(self, *_):
            if isinstance(cai, Exception):
                raise cai
            return cai

    falhou = subprocess.CompletedProcess([], 56, b"", b"")
    monkeypatch.setattr(fetch.urllib.request, "urlopen", lambda *a, **k: Resposta())
    monkeypatch.setattr(fetch.shutil, "which", lambda nome: "curl")
    monkeypatch.setattr(fetch.subprocess, "run", lambda *a, **k: falhou)
    monkeypatch.setattr("sys.argv", ["fetch.py", "--conferir"])
    assert fetch.main() == 1
    assert capsys.readouterr().err.count("NÃO CONFERIDA") == len(fetch.ler_fontes())


@pytest.mark.parametrize("teto", ["nan", "0"])
def test_teto_da_ingestao_barra_antes_de_abrir_a_aws(monkeypatch, tmp_path, teto):
    (tmp_path / "a.md").write_text("x" * 1000, encoding="utf-8")
    monkeypatch.setattr(ingest, "listar", lambda pasta: [tmp_path / "a.md"])
    monkeypatch.setattr(ingest.boto3, "client", lambda *a, **k: pytest.fail("abriu a AWS"))
    opcoes = ["--config", "A_fixo", "--bucket", "b", "--kb", "k", "--data-source", "d"]
    monkeypatch.setattr("sys.argv", ["ingest.py", *opcoes, "--max-usd", teto])
    with pytest.raises(SystemExit, match="nada foi enviado"):
        ingest.main()


def test_conferir_conta_sem_login_explica(monkeypatch):
    def sem_login(*_):
        raise NoCredentialsError

    monkeypatch.setattr(conferir_conta, "conferir", sem_login)
    monkeypatch.setattr(conferir_conta.boto3, "client", lambda *a, **k: None)
    with pytest.raises(SystemExit, match="sem acesso à conta"):
        conferir_conta.main()


def test_portao_nao_aceita_dois_resumos(capsys):
    assert portao.main(["antigo.json", "novo.json"]) == 1
    assert "um resumo só" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("nomes", "valor", "motivo"),
    [
        (["A_fixo", "B_por_artigo"], "", "KB_B_POR_ARTIGO"),
        (["A_fixo", "B_errada"], "kb", "não existe"),
        (["A_fixo", "B_sem_topo"], "kb", "medição local"),
    ],
)
def test_configuracao_errada_para_antes_de_gastar(monkeypatch, nomes, valor, motivo):
    monkeypatch.setenv("KB_A_FIXO", "kb")
    monkeypatch.setenv("KB_B_POR_ARTIGO", valor)
    with pytest.raises(SystemExit, match=motivo):
        run_eval.bases_da_aws(CFG, nomes)


def test_csv_nao_leva_texto_de_norma_nem_resposta(tmp_path):
    linha = {"run_id": "r", "config": "A", "id": "q1", "resposta": "segredo", "trechos": ["x"]}
    linha |= {"hit5": 1.0, "juiz": {"correcao": "correta", "fiel": True, "regra_vigente": True}}
    run_eval.gravar_csv(tmp_path / "r.csv", [linha])
    with (tmp_path / "r.csv").open(encoding="utf-8", newline="") as arq:
        (lida,) = csv.DictReader(arq)
    assert lida["correcao"] == "correta"
    assert "segredo" not in lida.values()


JULGADAS = {
    ("r1", f"q{n}"): {"id": f"q{n}", "resposta": f"resposta {n}", "juiz": {"correcao": nota}}
    for n, nota in enumerate(["correta", "correta", "errada", "invalida"])
}


def test_planilha_de_calibracao_nao_mostra_a_nota_do_juiz():
    gold = {f"q{n}": {"pergunta": "p", "resposta_esperada": "e"} for n in range(4)}
    linhas = calibrar.planilha(JULGADAS, gold, 40)
    assert len(linhas) == 4
    assert all(list(li) == calibrar.CAMPOS and li["rotulo_humano"] == "" for li in linhas)


def test_calibracao_conta_nota_invalida_como_discordancia():
    rotulos = [
        {"rodada": "r1", "id": f"q{n}", "rotulo_humano": r}
        for n, r in enumerate(["correta", "Correta ", "errada", "errada"])
    ]
    medido = calibrar.medir(rotulos, JULGADAS, minimo=4)
    assert medido["juiz_vale"]
    # Observada 3/4; ao acaso (2*2 + 2*1)/16 = 3/8; kappa = (3/4 - 3/8) / (5/8) = 0,6.
    assert medido["kappa"] == pytest.approx(0.6)
    assert medido["matriz_humano_juiz"]["errada->invalida"] == 1
    with pytest.raises(ValueError, match="q0"):
        calibrar.medir([rotulos[0] | {"rotulo_humano": ""}], JULGADAS)


@pytest.mark.parametrize(("n", "motivo"), [(1, "amostra insuficiente"), (40, "não medido")])
def test_calibracao_nao_aprova_sem_base(n, motivo):
    julgadas = {("r1", f"q{i}"): {"juiz": {"correcao": "correta"}} for i in range(n)}
    rotulos = [{"rodada": "r1", "id": f"q{i}", "rotulo_humano": "correta"} for i in range(n)]
    medido = calibrar.medir(rotulos, julgadas)
    assert not medido["juiz_vale"]
    assert motivo in medido["motivo"]


@pytest.mark.parametrize("separador", [",", ";"])
def test_planilha_salva_pelo_excel(tmp_path, separador):
    arq = tmp_path / "p.csv"
    linhas = [separador.join(li) for li in (["rodada", "id", "rotulo_humano"], ["r1", "q1", "é"])]
    arq.write_text("\n".join(linhas), encoding="utf-8-sig")
    assert calibrar.ler_planilha(arq) == [{"rodada": "r1", "id": "q1", "rotulo_humano": "é"}]
    arq.write_text("\n".join(linhas), encoding="cp1252")
    with pytest.raises(ValueError, match="UTF-8"):
        calibrar.ler_planilha(arq)
