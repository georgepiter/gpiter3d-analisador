# ☁️ Publicação da versão gratuita

## 🌐 Endereço em produção

**https://gpiter3d-analisador.netlify.app/**

O aplicativo está público na Netlify, gratuito e sem cadastro. A análise ocorre no navegador; não é necessário hospedar um servidor Python ou configurar banco, login, SMTP ou assinatura.

## 📦 Gerar o site

```sh
node site/build.mjs
node site/check.mjs
```

Somente `site/dist` é publicado. O build usa uma lista explícita de arquivos e não inclui `runtime/`, contas, chaves, `.venv` ou modelos originais dos usuários.

## 🚀 Atualizar manualmente a hospedagem

1. Gere e confira o build.
2. Compacte o **conteúdo** de `site/dist` em ZIP, deixando `index.html` na raiz.
3. Abra o aplicativo **gpiter3d-analisador** no painel da Netlify e envie a nova versão para esse mesmo aplicativo.
4. Confira o preview e os testes antes de disponibilizar a atualização.
5. Confirme que o acesso de visitantes permanece **Public**, sem senha.

A implantação inicial foi feita com upload manual. Commits no GitHub **não atualizam automaticamente a Netlify** enquanto uma integração com Git não estiver configurada.

## 🔗 Configuração para uma futura integração com Git

O `netlify.toml` usa:

- Base: `site`
- Comando de build: `node build.mjs`
- Saída: `dist`
- Node: `22`

A integração futura deve usar o mesmo aplicativo, evitando criar outro endereço sem necessidade.

## 🧪 Conferir após publicar

- Abra o site sem autenticação.
- Acesse `/qa.html` e execute os testes do motor.
- Importe a amostra e confira as dimensões.
- Analise um G-code de teste e compare o relatório com seu cabeçalho.
- Verifique os créditos **George Piter Dev** na página e no relatório exportado.

## 🔒 Privacidade e limites

Os arquivos abertos são lidos no dispositivo do visitante. O motor baixa bibliotecas do CDN jsDelivr. O site não implementa endpoints de envio de modelos ou histórico na nuvem.

O plano gratuito da Netlify e os recursos do CDN estão sujeitos às regras/limites dos respectivos fornecedores. Não há cobrança do visitante implementada.

A documentação do antigo servidor com contas foi preservada em `docs/legacy/DEPLOYMENT.md`; ela não descreve o site público atual.
