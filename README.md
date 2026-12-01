<p align="center"><img src="docs/assets/banner.svg" alt="GPiter3D — analisador gratuito de pré-impressão desenvolvido por George Piter Dev" width="100%"></p>

# 🧩 GPiter3D — analisador de pré-impressão

**Desenvolvido por George Piter Dev.** Uma ferramenta gratuita para abrir arquivos de impressão 3D, visualizar informações e comparar dados antes de iniciar uma impressão.

## 🌐 Use agora — sem instalar e sem criar conta

### 👉 [Abrir o GPiter3D na Netlify](https://gpiter3d-analisador.netlify.app/)

**Gratuito · Sem cadastro · Sem login · Sem assinatura**

> Os modelos são processados no seu navegador. O site não envia seus arquivos para um servidor de análise.

## 🎯 Qual é o objetivo do software?

Ajudar quem imprime em 3D a **entender melhor o arquivo que pretende imprimir** e a comparar versões de um mesmo projeto usando as informações disponíveis.

O GPiter3D reúne uma prévia do modelo, dimensões, alguns alertas geométricos e, quando o arquivo contém esses dados, as **estimativas de tempo e filamento gravadas pelo fatiador**. Você pode guardar uma referência, abrir outra versão e comparar os números.

**Ele não é um fatiador e não é uma simulação física da impressora.** Não determina com certeza se uma peça vai soltar da mesa ou se uma impressão terá sucesso.

## 🖼️ Veja a interface real

### Tela inicial

![Tela inicial pública do GPiter3D, com créditos George Piter Dev e acesso sem cadastro](docs/assets/inicio.jpg)

### Leitura de um G-code real

![Captura real da análise de G-code com tempo, consumo e prévia dos percursos](docs/assets/analise-real.jpg)

*Essa captura usa um arquivo real de teste. Os valores mostrados vieram do cabeçalho do fatiador; não representam uma medição da impressão ou uma promessa de economia.*

<details>
<summary>📱 Ver a interface no celular</summary>

<img src="docs/assets/mobile.jpg" alt="Layout real do GPiter3D no celular" width="320">

</details>

## ✅ O que existe na versão atual

| Recurso | O que faz de verdade |
|---|---|
| 📂 Abrir arquivos | Aceita `.3mf`, `.gcode.3mf` e `.gcode`, respeitando os limites da versão web. |
| 🍽️ Selecionar bandeja | Lista as bandejas reconhecidas em projetos 3MF e permite analisar uma por vez. |
| 🧊 Prévia da malha | Mostra uma prévia 3D rotacionável; arraste para girar e role para aproximar. Modelos grandes podem ser amostrados. |
| 📐 Dimensões | Calcula o envelope X × Y × Z da geometria que conseguiu ler, em milímetros. |
| 🟦 Contato com a mesa | Mostra um mapa aproximado das faces no plano da mesa. Isso não mede força de adesão. |
| ⚠️ Alertas geométricos | Sinaliza alguns casos detectáveis: bordas de malha, pouco contato, componentes acima da mesa ou formas altas/estreitas. Exigem revisão no fatiador. |
| 🎨 Slots mapeados | Mostra os slots atribuídos por peça/objeto quando reconhecidos. Não interpreta toda pintura por face nem certifica as cores finais. |
| ⏱️ Tempo e filamento | Lê estimativas já registradas no arquivo pelo fatiador. Não calcula esses números do zero. |
| 🧵 Percursos por altura | Exibe uma prévia amostrada do G-code por altura Z, quando disponível. Não é uma inspeção completa de todas as camadas. |
| 🔁 Comparar versões | Guarda os dados de uma análise como referência e mostra a diferença de tempo/gramas ao abrir outra análise com esses dados. |
| 📄 Exportar relatório | Baixa um JSON com resultados, identificação SHA-256, origem dos dados, limites e créditos. |
| 🛑 Cancelar análise | Interrompe o motor do navegador se você quiser parar. |
| 🧹 Limpar sessão | Remove da memória a lista e as análises abertas, sem apagar os arquivos originais do computador. |

## 🚀 Como usar, passo a passo

