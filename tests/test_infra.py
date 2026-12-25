"""Garantias da infraestrutura, conferidas no template gerado. Nada aqui chama a AWS."""

from pathlib import Path

import pytest
import yaml

cdk = pytest.importorskip("aws_cdk")

# O jsii só carrega este módulo quando precisa e, se a carga falha, esconde o motivo. No CI isso
# derrubou um teste de forma intermitente; importar aqui evita a carga tardia e mostra o erro real.
import aws_cdk.cloud_assembly_schema  # noqa: E402, F401
from aws_cdk.assertions import Annotations, Match, Template  # noqa: E402

from copiloto import retrieve  # noqa: E402
from infra.app import REGIAO, montar  # noqa: E402
from infra.stacks import modelos  # noqa: E402

EMAIL = "alerta@example.com"
REPO = "dono@123/repo@456"


@pytest.fixture(autouse=True)
def _sem_config_do_ambiente(monkeypatch):
    for nome in ("EMAIL_ALERTA", "REPO_GITHUB", "OIDC_PROVIDER_ARN", "PAPEL_DEV"):
        monkeypatch.delenv(f"COPILOTO_{nome}", raising=False)


def _app(**contexto):
    app = cdk.App(context=contexto)
    montar(app)
    return app


def _templates(app):
    return {s.node.id: Template.from_stack(s) for s in app.node.children if cdk.Stack.is_stack(s)}


@pytest.fixture(scope="module")
def templates():
    return _templates(_app(email_alerta=EMAIL, repo_github=REPO))


def _propriedades(template, tipo):
    return [r["Properties"] for r in template.find_resources(tipo).values()]


def _declaracoes(template, efeito, tipo="AWS::IAM::Policy"):
    for politica in _propriedades(template, tipo):
        for declaracao in politica["PolicyDocument"]["Statement"]:
            if declaracao["Effect"] == efeito:
                yield declaracao


def _lista(valor):
    return valor if isinstance(valor, list) else [valor]


def test_bucket_privado_criptografado_e_removivel(templates):
    templates["copiloto-corpus"].has_resource(
        "AWS::S3::Bucket",
        {
            "DeletionPolicy": "Delete",
            "Properties": {
                "PublicAccessBlockConfiguration": {
                    "BlockPublicAcls": True,
                    "BlockPublicPolicy": True,
                    "IgnorePublicAcls": True,
                    "RestrictPublicBuckets": True,
                },
                "BucketEncryption": Match.any_value(),
            },
        },
    )
    templates["copiloto-corpus"].resource_count_is("Custom::S3AutoDeleteObjects", 1)


def test_nenhum_recurso_fica_para_tras_no_destroy(templates):
    for template in templates.values():
        for nome, recurso in template.to_json().get("Resources", {}).items():
            assert recurso.get("DeletionPolicy", "Delete") == "Delete", nome


def test_indice_e_embedding_tem_1024_dimensoes(templates):
    kb = templates["copiloto-kb"]
    indices = _propriedades(kb, "AWS::S3Vectors::Index")
    assert [i["Dimension"] for i in indices] == [1024, 1024]
    for indice in indices:
        assert set(indice["MetadataConfiguration"]["NonFilterableMetadataKeys"]) == {
            "AMAZON_BEDROCK_TEXT",
            "AMAZON_BEDROCK_METADATA",
        }
    dimensoes = [
        b["KnowledgeBaseConfiguration"]["VectorKnowledgeBaseConfiguration"][
            "EmbeddingModelConfiguration"
        ]["BedrockEmbeddingModelConfiguration"]["Dimensions"]
        for b in _propriedades(kb, "AWS::Bedrock::KnowledgeBase")
    ]
    assert dimensoes == [1024, 1024]


def test_cada_config_corta_o_seu_prefixo(templates):
    cortes = {
        f["DataSourceConfiguration"]["S3Configuration"]["InclusionPrefixes"][0]: f[
            "VectorIngestionConfiguration"
        ]["ChunkingConfiguration"]
        for f in _propriedades(templates["copiloto-kb"], "AWS::Bedrock::DataSource")
    }
    assert cortes == {
        "inteiro/": {
            "ChunkingStrategy": "FIXED_SIZE",
            "FixedSizeChunkingConfiguration": {"MaxTokens": 300, "OverlapPercentage": 20},
        },
        "artigos/": {"ChunkingStrategy": "NONE"},
    }


