"""Papel que o GitHub Actions assume por OIDC, sem chave guardada. Só lê e faz inferência.

Fontes (lidas em 23/12/2026):
- formato do `sub`: https://docs.github.com/en/actions/reference/security/oidc
- AWS::IAM::OIDCProvider:
  https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-iam-oidcprovider.html
- política do perfil `us.`:
  https://docs.aws.amazon.com/bedrock/latest/userguide/geographic-cross-region-inference.html
"""

import re

import aws_cdk as cdk
from aws_cdk import aws_iam as iam
from constructs import Construct

from infra.stacks.guard_stack import negar_marketplace
from infra.stacks.modelos import (
    EMBEDDING,
    GERADOR,
    JUIZ,
    REGIOES_PERFIL_US,
    RERANK,
    arn_modelo,
    arn_perfil_us,
)

EMISSOR = "token.actions.githubusercontent.com"
# Eval de PR e eval manual a partir da main. Nenhum outro ramo assume o papel.
GATILHOS = ("pull_request", "ref:refs/heads/main")
# Repositório criado depois de 15/07/2026 leva os IDs no `sub`: dono@123/repo@456.
# A expressão também impede curinga, que abriria o papel a outros repositórios.
FORMATO_REPO = re.compile(r"[\w.-]+/[\w.-]+|[\w.-]+@\d+/[\w.-]+@\d+", re.ASCII)


class CiOidcStack(cdk.Stack):
    def __init__(
        self,
        scope: Construct,
        id: str,
        *,
        repo: str,
        kb_arns: list[str],
        provedor_arn: str | None = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, id, **kwargs)
        if not FORMATO_REPO.fullmatch(repo):
            raise ValueError(f"repo_github inválido: {repo!r}. Use dono/repo ou dono@ID/repo@ID.")

        if not provedor_arn:
            # A conta aceita um só provedor por endereço; se já houver, informe o ARN dele.
            provedor_arn = iam.CfnOIDCProvider(
                self,
                "GitHub",
                url=f"https://{EMISSOR}",
                client_id_list=["sts.amazonaws.com"],
            ).attr_arn

        self.papel = papel = iam.Role(
            self,
            "PapelCi",
            max_session_duration=cdk.Duration.hours(1),
            assumed_by=iam.WebIdentityPrincipal(
                provedor_arn,
                conditions={
                    "StringEquals": {
                        f"{EMISSOR}:aud": "sts.amazonaws.com",
                        f"{EMISSOR}:sub": [f"repo:{repo}:{gatilho}" for gatilho in GATILHOS],
                    }
                },
            ),
        )

        perfis = [arn_perfil_us(self, modelo) for modelo in (GERADOR, JUIZ)]
        papel.add_to_policy(
            iam.PolicyStatement(
                sid="ModelosDiretos",
                actions=["bedrock:InvokeModel"],
                resources=[*perfis, arn_modelo(self, EMBEDDING), arn_modelo(self, RERANK)],
            )
        )
        papel.add_to_policy(
            iam.PolicyStatement(
                sid="ModelosPeloPerfil",
                actions=["bedrock:InvokeModel"],
                resources=[
                    arn_modelo(self, modelo, regiao)
                    for modelo in (GERADOR, JUIZ)
                    for regiao in REGIOES_PERFIL_US
                ],
                conditions={"StringEquals": {"bedrock:InferenceProfileArn": perfis}},
            )
        )
        papel.add_to_policy(
            iam.PolicyStatement(sid="Buscar", actions=["bedrock:Retrieve"], resources=kb_arns)
        )
        # bedrock:Rerank não aceita recurso; o limite real está no InvokeModel acima.
        papel.add_to_policy(
            iam.PolicyStatement(sid="Rerank", actions=["bedrock:Rerank"], resources=["*"])
        )
        # Hoje nada concede isto ao papel; a negação vale mesmo que alguém conceda depois.
        papel.add_to_policy(negar_marketplace())
        cdk.CfnOutput(self, "PapelCiArn", value=papel.role_arn)