1. Acesse **[o site público](https://gpiter3d-analisador.netlify.app/)**.
2. Clique em **Importar 3MF / G-code** e escolha seu arquivo. Para conhecer a interface, use **Importar amostra**.
3. Escolha a bandeja reconhecida pelo projeto.
4. Escolha um dos modos abaixo:
   - **Analisar bandeja:** tenta ler a geometria, o contato e os dados disponíveis.
   - **Só dados do fatiador:** lê estimativas e percursos, sem carregar a geometria pesada.
5. Explore as abas **Malha**, **Contato** e **Camadas**, conforme o conteúdo disponível.
6. Leia os alertas junto com as limitações. Confira os pontos importantes no Bambu Studio/Orca.
7. Clique em **Baixar relatório** se quiser guardar o resultado.

💡 **Primeiro carregamento:** o motor e suas bibliotecas são baixados para o navegador. Isso exige conexão e pode levar alguns segundos. A interface continua separada do processamento.

## 🖨️ Já fatiei no Bambu Studio. Como trazer tempo e consumo?

Fatiar no Bambu Studio **não atualiza automaticamente** a cópia que você abriu no GPiter3D.

1. Termine o fatiamento da bandeja no Bambu Studio.
2. Abra a seta ao lado de **Imprimir bandeja**.
3. Escolha **Export plate sliced file** — exportar o arquivo fatiado da bandeja.
4. Salve o novo arquivo **`.gcode.3mf`** no computador.
5. Importe **esse arquivo novo** no GPiter3D.
6. Escolha a bandeja e clique em **Só dados do fatiador**.

Se aparecer **“Importe o fatiado”**, o arquivo analisado não trouxe aquela estimativa. Não significa necessariamente que você esqueceu de fatiar no Bambu; pode ter importado o projeto anterior, sem os resultados exportados.

Alguns `.gcode.3mf` contêm somente dados fatiados. Neles, tempo/consumo e percursos podem estar disponíveis, mas a malha editável não. Para inspecionar a geometria, abra também o 3MF original como outro arquivo.

📚 [Referência do formato exportado no projeto oficial Bambu Studio](https://github.com/bambulab/BambuStudio/issues/1479).

## 🔁 Como comparar duas configurações

1. Fatie uma versão no Bambu/Orca, exporte e analise no site.
2. Clique em **Guardar comparação**.
3. Altere uma configuração no seu fatiador, exporte novamente e importe a segunda versão.
4. Analise a segunda versão e veja a diferença de tempo e filamento em **Configuração e evidências**.

Compare a **mesma quantidade de peças, material e perfil de impressora**. O site mostra a diferença dos dados lidos; ele não escolhe automaticamente a melhor configuração ou altera o projeto.

## 🔒 Onde ficam meus arquivos?

- O arquivo é lido no navegador e processado por um Web Worker com Python/WebAssembly.
- **Não existe upload dos modelos para um backend de análise.**
- Não há contas, banco de usuários ou histórico na nuvem na versão pública.
- Arquivos e relatórios ficam somente na sessão da página. Ao fechar ou recarregar, a lista é apagada.
- Baixe seus relatórios para guardar os resultados. Seus arquivos originais permanecem no computador.
- O motor e bibliotecas são carregados do CDN jsDelivr; a hospedagem é da Netlify. A visita e o download desses recursos geram requisições normais de acesso, sem envio dos modelos pelo analisador.

## 📏 Limites da versão web

| Limite | Valor |
|---|---|
| Tamanho por arquivo | Até **40 MiB** |
| Arquivos abertos | Até **3** nesta sessão |
| Relatórios mantidos | Até **5** nesta sessão |
| Tarefas simultâneas | **Uma** por vez |
| Tempo de uma operação | Até **120 segundos**, incluindo a inicialização |
| Membro XML | Até **16 MiB** |
| ZIP descompactado | Até **200 MiB** no total |
| Geometria | Até **120 mil faces por malha** e **180 mil por bandeja**, além de limites do motor |

Esses controles reduzem consumo, mas **não garantem um teto rígido de RAM**. Para arquivos grandes, prefira um computador e exporte uma bandeja por vez. Se a geometria exceder o limite, tente **Só dados do fatiador**.

Prévia de faces e percursos pode ser simplificada/amostrada. Arcos G2/G3 são mostrados por seus extremos. Volumes negativos não são subtraídos. Ajustes por objeto podem substituir parâmetros globais. Os resultados informam essas limitações.

## 🚧 O que o software não faz

- Não executa fatiamento, gera G-code ou controla sua impressora.
- Não garante aderência, resistência, encaixe ou movimento de juntas.
- Não simula temperatura, empenamento, forças ou o firmware da máquina.
- Não certifica que a impressão está pronta para venda ou que não terá falhas.
- Não repara automaticamente malhas e não faz análise completa de autointerseções.
- Não calcula automaticamente o custo em dinheiro ou a purga em gramas quando esses dados não existem no arquivo.
- Não recolore modelos, otimiza configurações sozinho ou valida toda pintura por face.

**“Nenhum alerta detectado” não equivale a “impressão garantida”.** Use o resultado como apoio e faça a revisão no fatiador e os testes físicos necessários.

## 🧪 Como foi testado

**Validação funcional atualizada em 01/12/2026**, usando dois projetos reais e um G-code novo gerado no Bambu Studio. Os modelos do usuário não estão incluídos no repositório.

| Verificação | Resultado observado |
|---|---|
| Testes locais | **35 aprovados**: 17 do analisador e 18 do protótipo legado; estes últimos não representam recursos do site público. |
| Motor no site publicado | **17 testes aprovados** em Python/WebAssembly no navegador. |
| G-code recém-gerado no Bambu Studio | Cabeçalho com **4.326 segundos (1h12min06s) e 17,53 g**, lidos corretamente pelo site e pelo JSON exportado. |
| Projeto 3MF fatiado | Geometria, duas bandejas reconhecidas, perfil A1, dois slots e totais do G-code conferidos. |
| Segundo projeto real | Projeto PETG com quatro bandejas; seleção e análise das bandejas 1 e 4 exercitadas. Sem estimativas gravadas, mostra **“Importe o fatiado”**, sem inventar tempo ou consumo. |
| Visualização e comparação | Prévia da malha, contato aproximado, navegação por altura Z, referência de comparação e diferenças entre dois fatiamentos exercitados. |
| Relatório | Exportação JSON, SHA-256, origem dos totais e créditos **George Piter Dev** conferidos. |
| Proteções e sessão | Arquivo inválido, limite de 40 MiB, limite de três arquivos, cancelamento, recuperação de relatório, remoção e limpeza da sessão exercitados. |
| Pacote público | Verificador estático passou: sem formulário de login, endpoints de upload do analisador ou dados privados no pacote. |

Os dois fatiamentos de teste foram executados **um por vez**. O processo CLI monitorado ficou em aproximadamente **128 MiB de pico RSS**; isso não mede nem limita a memória total do navegador ou do computador. Os 14 arquivos temporários criados para esta rodada foram enviados à Lixeira após os testes.

A validação anterior também conferiu outro G-code real (**5.504 segundos / 26,34 g**) e o layout em computador e celular.

📋 [Relatório da publicação](docs/VALIDACAO-PUBLICA-2026-12-01.md).

👉 [Abrir a verificação do motor no navegador](https://gpiter3d-analisador.netlify.app/qa.html).

Os testes usam dados sintéticos para regressões e não substituem auditoria independente ou ensaio físico. A validação descrita corresponde aos casos exercitados, não a todos os modelos possíveis.

## 🛠️ Executar o site localmente

É necessário **Node.js 20+** para montar a versão estática. Não há dependências npm nesta interface.

```sh
node site/build.mjs
node site/check.mjs
node site/serve.mjs
```

Abra **http://127.0.0.1:8771**. O motor exige conexão no primeiro carregamento.

Para os testes Python do motor no ambiente de desenvolvimento:

```sh
python -m pip install -r requirements-dev.txt
python -m unittest -v test_analyzer
```

O protótipo anterior com contas foi preservado no código/histórico, mas **não faz parte do site publicado**. Não é necessário executar `server.py` para usar a versão pública.

## ☁️ Publicação na Netlify

O [`netlify.toml`](netlify.toml) configura:

- Pasta base: `site`
- Comando: `node build.mjs`
- Pasta publicada: `dist`

No deploy manual, compacte **somente o conteúdo de `site/dist`**, com `index.html` na raiz do ZIP, e envie à Netlify. O pacote não deve conter `runtime/`, `.venv`, bancos, chaves ou modelos originais do usuário.

🔗 **Endereço público:** https://gpiter3d-analisador.netlify.app/

A hospedagem/CDN gratuitos estão sujeitos aos limites dos fornecedores; não há cobrança de visitantes implementada no software.

## 📣 Compartilhar com a comunidade

Texto pronto para LinkedIn e comunidades em [docs/DIVULGACAO.md](docs/DIVULGACAO.md), com a arte para download. Compartilhe o **link público do site**, sem prometer que ele evita todas as falhas de impressão.

## 👨‍💻 Créditos

**George Piter Dev — GPiter 3D**

- [Perfil no GitHub](https://github.com/georgepiter)
- [Usar o GPiter3D gratuitamente](https://gpiter3d-analisador.netlify.app/)

Feito para ajudar a comunidade de impressão 3D a inspecionar seus arquivos com mais informação antes de imprimir. 🧡
