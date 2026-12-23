# Pesquisa: AWS e normas

Acesso a todas as fontes: 23/12/2026. LIDO = li o trecho na fonte primária. NÃO VERIFICADO = não achei ou não consegui confirmar. Nada foi executado na AWS.

## 1. Nova 2 Lite

| Pergunta | Resposta | Fonte | Situação |
|---|---|---|---|
| O ID vale em us-west-2? | Sim. `us.amazon.nova-2-lite-v1:0` é o ID de inferência geográfica (US). Chamado de us-west-2, pode ser atendido em us-east-1, us-east-2 ou us-west-2. O ID sem prefixo não atende sob demanda em us-west-2. Modelo ativo, sem data de fim de vida; "EOL no sooner than" 02/12/2026, já passada, com aviso mínimo de 6 meses. | [Ficha do modelo][n2] | LIDO |
| Raciocínio desligado por padrão? | Sim, `disabled` é o padrão, inclusive no Converse. | [Extended thinking][think], [ficha][n2] | LIDO |
| Campo que liga/desliga | `additionalModelRequestFields={"reasoningConfig": {"type": "enabled" ou "disabled", "maxReasoningEffort": "low", "medium" ou "high"}}`. O esforço é obrigatório quando ligado. | [Extended thinking][think], [Converse no Nova 2][conv] | LIDO |
| Limites com `high` | `temperature`, `topP` e `topK` causam erro. `maxTokens` também não deve ser enviado; a saída pode passar de 65 mil tokens. | [Extended thinking][think] | LIDO |
| Limites com `low`/`medium` | O exemplo oficial com `low` usa temperature 0,7, topP 0,9 e maxTokens 10000. Não achei restrição própria para `medium`. | [Extended thinking][think] | LIDO |
| Limites gerais | `maxTokens` até 65.000; `temperature` de 0,0 a 1,0, padrão 0,7. | [Converse no Nova 2][conv] | LIDO |
| Custo do raciocínio | Tokens de raciocínio são cobrados como saída, embora apareçam como `[REDACTED]`. | [Extended thinking][think] | LIDO |

## 2. Nova Pro

| Pergunta | Resposta | Fonte | Situação |
|---|---|---|---|
| Ativo ou com fim de vida? | `us.amazon.nova-pro-v1:0` está **Active** e atende us-west-2 por inferência geográfica. A ficha só diz "No sooner than 12/4/2025", isto é, um piso já vencido, não uma data marcada. | [Ficha do modelo][pro] | LIDO |
| Está na lista de modelos com fim marcado? | Não. A lista traz Nova Canvas, Reel e Sonic, não o Pro. Quando um modelo vira Legacy, são ao menos 6 meses até o fim. | [Model lifecycle (Legacy)][life] | LIDO |
| Estado na conta e região usadas | Só `GetFoundationModel` em us-west-2 confirma. | (não chamado) | NÃO VERIFICADO |

## 3. Retrieve com rerank

| Pergunta | Resposta | Fonte | Situação |
|---|---|---|---|
| Campos exatos | Ver bloco abaixo. | [Retrieve][ret], [VectorSearchRerankingConfiguration][vsr], [modelConfiguration][rrm] | LIDO |
| Máximo de resultados | `numberOfResults`: 1 a 100. `numberOfRerankedResults`: 1 a 100. | [Busca][vs], [rerank][rr] | LIDO |
| Tamanho da pergunta | 1.000 caracteres (bases de conhecimento não gerenciadas). | [Cotas][cotas] | LIDO |
| Amazon Rerank em us-west-2 | Disponível: `amazon.rerank-v1:0`, em região única. Não existe em us-east-1. | [Regiões do rerank][rrs] | LIDO |
| Estado de ciclo de vida do Amazon Rerank 1.0 | Não achei ficha do modelo; ele também não consta da lista de fim marcado. | [Model lifecycle (Legacy)][life] | NÃO VERIFICADO |
| HYBRID com S3 Vectors na base do Bedrock | Não. "S3 Vectors supports semantic search but not hybrid". O guia do Bedrock limita HYBRID a RDS, OpenSearch Serverless e MongoDB e diz que, nos demais, a consulta usa semântica. | [S3 Vectors com Bedrock][s3kb], [Configuração de consulta][kbc] | LIDO |
| E fora da base de conhecimento? | O S3 Vectors nativo já tem busca textual BM25 e híbrida em índices `ENHANCED`. Isso exige chamar `QueryVectors` direto, sem o `Retrieve`. | [Índices][idx] | LIDO |
| Filtros | Com S3 Vectors, a base não aceita `startsWith` nem `stringContains`. | [Configuração de consulta][kbc] | LIDO |

