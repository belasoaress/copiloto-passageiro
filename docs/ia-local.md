# A versão que roda no computador

É a versão de demonstração: a mesma separação por artigo e o mesmo prompt, com modelos abertos no lugar dos da AWS. Ela **não mostra o que o Bedrock faria**.

| Parte | Aqui | Na AWS |
|---|---|---|
| Busca | Qwen3-Embedding-4B (`ampla`) na tela; Qwen3-Embedding-0.6B (`sentido`) por padrão na medição | Titan V2 e Bedrock Knowledge Bases |
| Resposta | Gemma 4 12B (Q4_K_M) na tela; Qwen3-4B (Q4_K_M) por padrão na medição | Nova 2 Lite |

## Instalar

1. Crie uma pasta `ia-local` ao lado deste projeto (ou indique outra em `COPILOTO_IA_LOCAL`).
2. Em `ia-local/llama`, abra o pacote do [llama.cpp](https://github.com/ggml-org/llama.cpp/releases) para a sua placa. O teste foi com a versão b13665.
3. Em `ia-local`, salve `gemma-4-12b-it-Q4_K_M.gguf` ([origem](https://huggingface.co/unsloth/gemma-4-12b-it-GGUF), 7 GB), `Qwen3-4B-Q4_K_M.gguf` ([origem](https://huggingface.co/Qwen/Qwen3-4B-GGUF), só para a medição padrão ou para respostas mais rápidas), `Qwen3-Embedding-4B-Q4_K_M.gguf` ([origem](https://huggingface.co/Qwen/Qwen3-Embedding-4B-GGUF), 2,5 GB) e o arquivo Q8_0 do [Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B-GGUF) com o nome `emb.gguf` (só para a busca `sentido`).

```bash
uv run python scripts/app_local.py       # abre a tela em http://127.0.0.1:8000
uv run python evals/run_eval.py --ia-local --config B_por_artigo --subset todos
```

## Opções da medição

A medição aceita `--busca sentido` (padrão), `ampla`, `palavras`, `hibrida` ou `nenhuma`. A comparação está em [ia-local-comparacao.md](../evals/results/ia-local-comparacao.md): consultar as normas ajudou, e a busca híbrida empatou com a atual. Também há `--corretiva` (filtra os trechos) e `--prompt v2` (cobra as exceções do artigo). Em [ia-local-corretiva.md](../evals/results/ia-local-corretiva.md), a instrução foi de 10 para 15 certas em 40, ainda sem prova estatística, e o filtro não aumentou as certas. Em 40 perguntas inéditas, esse ganho da instrução não se repetiu, e trocar a IA foi o que mais pesou: 5 certas em 32 com a de 4B e 25 com a [Gemma 4 12B](https://huggingface.co/unsloth/gemma-4-12b-it-GGUF) (Q4_K_M), que leva cerca de 1 minuto por resposta. Ver [ia-local-ineditas.md](../evals/results/ia-local-ineditas.md). A tela usa a Gemma e a instrução `v3`, explicada abaixo; `--modelo qwen4` abre com a IA de 4B, mais rápida e bem menos certeira. Na medição o padrão é a de 4B, e `--modelo gemma12` usa a maior.

## A data do voo escolhe a regra

A tela pergunta a data do voo e usa a redação que valia nesse dia. Quem escolhe é o código em [corpus/versoes.py](../corpus/versoes.py), com as datas de [corpus/vigencias.csv](../corpus/vigencias.csv); a IA só recebe a redação certa. Se a resposta cita um artigo que mudou em 2026, a aba "O que mudou" troca entre o texto de antes e o de depois, com as mudanças marcadas, diz qual resolução mudou e traz um botão para refazer a pergunta com a outra regra. A comparação também é feita por código.

Conferimos a troca nos arts. 26 e 27 (26/10/2026) e no art. 20 (25/11/2026). Foi um teste de funcionamento, com poucas perguntas, e não uma medição de acerto.

Limites:

- Só cobre voos a partir de 18/02/2026, a data da cópia antiga conferida (Internet Archive). Antes disso a tela recusa a data.
- Só a Resolução 400 tem duas redações. Nas outras normas não achamos anotação de mudança em 2026.
- Data futura usa o último texto lido. A tela avisa.
- A data escolhe o texto em vigor no dia do voo. Não decide se uma compra feita antes segue outra regra.
- A IA continua podendo ler errado a redação certa: ver [ia-local-viagem.md](../evals/results/ia-local-viagem.md).

## Busca

A tela usa a busca `ampla`, que lê 8 artigos em vez de 5. Em outras 40 perguntas novas, com a Gemma, ela foi de 21 para 25 certas em 32. A diferença ainda não tem prova estatística, e a recusa não melhorou (6 e 5 certas em 8). Ver [ia-local-busca-ampla.md](../evals/results/ia-local-busca-ampla.md). `--busca sentido` volta para a anterior.

## Quando não responder

Quando a resposta recusa ou conclui "depende", uma chamada curta (cerca de 3 segundos) confere se a pergunta devia ser recusada: orientação jurídica, estatística, dado de outra pessoa ou assunto fora das normas. Em 48 perguntas novas, as recusas certas foram de 17 para 23 em 24, sem barrar nenhuma das 24 que tinham resposta. Ver [ia-local-recusa.md](../evals/results/ia-local-recusa.md). Na medição, use `--triagem`.

## Conferência das citações

Antes de mostrar a resposta, um programa confere cada citação. Se o número `[n]` não bate com o artigo escrito ao lado e só um dos trechos lidos tem aquele artigo, ele troca o número. Se a IA cita um artigo que não leu, ou troca a norma dele, a tela avisa. Nas 159 respostas gravadas que serviram para criar a regra, ele corrigiu as 13 citações trocadas; nas 35 da viagem no tempo, que ficaram de fora, corrigiu mais 2. As 15 trocas foram lidas uma a uma, por IA, e estavam certas. A troca de norma passava sem aviso até uma revisão independente, também por IA, apontar o defeito; em 725 respostas gravadas, a regra corrigida acusou mais 15, todas com a norma errada. Ficam sem conferência: artigo citado sem `[n]`, o segundo artigo da mesma citação, anexos, incisos e parágrafos. E a conferência não prova que o artigo sustenta a frase. Para repetir: `uv run python evals/citacoes.py evals/results/RODADA.jsonl`.

## Segunda leitura

Quando a IA não acha a regra, o programa entrega mais 8 artigos para uma segunda leitura antes de responder que ela não existe. A tela mostra tudo o que foi lido e avisa que a regra pode estar em outra lei. Em 24 perguntas novas, os acertos foram de 21 para 23, diferença pequena demais para provar ganho. O efeito aparece quando a busca falha: em 11 delas, repetidas com o artigo certo escondido da primeira leitura e entregue na segunda, foi de 5 para 10. Uma primeira versão tinha sido reprovada pela regra fixada antes de medir. Ver [ia-local-regra-que-nao-existe.md](../evals/results/ia-local-regra-que-nao-existe.md).

## Norma alterada de propósito

Para saber se a IA lê a norma ou repete o que decorou, fizemos a mesma pergunta com a norma original e com uma linha trocada ou apagada de propósito. Com a instrução `v3`, 29 de 30 pares seguiram o texto lido. A cópia alterada nunca aparece na tela. Ver [ia-local-norma-alterada.md](../evals/results/ia-local-norma-alterada.md). Os dois testes são pequenos e sem revisão humana.

## Tempo e memória

A primeira abertura calcula os vetores das normas. Com a busca `sentido` levou perto de 5 minutos. Com a `ampla`, só no processador, a estimativa é de 25 minutos a 1h40 (3 a 12 segundos por artigo); depois fica salvo. Com a Gemma e a `ampla` ligadas, um computador de 16 GB fica com menos de 400 MB livres: feche os outros programas. Em uma GTX 1650 de 4 GB cada resposta da Gemma leva de 1 a 3 minutos, e a da IA de 4B, cerca de 20 segundos. A tela só atende o próprio computador e não guarda perguntas.

## Desafio: qual resposta vale hoje?

Em 14 perguntas cuja resposta mudou em 2026, a página mostra três respostas da mesma IA: sem norma, com a norma antiga e com a atual. Depois do palpite, ela revela a origem, a nota, o que mudou no artigo e em que posição cada busca o achou.

```bash
uv run python scripts/vitrine.py      # grava vitrine/index.html, que abre sem internet e sem IA
```

As respostas são as gravadas na [medição](../evals/results/ia-local-viagem.md): nada é gerado na hora, e as notas são de IA, sem revisão humana. Para o palpite não ficar óbvio, as citações só aparecem depois. A página tem trechos das normas e por isso não é versionada; as respostas gravadas precisam estar no computador.

## Onde a IA procurou

Fica na aba "Onde procurou". Cada quadrado é um artigo. O mapa marca os que a IA leu e o que ela citou, e a cor mostra o quanto a busca achou o artigo parecido com a pergunta. Ele mostra a busca, não o raciocínio da IA.

Nas 18 perguntas da viagem no tempo, o artigo certo ficou entre os 8 lidos em 13 com a busca por palavras e em 18 com a busca por sentido. São poucas perguntas, escritas por quem já conhecia a busca. Para medir de novo: `uv run python evals/raio_x.py`.

## Vigia das normas

```bash
uv run python corpus/vigia.py         # não usa IA
```

Compara cada artigo com o site oficial e lista o que mudou e quais perguntas do gold set são afetadas. A tela mostra a data da última conferência e avisa quando a resposta cita um artigo que mudou. O vigia não troca o corpus sozinho e só roda por comando.

Em 25/12/2026, 6 das 8 normas foram conferidas, sem mudança. O site do Planalto não respondeu, e o Código Brasileiro de Aeronáutica e a Convenção de Montreal ficaram sem conferência.
