# Direção técnica

23/12/2026, escrita pelo agente no papel de CTO. Base: commit `ea464c9`. Nada foi medido no Bedrock. Os números abaixo são da busca local (BM25), com gold set sem revisão humana.

## 1. Pergunta central

**Quando a regra muda, quem está velho: o modelo ou o corpus? E a busca ajuda ou atrapalha?**

Os dados trazem os dois casos, em sentidos opostos.

| Caso | O que o modelo pode ter decorado | O que o corpus diz | Quem está velho |
|---|---|---|---|
| Assistência na espera de 1 hora (Res. 400, art. 27, I) | "superior a 1 (uma) hora: facilidades de comunicação" [1] | "I - (Revogado pela Resolução nº 813)" | O modelo |
| Aviso de atraso (Res. 400, art. 20, § 1º) | aviso "no máximo, a cada 30 (trinta) minutos" [1] | Manter atualizado "enquanto perdurar a ocorrência", sem intervalo fixo | O modelo |
| Mala em voo internacional (Montreal, art. 22) | 1.519 DES desde 28/12/2024 [2] | 1.000 DES, texto do Decreto 5.910 | O corpus, com a ressalva jurídica da pesquisa |

O Nova 2 Lite tem corte de conhecimento em outubro de 2025 [3]. A Resolução 813 é de setembro de 2026. Logo, o modelo não pode ter aprendido a mudança. Se ele de fato responde a regra antiga: NÃO VERIFICADO, é o que vamos medir.

**Achado que dá originalidade: o ponto cego da revogação.** O texto compilado apaga a regra revogada. A expressão "facilidades de comunicação" não existe em nenhum dos 510 arquivos por artigo. Quem pergunta pela regra antiga usa palavras que sumiram da norma:

- q041 ("internet ou telefone"): o art. 27 fica na posição 125 de 510, fora do top 5 na A e na B.
- Teste em memória: devolvendo a frase antiga ao artigo, marcada como sem efeito, a pergunta com as palavras da regra antiga foi da posição 297 para a 1. A de "30 minutos" foi da 91 para a 1. A q041 não melhorou (125 para 128), porque usa outras palavras. As duas primeiras perguntas repetem termos da frase devolvida, então isso é indício, não prova. No Titan: NÃO VERIFICADO.

## 2. Crítica técnica

Resultados reproduzidos em memória. Linhas do commit acima.

**Graves: mudam a conclusão ou perdem dinheiro**

1. **O teste não mede a pergunta central.** Só a q041 contradiz uma regra antiga, e ela está em `dev`. As de `teste` (q042, q043, q044) tratam de data ou de regra nova.
2. **A métrica de regra antiga erra para os dois lados** (`evals/metrics.py:15` e `:63`). "Sim, a empresa deve oferecer facilidades de comunicação, como internet e telefone, após 1 hora" passa sem alarme. "Não é verdade que você tem direito a internet" é acusada.
3. **O portão do CI aprova um assistente que recusa tudo** (`evals/metrics.py:121`). Com 12 recusas indevidas em 12, `portao_smoke` devolveu lista vazia.
4. **Erro da AWS joga fora o que já foi pago** (`evals/run_eval.py:125`). Só `TetoAtingido` é tratado e os arquivos só são gravados no fim (`:258`). Um limite de taxa na pergunta 49 perde as 48 anteriores.
5. **Faltam duas entregas do plano.** `resumir` (`run_eval.py:131`) não calcula atualidade: `regra_vigente` é lida e nunca somada. Não há comando que compare A, B e C com intervalo no Bedrock; o bootstrap só roda no modo local (`:186`).

**Médias: distorcem números**

6. **Juiz** (`evals/juiz.py:29` e `:32`): `"apoiada": "false"` vira verdadeiro, porque `bool("false")` é `True`. `"correcao": ["correta"]` derruba a rodada com `TypeError`.
7. **Citação certa** (`evals/metrics.py:13`, `:14`, `:55`): "[1, 2]", "arts. 21 e 28" e o hífen especial de "27‑B" não são lidos. E citar "art. 27" sem ter recuperado o art. 27 conta como certo, se o trecho for da mesma norma.
8. **O prompt entrega o artigo de quatro respostas** (`src/copiloto/prompts/sistema_v1.md:5`): o exemplo de citação é "Resolução 400, art. 27", gabarito de q017, q018, q041 e q047.
9. **Recusa seguida de afirmação conta como recusa** (`src/copiloto/recusa.py:24`), o que esconde uma afirmação sem apoio.
10. **A e B não diferem só no corte.** A B repete norma e capítulo no topo de cada arquivo (`corpus/split_artigos.py:121`). Hit@5: A 42%, B sem cabeçalho 50%, B 55%. Os trechos da B também são menores (mediana de 565 caracteres, contra até 1.200).

**Limites da amostra**

11. No `teste` (28 perguntas com resposta), B menos A em hit@5 é +0,11, de -0,04 a +0,25: sem diferença clara. Só diferenças grandes vão aparecer.
12. Seis perguntas de `teste` usam artigo que também está em `dev` (q002, q009, q012, q018, q047, q050). O relatório local de `todos` lista falhas de `teste` por id (`run_eval.py:195`). Ninguém deve ajustar nada por essa lista.
13. A Res. 813 (arts. 1º e 3º) repete evidências de 7 perguntas cujo gabarito é a Res. 400. Achar só essa cópia conta como erro: medida conservadora, a declarar no artigo.
14. Três execuções com temperatura 0 não são três amostras. A unidade do intervalo é a pergunta: tirar a média das execuções antes do bootstrap.

### Situação dos 14 itens depois das correções

