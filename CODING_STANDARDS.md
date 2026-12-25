# Padrões do repositório

1. Código, comentários e textos em português. Nomes de API ficam no original.
2. Comentário explica o motivo, não repete o código.
3. Nada inventado: campo de API, preço ou regra só entra depois de lido na fonte. Fonte vai em `docs/pesquisa-*.md` ou no próprio arquivo de configuração. O que não foi conferido leva `NÃO VERIFICADO`.
4. Nenhum teste chama a AWS. Chamadas usam `botocore.stub.Stubber`, que confere os campos no modelo oficial do serviço.
5. Resultado medido sem a AWS sai com o rótulo "local" e nunca é apresentado como resultado do Bedrock.
6. Textos das normas não entram no git. Só lista, endereço e hash.
7. Nenhum dado pessoal, conta AWS, chave ou caminho do computador em arquivo versionado. Casos de teste são sintéticos.
8. Teste verifica comportamento pela interface pública, com valor esperado calculado à parte.
9. Função que gasta dinheiro tem teto (`--max-usd`) e não roda por padrão.
10. `ruff check`, `ruff format --check` e `pytest` passam antes de cada commit.
11. Mensagem de commit no padrão Conventional Commits, em português: `feat:`, `fix:`, `docs:`, `test:`, `refactor:`, `chore:`, `ci:`.
