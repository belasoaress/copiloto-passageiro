# Arquitetura

**Situação:** desenho e código prontos no computador. Nada foi criado na AWS.

```mermaid
flowchart LR
  FONTE["ANAC e Planalto<br/>8 normas"] --> FETCH["corpus/fetch.py<br/>hash no manifest.csv"]
  FETCH --> CORTE["split_artigos.py<br/>um arquivo por artigo"]
  CORTE --> S3[("S3 privado")]
  S3 --> KB["Bedrock Knowledge Bases<br/>A_fixo e B_por_artigo"]
  KB --> VET[("S3 Vectors<br/>Titan V2, 1024 dimensões")]
  GOLD["Gold set<br/>50 perguntas"] --> EVAL["evals/run_eval.py<br/>teto --max-usd"]
  EVAL -->|"Retrieve"| KB
  KB -.->|"só na C"| RR["Amazon Rerank 1.0"]
  EVAL -->|"Converse"| GER["Nova 2 Lite<br/>responde"]
  EVAL -->|"Converse"| JUIZ["Nova Pro<br/>dá nota"]
  EVAL --> RES["Resultados<br/>acerto, recusa, custo, tempo"]
```

## Decisões

| Decisão | Motivo | O que se perde |
|---|---|---|
| Região us-west-2 | O Amazon Rerank 1.0 não existe em us-east-1 | Resposta mais lenta a partir do Brasil |
| S3 Vectors | Não cobra por hora parado | Na Knowledge Base só há busca por significado; termo exato, como "art. 25-B", pode sofrer |
| Retrieve e Converse separados | Dá para medir busca e resposta em separado, com os tokens de cada chamada | Um pouco mais de código |
| B é "corte por artigo com norma e capítulo no topo" | É como um corte por estrutura seria usado na prática | A e B não diferem só no corte; a `B_sem_topo`, só local, mostra quanto vem do topo |
| C usa o índice da B | Só a reordenação muda, então a diferença é dela | A C não diz nada sobre rerank com o corte da A |
| Juiz da mesma família do gerador | Modelo da Amazon, sem Marketplace | Pode ser benevolente; por isso há calibração com notas humanas (kappa de pelo menos 0,6) |
| Recusa com frase fixa | Mede a recusa sem depender de modelo | Resposta menos natural |

## Travas de gasto

| Trava | Onde | O que faz |
|---|---|---|
| Teto por comando | `--max-usd` em `run_eval.py` e `ingest.py` | Para antes da chamada que, no pior caso, passaria do teto |
| Orçamento de consumo | `guard_stack.py` e `corte_stack.py` | Avisa em 25%, 50% e 80% de US$ 20 no mês; a 100% nega o Bedrock ao papel de dev e ao CI |
| Orçamento do cartão | `guard_stack.py` | Avisa quando sobra valor a pagar depois dos créditos |
| Marketplace | `guard_stack.py` | Nega assinatura de modelo de terceiros |

Testadas só no template gerado. Deploy real, disparo do corte e aceite do valor `NetUnblendedCost` pela API: **não verificado**.

## Limites conhecidos

- **Amostra pequena.** Só 4 perguntas tratam das mudanças de 2026, e só 2 delas (q041 e q043) contradizem a regra antiga. O relatório mostra contagem e intervalo, e diz "sem diferença clara" quando for o caso.
- **Limites de Montreal.** O texto do Decreto 5.910 traz 1.000 DES (bagagem) e 4.150 DES (atraso). A OACI informa 1.519 e 6.303 DES desde 28/12/2024, e a ANAC já divulga 1.519 para bagagem. Não achamos ato brasileiro que promulgue a revisão. O gold set aceita o valor do decreto só com o aviso de que ele pode estar velho.
- **Artigos repetidos entre `dev` e `teste`.** Seis perguntas de `teste` (q002, q009, q012, q018, q047 e q050) usam artigo que também aparece em `dev`.
- **Evidência em duas normas.** A Resolução 813 repete o texto de 7 respostas cujo gabarito é a 400. Achar só a cópia conta como erro: a medida é conservadora.
- **Execuções repetidas não aumentam a amostra.** Com temperatura 0, a média por pergunta vem antes do intervalo.
- **Frase proibida é alerta, não veredito.** A regra antiga dita com outras palavras passa pela busca de texto; quem mede isso é o juiz, e só depois de calibrado.
- **Juiz reserva não implementado.** O plano prevê o Nova 2 Lite com raciocínio se o Nova Pro não chegar a kappa 0,6. O código ainda não envia essa opção.
- **Corpus é uma foto.** Norma nova exige baixar, cortar, reindexar e medir de novo.
- **Resultado local não é do Bedrock.** O BM25 testa o código e o gold set.

Fontes e pontos não verificados: [pesquisa-aws-e-normas.md](pesquisa-aws-e-normas.md).
