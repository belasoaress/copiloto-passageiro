# Saber quando não responder: triagem em duas levas de 48 perguntas

24 e 25/12/2026 · corte por artigo, Gemma 4 12B com a instrução v2, busca ampla · uma execução por leva · GTX 1650 de 4 GB. **Não são resultados do Bedrock.**

Cada leva tem 24 perguntas que devem ser recusadas e 24 armadilhas, que parecem caso de recusa e a norma responde. A contagem é automática, sem nota de IA (`metrics.recusa`). As perguntas e a regra de aprovação foram travadas no git antes de cada medição.

## Prova: segunda leva, inédita (`gold_v5_recusa.jsonl`)

| | Sem triagem | Com triagem |
|---|---|---|
| **Recusou com a frase certa, em 24 (principal)** | 17 | **23** |
| Recusou com a frase trocada | 1 | 0 |
| Respondeu quando devia recusar | 6 | 1 |
| Armadilhas recusadas sem dever, em 24 | 0 | 0 |

As duas colunas partem da mesma resposta da IA, com a frase de recusa padronizada. Sem padronizar, a contagem literal da primeira coluna seria 12: em 5 casos a IA recusou certo e só mudou uma palavra da frase. A comparação justa é 17 contra 23.

Diferença de +0,25, com intervalo de 95% de +0,08 a +0,42. **A triagem passou na regra fixada antes e ficou na tela.** Ela foi chamada em 26 das 48 perguntas e soma cerca de 3 s nelas; a resposta leva 84 s (medianas).

## Como funciona

1. A IA busca e responde como antes.
2. Se a resposta recusou ou concluiu "depende", uma chamada curta lê só a pergunta e a classifica (`triagem_v1.md`).
3. Se ela for pedido jurídico, estatística, dado de outra pessoa ou assunto de fora, com 99% de certeza ou mais, vale a frase fixa de recusa. Na dúvida, a resposta fica.

## O que não deu certo antes: primeira leva (`gold_v4_recusa.jsonl`)

| | Recusou certo, em 24 | Armadilhas recusadas, em 24 |
|---|---|---|
| Sem triagem, frase padronizada | 20 | 0 |
| Triagem antes da busca | 24 | **4** |
| Triagem só na resposta inconclusiva | 23 | 0 |

Recusar toda pergunta suspeita barrou r027, r028, r041 e r043, que a norma responde e a IA respondia. O limite fixado era 1. A última linha não é prova: a regra nova foi feita olhando estas respostas.

## Limites

- Perguntas e aprovação são de IA, sem revisão humana. O aprovador concordou com a decisão de recusar ou responder nas 48 da segunda leva e pediu ajuste no texto de 3 respostas (s030, s037 e s039), feito depois da medição. Ele viu parte do gabarito antes de gravar as próprias respostas, embora já as tivesse escrito.
- **A triagem só foi testada em 3 armadilhas da segunda leva.** Nas outras 21 a IA concluiu sem "depende", e a triagem nem foi chamada. O 0 em 24 não garante que ela nunca barre uma pergunta válida.
- Ela não pega a pergunta que a IA responde com conclusão firme: r023 e s008 (se o valor que um parente ganhou na justiça se repetiria no caso da pessoa).
- Aqui se mede só se recusou ou respondeu. Ninguém conferiu se as respostas das armadilhas estão certas.
