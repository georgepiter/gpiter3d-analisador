# Hospedagem do beta

Estado: execução local testada. A imagem Docker é fornecida para implantação; a construção/execução do container não foi validada neste Windows. Nenhuma hospedagem externa ou cobrança foi ativada.

## Configuração

- Python 3.12, dependências de `requirements.txt`.
- Defina `PITER_ENV=production` e `PITER_ORIGIN=https://seu-dominio-real`.
- Defina `PITER_DATA_DIR` para um diretório privado e persistente, fora de qualquer diretório servido pela web.
- Exponha o app por um proxy HTTPS. Execute `uvicorn server:create_app --factory --host 127.0.0.1 --port 8000 --workers 1 --no-proxy-headers` atrás do proxy na mesma máquina.
- No Docker, o processo escuta em 8000 dentro do container e usa `/data`. Monte um volume persistente gravável pelo UID 10001. Não monte `/data` como pasta pública.
- Use **uma instância e um worker**: a fila é local ao processo e o banco é SQLite. Várias réplicas exigem migração da fila, banco e armazenamento.
- Não há Stripe, Supabase ou segredo externo obrigatório. O serviço gera sua chave local de sessões em `session.key` no diretório privado.

`.env.example` é um exemplo; `.env` não é carregado automaticamente. Configure variáveis pelo ambiente do sistema ou painel da hospedagem.

## Antes de disponibilizar a terceiros

Configure HTTPS, backups, retenção e política de privacidade; avalie os limites do servidor e mantenha dependências atualizadas. Confirmação/recuperação por e-mail não existe nesta versão: não prometa essas funções aos testadores. Considere convites e confirmação de e-mail antes de abrir cadastro irrestrito na internet.

O servidor processa arquivos potencialmente não confiáveis. O subprocesso tem limite de tempo e monitoramento de RSS, mas não constitui sandbox de segurança. Use um usuário de sistema sem privilégios, permissões mínimas e limites de recursos do container/servidor. A imagem fornecida usa um usuário sem privilégios.

## Dados e backups

O volume privado contém SQLite (incluindo WAL quando ativo), chave de sessões e pastas por conta. Para um backup consistente, pare a aplicação ou use backup transacional do SQLite junto com os arquivos. Nunca envie o volume ao Git. Restaurar somente o código não restaura contas nem relatórios.

## Assinatura futura

O plano atual é fixo `beta_free` e `billing_enabled=false`. A implementação futura deverá usar autorização de assinatura no backend, eventos de pagamento verificados, limites de uso e tratamento de cancelamento; não bastará esconder botões na interface.
