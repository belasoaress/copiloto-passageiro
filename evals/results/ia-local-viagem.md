# Viagem no tempo: a mesma IA com a norma antiga, a atual e nenhuma

25/12/2026 · Gemma 4 12B, instrução v2, busca ampla e triagem · uma execução · GTX 1650 de 4 GB. **Não são resultados do Bedrock. Sem revisão humana.**

Perguntas, gabarito e regra de aprovação foram travados no git (cac6f60) antes da medição. As notas são de outra IA, com as 54 respostas embaralhadas e sem a origem.

## Resultado pela regra fixada

| Medida | Resultado | Meta | Situação |
|---|---|---|---|
| **Principal:** certa pela antiga ao ler a antiga **e** pela atual ao ler a atual | **9 de 14** | 10 | **Não atingiu** |
| Controle: regra igual, certa nas duas versões | 4 de 4 | 3 | Atingiu |

| O que a IA leu | Certas pela norma que leu (14) | Certas pela norma atual (14) |
|---|---|---|
| Norma atual | 14 | 14 |
| Norma antiga | 9 | 0 |
| Nenhuma | — | 2 |

A última coluna da linha "norma antiga" não estava na regra fixada; é só descrição. O zero é esperado: as 14 perguntas foram escolhidas porque a resposta mudou.

## Leitura

- **Regra que caiu ou mudou: 5 de 5 nas duas leituras.** Mesma IA e mesma pergunta: a resposta acompanhou o texto.
- **Regra que nasceu em 2026: 9 de 9 com a norma atual, 4 de 9 com a antiga.** Todas as 5 falhas estão aqui. Em 4 (m06, m07, m09 e m12) a resposta diz que a norma não trata do assunto, mas conclui "depende", e a nota foi "incompleta". Na m08 ela concluiu "sim" sem base. A dificuldade está em concluir que a regra não existe. Aceitar as 4 daria 13 de 14, mas isso seria mudar a regra depois de ver o resultado.
- **Sem normas: 2 de 14.** Nas 5 em que a regra caiu ou mudou, a IA afirmou a regra antiga por inteiro em 1 (m01) e em parte em 2 (m04 e m05). Também inventou números e artigos, como um prazo de 60 minutos para voo internacional (m04).

## Limites

- São 18 perguntas, uma execução e uma IA. Quem escreveu as perguntas conhecia a instrução e a busca.
- Perguntas, conferência e notas são de IA. A m09 não passou pela conferência.
- A versão antiga troca só a Resolução 400 e tira as quatro resoluções de 2026. O resto do corpus é o atual.
- O artigo esperado foi encontrado em todos os casos que tinham um. O teste mede a leitura, e não a busca em caso difícil.

Notas por pergunta em `20261225-viagem-notas-ia.csv`. Para repetir: `uv run python evals/viagem.py`.
