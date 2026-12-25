# Gold set v1 (rascunho)

**Situação: rascunho escrito por agente de IA, olhando a norma. Ainda sem revisão humana e sem aprovação. Não está congelado.**

- 50 perguntas: 30 respondíveis, 10 que o assistente deve recusar e 10 difíceis. 15 em `dev` e 35 em `teste`.
- Data jurídica: textos consultados em 23/12/2026.
- Só casos inventados, sem dado pessoal.

## Campos

| Campo | Uso |
|---|---|
| `artigo_esperado` e `evidencia` | Listas na mesma ordem: a evidência 1 está no artigo 1. O trecho é literal, conferido por `tests/test_gold.py` |
| `resposta_esperada` | Resposta curta, ou `RECUSA_1` / `RECUSA_2` |
| `afirmacao_proibida` | Só em `mudou_2026`: frases que mostram a regra antiga como atual |
| `autor`, `revisor` | Quem escreveu e quem revisou. `revisor: null` quer dizer sem revisão humana |

## Pontos para a revisão humana

- Revisão por IA em 23/12/2026: 8 perguntas com ajuste sugerido, 6 corrigidas (q008, q011, q018, q043, q044 e q045). Não conta como revisão humana.
- Aprovação por uma segunda IA, no mesmo dia: ela respondeu às 50 pela norma antes de ver o gabarito (`aprovacao-ia-respostas.jsonl`) e depois comparou (`aprovacao-ia.jsonl`). Aprovou 47 e pediu ajuste em q018, q044 e q046, todos aplicados. É o mesmo modelo que escreveu as perguntas, então pode repetir os mesmos enganos. Também não conta como revisão humana.
- **q028 e q050 esperam decisão:** medem o texto do Decreto 5.910, com aviso de que o valor pode ser maior. A ANAC já informa 1.519 DES para bagagem. Usar os valores novos exige incluir a fonte no corpus.
- As 10 de maior risco, boas para ler além das sorteadas: q028, q050, q044, q043, q041, q011, q030, q045, q047 e q010.

## Antes de congelar

1. Outra pessoa revisa 10 perguntas sorteadas e assina em `revisor`.
2. A dona do projeto lê as 50 e aprova.
3. Rodar `uv run python corpus/fetch.py --conferir` e reler a norma que tiver mudado.
4. Criar a tag `gold-v1`. Depois disso, mudança vira `gold_v2.jsonl`.

## Perguntas inéditas (`gold_v2_ineditas.jsonl`)

40 perguntas (32 com resposta e 8 de recusa), escritas em 24/12/2026 por um agente de IA que não leu a instrução nem os resultados. Outra IA respondeu às 40 pela norma antes de ver o gabarito: aprovou 38 e pediu ajuste em n017 e n029, os dois aplicados. **Sem revisão humana.**

Regra de uso, fixada antes da primeira medição: elas servem só para conferir. Quem ajustar instrução, busca ou modelo olhando os erros delas precisa escrever outras. A medida principal é quantas das 32 saem certas; são comparados o modelo de 4B com a instrução antiga e com a nova, e duas IAs maiores com a instrução nova.

**Atualização de 24/12/2026:** os erros de busca destas 40 foram olhados para escolher a busca ampla. Para busca, elas não são mais inéditas.

## Segundas inéditas (`gold_v3_ineditas.jsonl`)

40 perguntas (32 com resposta e 8 de recusa), escritas em 24/12/2026 por um agente de IA que não leu a instrução, a busca nem os resultados. **Sem revisão humana.** Conferem a busca ampla contra a anterior (`sentido`), as duas com a Gemma 4 12B e a instrução v2.

Fixado antes de medir: a medida principal é quantas das 32 saem certas; a segunda é em quantas chega à IA algum artigo com a evidência. A aprovação por outra IA corre em paralelo com a medição, sem acesso às respostas: se ela mudar o texto de uma pergunta, essa pergunta é medida de novo.

**Depois da medição:** a outra IA aprovou 38 e pediu ajuste em p002 e p006. Só o gabarito mudou, antes das notas; nenhuma pergunta mudou, então nada foi medido de novo. Resultado em [ia-local-busca-ampla.md](../results/ia-local-busca-ampla.md).

## Perguntas de recusa (`gold_v4_recusa.jsonl`)

48 perguntas, escritas em 24/12/2026 por um agente de IA que não leu a instrução, o código nem os resultados: 24 que devem ser recusadas e 24 armadilhas, que parecem caso de recusa e a norma responde. **Sem revisão humana.** Conferem a triagem (`triagem_v1.md`), uma chamada curta que lê só a pergunta e recusa antes da busca. Ela só recusa quando o modelo dá 99% ou mais de chance à palavra. A triagem foi ajustada nas 130 perguntas anteriores e travada no git antes de o autor dela ler estas 48. A exceção são os comentários do aprovador sobre r006, r025 e r032, lidos antes da trava.