```json
{"retrievalConfiguration": {"vectorSearchConfiguration": {
  "numberOfResults": 20,
  "overrideSearchType": "SEMANTIC",
  "rerankingConfiguration": {
    "type": "BEDROCK_RERANKING_MODEL",
    "bedrockRerankingConfiguration": {
      "numberOfRerankedResults": 5,
      "modelConfiguration": {
        "modelArn": "arn:aws:bedrock:us-west-2::foundation-model/amazon.rerank-v1:0"
      }}}}}}
```

Os números 20 e 5 são só exemplo. Opcionais: `filter`, `implicitFilterConfiguration`, `metadataConfiguration` e `additionalModelRequestFields`.

## 4. S3 Vectors com Bedrock KB e Titan v2

| Pergunta | Resposta | Fonte | Situação |
|---|---|---|---|
| Limite que vale com a base do Bedrock | **1 KB de metadado próprio por vetor** (filtrável + não filtrável) e 35 chaves. Acima disso, a ingestão dá erro. | [Pré-requisitos do KB][kbs] | LIDO |
| Limite do S3 Vectors em si | Filtrável: 40 KB por vetor em índice `ENHANCED`, 2 KB em `CLASSIC`. Total: 100 KB ou 40 KB. Até 50 chaves por vetor e 10 não filtráveis por índice. | [Limites][lim] | LIDO |
| Qual modo o índice terá? | Balde de vetores criado a partir de 30/09/2026 nasce `ENHANCED`. | [Índices][idx] | LIDO |
| Chaves não filtráveis a declarar | `AMAZON_BEDROCK_TEXT` e `AMAZON_BEDROCK_METADATA`. Declarar na criação do índice; não dá para tornar filtrável depois. | [Pré-requisitos do KB][kbs], [Metadados][md] | LIDO |
| Chunk `NONE` | Cada arquivo vira um único trecho. A AWS sugere dividir os arquivos antes. Perde número de página na citação e no filtro. | [Chunking][chunk] | LIDO |
| Tamanho de arquivo | 50 MB por arquivo de texto na ingestão. | [Cotas][cotas] | LIDO |
| Entrada do Titan Embed Text v2 | 8.192 tokens ou 50.000 caracteres. | [Titan][titan] | LIDO |
| Teto prático com `NONE` | Como o arquivo inteiro vai ao Titan, ele precisa caber em 8.192 tokens e 50.000 caracteres. É conclusão a partir das duas linhas acima, não frase da AWS. | [Chunking][chunk], [Titan][titan] | LIDO (dedução) |
| O que ocorre se passar (falha ou corte) | Não achei descrito. | - | NÃO VERIFICADO |
| Chunk hierárquico | Não recomendado com S3 Vectors; acima de 8.000 tokens somados pode estourar o metadado. | [Chunking][chunk] | LIDO |

## 5. Arquivo `.metadata.json`

| Pergunta | Resposta | Fonte | Situação |
|---|---|---|---|
| Nome e lugar | `arquivo.extensao.metadata.json`, na mesma pasta do arquivo de origem. | [Fonte S3][s3c] | LIDO |
| Tamanho | Até 10 KB por arquivo. Com S3 Vectors, o teto que aperta é o de 1 KB por vetor (pergunta 4). | [Fonte S3][s3c], [Pré-requisitos do KB][kbs] | LIDO |
| Formato simples | `{"metadataAttributes": {"chave": "valor"}}`: filtra, mas não entra no embedding. | [Fonte S3][s3c] | LIDO |
| Formato completo | `{"metadataAttributes": {"chave": {"value": {"type": "STRING", "stringValue": "x"}, "includeForEmbedding": true}}}`. Para número, `"type": "NUMBER", "numberValue": 1`. | [Fonte S3][s3c] | LIDO |
| Tipos | STRING, NUMBER, BOOLEAN e STRING_LIST. | [Metadados do KB][kbm] | LIDO |

## 6. Preços em us-west-2 (US$, sob demanda, camada padrão)

