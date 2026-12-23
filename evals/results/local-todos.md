# Busca local (BM25), sem AWS

23/12/2026 · subset todos · 40 perguntas com resposta na norma.

Estes números medem a busca por palavras no computador. **Não são resultado do Titan nem do Bedrock.** O gold set ainda é rascunho, sem revisão humana.

| Configuração | hit@1 | hit@5 | hit@5 com todas as normas | MRR@5 | hit@5 por artigo |
|---|---|---|---|---|---|
| A_fixo | 30% | 45% | 38% | 0.35 | não se aplica |
| B_sem_topo | 32% | 50% | 40% | 0.39 | 50% |
| B_por_artigo | 32% | 55% | 48% | 0.42 | 55% |

Diferença B_sem_topo menos A_fixo, com intervalo de 95% (bootstrap pareado):

- hit1: +0.03 [-0.08; +0.12], sem diferença clara
- hit5: +0.05 [-0.05; +0.15], sem diferença clara
- mrr5: +0.04 [-0.05; +0.11], sem diferença clara

Diferença B_por_artigo menos A_fixo, com intervalo de 95% (bootstrap pareado):

- hit1: +0.03 [-0.10; +0.15], sem diferença clara
- hit5: +0.10 [+0.03; +0.20], diferença clara
- mrr5: +0.06 [-0.03; +0.15], sem diferença clara

Sem evidência no top 5, A_fixo: 22. Só as de dev por nome: q015 (pretericao), q017 (assistencia), q023 (acessibilidade), q028 (internacional), q041 (mudou_2026).

Sem evidência no top 5, B_sem_topo: 20. Só as de dev por nome: q015 (pretericao), q017 (assistencia), q023 (acessibilidade), q028 (internacional), q041 (mudou_2026), q048 (termo_exato).

Sem evidência no top 5, B_por_artigo: 18. Só as de dev por nome: q015 (pretericao), q017 (assistencia), q028 (internacional), q041 (mudou_2026).