def test_curinga_so_no_rerank_que_nao_aceita_recurso(templates):
    com_curinga = [
        _lista(p["Action"])
        for template in templates.values()
        for p in _declaracoes(template, "Allow")
        if "*" in _lista(p["Resource"])
    ]
    assert com_curinga == [["bedrock:Rerank"], ["bedrock:Rerank"]]  # papel da KB B e do CI


def test_ci_so_faz_inferencia_e_so_no_repositorio(templates):
    ci = templates["copiloto-ci-oidc"]
    acoes = {acao for p in _declaracoes(ci, "Allow") for acao in _lista(p["Action"])}
    assert acoes == {"bedrock:InvokeModel", "bedrock:Retrieve", "bedrock:Rerank"}

    (papel,) = _propriedades(ci, "AWS::IAM::Role")
    (confianca,) = papel["AssumeRolePolicyDocument"]["Statement"]
    assert confianca["Condition"] == {
        "StringEquals": {
            "token.actions.githubusercontent.com:aud": "sts.amazonaws.com",
            "token.actions.githubusercontent.com:sub": [
                "repo:dono@123/repo@456:pull_request",
                "repo:dono@123/repo@456:ref:refs/heads/main",
            ],
        }
    }


@pytest.mark.parametrize("repo", ["*", "dono/*", "dono", "dono/repo:*"])
def test_repositorio_com_curinga_ou_incompleto_e_recusado(repo):
    with pytest.raises(Exception, match="repo_github inválido"):
        _app(email_alerta=EMAIL, repo_github=repo)


def _orcamento(templates, teto):
    (orcamento,) = [
        o
        for o in _propriedades(templates["copiloto-guard"], "AWS::Budgets::Budget")
        if o["Budget"]["BudgetLimit"] == {"Amount": teto, "Unit": "USD"}
    ]
    avisos = []
    for aviso in orcamento["NotificationsWithSubscribers"]:
        assert aviso["Subscribers"] == [{"Address": EMAIL, "SubscriptionType": "EMAIL"}]
        n = aviso["Notification"]
        avisos.append((n["NotificationType"], n["ThresholdType"], n["Threshold"]))
    return orcamento["Budget"], avisos


def test_consumo_de_20_dolares_nao_desconta_credito(templates):
    orcamento, avisos = _orcamento(templates, 20)
    assert orcamento["CostTypes"] == {"IncludeCredit": False, "IncludeRefund": False}
    assert avisos == [("ACTUAL", "PERCENTAGE", pct) for pct in (25, 50, 80)]


def test_cartao_avisa_no_primeiro_centavo_liquido(templates):
    orcamento, avisos = _orcamento(templates, 1)
    assert orcamento["Metrics"] == ["NetUnblendedCost"]
    assert "CostTypes" not in orcamento  # a API recusa os dois juntos
    assert avisos == [("ACTUAL", "PERCENTAGE", 1)]  # 1% de US$ 1 = US$ 0,01


def test_a_100_por_cento_o_bedrock_e_negado_ao_ci_sem_aprovacao(templates):
    corte = templates["copiloto-corte"]
    (acao,) = _propriedades(corte, "AWS::Budgets::BudgetsAction")
    assert acao["ActionThreshold"] == {"Type": "PERCENTAGE", "Value": 100}
    assert (acao["NotificationType"], acao["ApprovalModel"]) == ("ACTUAL", "AUTOMATIC")
    assert acao["Subscribers"] == [{"Address": EMAIL, "Type": "EMAIL"}]

    ((politica, _),) = corte.find_resources("AWS::IAM::ManagedPolicy").items()
    alvo = acao["Definition"]["IamActionDefinition"]
    assert alvo["PolicyArn"] == {"Ref": politica}
    (papel,) = alvo["Roles"]
    ((papel_ci, _),) = templates["copiloto-ci-oidc"].find_resources("AWS::IAM::Role").items()
    assert papel_ci in papel["Fn::ImportValue"]
    (consumo,) = [
        nome
        for nome, r in templates["copiloto-guard"].find_resources("AWS::Budgets::Budget").items()
        if r["Properties"]["Budget"]["BudgetLimit"]["Amount"] == 20
    ]
    assert consumo in acao["BudgetName"]["Fn::ImportValue"]

    (negacao,) = _declaracoes(corte, "Deny", "AWS::IAM::ManagedPolicy")
    assert negacao["Resource"] == "*"
    # Retrieve: quem chama o modelo na busca é o papel da KB, fora do alcance do InvokeModel.
    assert {"bedrock:InvokeModel*", "bedrock:Rerank", "bedrock:Retrieve*"} <= set(negacao["Action"])


