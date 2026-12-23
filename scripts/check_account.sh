#!/usr/bin/env bash
# Confere a conta antes do primeiro deploy. Só lê, não cria nada.
set -euo pipefail
REGIAO=us-west-2

aws sts get-caller-identity --query Arn --output text
for modelo in amazon.nova-2-lite-v1:0 amazon.nova-pro-v1:0 amazon.titan-embed-text-v2:0 amazon.rerank-v1:0; do
  aws bedrock get-foundation-model --region "$REGIAO" --model-identifier "$modelo" \
    --query 'modelDetails.[modelId,modelLifecycle.status]' --output text || echo "SEM ACESSO: $modelo"
done

echo
echo "Confira à mão em Billing > Credits: o crédito aparece, cobre Bedrock e S3, e não venceu."
echo "Sem crédito visível, não faça o deploy."
