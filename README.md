# Copiloto do Passageiro

Assistente em português que responde sobre direitos do passageiro aéreo citando o artigo da norma, com avaliação feita para pegar respostas erradas.

> **Projeto de estudo. Não é canal oficial da ANAC nem orientação jurídica.**

**Situação em 23/12/2026:** a parte local funciona. Nada foi criado na AWS e nenhum resultado do Bedrock existe ainda. O gold set é rascunho, sem revisão humana.

## Por que este tema

As regras mudaram em 2026. A Resolução 813 revogou o inciso I do art. 27 da Resolução 400 e a 819 mudou, um mês depois, a data em que parte dela passa a valer. Um assistente que decorou o texto antigo pode responder errado com toda a confiança. Aqui cada resposta é comparada com o texto em vigor.

## O que é comparado

| Configuração | Corte do texto | Reordenação |
|---|---|---|
| `A_fixo` | Pedaços de 300 tokens com 20% de sobreposição | — |
| `B_por_artigo` | Um arquivo por artigo da norma | — |
| `C_rerank` | Igual à B | Amazon Rerank 1.0 |

As perguntas, as métricas e o prompt são os mesmos nas três. O desenho está em [docs/arquitetura.md](docs/arquitetura.md).

## Rodar no computador (sem AWS e sem custo)

Precisa de [uv](https://docs.astral.sh/uv/). No Git Bash, Linux ou macOS:

```bash
uv sync
uv run python corpus/fetch.py            # baixa 8 normas das páginas oficiais
uv run python corpus/split_artigos.py    # separa por artigo
uv run pytest
uv run python evals/run_eval.py --local --config A_fixo B_por_artigo --subset todos
```

A medição local usa busca por palavras (BM25). Ela serve para testar o código e o gold set, e **não prevê o resultado do Bedrock**. O último resultado está em [evals/results/local-todos.md](evals/results/local-todos.md).

O texto das normas não fica no repositório. `corpus/manifest.csv` guarda o endereço e o hash de cada página, e `python corpus/fetch.py --conferir` avisa se alguma mudou.

## Rodar na AWS (gasta crédito)

**Só comece com o crédito visível em Billing → Credits.** Estimativa do projeto inteiro: cerca de US$ 6, com teto de US$ 20. É conta de planejamento, ainda não medida.

```bash
bash scripts/check_account.sh
cd infra
cdk bootstrap
cdk deploy --all -c email_alerta=SEU_EMAIL
cd ..
uv run python scripts/ingest.py --config A_fixo       --bucket BUCKET --kb KB_A --data-source FONTE_A
uv run python scripts/ingest.py --config B_por_artigo --bucket BUCKET --kb KB_B --data-source FONTE_B
export KB_A_FIXO=KB_A KB_B_POR_ARTIGO=KB_B
uv run python evals/run_eval.py --config B_por_artigo --subset dev --max-usd 0.50
```

Os nomes em maiúsculas saem no fim do `cdk deploy`. O `--max-usd` é obrigatório: antes de cada chamada, o programa calcula o pior caso e para se ele passar do teto.

### Apagar tudo

```bash
cd infra
cdk destroy --all
aws s3vectors list-vector-buckets --region us-west-2
aws bedrock-agent list-knowledge-bases --region us-west-2
```

As duas listas não devem mostrar nada deste projeto. O `cdk bootstrap` cria recursos próprios (stack `CDKToolkit`), que o `destroy` não apaga.

## Pastas

| Pasta | Conteúdo |
|---|---|
| `corpus/` | Lista das normas, download e corte por artigo |
| `src/copiloto/` | Busca, prompt, geração, recusa e custo |
| `evals/` | Gold set, métricas, juiz e portão do CI |
| `infra/` | AWS em CDK Python |
| `.claude/agents/` | Papéis de IA que ajudaram a construir e revisar |

Código sob licença [MIT](LICENSE). Créditos e base legal em [NOTICE.md](NOTICE.md).
