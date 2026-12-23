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

## Antes de congelar

1. Outra pessoa revisa 10 perguntas sorteadas e assina em `revisor`.
2. A dona do projeto lê as 50 e aprova.
3. Rodar `uv run python corpus/fetch.py --conferir` e reler a norma que tiver mudado.
4. Criar a tag `gold-v1`. Depois disso, mudança vira `gold_v2.jsonl`.