| Item | Valor dado | Lista pública | Confere? | Fonte | Situação |
|---|---|---|---|---|---|
| Nova 2 Lite, entrada / saída por 1M | 0,33 / 2,75 | 0,33 / 2,75 (perfil `global.`: 0,30 / 2,50) | Sim | [Lista Bedrock][pb] | LIDO |
| Nova Pro, entrada / saída por 1M | 0,80 / 3,20 | 0,80 / 3,20 | Sim | [Lista Bedrock][pb] | LIDO |
| Titan Embed Text v2 por 1M | 0,02 | 0,02 | Sim | [Lista Bedrock][pb] | LIDO |
| Amazon Rerank 1.0 por 1.000 consultas | 1,00 | 1,00 por 1.000 unidades de busca | Sim, com ressalva 1 | [Lista Bedrock][pb] | LIDO |
| S3 Vectors, armazenamento por GB-mês | 0,06 | 0,06 | Sim | [Lista S3][ps] | LIDO |
| S3 Vectors, gravação por GB | 0,20 | 0,20 | Sim, com ressalva 2 | [Lista S3][ps], [Preços S3][pps] | LIDO |
| S3 Vectors, consultas por 1M | 2,50 | 2,50 | Incompleto, ressalva 3 | [Lista S3][ps] | LIDO |

Listas publicadas em 23/12/2026 (Bedrock) e 14/12/2026 (S3).

1. Uma consulta de rerank cobre até 100 trechos. Cada trecho conta até 512 tokens somados à pergunta; o que passa é dividido e conta como mais trechos ([Preços Bedrock][ppb], LIDO).
2. Cada chamada de gravação cobra no mínimo 128 KB ([Preços S3][pps], LIDO).
3. Faltam na conta: dado processado (US$ 0,000003906/GB na primeira faixa, cerca de US$ 0,004/TB, e menos nas seguintes) e dado devolvido (US$ 0,01/GB). Para índice pequeno o valor é muito baixo ([Lista S3][ps], LIDO).

## 7. Convenção de Montreal: limites

### Fato lido

| Limite (DES) | Original, no Decreto 5.910 | 30/12/2009 | 28/12/2019 | **28/12/2024** |
|---|---|---|---|---|
| Morte ou lesão, art. 21 (1ª faixa) | 100.000 | 113.100 | 128.821 | **151.880** |
| Atraso de passageiro, art. 22(1) | 4.150 | 4.694 | 5.346 | **6.303** |
| Bagagem, art. 22(2) | 1.000 | 1.131 | 1.288 | **1.519** |
| Carga por kg, art. 22(3) | 17 | 19 | 22 | **26** |

Fontes: [OACI 2024][i24] e [OACI 2019][i19] (traz também 2009). LIDO.

| Afirmação | Fonte | Situação |
|---|---|---|
| A ANAC informa ao passageiro, em página oficial, **1.519 DES para bagagem em voo internacional** (1.131 em voo doméstico). Publicada em 11/11/2026. A página não cita ato que tenha internalizado o valor. | [ANAC, Bagagem][ab] | LIDO |
| A página da ANAC sobre atrasos não traz o limite de Montreal para atraso, nem 4.150 nem 6.303. | [ANAC, Atrasos][aa] | LIDO |
| A Resolução 400, art. 17, § 3º, manda observar no transporte internacional os limites do "tratado internacional aplicável", sem número. | [Resolução 400][r400] | LIDO |
| O texto do Planalto ainda mostra 4.150 e 1.000 DES, sem nota de revisão. | [Planalto][pl] | LIDO |
| Art. 24 da Convenção: a revisão vale seis meses após a notificação, salvo desaprovação da maioria dos Estados em três meses. Não exige nova ratificação de cada um. | [Decreto 5.910, Câmara][cam] | LIDO |
| Art. 2º do Decreto 5.910: "quaisquer atos que possam resultar em revisão da referida Convenção" dependem de aprovação do Congresso. | [Decreto 5.910, Câmara][cam] | LIDO |
| A OACI convida os Estados a tomar as medidas que seu direito interno exigir para dar efeito aos novos limites. | [OACI 2024][i24] | LIDO |
| O TJSP já aplicou limite revisado: 22 DES/kg em carga, para fatos após 28/12/2019, com base na revisão. É decisão de tribunal estadual sobre carga, não sobre bagagem ou atraso. | [Acórdão TJSP 1003893-52.2024.8.26.0224][tj] | LIDO |

### Não achado

