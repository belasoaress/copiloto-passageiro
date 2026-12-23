"""Infraestrutura do copiloto. Ver o template não exige conta, credencial nem CDK CLI:

    uv run --group infra python infra/app.py

Configuração, por contexto do CDK (`-c chave=valor`) ou variável de ambiente:

- email_alerta / COPILOTO_EMAIL_ALERTA: quem recebe o alerta. Sem ele, o CLI barra o deploy.
- repo_github / COPILOTO_REPO_GITHUB: repositório do CI. Sem ele, a stack de CI não é criada.
- oidc_provider_arn / COPILOTO_OIDC_PROVIDER_ARN: provedor do GitHub já existente (opcional).
"""

import os
import sys
from pathlib import Path

import aws_cdk as cdk

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from infra.stacks.ci_oidc_stack import CiOidcStack
from infra.stacks.corpus_stack import CorpusStack
from infra.stacks.guard_stack import GuardStack
from infra.stacks.kb_stack import KbStack

# O Amazon Rerank 1.0 não existe em us-east-1; em us-west-2 há todos os serviços usados.
REGIAO = "us-west-2"
SAIDA = Path(__file__).resolve().parent / "cdk.out"


def _config(app: cdk.App, chave: str) -> str | None:
    return app.node.try_get_context(chave) or os.environ.get(f"COPILOTO_{chave.upper()}") or None


def montar(app: cdk.App) -> None:
    """Cria as stacks no app. A conta vem da credencial de quem publica, nunca do código."""
    env = cdk.Environment(region=REGIAO)

    guard = GuardStack(app, "copiloto-guard", email=_config(app, "email_alerta"), env=env)
    corpus = CorpusStack(app, "copiloto-corpus", env=env)
    # O alerta entra antes de qualquer recurso que gasta e, no destroy, sai por último.
    corpus.add_stack_dependency(guard)
    kb = KbStack(app, "copiloto-kb", bucket=corpus.bucket, env=env)

    if repo := _config(app, "repo_github"):
        CiOidcStack(
            app,
            "copiloto-ci-oidc",
            repo=repo,
            kb_arns=kb.kb_arns,
            provedor_arn=_config(app, "oidc_provider_arn"),
            env=env,
        )
    else:
        print("repo_github não informado: stack copiloto-ci-oidc não criada", file=sys.stderr)

    cdk.Tags.of(app).add("projeto", "copiloto-passageiro")


if __name__ == "__main__":
    # Com o CDK CLI, quem define a pasta de saída é ele (CDK_OUTDIR).
    app = cdk.App(outdir=os.environ.get("CDK_OUTDIR", str(SAIDA)))
    montar(app)
    app.synth()
