"""Modelos que o projeto pode chamar. Só eles entram nas políticas IAM."""

import aws_cdk as cdk

EMBEDDING = "amazon.titan-embed-text-v2:0"
RERANK = "amazon.rerank-v1:0"
GERADOR = "amazon.nova-2-lite-v1:0"
JUIZ = "amazon.nova-pro-v1:0"

# Para onde os perfis `us.` dos dois Nova mandam a chamada feita em us-west-2. Fontes:
# https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html
# https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-pro.html
REGIOES_PERFIL_US = ("us-east-1", "us-east-2", "us-west-2")


def arn_modelo(stack: cdk.Stack, modelo: str, regiao: str | None = None) -> str:
    return stack.format_arn(
        service="bedrock",
        region=regiao,
        account="",
        resource="foundation-model",
        resource_name=modelo,
    )


def arn_perfil_us(stack: cdk.Stack, modelo: str) -> str:
    return stack.format_arn(
        service="bedrock", resource="inference-profile", resource_name=f"us.{modelo}"
    )
