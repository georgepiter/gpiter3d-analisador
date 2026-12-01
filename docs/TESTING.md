# 🧪 Testes da versão pública

## 🌍 Motor no navegador

Abra **https://gpiter3d-analisador.netlify.app/qa.html** e clique em **Executar verificação**.

Foram conferidos **17 testes de regressão do motor**, dentro do navegador e na hospedagem pública. Eles exercitam transformações 3MF, dimensões, unidades, cores por peça, alguns limites geométricos, leitura de cabeçalhos/G-code e `.gcode.3mf` sem malha editável.

Os dados desses testes são sintéticos. A aprovação dos testes não equivale a um ensaio físico, certificação de impressão ou prova de ausência de bugs.

## 💻 Conferência do pacote

```sh
node site/build.mjs
node site/check.mjs
node --check site/public.js
node --check site/public-worker.mjs
```

A verificação do pacote confirma créditos, ausência de formulário de senha, ausência de endpoints de upload no controlador público e exclusão dos dados privados do diretório publicado.

## 🔍 Conferências manuais realizadas

- Importação e análise geométrica da amostra.
- Leitura de G-code real: **5.504 s e 26,34 g**, iguais aos dados registrados no arquivo.
- Prévia de percursos e exportação de relatório JSON com créditos.
- Limpeza da sessão, sem alterar os arquivos originais.
- Interface em computador e celular.
- Carregamento do motor com os cabeçalhos de produção.
- Acesso público na Netlify, sem cadastro ou autenticação do visitante.

As capturas em `docs/assets` foram feitas na versão real do site, sem inserir resultados fictícios na interface.

## 🔁 Testar comparação manualmente

1. Analise um arquivo fatiado e clique **Guardar comparação**.
2. Analise uma segunda versão, usando a mesma quantidade de peças, material e perfil.
3. Confira a diferença em **Configuração e evidências**.
4. Se uma estimativa estiver ausente, a comparação deve declarar que não há dados comparáveis.

A referência é temporária e se perde ao recarregar a página.

## 🗃️ Histórico

Os testes do protótipo antigo com contas permanecem no repositório para preservar sua história técnica. Eles não representam recursos da versão pública atual. A documentação correspondente está em `docs/legacy/TESTING.md`.
