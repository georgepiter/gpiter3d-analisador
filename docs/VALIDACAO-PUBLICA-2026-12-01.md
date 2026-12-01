# ✅ Validação funcional da publicação

Rodada concluída em **01/12/2026**, no site **https://gpiter3d-analisador.netlify.app/**. Gratuito, sem cadastro; créditos **George Piter Dev** presentes no site e no relatório.

## 🧪 Testes automatizados

- `python -m unittest test_analyzer test_beta -q`: **35 testes aprovados**, sendo 17 do analisador e 18 do protótipo legado com contas. O protótipo não integra a versão pública.
- `node site/check.mjs`: passou na verificação do pacote estático, sem formulário de senha, endpoints de envio do analisador ou dados privados incluídos.
- Página pública `/qa.html`: **17 testes aprovados no navegador**, em Python/WebAssembly. Não somar estes 17 aos 35 como casos independentes: repetem a suíte do motor em outro ambiente.

## 🖨️ Arquivos reais e fatiamento novo

Foram usados dois projetos locais do usuário, sem incorporar seus modelos ao repositório:

1. **ITABAR**, perfil A1/PLA: uma cópia foi fatiada pela CLI do Bambu Studio 02.09.02.62. O site importou tanto o G-code gerado quanto o 3MF fatiado. O cabeçalho registrava **4.326 segundos (1h12min06s), 17,53 g e dois filamentos**; os valores de segundos e gramas, SHA-256 e créditos foram conferidos no JSON exportado. A geometria analisada apresentou envelope **70 × 32,55 × 35 mm**.
2. **Reef Mini V5**, perfil A1/PETG: quatro bandejas reconhecidas; análise das bandejas 1 e 4, com envelopes **186 × 217 × 2 mm** e **90 × 70 × 5 mm**. Sem estimativas gravadas, o site pediu o arquivo fatiado em vez de mostrar zero ou inventar valores.

Um segundo fatiamento registrou **4.331 segundos e 17,53 g**. A comparação mostrou **+0 g e +0,08 min**, coerente com a diferença de cinco segundos. Esse teste valida a leitura e a comparação, não demonstra melhoria de configuração ou economia.

## 🧭 Fluxos exercitados no site publicado

- Importação de G-code e 3MF; seleção de bandejas; análise geométrica e modo somente dados do fatiador.
- Prévia de malha, mapa de contato aproximado e navegação por altura Z.
- Referência de comparação, exportação JSON, recuperação de relatório e remoção de arquivo da sessão.
- Cancelamento de carregamento e limpeza da sessão.
- Rejeição de 3MF inválido, arquivo maior que 40 MiB e quarto arquivo na sessão.
- Alertas geométricos acompanhados das limitações: um detalhe integrado acima do plano da mesa pode ser sustentado por outra peça; o alerta não prova necessidade de suporte.

## 🧹 Recursos e limpeza

Os dois fatiamentos foram executados em sequência, com monitoramento e condições de interrupção em caso de excesso de memória ou duração. O processo CLI observado atingiu aproximadamente **128 MiB de pico RSS**; isso não é a memória total do PC nem uma medição do navegador.

Os **14 arquivos temporários**, incluindo cópia do modelo, G-codes e relatório de teste, foram enviados à Lixeira. A exclusão permanente foi bloqueada pela revisão automática. A geometria e as configurações de impressão do arquivo fonte foram comparadas com a cópia inicial e permaneceram iguais; houve atualização de metadados/prévias do arquivo fonte durante a rodada, sem sobrescrita pelo teste.

## 📋 Evidência anterior e limites

A rodada anterior conferiu outro G-code real (**5.504 segundos / 26,34 g**), cabeçalhos de produção e layout em computador/celular. Capturas dessa publicação estão em `docs/assets`.

Validação limitada aos casos exercitados, sem ensaio físico ou auditoria independente. Não certifica aderência, resistência, encaixes, movimento de juntas ou sucesso de impressão. A prévia de percursos é amostrada e não equivale a inspeção integral de todas as camadas. O site não gera G-code: os arquivos desta validação foram gerados no Bambu Studio.
