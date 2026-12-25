# Norma alterada de propósito: a IA segue o texto ou repete o que decorou?

25/12/2026 · Gemma 4 12B, instruções v2 e v3 · uma execução de cada · GTX 1650 de 4 GB. **Não são resultados do Bedrock. Sem revisão humana.**

Perguntas, trocas, artigos lidos e metas foram travados no git (dc8b27a) antes da medição. As notas são por regra escrita, sem IA.

## Resultado pela regra fixada

Um par só conta quando as duas respostas seguem o texto lido: a original e a alterada.

| O que mudou na norma | Meta | v2 (a da tela na época) | v3 |
|---|---|---|---|
| Valor trocado (14 pares) | 11 | **13** (69% a 99%) | **14** |
| Linha apagada (10 pares) | 7 | **7** (40% a 89%) | **9** |
| Linha que não interessa à pergunta (6 pares) | 5 | **6** (61% a 100%) | **6** |
| Total (30 pares) | — | 26 (70% a 95%) | 29 (83% a 99%) |

As três metas foram atingidas com as duas instruções. Entre parênteses, o intervalo de 95% (Wilson).

## Leitura

- **Com o valor trocado, a resposta acompanhou o texto em 13 de 14 pares.** Na a11, a única falha, a IA concluiu "depende" nas duas versões: citou o prazo certo, mas também os 21 dias de outra regra. Como 21 é o número da versão alterada, a nota contou erro. Ela foi mantida.
- **Apagar a linha é mais difícil do que trocar.** Nas 3 falhas da v2 (a15, a22 e a23), ela concluiu "depende" quando a regra tinha sumido.
- **A v3 acertou 3 pares a mais e não perdeu nenhum.** Com só 3 de diferença não há prova estatística (p = 0,25).
- **Depois da correção da segunda leitura**, a a16 e a a20 alteradas foram repetidas, porque a correção mudava o caminho delas. O resultado da v3 continuou em 29 de 30.

## Revisão independente

Outra IA (Sonnet), que não participou do projeto, deu as próprias notas antes de ver estas e chegou aos mesmos totais: 26 e 29 pares. **Não é revisão humana.** Ela fez duas ressalvas:

- **a06 e a07 são discutíveis.** A troca mexeu só na Resolução 400, e o art. 231 do Código Brasileiro de Aeronáutica, também lido, trata de alimentação e hospedagem. Sem esses dois pares: v2 24 e v3 27 em 28.
- **A a19 alterada acertou a conclusão pelo motivo errado,** nas duas instruções. A nota olha só a conclusão.

## Limites

- São 30 pares, uma execução e uma IA: é um piloto.
- Perguntas e trocas foram escritas pelo mesmo agente de IA que montou o teste.
- O artigo certo sempre foi entregue. Em a11 e a20 a busca não o trouxe entre os 8 e ele foi colocado no lugar do último. O teste mede a leitura, e não a busca.
- A ideia de alterar o texto para separar leitura de memória não é nova. Ver ClashEval (arXiv 2404.10198) e FiscalQA Pro (arXiv 2608.09393).

Para repetir: `uv run python evals/norma_alterada.py rodar --conjunto alterada --instrucao v2` e depois `notas --conjunto alterada`.
