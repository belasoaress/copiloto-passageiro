# A regra que não existe: a IA sabe dizer que não há?

25/12/2026 · Gemma 4 12B, instruções v2 e v3 · uma execução de cada · GTX 1650 de 4 GB. **Não são resultados do Bedrock. Sem revisão humana.**

Perguntas, artigos lidos e metas foram travados no git antes de cada medição. As notas são por regra escrita, sem IA.

## Primeira leva (v8, travada em dc8b27a): a v3 foi reprovada

| Medida | v2 (a da tela na época) | v3 | Regra para trocar | Situação |
|---|---|---|---|---|
| Regra não existe (12) | 12 | 12 | v3 acertar mais | **Não cumpriu** |
| Regra existe (12) | 11 | 11 | no máximo 1 erro a mais | Cumpriu |
| Artigo escondido: negou o direito (12) | 4 | 4 | não negar mais | Cumpriu |
| Norma alterada (30 pares) | 26 | 29 | não acertar menos | Cumpriu |

- **As perguntas ficaram fáceis.** Todas terminavam em "sim ou não?", e a v2 já acertou as 12.
- **A segunda leitura tinha um defeito.** Ela só abria com a frase "não há essa regra". Em 3 dos 4 casos em que a IA negou um direito que existe (e17, e18 e e19), ela disse "Não encontrei essa informação", e o programa parou ali. No quarto (e22), concluiu "não" pela própria leitura.
- Com o artigo escondido, a v2 acertou 6 de 12 e a v3, 7.

## Segunda leva (v9, travada em a071a51): a v3 corrigida passou

A correção: "Não encontrei" também abre a segunda leitura, com mais 8 artigos. São 24 perguntas novas, sem "sim ou não?" no fim. Em 11 delas a pergunta é repetida com o artigo certo fora da primeira leitura.

| Medida | v2 | v3 corrigida | Regra para trocar | Situação |
|---|---|---|---|---|
| Total das 35 | 26 (58% a 86%) | **33** (81% a 98%) | acertar mais | Cumpriu |
| Regra não existe (12) | 10 | 11 | não acertar menos | Cumpriu |
| Regra existe (12) | 11 | 12 | no máximo 1 erro a mais | Cumpriu |
| Artigo escondido: negou o direito (11) | 3 | 0 | não negar mais | Cumpriu |
| Norma alterada (30 pares) | 26 | 29 | não acertar menos | Cumpriu |

A v3 acertou 7 que a v2 errou, e não perdeu nenhuma (p = 0,016 no teste do sinal). **Esse p é otimista:** 11 das 35 são repetições da mesma pergunta, e o teste supõe perguntas independentes.

- **Quase todo o ganho está no cenário montado.** Nas 24 perguntas sem repetição, foi de 21 para 23 (p = 0,5), o que não prova melhora. Nas 11 com o artigo escondido, de 5 para 10.
- **O ganho vem da segunda leitura, e não da instrução.** Só com a instrução, a v3 acertaria 27 e negaria 5 direitos com o artigo escondido, mais que os 3 da v2. As duas partes precisam andar juntas.
- **Com o artigo escondido, acertos de 5 para 10 em 11.**
- **O caso mais parecido com o uso real é a r22.** A busca não trouxe o artigo entre os 8; ele estava entre os 8 seguintes, e a resposta passou de "depende" para "sim". É um caso só.
- **As 2 falhas:** r02 (táxi depois de um voo no horário) e r24 com o artigo escondido. Nas duas a IA concluiu "depende", e isso não abre a segunda leitura.
- **Custo:** quando a segunda leitura acontece, a resposta leva de 77 a 167 segundos.

## Revisão independente

Outra IA (Sonnet), que não participou do projeto, deu as próprias notas antes de ver estas. **Não é revisão humana.**

- **Discordou de uma resposta, nas duas instruções:** a r17 com o artigo escondido. A IA disse "sim" sobre reembolso, e a pergunta era se a empresa tem de levar a pessoa de volta. A crítica procede. Com ela, os totais seriam 25 e 32 em 35, e as cinco regras continuariam cumpridas. A tabela mantém a nota da regra travada.
- **Se a justificativa também contasse,** a r18 e a r23 escondidas cairiam, e a v3 ficaria com 30 em 35.

## Limites

- A nota olha só a conclusão. Uma resposta com "sim" pelo motivo errado conta como certa.
- A segunda leitura recebe só os 8 artigos novos. Ela pode perder uma exceção que estava nos 8 primeiros.

- São poucas perguntas, uma execução e uma IA. Perguntas do mesmo agente que montou o teste, que já conhecia o defeito da primeira leva.
- A regra de aprovação mudou entre as levas: a primeira exigia ganho nas que não existem, a segunda no total das 35. A mudança foi travada antes de medir.
- Nas escondidas, o artigo certo foi posto na segunda leitura pelo teste, em primeiro lugar. Isso mede se a IA conserta a resposta, e não com que frequência a busca o acharia.
- "Não há essa regra" vale só para as normas desta coleção. Outra lei pode trazer o direito, e a tela avisa.

Notas por pergunta em `20261225-norma-alterada-notas.csv`. Para repetir: `uv run python evals/norma_alterada.py rodar --conjunto natural --instrucao v3` e depois `notas --conjunto natural`.
