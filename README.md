# GPiter3D — beta gratuito

Analisador de pré-impressão para 3MF, `.gcode.3mf` e G-code. Repositório privado da GPiter 3D. Cadastro, login e biblioteca individual; nenhuma assinatura ou cobrança implementada.

## Executar localmente

Python **3.12**. No terminal, dentro desta pasta:

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe server.py
```

Abra **http://127.0.0.1:8769** e crie sua própria conta. No Windows, `Iniciar.cmd` inicia em segundo plano; `Encerrar.cmd` encerra esse processo e seus trabalhadores. O servidor local não fica acessível a outros computadores por padrão.

Não há conta administrativa ou senha padrão. As contas criadas pelos testes automatizados ficam em diretórios temporários; nunca use dados reais nos testes.

## Funcionalidades

- Cadastro com e-mail, nome e senha de pelo menos 12 caracteres; login e logout.
- Senhas com Argon2id; cookies HttpOnly/SameSite e token CSRF vinculado à sessão.
- Arquivos, tarefas e relatórios consultados sempre pelo usuário autenticado.
- Importação com nomes internos aleatórios e separação de diretórios por usuário.
- Biblioteca e histórico persistentes em SQLite, incluindo após reiniciar o servidor.
- Download do original e do relatório JSON; exclusão do próprio arquivo e seus relatórios.
- Dois modos: geometria + dados ou somente dados do fatiador.
- Fila com um subprocesso de análise por vez, monitoramento de memória e tempo.
- Comparação entre relatórios da mesma conta, prévia de malha, contato e percursos amostrados.

O servidor é a autoridade para identificar o proprietário; IDs, campos `user_id` ou cabeçalhos enviados pelo navegador não concedem acesso a outra conta.

## Já fatiei, mas não aparecem tempo e gramas

1. Termine o fatiamento no Bambu Studio.
2. Use a seta ao lado de **Imprimir bandeja** e escolha **Export plate sliced file**.
3. Salve o novo **`.gcode.3mf`**.
4. Importe esse arquivo na sua biblioteca e use **Só dados do fatiador**.

Fatiar não atualiza automaticamente a cópia enviada ao analisador. Alguns arquivos exportados contêm somente G-code; nesse caso, a análise informa que a malha editável não está disponível. Importe o projeto original separadamente para geometria.

## Testes

```powershell
.venv\Scripts\python.exe -m unittest -v test_analyzer test_beta
```

O conjunto inclui duas contas tentando acessar os arquivos, downloads, tarefas, análises e relatórios uma da outra, além de CSRF, logout, expiração de sessão, persistência, limites e subprocessos reais. A integração contínua executa os testes em Windows e Linux. Veja [docs/TESTING.md](docs/TESTING.md).

## Limites do beta

- 10 arquivos, até 160 MiB por envio e 500 MiB de originais por conta.
- Até 30 relatórios por conta. Remover um arquivo também remove seus relatórios.
- Uma tarefa ativa por usuário; fila global com 16 posições.
- Análise: até 120 segundos e supervisão de RSS de 512 MiB por subprocesso. O monitor não é um limite rígido do sistema operacional; pode haver picos entre amostras.
- Limites adicionais de XML, faces, vértices e prévia no motor.
- Uma instância do servidor, **um worker web** e volume persistente local. Não executar múltiplas réplicas desta arquitetura.

**Não é uma simulação física.** Tempo e consumo são estimativas gravadas pelo fatiador. Não certifica aderência, resistência, encaixes, juntas livres, pintura por face ou impressão sem falhas. Não fatia, não repara automaticamente e não envia comandos à impressora.

Confirmação de e-mail, recuperação de senha, cobrança e assinatura **não estão implementadas**. A interface informa essa limitação. O e-mail funciona como identificador de login, não como identidade verificada. O beta não deve armazenar dados sensíveis sem avaliar a operação e sua política de privacidade.

## Publicação futura

O código está preparado para implantação em um único servidor Python, com HTTPS externo e volume persistente. [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) descreve a configuração. **Um repositório privado não equivale a um site hospedado**; a implantação externa depende de um destino de hospedagem e domínio.

`runtime/`, `.env`, senhas, chaves de sessão, bancos, uploads e relatórios ficam fora do Git. Backups devem preservar o banco, a chave e os diretórios privados juntos. Nenhum modelo original do usuário faz parte deste repositório.

Código próprio reservado à GPiter 3D; dependências de terceiros permanecem sob suas próprias licenças. O beta gratuito não constitui licença pública de redistribuição do código.
