"""Alerta de gasto do projeto.

Fonte: AWS::Budgets::Budget (BudgetData, CostTypes, Notification, Subscriber) em
https://docs.aws.amazon.com/AWSCloudFormation/latest/TemplateReference/aws-resource-budgets-budget.html
"""

import aws_cdk as cdk
from aws_cdk import aws_budgets as budgets
from constructs import Construct

TETO_USD = 20
# (tipo, % do teto): o previsto avisa antes de o gasto acontecer.
ALERTAS = (("ACTUAL", 50), ("ACTUAL", 80), ("ACTUAL", 100), ("FORECASTED", 100))


class GuardStack(cdk.Stack):
    def __init__(self, scope: Construct, id: str, *, email: str | None, **kwargs) -> None:
        super().__init__(scope, id, **kwargs)

        if not email:
            # Erro de anotação barra o deploy pelo CLI, mas deixa o synth offline funcionar.
            cdk.Annotations.of(self).add_error(
                "Informe o e-mail do alerta: -c email_alerta=... ou COPILOTO_EMAIL_ALERTA."
            )

        budgets.CfnBudget(
            self,
            "Orcamento",
            budget=budgets.CfnBudget.BudgetDataProperty(
                budget_type="COST",
                time_unit="MONTHLY",
                budget_limit=budgets.CfnBudget.SpendProperty(amount=TETO_USD, unit="USD"),
                # Sem isto o crédito promocional zera o custo e o alerta nunca dispara.
                cost_types=budgets.CfnBudget.CostTypesProperty(
                    include_credit=False, include_refund=False
                ),
            ),
            notifications_with_subscribers=[
                budgets.CfnBudget.NotificationWithSubscribersProperty(
                    notification=budgets.CfnBudget.NotificationProperty(
                        notification_type=tipo,
                        comparison_operator="GREATER_THAN",
                        threshold=limite,
                        threshold_type="PERCENTAGE",
                    ),
                    subscribers=[
                        budgets.CfnBudget.SubscriberProperty(
                            address=email, subscription_type="EMAIL"
                        )
                    ],
                )
                for tipo, limite in ALERTAS
            ]
            if email
            else None,
        )