| Itens | Situação |
|---|---|
| 1 | Parcial: a q043 nova contradiz a regra antiga e está em `teste`. Medir bem exige a proposta 1 da seção 4 |
| 2 | Resolvido como alerta para leitura humana; paráfrase depende do juiz |
| 3 a 9 | Resolvidos, com teste. O fluxo do CI (item 3) só ficou certo na última revisão: antes podia ler uma rodada antiga |
| 10 | Declarado; `B_sem_topo` mede a diferença no computador |
| 11 a 14 | Aceitos como limites, em `docs/arquitetura.md`; a média por pergunta está em `evals/comparar.py` |

Os números das seções 1 e 2 são do commit `ea464c9`. Depois disso a config A passou a incluir ementa e títulos, que antes ficavam de fora. O resultado local atual está em `evals/results/local-todos.md`.

## 3. Ordens, por prioridade (até 16h40, local, custo zero)

A IA construtora executa ou delega. Cada correção entra com teste que falha antes e passa depois.

| # | Papel | Arquivo | O que fazer | Pronto quando |
|---|---|---|---|---|
| 1 | IA construtora | `evals/run_eval.py` | Gravar cada linha no `.jsonl` assim que medida. Em erro da AWS, salvar o resumo com `completo: false` e sair com erro | Teste com Stubber: erro na 2ª pergunta mantém a 1ª no arquivo |
| 2 | IA construtora | `evals/metrics.py`, `evals/portao.py` | Reprovar se `recusa_indevida` subir 3 ou mais sobre a base, e se config, subset ou `completo` da base não baterem | "Recusa tudo" é reprovado; base de outra config é reprovada |
| 3 | IA construtora, depois revisor-gabarito | `evals/gold/gold_v1.jsonl` | Trocar a q043 (regra nova, não contradiz a antiga) por: "meu voo atrasou, a empresa tem que me atualizar a cada 30 minutos?". Resposta: a redação atual não fixa intervalo; a empresa mantém a informação atualizada enquanto durar o atraso. Evidência: art. 20, caput. Continua em `teste` e `mudou_2026` | 50 perguntas, `test_gold.py` verde, revisor confere no texto. A q044 fica, para não perder a pergunta da Res. 800 |
| 4 | IA construtora | `evals/metrics.py`, `evals/juiz.py`, `evals/run_eval.py` | Somar atualidade em contagem ("2 de 4"): `regra_vigente` verdadeira e sem frase proibida. Sem juiz, mostrar "não medida". Aceitar só booleano de verdade; tipo errado vira `invalida`. Frase proibida vira alerta para leitura humana, com as duas frases do item 2 nos testes | Testes dos itens 2 e 6 verdes; resumo traz a contagem |
| 5 | IA construtora | `evals/metrics.py`, `src/copiloto/recusa.py`, `src/copiloto/prompts/sistema_v1.md` | Ler "[1, 2]", "arts. 21 e 28" e hífen especial. Exigir que o artigo citado esteja no texto do trecho citado. Contar à parte recusa com texto além do aviso. Trocar o exemplo do prompt por "[n] Norma, art. X" | Casos dos itens 7, 8 e 9 viram testes verdes |
| 6 | IA construtora | `evals/comparar.py` (novo) | Ler os `.jsonl`, tirar a média por pergunta e gerar tabela A/B/C com bootstrap pareado. Recusar conjuntos de perguntas diferentes e rodadas incompletas | Um comando gera a tabela a partir de dados sintéticos de teste, com o rótulo "sintético" |
| 7 | IA construtora | `evals/run_eval.py`, `docs/arquitetura.md`, `README.md` | Listar ids de falha só para `dev`. Dizer que a B é "corte por artigo com cabeçalho" e incluir a B sem cabeçalho só na medição local. Pôr a pergunta central no README | Relatório local refeito, sem ids de `teste`, com o rótulo "local" |
| 8 | revisor-padroes e revisor-especificacao | Repositório todo | Revisar depois das ordens 1 a 7. Conferir os 14 itens acima contra o código final | Cada item: resolvido, aceito como limite ou aberto, com arquivo e linha |

Se faltar tempo, parar na 5. A 6 pode esperar a primeira medição paga, mas não o artigo.

## 4. Propostas para a dona decidir (mudam o plano)

Custos são estimativas com os preços e tokens do plano, não medições.

1. **Medir o modelo sem busca e criar um conjunto extra de cerca de 12 perguntas sobre regras que mudaram.** Sem isso, o artigo não separa "o modelo decorou" de "a busca falhou", e a conclusão se apoia em duas perguntas. Cerca de US$ 0,40 sem juiz. **É a que eu recomendo.**
2. **Configuração D: B com nota de revogação**, isto é, a regra antiga no artigo, marcada como sem efeito. Testa a correção do ponto cego. Risco: o modelo repetir a regra antiga. Cerca de US$ 0,25 sem juiz, para 50 perguntas e 3 execuções.
3. **Incluir a tabela de 2024 da OACI no corpus**, para tratar o limite antigo de Montreal. Antes, confirmar a base legal de uso (não é ato oficial brasileiro) e manter o aviso de que não achamos ato interno com o valor novo.

## Fontes

- [1] Redação original da Resolução 400, [cópia no Procon Goiás](https://goias.gov.br/procon/wp-content/uploads/sites/19/2017/03/resolucao-400-anac.pdf). LIDO. Serve só de prova do texto antigo, não entra no corpus.
- [2] [OACI, limites de 2024](https://www.icao.int/sites/default/files/secretariat/legal/LEB%20Treaty%20Collection%20Documents/2024_Revised_Limits_of_Liability_Under_the_Montreal_Convention_of_1999_en.pdf). LIDO.
- [3] [Ficha do Nova 2 Lite](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html). LIDO.
