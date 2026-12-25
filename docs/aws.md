# Rodar na AWS (gasta crédito)

> **Nada disto foi executado ainda.** O código e os templates passam nos testes, mas nenhum recurso foi criado e nenhum resultado do Bedrock existe.

**Só comece com o crédito visível em Billing → Credits.** Estimativa do projeto inteiro: cerca de US$ 6, com teto de US$ 20. É conta de planejamento, ainda não medida.

Precisa também do [AWS CDK CLI](https://docs.aws.amazon.com/cdk/v2/guide/getting-started.html) e de um **papel IAM comum** para trabalhar (`PAPEL_DEV` abaixo). Não use root. Papel criado pelo IAM Identity Center (`AWSReservedSSO_...`) não serve, porque o corte automático não consegue bloqueá-lo: entre pelo Identity Center e assuma o papel comum.

```bash
uv sync --all-groups
uv run python scripts/conferir_conta.py
cd infra
cdk bootstrap
cdk deploy --all -c email_alerta=SEU_EMAIL -c papel_dev=PAPEL_DEV
cd ..
aws iam attach-role-policy --role-name PAPEL_DEV --policy-arn ARN_NEGAR_MARKETPLACE
uv run python scripts/ingest.py --config A_fixo       --bucket BUCKET --kb KB_A --data-source FONTE_A --max-usd 0.05
uv run python scripts/ingest.py --config B_por_artigo --bucket BUCKET --kb KB_B --data-source FONTE_B --max-usd 0.05
export KB_A_FIXO=KB_A KB_B_POR_ARTIGO=KB_B
uv run python evals/run_eval.py --config B_por_artigo --subset dev --max-usd 0.50
# Para comparar e calibrar: as duas configurações, todas as perguntas e o juiz ligado
uv run python evals/run_eval.py --config A_fixo B_por_artigo --subset todos --juiz-runs 1 --max-usd TETO
```

`TETO` é o limite em dólares que você escolher. Os outros nomes em maiúsculas saem no fim do `cdk deploy`. O `--max-usd` é obrigatório: o programa calcula o pior caso antes de gastar e para se ele passar do teto.

## Travas de gasto

- **Consumo:** aviso em 25%, 50% e 80% de US$ 20. A 100%, o Bedrock é negado ao `PAPEL_DEV` e ao CI. Sem `papel_dev` ou `repo_github`, o deploy é barrado.
- **Cartão:** aviso no primeiro centavo cobrado depois dos créditos.
- **Marketplace:** o papel de trabalho não pode assinar modelo de terceiros.
- **Limites destas travas:** o orçamento é mensal, soma a conta inteira e lê o gasto com atraso. Se o projeto passar de um mês, some à mão. O corte não alcança o usuário root.

## GitHub Actions (opcional)

Para medir pelo CI, publique também com `-c repo_github=...` (o formato está em `infra/stacks/ci_oidc_stack.py`) e crie no repositório as variáveis `AWS_ROLE_ARN`, `KB_A_FIXO` e `KB_B_POR_ARTIGO`. O teste rápido só roda depois que existir `evals/baseline.json`, tirado da primeira medição.

## Comparar e calibrar

```bash
uv run python evals/comparar.py evals/results/RODADA_A.jsonl evals/results/RODADA_B.jsonl
uv run python evals/calibrar.py exportar evals/results/RODADA_B.jsonl --saida rotular.csv
uv run python evals/calibrar.py medir evals/results/RODADA_B.jsonl --planilha rotular.csv
```

O primeiro exige rodadas de pelo menos duas configurações e gera a tabela com intervalo de 95%, custo e latência. Os outros comparam o juiz automático com uma pessoa, que não vê a nota dele. São 40 respostas, o mínimo para o resultado valer. Com kappa abaixo de 0,6, a nota do juiz não deve ser publicada.

## Apagar tudo

Antes, desanexe a política do Marketplace. Se o corte automático disparou, reverta a ação no console do AWS Budgets. O IAM não apaga política anexada, e o `destroy` pararia no meio. Repita as mesmas opções `-c` do deploy, senão as stacks opcionais ficam para trás.

```bash
aws iam detach-role-policy --role-name PAPEL_DEV --policy-arn ARN_NEGAR_MARKETPLACE
cd infra
cdk destroy --all -c email_alerta=SEU_EMAIL -c papel_dev=PAPEL_DEV
aws s3vectors list-vector-buckets --region us-west-2
aws bedrock-agent list-knowledge-bases --region us-west-2
```

As duas listas não devem mostrar nada deste projeto. O `cdk bootstrap` cria recursos próprios (stack `CDKToolkit`), que o `destroy` não apaga.

## O que é comparado

| Configuração | Corte do texto | Reordenação |
|---|---|---|
| `A_fixo` | Pedaços de 300 tokens com 20% de sobreposição | — |
| `B_por_artigo` | Um arquivo por artigo, com norma e capítulo no topo | — |
| `C_rerank` | Igual à B | Amazon Rerank 1.0 |

As perguntas, as métricas e o prompt são os mesmos nas três. A `B_sem_topo` existe só na medição local, para separar o efeito do corte do efeito do topo. O desenho está em [arquitetura.md](arquitetura.md).
