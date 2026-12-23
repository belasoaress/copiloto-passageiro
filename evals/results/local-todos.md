# Busca local (BM25), sem AWS

23/12/2026 · subset todos · 40 perguntas com resposta na norma.

Estes números medem a busca por palavras no computador. **Não são resultado do Titan nem do Bedrock.** O gold set ainda é rascunho, sem revisão humana.

| Configuração | hit@1 | hit@5 | hit@5 com todas as normas | MRR@5 |
|---|---|---|---|---|
| A_fixo | 30% | 42% | 35% | 0.35 |
| B_por_artigo | 32% | 55% | 48% | 0.42 |

Diferença B_por_artigo menos A_fixo, com intervalo de 95% (bootstrap pareado):

- hit1: +0.03 [-0.12; +0.17], sem diferença clara
- hit5: +0.12 [+0.00; +0.25], sem diferença clara
- mrr5: +0.06 [-0.04; +0.17], sem diferença clara

Sem evidência no top 5, A_fixo: q002 (compra), q003 (compra), q006 (compra), q007 (compra), q009 (alteracao), q013 (atraso), q015 (pretericao), q017 (assistencia), q018 (assistencia), q020 (bagagem), q021 (bagagem), q022 (bagagem), q023 (acessibilidade), q024 (acessibilidade), q025 (acessibilidade), q028 (internacional), q029 (internacional), q030 (cba), q041 (mudou_2026), q043 (mudou_2026), q046 (cruzada), q047 (cruzada), q048 (termo_exato).

Sem evidência no top 5, B_por_artigo: q002 (compra), q003 (compra), q007 (compra), q009 (alteracao), q013 (atraso), q015 (pretericao), q017 (assistencia), q018 (assistencia), q020 (bagagem), q022 (bagagem), q024 (acessibilidade), q025 (acessibilidade), q028 (internacional), q029 (internacional), q041 (mudou_2026), q043 (mudou_2026), q044 (mudou_2026), q046 (cruzada).
