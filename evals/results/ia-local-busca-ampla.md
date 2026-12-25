# Busca ampla contra a busca anterior, em 40 perguntas novas

24/12/2026 · corte por artigo, Gemma 4 12B com a instrução v2 nas duas · uma execução por busca · GTX 1650 de 4 GB e 16 GB de memória. **Não são resultados do Bedrock.**

- `sentido` (anterior): Qwen3-Embedding-0.6B, 5 artigos.
- `ampla`: Qwen3-Embedding-4B, 8 artigos, e o artigo citado por número na pergunta vai para a frente.

As perguntas foram escritas sem ver a busca nem os resultados e travadas no git (1051b9c) antes da medição. 32 têm resposta na norma e 8 devem ser recusadas.

| | `sentido` | `ampla` |
|---|---|---|
| **Certas em 32 (medida principal)** | 21 (21) | **25 (25)** |
| Incompletas | 1 (1) | 3 (4) |
| Erradas | 10 (10) | 4 (3) |
| Algum artigo com a evidência chegou à IA | 24 | 28 |
| Todos os artigos com a evidência chegaram | 16 | 20 |
| Recusas certas em 8 | 6 (6) | 5 (5) |
| Mediana da geração | 76 s | 84 s |

Notas da IA que construiu o projeto; entre parênteses, as de um segundo corretor de IA. Os dois corrigiram com as respostas embaralhadas e concordaram em 77 de 80 notas. Notas por pergunta em `20261224-ineditas2-notas-ia.csv`.

## Leitura

- **A ampla acertou 4 a mais, mas ainda não está provado.** Diferença de +0,125, com intervalo de 95% de −0,06 a +0,31. Ela ganhou 7 perguntas (p009, p015, p018, p023, p028, p030 e p032) e perdeu 3 (p004, p014 e p031).
- **As erradas caíram de 10 para 4** (3 no segundo corretor).
- **Ela também piora casos.** Em p004 e p014 o artigo certo vinha na busca anterior e não veio na ampla.
- **Recusa é o ponto fraco.** Em p038 (aceitar ou não um acordo na justiça), a versão com a ampla respondeu em vez de recusar. Em p037 as duas responderam.
- **Uma resposta foi cortada** pelo limite de tamanho (p032, ampla). O conteúdo principal já estava escrito, e ela contou como certa.

## Limites

- Gabarito, aprovação e notas são de IA, sem revisão humana. Foi uma execução só.
- A IA que construiu o projeto já tinha visto em quais perguntas cada busca falhou antes de dar as notas. A correção dela não foi totalmente cega. A do segundo corretor foi, e deu o mesmo número de certas.
- Depois da medição e antes das notas, o gabarito mudou em p002 (aceita também o art. 228 do CBA) e p006 (inclui a assistência material). Os `.csv` e `.json` das duas rodadas foram calculados com o gabarito anterior; os números de artigos acima usam o novo.
- Estas 40 deixam de ser inéditas se alguém ajustar o sistema olhando estes erros.
