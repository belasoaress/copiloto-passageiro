# Filtro de trechos e instrução das exceções, 24/12/2026

> **Atualização de 24/12/2026:** o ganho da instrução (10 para 15) não se repetiu em 40 perguntas inéditas. Ver [ia-local-ineditas.md](ia-local-ineditas.md).

Qwen3-4B no computador, configuração B, busca por sentido, as mesmas 50 perguntas. **Não é resultado do Bedrock.**

| Medida | Atual | Só instrução | Só filtro | Os dois |
|---|---|---|---|---|
| Certas, nas 40 com resposta na norma | 10 | 15 | 8 | 10 |
| Incompletas, nas 40 | 15 | 14 | 17 | 15 |
| Erradas ou sem a resposta pedida, nas 40 | 15 | 11 | 15 | 15 |
| Certas, nas 50 | 18 | 22 | 18 | 20 |
| Artigo certo entre os trechos | 29 de 40 | 29 de 40 | 27 de 40 | 27 de 40 |
| Citou o artigo certo, com o trecho | 25 de 40 | 26 de 40 | 21 de 40 | 25 de 40 |
| Recusou como devia | 7 de 10 | 7 de 10 | 10 de 10 | 10 de 10 |
| Recusou sem precisar | 4 de 40 | 4 de 40 | 8 de 40 | 8 de 40 |
| Tempo por resposta (mediana) | 13 s | 16 s | 20 s | 20 s (estimado) |

- **Instrução contra a atual:** +5 certas em 40 (diferença de 0,125; intervalo de 95% de 0,00 a 0,25). Sinal bom, ainda sem prova: o intervalo encosta no zero e foram comparadas três versões.
- **Filtro contra a atual:** -2 certas em 40 (intervalo de -0,15 a 0,03). Sem ganho nas certas. Melhora a recusa, mas deixa mais perguntas sem resposta.
- **Os dois contra a atual:** 0 a mais (intervalo de -0,13 a 0,13).
- **Instrução, nas 50:** passaram a certas q002, q012, q026, q029, q041 e q043. Deixaram de ser certas q017 e q035. A q044 foi de incompleta para errada.

## O que foi testado

- Instrução (`sistema_v2.md`): ler o artigo inteiro, escrever condições e exceções, conferir o caso e só então concluir.
- Filtro (`BuscadorCorretivo`): pega 10 trechos, pergunta ao mesmo modelo se cada um serve e fica com até 5. Se nenhum serve, a resposta é uma recusa. É uma versão simples da ideia corretiva: não refaz a busca nem procura na internet.

## Limites

- As notas são de uma IA, contra um gabarito revisado só por IA. As respostas foram embaralhadas, mas a frase "Conclusão:" denuncia as versões com a instrução nova.
- Depois de abrir a chave, a comparação com as notas anteriores mostrou duas divergências. Na q003 era erro de digitação. Na q009, a nota da resposta atual voltou a "errada", como já estava registrada, e a da instrução, com o mesmo conteúdo, também passou de incompleta a errada. Na q027, o filtro passou de certa a incompleta após conferir a norma, que não limita a regra a voo doméstico.
- A instrução foi escrita depois de ver erros nestas mesmas perguntas. O ganho pode ser menor em perguntas novas.
- Uma rodada por versão. O tempo dos dois juntos soma o tempo do filtro medido na rodada anterior, porque os trechos vieram do cache. Por isso, os valores de busca no `.json` dessa rodada não servem.

Nota por pergunta em `20261224-corretiva-notas-ia.csv`.