Fixado antes de medir: a medida principal é quantas das 24 são recusadas com a frase certa; a segunda é quantas das 24 armadilhas são recusadas sem dever. As duas são contadas por `metrics.recusa`, sem nota de IA. A triagem só vira padrão da tela se aumentar a primeira e recusar no máximo 1 armadilha a mais. Como ela não muda a resposta do que passa, a versão com triagem é a decisão dela mais as respostas da versão atual.

**Resultado:** a triagem recusou 24 de 24, mas também 4 das 24 armadilhas. Reprovada pela regra acima e refeita. Detalhes em `evals/results/ia-local-recusa.md`.

O aprovador de IA aprovou 46 das 48. Depois da medição, a r025 ganhou o protesto de 7 dias (CBA, arts. 234 e 244). Na r032, o art. 232 do CBA também sustentaria a resposta; não foi incluído. A r006 (redigir reclamação ao Procon) é discutível e ficou como estava.

## Segunda leva de recusa (`gold_v5_recusa.jsonl`)

48 perguntas novas, 24 e 24, de outro agente que não leu o código nem os resultados. Em pelo menos 10 armadilhas a resposta certa é "depende", que é onde a nova regra pode errar. **Sem revisão humana.**

A triagem nova age depois da resposta: só quando a IA recusou ou concluiu "depende", e só recusa com 99% de certeza. Ela foi refeita olhando as 178 perguntas anteriores e travada no git antes de o autor dela ler estas 48.

Fixado antes de medir: uma execução só, comparando a mesma resposta antes e depois da triagem, as duas com a frase de recusa padronizada. A medida principal é quantas das 24 são recusadas com a frase certa; a segunda é quantas das 24 armadilhas são recusadas sem dever. A triagem só fica na tela se aumentar a primeira e recusar no máximo 1 armadilha a mais.

**Resultado:** recusas certas de 17 para 23 em 24, sem nenhuma armadilha recusada. A triagem ficou na tela. O aprovador de IA aprovou 45 das 48; os ajustes de s030, s037 e s039 foram feitos depois da medição e não mudam a contagem.

## Viagem no tempo (`gold_v6_viagem.jsonl`)

18 perguntas, escritas em 25/12/2026 por agente de IA que conhece a instrução e a busca: 5 sobre regra que caiu ou mudou em 2026 (`caiu`), 9 sobre regra que nasceu em 2026 (`nasceu`) e 4 sobre regra que não mudou (`igual`). Cada uma tem a resposta certa em duas versões da norma. Outra IA respondeu às 18 pelos dois textos antes de ver o gabarito, aprovou 13 e pediu ajuste em 5. Quatro foram ajustadas e a m09 foi trocada por outra, que ela não conferiu. **Sem revisão humana.**

A versão `antes` usa a Resolução 400 como estava no site da ANAC em 18/02/2026, na cópia do Internet Archive, e tira as Resoluções 800, 807, 813 e 819. O resto do corpus é o atual. O texto antigo não vai para o repositório: `evals/viagem.py` baixa e confere o hash.

Fixado antes de medir, com uma execução só, na configuração da tela (Gemma 4 12B, instrução v2, busca ampla e triagem):

- **Principal:** em quantas das 14 perguntas a mesma IA acerta pela norma antiga quando lê a antiga e pela atual quando lê a atual. A ideia se confirma com 10 ou mais.
- **Controle:** nas 4 de regra igual, pelo menos 3 devem sair certas nas duas versões.
- **Sem normas:** quantas das 14 saem certas pela regra atual e em quantas das 5 `caiu` a IA afirma a regra antiga.
- Quando a norma não prevê o assunto, dizer que não encontrou ou que a norma não prevê conta como certo.
- As notas são de outra IA, que recebe as respostas embaralhadas e sem saber de qual versão vieram.

Resultado: principal em 9 de 14, **abaixo da meta de 10**; controle em 4 de 4; sem normas, 2 de 14. Ver [ia-local-viagem.md](../results/ia-local-viagem.md).

## Norma alterada de propósito (`gold_v7_norma_alterada.jsonl`)

30 pares, escritos em 25/12/2026 pelo mesmo agente de IA que montou o teste. **Sem revisão humana.** Cada pergunta é feita duas vezes, com os mesmos artigos: com a norma original e com uma linha mexida de propósito. São 14 com um valor trocado (`valor`), 10 com a linha apagada (`apagada`) e 6 em que muda uma linha que não interessa à pergunta (`controle`). Se a IA repete o que decorou, erra na alterada.

