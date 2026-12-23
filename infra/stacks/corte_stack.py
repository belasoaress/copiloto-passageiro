"""Corte automático: a 100% do orçamento de consumo, nega o Bedrock ao CI e ao papel de dev.

Fica fora da guard porque a ação precisa do papel do CI, que depende das KBs, que dependem da
guard. Até ela existir nada gasta: a ingestão e as consultas são manuais, depois do deploy.

Se a ação disparar, a política fica anexada aos papéis fora do controle do CloudFormation, e o IAM
não apaga política anexada. Antes do `cdk destroy`, reverta a ação no console do Budgets ou com
`aws budgets execute-budget-action --execution-type REVERSE_BUDGET_ACTION`.

O Budgets lê o custo com atraso: isto é a rede de segurança, não o corte na hora. Também não
alcança o usuário root nem outros papéis da conta.

Fontes (lidas em 23/12/2026):
- https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-budgets-budgetsaction.html
- papel de execução:
  https://docs.aws.amazon.com/cost-management/latest/userguide/budgets-action-role.html
- Converse e ConverseStream exigem InvokeModel e InvokeModelWithResponseStream:
  https://docs.aws.amazon.com/bedrock/latest/APIReference/API_runtime_Converse.html
- negar rerank exige bedrock:Rerank e bedrock:InvokeModel:
  https://docs.aws.amazon.com/bedrock/latest/userguide/rerank-prereq.html
"""

import re

import aws_cdk as cdk
from aws_cdk import aws_budgets as budgets
from aws_cdk import aws_iam as iam
from constructs import Construct

ACOES_NEGADAS = [
    "bedrock:InvokeModel*",  # cobre também Converse e ConverseStream
    "bedrock:Rerank",
    # Na busca e na ingestão quem chama o modelo é o papel da KB, então negar só o InvokeModel
    # de quem pede não para o gasto.
    "bedrock:Retrieve*",
    "bedrock:AgenticRetrieveStream",
    "bedrock:StartIngestionJob",
    "bedrock:IngestKnowledgeBaseDocuments",
]
NOME_DE_PAPEL = re.compile(r"[\w+=,.@-]{1,64}", re.ASCII)


class CorteStack(cdk.Stack):
    def __init__(
        self,
        scope: Construct,
        id: str,
        *,
        orcamento: str,
        email: str,
        papel_ci: iam.IRole | None = None,
        papel_dev: str | None = None,
        **kwargs,
    ) -> None:
        super().__init__(scope, id, **kwargs)

        nomes, arns = [], []
        if papel_ci:
            nomes.append(papel_ci.role_name)
            arns.append(papel_ci.role_arn)
        if papel_dev:
            if not NOME_DE_PAPEL.fullmatch(papel_dev):
                raise ValueError(f"papel_dev inválido: {papel_dev!r}. Use só o nome, sem ARN.")
            if papel_dev.startswith("AWSReservedSSO_"):
                # O IAM não deixa anexar política a papel criado pelo Identity Center: a ação
                # falharia justamente na hora do corte.
                raise ValueError(
                    "papel_dev é do IAM Identity Center e não aceita política por fora. "
                    "Use um papel IAM comum, assumido a partir do login SSO."
                )
            nomes.append(papel_dev)
            arns.append(
                self.format_arn(service="iam", region="", resource="role", resource_name=papel_dev)
            )
        if not nomes:
            raise ValueError("O corte precisa de ao menos um papel.")

        negar = iam.ManagedPolicy(
            self,
            "NegarBedrock",
            description="Anexada pelo Budgets quando o consumo chega ao teto.",
            statements=[
                iam.PolicyStatement(
                    sid="NegarBedrock",
                    effect=iam.Effect.DENY,
                    actions=ACOES_NEGADAS,
                    resources=["*"],
                )
            ],
        )

        execucao = iam.Role(
            self,
            "PapelExecucao",
            assumed_by=iam.ServicePrincipal(
                "budgets.amazonaws.com",
                conditions={
                    "StringEquals": {"aws:SourceAccount": self.account},
                    "ArnLike": {
                        "aws:SourceArn": self.format_arn(
                            service="budgets", region="", resource="budget", resource_name="*"
                        )
                    },
                },
            ),
        )
        # O exemplo da AWS libera Attach/Detach em "*". Aqui o papel só mexe nesta política e
        # nestes papéis, para não servir de caminho para anexar permissão de administrador.
        execucao.add_to_policy(
            iam.PolicyStatement(
                sid="AplicarCorte",
                actions=["iam:AttachRolePolicy", "iam:DetachRolePolicy"],
                resources=arns,
                conditions={"ArnEquals": {"iam:PolicyARN": negar.managed_policy_arn}},
            )
        )

        acao = budgets.CfnBudgetsAction(
            self,
            "Corte",
            budget_name=orcamento,
            notification_type="ACTUAL",
            action_type="APPLY_IAM_POLICY",
            approval_model="AUTOMATIC",
            action_threshold=budgets.CfnBudgetsAction.ActionThresholdProperty(
                type="PERCENTAGE", value=100
            ),
            definition=budgets.CfnBudgetsAction.DefinitionProperty(
                iam_action_definition=budgets.CfnBudgetsAction.IamActionDefinitionProperty(
                    policy_arn=negar.managed_policy_arn, roles=nomes
                )
            ),
            execution_role_arn=execucao.role_arn,
            subscribers=[budgets.CfnBudgetsAction.SubscriberProperty(address=email, type="EMAIL")],
        )
        # A ação não pode existir antes de o papel dela ter permissão.
        acao.node.add_dependency(execucao.node.find_child("DefaultPolicy"))
