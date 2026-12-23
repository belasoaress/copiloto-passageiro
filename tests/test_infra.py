"""Garantias da infraestrutura, conferidas no template gerado. Nada aqui chama a AWS."""

import pytest

cdk = pytest.importorskip("aws_cdk")

from aws_cdk.assertions import Annotations, Match, Template  # noqa: E402

from infra.app import montar  # noqa: E402

EMAIL = "alerta@example.com"
REPO = "dono@123/repo@456"


@pytest.fixture(autouse=True)
def _sem_config_do_ambiente(monkeypatch):
    for nome in ("EMAIL_ALERTA", "REPO_GITHUB", "OIDC_PROVIDER_ARN"):
        monkeypatch.delenv(f"COPILOTO_{nome}", raising=False)


def _app(**contexto):
    app = cdk.App(context=contexto)
    montar(app)
    return app


@pytest.fixture(scope="module")
def templates():
    app = _app(email_alerta=EMAIL, repo_github=REPO)
    return {s.node.id: Template.from_stack(s) for s in app.node.children if cdk.Stack.is_stack(s)}


def _propriedades(template, tipo):
    return [r["Properties"] for r in template.find_resources(tipo).values()]


def _permissoes(template):
    for politica in _propriedades(template, "AWS::IAM::Policy"):
        yield from politica["PolicyDocument"]["Statement"]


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
        for p in _permissoes(template)
        if "*" in _lista(p["Resource"])
    ]
    assert com_curinga == [["bedrock:Rerank"], ["bedrock:Rerank"]]  # papel da KB B e do CI


def test_ci_so_faz_inferencia_e_so_no_repositorio(templates):
    ci = templates["copiloto-ci-oidc"]
    acoes = {acao for p in _permissoes(ci) for acao in _lista(p["Action"])}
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


def test_orcamento_de_20_dolares_avisa_por_email_sem_descontar_credito(templates):
    (orcamento,) = _propriedades(templates["copiloto-guard"], "AWS::Budgets::Budget")
    assert orcamento["Budget"]["BudgetLimit"] == {"Amount": 20, "Unit": "USD"}
    assert orcamento["Budget"]["CostTypes"]["IncludeCredit"] is False
    avisos = orcamento["NotificationsWithSubscribers"]
    assert avisos
    for aviso in avisos:
        assert aviso["Subscribers"] == [{"Address": EMAIL, "SubscriptionType": "EMAIL"}]


def test_sem_email_o_deploy_e_barrado():
    guard = _app().node.find_child("copiloto-guard")
    Annotations.from_stack(guard).has_error("*", Match.string_like_regexp("email_alerta"))
