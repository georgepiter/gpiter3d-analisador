# Verificação do beta

Use `python -m unittest -v test_analyzer test_beta`. O relatório local datado em `artifacts/` não é versionado porque pode conter caminhos do computador.

## Cobertura funcional

| Área | Verificação |
|---|---|
| Cadastro/login | Senha mínima, Argon2id, e-mail normalizado, rejeição de duplicata, erro genérico de credenciais |
| Sessões | Token opaco armazenado somente como hash, logout, expiração, cookie HttpOnly/SameSite e Secure em produção |
| Isolamento | Conta B recebe 404 ao tentar acessar arquivo, download, tarefa, relatório, exportação, análise ou exclusão da conta A |
| Interface | Cadastro, importação de amostra, relatório, download, logout, segunda conta vazia e retorno à biblioteca da primeira |
| Proteção das rotas | Origem, host, cabeçalho de cliente, CSRF de outra sessão, acesso anônimo e caminhos de arquivos internos |
| Armazenamento | Quota, nomes/extensões, importação inválida, exclusão em cascata, preservação do original e reinício |
| Recursos | Uma tarefa por conta, subprocesso serializado, interrupção por tempo/memória e recuperação |
| Motor | Unidades, componentes, cores por peça, limites de geometria, cabeçalhos, extrusão e arquivos fatiados sem malha |

Os testes usam dados sintéticos e subprocessos reais do motor. Não são uma auditoria de segurança independente, ensaio físico de impressão ou prova de ausência de bugs. Os limites de memória e tempo devem ser reavaliados no hardware de hospedagem.

## Repetir manualmente a separação entre contas

1. Crie uma conta A e importe a amostra.
2. Analise e guarde o link do relatório.
3. Saia e crie uma conta B. Sua biblioteca deve estar vazia.
4. Na conta B, tente o link do relatório de A: deve receber 404.
5. Saia e entre novamente em A. O histórico deve reaparecer.

Os administradores do servidor têm acesso ao armazenamento. O isolamento descrito é entre usuários da aplicação, não criptografia que impeça acesso do operador.
