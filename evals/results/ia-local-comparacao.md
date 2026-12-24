# Sem busca, busca por sentido e busca híbrida, 24/12/2026

Qwen3-4B no computador, configuração B, as mesmas 50 perguntas. **Não é resultado do Bedrock.**

| Medida | Sem busca | Por sentido (atual) | Híbrida |
|---|---|---|---|
| Certas, nas 40 com resposta na norma | 1 | 10 | 10 |
| Incompletas, nas 40 | 2 | 15 | 14 |
| Erradas ou sem a resposta pedida, nas 40 | 37 | 15 | 16 |
| Certas, nas 50 | 9 | 18 | 17 |
| Artigo certo entre os 5 trechos | não se aplica | 29 de 40 | 28 de 40 |
| Citou o artigo certo, com o trecho | não se aplica | 25 de 40 | 24 de 40 |
| Recusou como devia | 7 de 10 | 7 de 10 | 7 de 10 |
| Recusou sem precisar | 23 de 40 | 4 de 40 | 2 de 40 |

- **Busca contra sem busca:** +9 certas em 40 (diferença de 0,23; intervalo de 95% de 0,08 a 0,38). Diferença clara.
- **Híbrida contra a atual:** 0 a mais em 40 (intervalo de -0,13 a 0,13). Sem diferença clara. A híbrida acertou q014, q024 e q049 e perdeu q003, q017 e q020.
- **Repetição:** a busca por sentido rodou em 23/12 e em 24/12. Algumas frases mudaram, nenhuma nota mudou.

## Como foi feito

- Híbrida: junta a busca por palavras (BM25) e a por sentido pela posição na lista (RRF, k = 60, 20 de cada uma), valores definidos antes de medir.
- As notas são de uma IA, contra um gabarito também revisado só por IA. Nas versões com busca, as respostas foram embaralhadas e a IA deu a nota sem ver a versão. A sem busca foi lida à parte, sabendo qual era. A mesma IA já tinha dado as notas de 23/12, então a repetição não é uma segunda opinião independente.
- A nota olha o conteúdo. Resposta certa com artigo errado conta como certa: é o caso da única certa sem busca (q014).

## Limites

- As instruções da versão sem busca trazem "Resolução 400, art. 11" só como exemplo, e o modelo repetiu "art. 11" em 15 respostas. Parte do resultado ruim pode vir daí e da frase pronta de recusa.
- Vale para este modelo pequeno. Um modelo maior sem busca pode ir bem melhor.
- Em 24/12 o limite de leitura do modelo subiu de 6.144 para 8.192 tokens, porque uma pergunta da híbrida não cabia.
- O programa da busca caiu uma vez, sem causa encontrada. A rodada foi refeita inteira.

Nota por pergunta em `20261224-comparacao-notas-ia.csv`.