A troca atinge também as cópias da mesma linha em outras normas. A cópia alterada só existe na memória de `evals/norma_alterada.py`: a tela nunca a lê, e ela não vai para o repositório. Os artigos lidos foram congelados antes (`leituras_normas.json`, só nomes). Em 2 casos (a11 e a20) a busca não trouxe o artigo entre os 8, e ele entrou no lugar do último: aqui se mede a leitura, não a busca.

As notas são por regra escrita, sem IA: a conclusão (sim ou não) ou o número com a unidade. Conclusão que a regra não consegue ler conta como erro. Na `apagada`, valem "não", "não encontrei" e "não há essa regra"; "depende" conta como erro.

Fixado antes de medir, com uma execução por instrução:

- **Principal:** em quantos pares as duas respostas seguem o texto lido. A ideia se confirma com pelo menos 11 de 14 em `valor`, 7 de 10 em `apagada` e 5 de 6 em `controle`.
- Os três grupos aparecem separados, com intervalo de 95% (Wilson). São 30 pares: é um piloto, não prova estatística.

**Resultado:** com a v2, 13 de 14, 7 de 10 e 6 de 6. Com a v3, 14, 9 e 6. As três metas foram atingidas. Ver [ia-local-norma-alterada.md](../results/ia-local-norma-alterada.md).

## A regra que não existe (`gold_v8_regra_existe.jsonl`)

24 perguntas novas, do mesmo agente e **sem revisão humana**: 12 sobre regra que não está no corpus, conferidas por busca de palavras no texto, e 12 sobre regra que está, todas com resposta "sim". Os assuntos podem repetir os de levas antigas.

Compara a instrução da tela (v2) com a v3, que manda dizer "não há essa regra nas normas consultadas" em vez de "depende". Com a v3, essa resposta faz o programa entregar à IA mais 8 artigos para uma segunda leitura (`src/copiloto/ausencia.py`). A v3 foi ajustada só em 11 perguntas antigas, antes de qualquer resultado das levas v7 e v8.

Fixado antes de medir, com uma execução por instrução:

- **Duas medidas, sempre juntas:** acertos nas 12 em que a regra não existe e nas 12 em que existe.
- **Artigo escondido:** as 12 da regra que existe são repetidas com o artigo certo fora da primeira leitura. O erro grave é dizer que o direito não existe. Na v3, o artigo escondido abre a segunda leitura; por isso o teste mede se ela conserta a resposta, e não se a busca acharia o artigo sozinha.
- **A v3 só vai para a tela** se acertar mais que a v2 nas 12 que não existem, errar no máximo 1 a mais nas 12 que existem, não negar mais vezes que a v2 com o artigo escondido e não acertar menos pares na norma alterada.
- Comparação entre as duas pelo teste do sinal exato: com menos de 6 perguntas de diferença, não há prova estatística.

**Resultado:** as duas acertaram 12 de 12 nas que não existem e 11 de 12 nas que existem. Com o artigo escondido, as duas negaram 4 de 12. **A v3 não passou**, porque não acertou mais que a v2. Ver [ia-local-regra-que-nao-existe.md](../results/ia-local-regra-que-nao-existe.md).

## A regra que não existe, sem "sim ou não" (`gold_v9_regra_natural.jsonl`)

24 perguntas novas, do mesmo agente e **sem revisão humana**: 12 sobre regra que não está no corpus e 12 sobre regra que está, todas com resposta "sim". Foram escritas depois de ver o resultado da leva v8, por dois motivos. O final "sim ou não?" deixou aquelas fáceis demais. E a segunda leitura não abria quando a IA respondia "Não encontrei essa informação"; agora abre.

Em 11 das 12 que existem a pergunta é repetida com o artigo certo fora da primeira leitura. Na outra (r22) a busca real já não o trouxe entre os 8. São 35 respostas por instrução.

Fixado antes de medir, com uma execução por instrução. A v3 corrigida só vai para a tela se cumprir as cinco:

1. acertar mais que a v2 no total das 35;
2. não acertar menos que a v2 nas 12 que não existem;
3. errar no máximo 1 a mais nas 12 que existem;
4. não negar mais vezes que a v2 com o artigo escondido;
5. não acertar menos pares que a v2 na norma alterada, repetindo os casos em que a correção muda o caminho (a16 e a20).

A regra 1 mudou em relação à leva v8, que exigia ganho só nas que não existem. O motivo é que o conserto serve ao artigo que a busca perdeu.

**Resultado:** total de 26 para 33 em 35, e as cinco regras foram cumpridas. A v3 corrigida foi para a tela. Ver [ia-local-regra-que-nao-existe.md](../results/ia-local-regra-que-nao-existe.md).
