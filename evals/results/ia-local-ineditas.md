# IA local nas 40 perguntas inéditas

24/12/2026 · busca por sentido, corte por artigo, 5 trechos · uma execução por versão · GTX 1650 de 4 GB e 16 GB de memória. **Não são resultados do Bedrock.**

As perguntas foram escritas sem ver a instrução, aprovadas por outra IA e travadas no git (8d1e05e) antes da medição. 32 têm resposta na norma e 8 devem ser recusadas.

| Versão | Certas em 32 | Incompletas | Erradas | Recusas certas em 8 | Mediana da geração |
|---|---|---|---|---|---|
| Qwen3 4B, instrução v1 | 4 (5) | 12 (10) | 16 (17) | 3 (3) | 19 s |
| Qwen3 4B, instrução v2 | 5 (4) | 12 (11) | 15 (17) | 4 (4) | 16 s |
| Qwen3.5 9B, instrução v2 | 15 (16) | 7 (5) | 10 (11) | 7 (6) | 31 s |
| **Gemma 4 12B, instrução v2** | **25 (25)** | 2 (2) | 5 (5) | 6 (6) | 58 s |

Notas da IA que construiu o projeto; entre parênteses, as de um segundo corretor de IA. Os dois corrigiram sem saber a origem e concordaram em 144 de 160 notas. Notas por pergunta em `20261224-ineditas-notas-ia.csv`.

## Leitura

- **O tamanho do modelo foi o que mais pesou.** Gemma menos Qwen3 4B, os dois com a v2: +20 certas em 32 (intervalo de 95%: +0,44 a +0,78). Ela não perdeu nenhuma que o 4B acertou.
- **O ganho da instrução v2 não se repetiu.** Nas 50 antigas foi de 10 para 15 em 40; nas inéditas, empate no modelo de 4B (4 e 5; no segundo corretor, 5 e 4). A v1 não foi medida nos modelos maiores.
- **A busca virou o limite.** O artigo esperado veio em 25 de 32. Dos 5 erros da Gemma, 4 são sem o artigo (n012, n017, n019 e n021). O outro é n029.
- **Risco que continua:** a Gemma respondeu em vez de recusar em n034 (perfume na mala) e n039 (valor a pedir na justiça).

## Limites

- Gabarito, aprovação e notas são de IA, sem revisão humana.
- A IA que construiu o projeto escreveu a instrução v2 e conhece o estilo dos modelos: a correção sem nomes reduz o viés, mas não elimina.
- As inéditas deixam de ser inéditas se alguém ajustar o sistema olhando estes erros.