def test_papel_do_budgets_so_anexa_a_politica_de_corte(templates):
    corte = templates["copiloto-corte"]
    (permissao,) = _declaracoes(corte, "Allow")
    ((politica, _),) = corte.find_resources("AWS::IAM::ManagedPolicy").items()
    assert permissao["Action"] == ["iam:AttachRolePolicy", "iam:DetachRolePolicy"]
    assert permissao["Condition"] == {"ArnEquals": {"iam:PolicyARN": {"Ref": politica}}}


def test_papel_dev_entra_no_corte_mesmo_sem_ci():
    corte = _templates(_app(email_alerta=EMAIL, papel_dev="copiloto-dev"))["copiloto-corte"]
    (acao,) = _propriedades(corte, "AWS::Budgets::BudgetsAction")
    assert acao["Definition"]["IamActionDefinition"]["Roles"] == ["copiloto-dev"]


@pytest.mark.parametrize(
    "papel", ["AWSReservedSSO_Admin_0123456789abcdef", "arn:aws:iam::111122223333:role/dev", "*"]
)
def test_papel_dev_que_o_corte_nao_alcanca_e_recusado(papel):
    with pytest.raises(Exception, match="papel_dev"):
        _app(email_alerta=EMAIL, papel_dev=papel)


def test_marketplace_negado_no_ci_e_na_politica_para_o_dev(templates):
    (no_ci,) = _declaracoes(templates["copiloto-ci-oidc"], "Deny")
    (para_dev,) = _declaracoes(templates["copiloto-guard"], "Deny", "AWS::IAM::ManagedPolicy")
    for negacao in (no_ci, para_dev):
        assert (negacao["Action"], negacao["Resource"]) == ("aws-marketplace:Subscribe", "*")


def test_sem_email_o_deploy_e_barrado():
    guard = _app().node.find_child("copiloto-guard")
    Annotations.from_stack(guard).has_error("*", Match.string_like_regexp("email_alerta"))


def test_sem_papel_para_cortar_o_deploy_e_barrado():
    app = _app(email_alerta=EMAIL)
    guard = app.node.find_child("copiloto-guard")
    erros = Annotations.from_stack(guard).find_error("*", Match.string_like_regexp("papel_dev"))
    assert len(erros) == 1


def test_infra_e_configs_yaml_dizem_o_mesmo(templates):
    raiz = Path(__file__).resolve().parents[1]
    cfg = yaml.safe_load((raiz / "configs.yaml").read_text(encoding="utf-8"))
    assert cfg["regiao"] == REGIAO
    assert cfg["gerador"]["modelo"] == f"us.{modelos.GERADOR}"
    assert cfg["juiz"]["modelo"] == f"us.{modelos.JUIZ}"
    assert cfg["configs"]["C_rerank"]["rerank"] == modelos.RERANK
    fixo = cfg["configs"]["A_fixo"]
    templates["copiloto-kb"].has_resource_properties(
        "AWS::Bedrock::DataSource",
        {
            "VectorIngestionConfiguration": {
                "ChunkingConfiguration": {
                    "FixedSizeChunkingConfiguration": {
                        "MaxTokens": fixo["trecho_tokens"],
                        "OverlapPercentage": fixo["sobreposicao_pct"],
                    }
                }
            }
        },
    )
    assert fixo["trecho_tokens"] * 4 == retrieve.TAMANHO_FIXO
    assert retrieve.TAMANHO_FIXO * fixo["sobreposicao_pct"] // 100 == retrieve.SOBREPOSICAO
