<p align="center">
  <img src="docs/img/banner.svg" alt="Copiloto do Passageiro: a regra mudou, a IA ficou sabendo? 14 de 14 lendo a norma, 2 de 14 de memória, roda no PC com US$ 0 de API." width="100%">
</p>

# Copiloto do Passageiro

[![ci](https://github.com/belasoaress/copiloto-passageiro/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/belasoaress/copiloto-passageiro/actions/workflows/ci.yml)

Portuguese RAG over Brazilian air passenger rights, running fully on a home PC (4 GB GPU, 16 GB RAM), that answers with the rule in force on the flight date and cites the article.
It was built to test one failure: when the law changes, does the AI notice? On 14 questions whose answer changed in 2026, the same model got 14 right reading the current text and 2 from memory.
Pilot-sized and graded by AI, with no human review yet.

---

Em 2026, a ANAC mudou regras de atraso, cancelamento e assistência. Uma IA que decorou o texto antigo continua respondendo com confiança, só que errado.

O Copiloto responde perguntas como "meu voo atrasou 3 horas, a empresa tem que me dar comida?". Ele procura nas normas, responde com o artigo citado e usa **a regra que valia no dia do voo**.

> Projeto de estudo. Não é canal oficial da ANAC nem orientação jurídica.

## A mesma pergunta, um dia de diferença

*"Meu voo está atrasado faz 1h20. A empresa já é obrigada a me dar alguma assistência material?"*

| Voo em 25/10/2026 | Voo em 26/10/2026 |
|---|---|
| ![Tela com a resposta sim, pela regra que valia até 25/10/2026](docs/img/voo-25-10.png) | ![Tela com a resposta não, pela regra nova](docs/img/voo-26-10.png) |

São respostas reais da IA local. Quem escolhe a redação certa é o código, pela data; a IA só lê o texto que recebeu.

## Resultado principal

**A mesma IA acertou 14 de 14 lendo a norma atual e 2 de 14 de memória.** Para saber se ela lê mesmo ou repete o que decorou, trocamos ou apagamos linhas da norma de propósito: em 29 de 30 pares, a resposta acompanhou o texto.

![Gráfico: 14 de 14 lendo a norma e 2 de 14 de memória; 29 de 30 e 26 de 30 com a norma alterada; 25 de 32 com a Gemma 12B e 5 de 32 com a Qwen 4B](docs/img/resultados.svg)

O gráfico sai das notas gravadas (`uv run python evals/figuras.py`), e um teste no CI falha se os números daqui ficarem diferentes delas.

| O que foi medido | Resultado | O que dá para concluir |
|---|---|---|
| [Regra que mudou em 2026](evals/results/ia-local-viagem.md) | 14 de 14 com a norma, 2 de 14 sem | Ler a norma fez a diferença |
| [Certa na época antiga e na atual](evals/results/ia-local-viagem.md) | 9 de 14 | **Meta de 10 não atingida** |
| [Norma alterada de propósito](evals/results/ia-local-norma-alterada.md) | 29 de 30 pares (antes, 26 de 30) | Segue o texto; o ganho entre versões não está provado (p = 0,25) |
| [Modelo maior, 32 perguntas inéditas](evals/results/ia-local-ineditas.md) | 25 de 32 com 12B, 5 de 32 com 4B | Foi o que mais pesou |
| [Busca que lê mais artigos](evals/results/ia-local-busca-ampla.md) | de 21 para 25 em 32 | Ainda sem prova estatística |
| [Saber quando não responder](evals/results/ia-local-recusa.md) | de 17 para 23 em 24 | Melhorou, sem barrar as 24 que tinham resposta |
| [Dizer que a regra não existe](evals/results/ia-local-regra-que-nao-existe.md) | de 21 para 23 em 24 | Pouco para provar ganho; a primeira versão foi reprovada |

**Como ler estes números**

- São pilotos: poucas perguntas e uma execução de cada.
- As perguntas foram escritas e conferidas por IA. As notas são de IA ou de regra escrita. **Ainda não há revisão humana.**
- Perguntas, gabarito e metas dos testes de 25/12 foram gravados no git antes de medir. O que falhou continua publicado.

## A tela

![Tela inicial com céu, avião, campo de pergunta e data do voo](docs/img/inicio.png)

| Quando a regra não existe | No celular |
|---|---|
| ![Resposta que avisa que não achou regra sobre wifi no avião](docs/img/sem-regra.png) | <img src="docs/img/celular.png" alt="Resposta no celular, com o tema escuro" width="300"> |

**Onde a IA procurou.** Cada lugar do avião é um dos 510 artigos. O mapa mostra os que ela leu e o que ela citou.

![Mapa em forma de avião com os artigos lidos e citados](docs/img/mapa.png)

**Desafio: qual resposta vale hoje?** A mesma IA respondeu três vezes: com a norma atual, com a antiga e sem ler nada. A pessoa tenta achar a certa.

![Desafio com três respostas embaralhadas da mesma IA](docs/img/desafio.png)

## Como funciona

```mermaid
flowchart TD
  P["Pergunta e data do voo"] --> V["Código escolhe a redação<br/>em vigor nesse dia"]
  V --> B["Busca por sentido<br/>8 de 510 artigos"]
  B --> G["Gemma 4 12B responde<br/>só com o que leu"]
  G --> A{"Achou a regra?"}
  A -->|sim| C["Programa confere<br/>cada citação"]
  A -->|não| S["Segunda leitura<br/>com mais 8 artigos"]
  S --> C
  G -->|"recusou ou depende"| T["Triagem: devia<br/>ser recusada?"]
  T -->|não| C
  T -->|sim| X["Recusa com frase fixa"]
  C --> R["Resposta com artigos,<br/>avisos e o que mudou"]
```

- **A data decide o texto.** As vigências estão em [corpus/vigencias.csv](corpus/vigencias.csv).
- **A citação é conferida por programa.** Ele corrige o número trocado e avisa quando a IA cita artigo que não leu.
- **Não achar não é o mesmo que não existir.** Antes de dizer que não há regra, a IA lê mais 8 artigos.
- **Vigia das normas.** Um comando compara cada artigo com o site oficial e aponta o que mudou.

Detalhes de cada parte em [docs/ia-local.md](docs/ia-local.md).

## Rodar no computador

Precisa de [uv](https://docs.astral.sh/uv/). No Git Bash, Linux ou macOS:

```bash
git clone https://github.com/belasoaress/copiloto-passageiro.git
cd copiloto-passageiro
uv sync
uv run python corpus/fetch.py            # baixa 8 normas das páginas oficiais
uv run python corpus/split_artigos.py    # separa por artigo
uv run pytest
```

Para abrir a tela com a IA local, baixe os modelos (cerca de 10 GB) como explica [docs/ia-local.md](docs/ia-local.md) e rode:

```bash
uv run python scripts/app_local.py       # abre em http://127.0.0.1:8000
```

Testado em uma GTX 1650 de 4 GB com 16 GB de memória. Cada resposta leva de 1 a 3 minutos.

Para medir só a busca, sem nenhuma IA:

```bash
uv run python evals/run_eval.py --local --config A_fixo B_sem_topo B_por_artigo --subset todos
```

## Decisões

| Decisão | Por quê | O que se perde |
|---|---|---|
| Um arquivo por artigo | A citação aponta para um lugar exato da norma | Artigos longos ocupam mais da leitura |
| Código escolhe a versão da regra | Data é conta exata, não palpite de IA | Alguém precisa manter as vigências |
| Modelo de 12B em vez de 4B | De 5 para 25 certas em 32 | De cerca de 20 segundos para mais de 1 minuto |
| Metas gravadas antes de medir | Impede mudar a régua depois de ver o resultado | Resultado bom fora da regra não conta |
| Norma fora do repositório | Quem usa baixa da fonte oficial, conferida por hash | Um passo a mais para instalar |

## Limitações

- **Cobre 8 normas** e voos a partir de 18/02/2026. Não decide casos, valores de indenização nem compra feita antes da mudança.
- **A busca pode falhar.** Quando o artigo certo não chega à IA, ela pode errar.
- **A conferência não vê tudo.** Ela não checa incisos, parágrafos e anexos, nem prova que o artigo sustenta a frase.
- **Lenta para uso real.** A versão local serve para estudo e demonstração.
- **Bagagem em voo internacional:** a norma brasileira traz um limite antigo, e não achamos ato que o atualize.

## AWS: pronto no código, ainda não rodado

A infraestrutura em CDK (Bedrock Knowledge Bases, S3 Vectors e travas de gasto) está escrita e testada só nos templates. **Nada foi criado na AWS e nenhum número daqui vem do Bedrock.** Os comandos estão em [docs/aws.md](docs/aws.md), e o desenho em [docs/arquitetura.md](docs/arquitetura.md).

## Trabalhos parecidos

Alterar o texto para separar leitura de memória não é ideia nova: ver [ClashEval](https://arxiv.org/abs/2404.10198) e [FiscalQA Pro](https://arxiv.org/abs/2608.09393). Aqui ela é aplicada às regras do passageiro brasileiro que mudaram em 2026.

## Pastas

| Pasta | Conteúdo |
|---|---|
| `corpus/` | Lista das normas, download, corte por artigo e redação por data |
| `src/copiloto/` | Busca, prompt, resposta, conferência e recusa |
| `scripts/` | Tela local, desafio e carga na AWS |
| `evals/` | Perguntas, métricas, notas e relatórios |
| `infra/` | AWS em CDK Python |
| `docs/` | Detalhes, decisões e pesquisa |
| `.claude/` | Papéis e skills das IAs que ajudaram a construir e revisar |

## Licença e dados

Código sob licença [MIT](LICENSE). As normas são atos oficiais e não ficam no repositório: [corpus/manifest.csv](corpus/manifest.csv) guarda o endereço e o hash de cada uma. Créditos em [NOTICE.md](NOTICE.md).