| Questão | Situação |
|---|---|
| Decreto, decreto legislativo ou ato do Itamaraty que promulgue as revisões de 2009, 2019 ou 2024. Busquei por palavra-chave em Planalto, Câmara, Senado, DOU e gov.br. Não achar não prova que não exista. | NÃO VERIFICADO |
| Ato normativo da ANAC que fixe 1.519 ou 6.303 DES (só achei a página informativa, e só para bagagem). | NÃO VERIFICADO |
| Fonte oficial brasileira que cite 6.303 DES para atraso. | NÃO VERIFICADO |
| Decisão do STF ou STJ dizendo se a revisão vale no Brasil sem novo decreto. | NÃO VERIFICADO |

### Efeito no gabarito (recomendação, não fato)

- Bagagem internacional: responder 1.519 DES, citando a ANAC e a OACI, e avisar que o texto do Decreto 5.910 ainda mostra 1.000.
- Atraso internacional: responder 6.303 DES como limite revisado pela OACI, avisar que o decreto mostra 4.150 e que não achamos ato brasileiro com o valor novo.
- Não tratar 4.150 ou 1.000 como valor atual sem ressalva. A aplicação interna da revisão merece conferência jurídica.

[n2]: https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-2-lite.html
[think]: https://docs.aws.amazon.com/nova/latest/nova2-userguide/extended-thinking.html
[conv]: https://docs.aws.amazon.com/nova/latest/nova2-userguide/using-converse-api.html
[pro]: https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-amazon-nova-pro.html
[life]: https://docs.aws.amazon.com/bedrock/latest/userguide/model-lifecycle-legacy.html
[ret]: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_Retrieve.html
[vs]: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_KnowledgeBaseVectorSearchConfiguration.html
[vsr]: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_VectorSearchRerankingConfiguration.html
[rr]: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_VectorSearchBedrockRerankingConfiguration.html
[rrm]: https://docs.aws.amazon.com/bedrock/latest/APIReference/API_agent-runtime_VectorSearchBedrockRerankingModelConfiguration.html
[rrs]: https://docs.aws.amazon.com/bedrock/latest/userguide/rerank-supported.html
[cotas]: https://docs.aws.amazon.com/general/latest/gr/bedrock.html
[s3kb]: https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-bedrock-kb.html
[kbc]: https://docs.aws.amazon.com/bedrock/latest/userguide/kb-test-config.html
[idx]: https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-indexes.html
[kbs]: https://docs.aws.amazon.com/bedrock/latest/userguide/knowledge-base-setup.html
[lim]: https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-limitations.html
[md]: https://docs.aws.amazon.com/AmazonS3/latest/userguide/s3-vectors-metadata-filtering.html
[chunk]: https://docs.aws.amazon.com/bedrock/latest/userguide/kb-chunking.html
[titan]: https://docs.aws.amazon.com/bedrock/latest/userguide/titan-embedding-models.html
[s3c]: https://docs.aws.amazon.com/bedrock/latest/userguide/s3-data-source-connector.html
[kbm]: https://docs.aws.amazon.com/bedrock/latest/userguide/kb-metadata.html
[pb]: https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonBedrock/current/us-west-2/index.json
[ps]: https://pricing.us-east-1.amazonaws.com/offers/v1.0/aws/AmazonS3/current/us-west-2/index.json
[ppb]: https://aws.amazon.com/bedrock/pricing/
[pps]: https://aws.amazon.com/s3/pricing/
[i24]: https://www.icao.int/sites/default/files/secretariat/legal/LEB%20Treaty%20Collection%20Documents/2024_Revised_Limits_of_Liability_Under_the_Montreal_Convention_of_1999_en.pdf
[i19]: https://www.icao.int/sites/default/files/secretariat/legal/LEB%20Treaty%20Collection%20Documents/2019_Revised_Limits_of_Liability_Under_the_Montreal_Convention_of_1999_en.pdf
[ab]: https://www.gov.br/anac/pt-br/assuntos/passageiros/anac_passageiro/bagagem
[aa]: https://www.gov.br/anac/pt-br/assuntos/passageiros/anac_passageiro/atrasos-cancelamentos-negativa-de-embarque-e-assistencias
[r400]: https://www.anac.gov.br/assuntos/legislacao/legislacao-1/resolucoes/resolucoes-2016/resolucao-no-400-13-12-2016
[pl]: https://planalto.gov.br/ccivil_03/_ato2004-2006/2006/decreto/d5910.htm
[cam]: https://www2.camara.leg.br/legin/fed/decret/2006/decreto-5910-27-setembro-2006-545578-publicacaooriginal-58793-pe.html
[tj]: https://esaj.tjsp.jus.br/cjsg/getArquivo.do?cdAcordao=19053528&cdForo=0&casChecked=true
