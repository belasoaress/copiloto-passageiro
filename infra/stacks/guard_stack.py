"""Travas de custo que existem antes de qualquer recurso que gasta.

Dois orçamentos e a política que nega assinatura no Marketplace. O corte automático a 100% fica
em `corte_stack.py`, porque depende do papel do CI, que só existe depois das KBs.

Fontes (lidas em 23/12/2026):
- https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-budgets-budget.html
- valores de Metrics:
  https://docs.aws.amazon.com/aws-cost-management/latest/APIReference/API_budgets_Budget.html
- custo líquido = depois de créditos e descontos:
  https://docs.aws.amazon.com/cost-management/latest/userguide/create-cost-budget.html
- Marketplace no Bedrock: https://docs.aws.amazon.com/bedrock/latest/userguide/model-access.html
"""

import aws_cdk as cdk
from aws_cdk import aws_budgets as budgets
from aws_cdk import aws_iam as iam
from constructs import Construct

# O teto do plano é do projeto inteiro, mas o orçamento MONTHLY zera na virada do mês: se o
# projeto passar de um mês, a soma pode superar US$ 20 sem disparar nada. Mantido mensal porque
# o período CUSTOM exige datas fixas e a AWS apaga o orçamento, com os avisos, quando ele acaba.
# O orçamento soma a conta toda, sem filtro de tag: gasto de fora do projeto também conta,
# o que corta mais cedo, nunca mais tarde.
TETO_CONSUMO_USD = 20
ALERTAS_CONSUMO_PCT = (25, 50, 80)  # a 100% quem avisa é a própria ação de corte

TETO_CARTAO_USD = 1
# 1% de US$ 1 = US$ 0,01. Em valor absoluto, o cfn-lint recusa limite abaixo de 0,1.
ALERTAS_CARTAO_PCT = (1,)


def negar_marketplace() -> iam.PolicyStatement:
    """O Bedrock assina sozinho o modelo do Marketplace na 1ª chamada, se a identidade puder."""
    return iam.PolicyStatement(
        sid="NegarMarketplace",
        effect=iam.Effect.DENY,
        actions=["aws-marketplace:Subscribe"],
        resources=["*"],
    )


def _avisos(
    email: str | None, limites_pct: tuple[int, ...]
) -> list[budgets.CfnBudget.NotificationWithSubscribersProperty] | None:
    if not email:
        return None
    return [
        budgets.CfnBudget.NotificationWithSubscribersProperty(
            notification=budgets.CfnBudget.NotificationProperty(
                notification_type="ACTUAL",
                comparison_operator="GREATER_THAN",
                threshold=limite,
                threshold_type="PERCENTAGE",
            ),
            subscribers=[
                budgets.CfnBudget.SubscriberProperty(address=email, subscription_type="EMAIL")
            ],
        )
        for limite in limites_pct
    ]


class GuardStack(cdk.Stack):
    def __init__(self, scope: Construct, id: str, *, email: str | None, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)

        if not email:
            # Erro de anotação barra o deploy pelo CLI, mas deixa o synth offline funcionar.
            cdk.Annotations.of(self).add_error(
                "Informe o e-mail do alerta: -c email_alerta=... ou COPILOTO_EMAIL_ALERTA."
            )

        # Trocar e-mail ou alerta recria o orçamento com outro nome, e a copiloto-corte importa esse
        # nome: apague a copiloto-corte antes da troca e publique de novo depois.
        consumo = budgets.CfnBudget(
            self,
            "Consumo",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(amount=TETO_CONSUMO_USD, unit="USD"),
                # Sem isto o crédito promocional zera o custo e o alerta nunca dispara.
                cost_types=budgets.CfnBudget.CostTypesProperty(
                    include_credit=False, include_refund=False
                ),
            ),
            notifications_with_subscribers=_avisos(email, ALERTAS_CONSUMO_PCT),
        )
        self.orcamento_consumo: str = consumo.ref

        budgets.CfnBudget(
            self,
            "Cartao",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(amount=TETO_CARTAO_USD, unit="USD"),
                # CostTypes não tem opção de custo líquido, e a API não aceita CostTypes junto com
                # Metrics. A referência lista NetUnblendedCost; os exemplos da mesma documentação
                # usam NET_UNBLENDED_COST. Se o deploy recusar o valor, é aqui que se troca.
                metrics=["NetUnblendedCost"],
            ),
            notifications_with_subscribers=_avisos(email, ALERTAS_CARTAO_PCT),
        )

        # Nome fixo: um permission set do IAM Identity Center só referencia política por nome.
        # Desanexe do papel de dev antes do destroy: o IAM não apaga política anexada.
        politica = iam.ManagedPolicy(
            self,
            "NegarMarketplace",
            managed_policy_name="copiloto-negar-marketplace",
            description="Nega assinatura no AWS Marketplace. Anexar ao papel de dev.",
            statements=[negar_marketplace()],
        )
        cdk.CfnOutput(self, "NegarMarketplaceArn", value=politica.managed_policy_arn)
