# Copiloto do Passageiro

Assistente em português que responde sobre direitos do passageiro aéreo citando o artigo da norma, com avaliação feita para pegar respostas erradas.

> **Projeto de estudo. Não é canal oficial da ANAC nem orientação jurídica.**

**Situação em 25/12/2026:** a parte local funciona. Nada foi criado na AWS e nenhum resultado do Bedrock existe ainda. O gold set passou por uma segunda IA, que respondeu às 50 perguntas pela norma antes de ver o gabarito. **Ainda não há revisão humana.**

## Por que este tema

As regras mudaram em 2026. A Resolução 813 revogou o inciso I do art. 27 da Resolução 400 e a 819 mudou, um mês depois, a data em que parte dela passa a valer. Um assistente que decorou o texto antigo pode responder errado com toda a confiança. Aqui cada resposta é comparada com o texto em vigor.

**Pergunta central: quando a regra muda, quem está velho, o modelo ou o corpus? E a busca ajuda ou atrapalha?** O raciocínio está em [docs/direcao-tecnica.md](docs/direcao-tecnica.md).

Primeira medição, na IA local: em 14 perguntas cuja resposta mudou em 2026, a mesma IA acertou 14 lendo a norma atual e 2 sem ler nenhuma. Com a norma antiga, respondeu pela regra da época em 9. A meta de 10 acertos nas duas épocas não foi atingida (9). São notas de IA, sem revisão humana. Ver [ia-local-viagem.md](evals/results/ia-local-viagem.md).

## O que é comparado

| Configuração | Corte do texto | Reordenação |
|---|---|---|
| `A_fixo` | Pedaços de 300 tokens com 20% de sobreposição | — |
| `B_por_artigo` | Um arquivo por artigo, com norma e capítulo no topo | — |
| `C_rerank` | Igual à B | Amazon Rerank 1.0 |

As perguntas, as métricas e o prompt são os mesmos nas três. A `B_sem_topo` existe só na medição local, para separar o efeito do corte do efeito do topo. O desenho está em [docs/arquitetura.md](docs/arquitetura.md).

## Rodar no computador (sem AWS e sem custo)

Precisa de [uv](https://docs.astral.sh/uv/). No Git Bash, Linux ou macOS:

```bash
uv sync
uv run python corpus/fetch.py            # baixa 8 normas das páginas oficiais
uv run python corpus/split_artigos.py    # separa por artigo
uv run pytest
uv run python evals/run_eval.py --local --config A_fixo B_sem_topo B_por_artigo --subset todos
```

A medição local usa busca por palavras (BM25). Ela serve para testar o código e o gold set, e **não prevê o resultado do Bedrock**. O último resultado está em [evals/results/local-todos.md](evals/results/local-todos.md).

O texto das normas não fica no repositório. `corpus/manifest.csv` guarda o endereço e o hash de cada página, e `uv run python corpus/fetch.py --conferir` baixa de novo e avisa se alguma mudou.

## Usar com uma IA no próprio computador (sem custo)

É a versão de demonstração: a mesma separação por artigo e o mesmo prompt, com modelos abertos no lugar dos da AWS. Ela **não mostra o que o Bedrock faria**.

| Parte | Aqui | Na AWS |
|---|---|---|
| Busca | Qwen3-Embedding-4B (`ampla`) na tela; Qwen3-Embedding-0.6B (`sentido`) por padrão na medição | Titan V2 e Bedrock Knowledge Bases |
| Resposta | Gemma 4 12B (Q4_K_M) na tela; Qwen3-4B (Q4_K_M) por padrão na medição | Nova 2 Lite |

1. Crie uma pasta `ia-local` ao lado deste projeto (ou indique outra em `COPILOTO_IA_LOCAL`).
2. Em `ia-local/llama`, abra o pacote do [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) para a sua placa. O teste foi com a versão b13665.
3. Em `ia-local`, salve `gemma-4-12b-it-Q4_K_M.gguf` ([origem](https://huggingface.co/unsloth/gemma-4-12b-it-GGUF), 7 GB), `Qwen3-4B-Q4_K_M.gguf` ([origem](https://huggingface.co/Qwen/Qwen3-4B-GGUF), só para a medição padrão ou para respostas mais rápidas), `Qwen3-Embedding-4B-Q4_K_M.gguf` ([origem](https://huggingface.co/Qwen/Qwen3-Embedding-4B-GGUF), 2,5 GB) e o arquivo Q8_0 do [Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF) com o nome `emb.gguf` (só para a busca `sentido`).

```bash
uv run python scripts/app_local.py       # abre a tela em http://127.0.0.1:8000
uv run python evals/run_eval.py --ia-local --config B_por_artigo --subset todos
```

![Tela com a resposta, a conclusão no começo e os artigos citados](docs/tela-local.png)

A medição aceita `--busca sentido` (padrão), `ampla`, `palavras`, `hibrida` ou `nenhuma`. A comparação está em [ia-local-comparacao.md](evals/results/ia-local-comparacao.md): consultar as normas ajudou, e a busca híbrida empatou com a atual. Também há `--corretiva` (filtra os trechos) e `--prompt v2` (cobra as exceções do artigo). Em [ia-local-corretiva.md](evals/results/ia-local-corretiva.md), a instrução foi de 10 para 15 certas em 40, ainda sem prova estatística, e o filtro não aumentou as certas. Em 40 perguntas inéditas, esse ganho da instrução não se repetiu, e trocar a IA foi o que mais pesou: 5 certas em 32 com a de 4B e 25 com a [Gemma 4 12B](https://huggingface.co/unsloth/gemma-4-12b-it-GGUF) (Q4_K_M), que leva cerca de 1 minuto por resposta. Ver [ia-local-ineditas.md](evals/results/ia-local-ineditas.md). A tela usa a Gemma e a instrução `v3`, explicada abaixo; `--modelo qwen4` abre com a IA de 4B, mais rápida e bem menos certeira. Na medição o padrão é a de 4B, e `--modelo gemma12` usa a maior.

### A data do voo escolhe a regra

A tela pergunta a data do voo e usa a redação que valia nesse dia. Quem escolhe é o código em [corpus/versoes.py](corpus/versoes.py), com as datas de [corpus/vigencias.csv](corpus/vigencias.csv); a IA só recebe a redação certa. Se a resposta cita um artigo que mudou em 2026, a aba "O que mudou" troca entre o texto de antes e o de depois, com as mudanças marcadas, diz qual resolução mudou e traz um botão para refazer a pergunta com a outra regra. A comparação também é feita por código.

As duas imagens abaixo são da versão anterior da tela.

| Voo em 25/10/2026: sim | Voo em 26/10/2026: não |
|---|---|
| ![Resposta sim, com a regra que valia até 25/10/2026](docs/tela-voo-antes.png) | ![Resposta não, com a regra nova](docs/tela-voo-depois.png) |

São respostas reais da IA local à mesma pergunta. Também conferimos o art. 20, que muda em 25/11/2026. Foi um teste de funcionamento, com poucas perguntas, e não uma medição de acerto.

Limites:

- Só cobre voos a partir de 18/02/2026, a data da cópia antiga conferida (Internet Archive). Antes disso a tela recusa a data.
- Só a Resolução 400 tem duas redações. Nas outras normas não achamos anotação de mudança em 2026.
- Data futura usa o último texto lido. A tela avisa.
- A data escolhe o texto em vigor no dia do voo. Não decide se uma compra feita antes segue outra regra.
- A IA continua podendo ler errado a redação certa: ver a primeira medição, acima.

A tela usa a busca `ampla`, que lê 8 artigos em vez de 5. Em outras 40 perguntas novas, com a Gemma, ela foi de 21 para 25 certas em 32. A diferença ainda não tem prova estatística, e a recusa não melhorou (6 e 5 certas em 8). Ver [ia-local-busca-ampla.md](evals/results/ia-local-busca-ampla.md). `--busca sentido` volta para a anterior.

Quando a resposta recusa ou conclui "depende", uma chamada curta (cerca de 3 segundos) confere se a pergunta devia ser recusada: orientação jurídica, estatística, dado de outra pessoa ou assunto fora das normas. Em 48 perguntas novas, as recusas certas foram de 17 para 23 em 24, sem barrar nenhuma das 24 que tinham resposta. Ver [ia-local-recusa.md](evals/results/ia-local-recusa.md). Na medição, use `--triagem`.

Antes de mostrar a resposta, um programa confere cada citação. Se o número `[n]` não bate com o artigo escrito ao lado e só um dos trechos lidos tem aquele artigo, ele troca o número. Se a IA cita um artigo que não leu, ou troca a norma dele, a tela avisa. Nas 159 respostas gravadas que serviram para criar a regra, ele corrigiu as 13 citações trocadas; nas 35 da viagem no tempo, que ficaram de fora, corrigiu mais 2. As 15 trocas foram lidas uma a uma, por IA, e estavam certas. A troca de norma passava sem aviso até uma revisão independente, também por IA, apontar o defeito; em 725 respostas gravadas, a regra corrigida acusou mais 15, todas com a norma errada. Ficam sem conferência: artigo citado sem `[n]`, o segundo artigo da mesma citação, anexos, incisos e parágrafos. E a conferência não prova que o artigo sustenta a frase. Para repetir: `uv run python evals/citacoes.py evals/results/RODADA.jsonl`.

Quando a IA não acha a regra, o programa entrega mais 8 artigos para uma segunda leitura antes de responder que ela não existe. A tela mostra tudo o que foi lido e avisa que a regra pode estar em outra lei. Em 24 perguntas novas, os acertos foram de 21 para 23, diferença pequena demais para provar ganho. O efeito aparece quando a busca falha: em 11 delas, repetidas com o artigo certo escondido da primeira leitura e entregue na segunda, foi de 5 para 10. Uma primeira versão tinha sido reprovada pela regra fixada antes de medir. Ver [ia-local-regra-que-nao-existe.md](evals/results/ia-local-regra-que-nao-existe.md).

Para saber se a IA lê a norma ou repete o que decorou, fizemos a mesma pergunta com a norma original e com uma linha trocada ou apagada de propósito. Com a instrução `v3`, 29 de 30 pares seguiram o texto lido. A cópia alterada nunca aparece na tela. Ver [ia-local-norma-alterada.md](evals/results/ia-local-norma-alterada.md). Os dois testes são pequenos e sem revisão humana.

A primeira abertura calcula os vetores das normas. Com a busca `sentido` levou perto de 5 minutos. Com a `ampla`, só no processador, a estimativa é de 25 minutos a 1h40 (3 a 12 segundos por artigo); depois fica salvo. Com a Gemma e a `ampla` ligadas, um computador de 16 GB fica com menos de 400 MB livres: feche os outros programas. Em uma GTX 1650 de 4 GB cada resposta da Gemma leva de 1 a 3 minutos, e a da IA de 4B, cerca de 20 segundos. A tela só atende o próprio computador e não guarda perguntas.

### Desafio: qual resposta vale hoje?

![Desafio com três respostas embaralhadas da mesma IA](docs/vitrine.png)

Em 14 perguntas cuja resposta mudou em 2026, a página mostra três respostas da mesma IA: sem norma, com a norma antiga e com a atual. Depois do palpite, ela revela a origem, a nota, o que mudou no artigo e em que posição cada busca o achou.

```bash
uv run python scripts/vitrine.py      # grava vitrine/index.html, que abre sem internet e sem IA
```

As respostas são as gravadas na [medição](evals/results/ia-local-viagem.md): nada é gerado na hora, e as notas são de IA, sem revisão humana. Para o palpite não ficar óbvio, as citações só aparecem depois. A página tem trechos das normas e por isso não é versionada; as respostas gravadas precisam estar no computador.

### Onde a IA procurou

![Mapa de lugares com os artigos lidos e o citado](docs/tela-raio-x.png)

Fica na aba "Onde procurou". Cada quadrado é um artigo. O mapa marca os que a IA leu e o que ela citou, e a cor mostra o quanto a busca achou o artigo parecido com a pergunta. Ele mostra a busca, não o raciocínio da IA.

Nas 18 perguntas da viagem no tempo, o artigo certo ficou entre os 8 lidos em 13 com a busca por palavras e em 18 com a busca por sentido. São poucas perguntas, escritas por quem já conhecia a busca. Para medir de novo: `uv run python evals/raio_x.py`.

### Vigia das normas

```bash
uv run python corpus/vigia.py         # não usa IA
```

Compara cada artigo com o site oficial e lista o que mudou e quais perguntas do gold set são afetadas. A tela mostra a data da última conferência e avisa quando a resposta cita um artigo que mudou. O vigia não troca o corpus sozinho e só roda por comando.

Em 25/12/2026, 6 das 8 normas foram conferidas, sem mudança. O site do Planalto não respondeu, e o Código Brasileiro de Aeronáutica e a Convenção de Montreal ficaram sem conferência.

## Rodar na AWS (gasta crédito)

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

### Travas de gasto

- **Consumo:** aviso em 25%, 50% e 80% de US$ 20. A 100%, o Bedrock é negado ao `PAPEL_DEV` e ao CI. Sem `papel_dev` ou `repo_github`, o deploy é barrado.
- **Cartão:** aviso no primeiro centavo cobrado depois dos créditos.
- **Marketplace:** o papel de trabalho não pode assinar modelo de terceiros.
- **Limites destas travas:** o orçamento é mensal, soma a conta inteira e lê o gasto com atraso. Se o projeto passar de um mês, some à mão. O corte não alcança o usuário root.

### GitHub Actions (opcional)

Para medir pelo CI, publique também com `-c repo_github=...` (o formato está em `infra/stacks/ci_oidc_stack.py`) e crie no repositório as variáveis `AWS_ROLE_ARN`, `KB_A_FIXO` e `KB_B_POR_ARTIGO`. O teste rápido só roda depois que existir `evals/baseline.json`, tirado da primeira medição.

### Comparar e calibrar

```bash
uv run python evals/comparar.py evals/results/RODADA_A.jsonl evals/results/RODADA_B.jsonl
uv run python evals/calibrar.py exportar evals/results/RODADA_B.jsonl --saida rotular.csv
uv run python evals/calibrar.py medir evals/results/RODADA_B.jsonl --planilha rotular.csv
```

O primeiro exige rodadas de pelo menos duas configurações e gera a tabela com intervalo de 95%, custo e latência. Os outros comparam o juiz automático com uma pessoa, que não vê a nota dele. São 40 respostas, o mínimo para o resultado valer. Com kappa abaixo de 0,6, a nota do juiz não deve ser publicada.

### Apagar tudo

Antes, desanexe a política do Marketplace. Se o corte automático disparou, reverta a ação no console do AWS Budgets. O IAM não apaga política anexada, e o `destroy` pararia no meio. Repita as mesmas opções `-c` do deploy, senão as stacks opcionais ficam para trás.

```bash
aws iam detach-role-policy --role-name PAPEL_DEV --policy-arn ARN_NEGAR_MARKETPLACE
cd infra
cdk destroy --all -c email_alerta=SEU_EMAIL -c papel_dev=PAPEL_DEV
aws s3vectors list-vector-buckets --region us-west-2
aws bedrock-agent list-knowledge-bases --region us-west-2
```

As duas listas não devem mostrar nada deste projeto. O `cdk bootstrap` cria recursos próprios (stack `CDKToolkit`), que o `destroy` não apaga.

## Pastas

| Pasta | Conteúdo |
|---|---|
| `corpus/` | Lista das normas, download, corte por artigo e redação por data |
| `src/copiloto/` | Busca, prompt, geração, recusa e custo |
| `evals/` | Gold set, métricas, juiz e portão do CI |
| `infra/` | AWS em CDK Python |
| `.claude/agents/` | Papéis de IA que ajudaram a construir e revisar |

Código sob licença [MIT](LICENSE). Créditos e base legal em [NOTICE.md](NOTICE.md).
