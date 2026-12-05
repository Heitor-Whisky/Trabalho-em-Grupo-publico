# Base viva sobre o painel da rodada3

O release `rodada3` (01/12/2026, anterior `bloco8_3`) publicou um painel contábil novo, mas a base viva ainda é a `viva_20261125_auditoria`, preparada sobre o painel do `bloco8_1`, igual byte a byte ao do `bloco8_3`. Esta pasta refaz a base viva sobre o painel novo. Ela muda só o que decorre do painel e publica a base como release `rodada3_base`.

## O mecanismo

A base não lê o painel contábil direto. Ela segue três passos:

1. **Formação.** Em cada fim de trimestre, a formação escolhe para cada companhia a demonstração mais recente já entregue (pela `knowledge_date`) e com até 200 dias. Os valores contábeis dessa demonstração são copiados para a linha da companhia naquela data. O mercado (preços, candidatos, capitalização) não vem do painel e não muda.
2. **Camadas.** Fazem a trilha de cada valor: a linhagem (de que conta e documento ele veio), a regra B3 de escopo e as marcas por linha.
3. **Preparação.** Deriva as razões da base, confere cada valor contra a linhagem, aplica as correções de valor da v17 e winsoriza por data.

O painel da rodada3 difere do antigo só por quatro coisas:

- **Três regras do pesquisador**, iguais para todas as companhias (`data/live/regras_release`):
  - `quebras_receita_20261130`: o TTM de receita que atravessa uma quebra de apresentação passa à rota do acumulado ou fica vazio, com causa.
  - `ebitda_dfc_20261129`: EBITDA e D&A passam a ser lidos da DFC.
  - `caixa_aplicacoes_20261130`: as aplicações financeiras entram em variáveis novas.
- **A Smart Fit (BR_CVM_024260)**, a única companhia com entrada nova. Duas primeiras versões com erro provado saíram (`data/live/versoes_fora.json`). A reapresentação vale a partir da data em que foi entregue. Por isso, em algumas datas, a formação escolhe outra demonstração da Smart Fit ou nenhuma.

Uma célula da base pode mudar só se for cópia de uma célula do painel que mudou, e essa célula do painel precisa ter uma causa. As causas aceitas são:

- **A regra do release que a cobre.** É recalculada com `marketdata/live/rules.py`, como o release faz.
- **A Smart Fit, com prova.** A célula muda por versão retirada quando a demonstração lia, no `bloco8_3`, uma das versões de `versoes_fora.json`. Muda por entrada nova só quando o painel ou a linhagem da rodada3 cita, na mesma referência ou 12 meses antes, a reapresentação (a substituta) ou um documento que não estava na lista de documentos do `bloco8_3`. O documento vai na coluna `prova`. Sem essa prova, a célula da Smart Fit é tratada como a de qualquer companhia: uma regra do release a explica, ou ela fica sem causa.
- **O resumo**, que acompanha as regras.
- **O ruído** abaixo de 1e-9 relativo que o próprio release aceitou ao travar o painel (`rules.differs`). O ruído só explica um número que vai de um valor a outro valor quase igual. Ele nunca explica um valor que vira NA, um texto ou um booleano que troca, nem um limite de winsorização que anda mais que o próprio ruído.

Nas camadas, uma diferença só de metadado (a rota, os documentos citados, os avisos) não explica um número que muda. Esse número passa só se a linha também tem uma célula da formação com causa.

Qualquer outra mudança reprova a cadeia.

## As duas decisões (pesquisador, 01/12/2026)

As duas ficam em `comum.py`. As duas alternativas estão implementadas.

- **`CORRECOES_V17`.** As correções de valor da v17 (`correcoes_valor_v17.csv`) põem NA ou um valor documentado numa célula (companhia, referência, variável) sem olhar o valor que o painel traz. Algumas tratam o mesmo defeito que a regra das quebras agora trata no próprio painel: o TTM de receita que mistura bases.
  - `"so_sobre_valor_corrigido"` (padrão): a correção só vale sobre o valor que ela corrigiu. Quando a célula do painel da rodada3 difere da do `bloco8_3` (comparação exata, e nulo conta como valor), a correção é retirada. Cada correção retirada precisa ter mudado por uma regra do release; se não, a cadeia para. As retiradas ficam em `base/correcoes_valor_retiradas.csv`, com o valor antigo, o novo e a regra.
  - `"sempre"`: o arquivo da v17 fica como está.
- **`MARCAS_5C`.**
  - `True` (padrão): as marcas ganham três colunas da frente 5c: `ttm_perimetro_misto`, `exercicio_nao_civil` e `ttm_quebra_apresentacao`. Marcas alimentam só cenários e a exportação, nunca a amostra principal. A trava e a comparação das camadas declaram essas colunas como novas, e os cenários não mudam.
  - `False`: as marcas ficam como estão.

Mudar uma decisão invalida o `preflight.json`, e a cadeia recomeça do passo 1.

## A cadeia

Rode da raiz, no Windows (PowerShell), uma etapa de cada vez e sem testes durante as rodadas. Cada script para e explica o motivo quando algo foge do esperado.

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$env:MKL_CBWR = "COMPATIBLE"
$env:PYTHONUTF8 = "1"
$env:PYTHONHASHSEED = "0"
$env:POLARS_MAX_THREADS = "2"
$py = "C:/Users/hcarr/anaconda3/envs/P314/python.exe"

& $py data/audits/base_rodada3_20261201/preflight.py
& $py data/audits/base_rodada3_20261201/configurar_formacao.py
& $py -m marketdata formation C:/motor_execucoes/rodada3_formacao/A/formacao.json
& $py -m marketdata formation C:/motor_execucoes/rodada3_formacao/B/formacao.json
& $py data/audits/base_rodada3_20261201/comparar_formacao.py
& $py data/research/base_viva_rodada3_20261201/montar.py
& $py data/audits/base_rodada3_20261201/configurar_base.py
& $py -m marketdata prepare-estimation C:/motor_execucoes/rodada3_base/base.json
& $py data/audits/base_rodada3_20261201/trava.py
& $py data/audits/base_rodada3_20261201/copiar.py
& $py -m marketdata atualizar base rodada3_base --base data/live/bases/viva_20261125_rodada3 --anterior rodada3 --so-montar
& $py -m marketdata atualizar base rodada3_base --base data/live/bases/viva_20261125_rodada3 --anterior rodada3
& $py data/audits/instrumento_20261031/conferir_kit.py --base data/live/bases/viva_20261125_rodada3 --release rodada3 --so-colunas --saida data/audits/base_rodada3_20261201/conferencia_kit.json
```

Os scripts só leem as pastas protegidas:

- `data/live/bloco8_3`
- `data/live/rodada3`
- `data/live/bases/viva_20261125_auditoria`
- `C:/motor_execucoes/auditoria_20261128_formacao`
- `C:/motor_execucoes/auditoria_20261128_base`
- `C:/motor_execucoes/vivo_rodada3`
- `C:/motor_execucoes/ebitda_divulgado_20261129`
- `data/audits/ebitda_divulgado_calibracao_20261129`

O staging fica em `C:/motor_execucoes/rodada3_formacao/{A,B}` e `C:/motor_execucoes/rodada3_base`. Nenhum script apaga staging: se uma pasta já existe, o script para.

### O que cada passo faz

1. **[preflight.py](preflight.py)**
   - Confere as decisões e o recibo da rodada3: anterior `bloco8_3`, sha256 do painel, dos documentos, da linhagem e das mudanças, as três regras com o sha256 do recibo, as versões retiradas, a Smart Fit como única entrada nova, o mercado igual ao do `bloco8_3`.
   - Confere o catálogo (`rodada3` é o `latest` e `rodada3_base` está livre), a pasta da rodada `vivo_rodada3` com o portão PIT aprovado contra o `bloco8_3`, e os arquivos protegidos.
   - Grava `preflight.json`. Os passos seguintes exigem que ele esteja aprovado e atual.
2. **[configurar_formacao.py](configurar_formacao.py)**
   - Copia as configurações das formações A e B da auditoria e troca só `inputs.panel` e a saída.
   - O painel antigo precisa ser o do `bloco8_1`, com o sha256 do painel do `bloco8_3`.
   - Cada insumo mantido precisa ter o sha256 do manifesto da auditoria.
3. **Formações A e B**, com `python -m marketdata formation`.
4. **[comparar_formacao.py](comparar_formacao.py)**
   - Compara o painel antigo com o novo, célula a célula, e classifica cada célula que mudou: regra, resumo, ruído, Smart Fit (versão retirada ou entrada nova) ou sem causa. Grava `formacao/celulas_painel.csv`.
   - As colunas de resumo (`variables_known_later` e as calculadas dela) são cobertas linha a linha: uma linha passa quando toda variável que entrou ou saiu dela mudou por uma regra do release. Na publicação a decisão era por companhia, mas a Smart Fit ficou fora dela; aqui ela entra, e as linhas de 2017, que mudaram só porque a regra do EBITDA deu à D&A da DFC um valor conhecido em 30/05/2018, não podem depender das linhas de 2022.
   - Confere essa classificação contra o `mudancas_vs_bloco8_3.parquet` e as contagens por regra do recibo.
   - Confere que a formação da auditoria é a que a base da auditoria leu: o `painel_formacao.parquet` da B tem o sha256 `painel_B` de `data/audits/auditoria_20261128/base_viva/formacao/comparacao.json`.
   - Compara cada formação com a da auditoria, arquivo por arquivo e sem tolerância. Uma célula da formação só passa se for cópia fiel de uma célula classificada do painel.
   - Um arquivo fora das tabelas comparadas célula a célula com bytes diferentes reprova, mesmo que o quadro lido seja igual (campo `iguais_so_no_quadro`). O código e os insumos são os mesmos, então os bytes também têm de ser.
   - Uma troca de demonstração só passa na Smart Fit. Para passar, o seletor da formação precisa reproduzir as duas referências, a observação antiga precisa ser da versão retirada e a nova precisa ser a reapresentação, com a data de entrega dela.
   - Grava `formacao/` e `formacao/comparacao.json`.
5. **[montar.py](../../research/base_viva_rodada3_20261201/montar.py)**
   - Refaz as camadas com as funções do Bloco 8 (`marketdata/live/base.py`): metadados, revisões conhecidas, catálogo B3 de escopo e marcas.
   - Exige as colunas da camada antiga, na mesma ordem. Nas marcas, aceita só as três colunas novas da frente 5c.
   - Compara cada camada com a antiga. Cada diferença recebe uma classe: regra, metadado da regra, herdada, Smart Fit (com a prova) ou marca 5c declarada.
   - Grava `diferencas_camadas.csv`, `relatorio.json` e `manifest.json`. O relatório guarda o sha256 da formação aprovada. Os passos seguintes conferem esse sha256 e o de cada fonte do manifesto.
6. **[configurar_base.py](configurar_base.py)**
   - Para antes de apagar qualquer saída se `C:/motor_execucoes/rodada3_base` já existe.
   - Copia a configuração da base da auditoria e troca só o que decorre do painel novo: a formação B, as camadas, os documentos e o painel de escala da rodada3, e (no padrão) as correções da v17.
   - Cada insumo trocado precisa partir do arquivo que a base da auditoria leu (o sha256 do manifesto dela). Cada insumo mantido precisa ter o sha256 desse manifesto.
   - Grava `base/configuracao.json`, com o sha256 da configuração e de cada correção, e, no padrão, a cópia versionada das correções e as retiradas.
   - A configuração publicada cita o CSV de correções na pasta de staging (`C:/motor_execucoes/rodada3_base/correcoes_valor_rodada3.csv`). A cópia com o mesmo sha256 fica em `base/` e, depois de `copiar.py`, em `data/live/bases/viva_20261125_rodada3`.
7. **Preparação**, com `python -m marketdata prepare-estimation`.
8. **[trava.py](trava.py)**
   - Antes de tudo confere que a base nova leu a configuração e os insumos aprovados: o sha256 de `base.json`, o `configuration_sha256` do manifesto da base, cada insumo trocado contra o aprovado (formação, camadas, correções) e cada insumo mantido contra o manifesto da `viva_20261125_auditoria`.
   - Roda a trava-mestra (`marketdata/validation/delivery_lock.py`) da `viva_20261125_auditoria` contra a base nova. As causas são lidas fora das bases:
     - as células classificadas da formação B, uma causa por classe e por regra;
     - as trocas de demonstração da Smart Fit;
     - as diferenças aceitas das camadas;
     - as correções retiradas, só na variável retirada e na coluna `value_corrections`;
     - o período comparado da receita que muda com os documentos da rodada3, só na Smart Fit.
   - Depois da trava-mestra, reprova toda célula com a causa de ruído que não seja um número de valor a valor, e toda célula numérica de valor a valor com causa só de metadado das camadas, salvo se a linha tem célula da formação com causa.
   - Linhas novas ou retiradas só passam se a linha tiver causa numa coluna que decide a amostra: as regressoras obrigatórias, o `complete_` do conjunto delas, os denominadores positivos, as marcas de exclusão e a idade da demonstração. O ruído e as marcas nunca decidem a amostra. `trava/causas/linhas_base_*.csv` grava a coluna e o critério que viraram cada linha. Uma linha que entra ou sai só porque uma data anterior da mesma companhia mudou de elegibilidade (a maturidade) não tem essa causa e para a cadeia: confira caso a caso.
   - Com `MARCAS_5C`, as três colunas novas de `base_principal` e de `observacoes_auditadas` têm de ser iguais às de `marcas.csv` das camadas.
   - As cópias winsorizadas são recalculadas. Um limite por data que anda mais de 10% só passa com exceção nominal e motivo em `WINSOR_EXCEPTIONS`. Na primeira passada essa lista está vazia, e `trava/limites_acima_de_10pct.csv` lista os candidatos, com as células classificadas da mesma data, para conferência caso a caso. Na primeira passada, em 03/12/2026, oito limites passaram de 10%, todos o mínimo w25 do giro do ativo (2012-12-31, 2013-12-31, 2015-12-31, 2016-03-31, 2016-12-31 e três datas de 2019). Conferidos com `diagnostico_trava.py`, entraram como exceção com o motivo de cada um. Em todos, a regra `quebras_receita_20261130` deixou a receita TTM de linhas da população com lacuna, ou mudou a rota da receita da BR_CVM_006815, cujo giro dobrou. O limite fica perto de zero, e a maior mudança absoluta é 0,0046. O cenário `sem_ttm_rotas_divergentes` ganhou 47 observações, as 47 linhas que perderam a marca pela mesma regra, e entrou em `SCENARIO_EXCEPTIONS`. Um limite cuja única causa na data é ruído pode andar no máximo o limite do ruído.
   - Depois compara `observacoes_auditadas` célula a célula, com as mesmas regras de ruído e de metadado, e sem linha só num lado. Prova também o painel de origem: os manifestos da base e da formação B citam o painel e os documentos da rodada3 com o sha256 do recibo.
   - A identidade do código (`code_sha256` dos manifestos de A e B) vai para `trava.json` só como informação, como no molde da auditoria. A comparação sem tolerância já pega qualquer efeito do código.
   - Grava `trava/` e `trava.json`.
   - Se a trava reprovar nos limites ou num cenário, [diagnostico_trava.py](diagnostico_trava.py) (só leitura) grava em `trava/diagnostico/`, para cada limite acima de 10% do giro do ativo, as observações mais baixas da população em A e em B, o quantil recalculado contra o gravado e as linhas que mudaram, com as células da formação. Para a marca `ttm_rotas_divergentes`, grava as linhas cuja marca mudou e a diferença das camadas que explica cada uma.
9. **[copiar.py](copiar.py)**
   - Copia a base aprovada para `data/live/bases/viva_20261125_rodada3`, passando por uma pasta `.partial`. Cada arquivo precisa ter o sha256 que a trava registrou.
   - Leva junto a configuração (`base_rodada.json`) e o CSV de correções que ela cita.
10. **Release `rodada3_base`**, com `atualizar base`: primeiro com `--so-montar` (monta e confere sem registrar), depois sem. Por fim, `conferir_kit --so-colunas`.

Depois do `copiar.py`, e mais ainda depois do release `rodada3_base`, nenhum script desta pasta roda de novo: cada um para no início, antes de apagar a evidência aprovada (`preflight.json`, `formacao/comparacao.json`, `relatorio.json`, `trava.json`).

## Quando a cadeia para

- **`configurar_base.py` para com "correção da v17 sobre célula que mudou sem regra do release".** Uma correção da v17 cai sobre uma célula do painel que mudou por outro motivo: a Smart Fit, o ruído, o resumo ou nada. A correção não pode sair, porque nenhuma regra tratou o defeito que ela corrigia. Ela também não pode ficar sem conferência, porque o valor que ela corrigia mudou. Confira a célula em `formacao/celulas_painel.csv`. A decisão volta ao pesquisador, como regra igual para todas as companhias: manter a correção quando a célula mudou só por ruído, por exemplo, ou rodar com `CORRECOES_V17 = "sempre"`.
- **Uma célula da Smart Fit fica sem causa.** A célula mudou sem que o painel ou a linhagem da rodada3 cite a reapresentação ou um documento novo na referência ou 12 meses antes. Confira em `formacao/comparacao.json` (`smartfit_documentos_de_prova` e `smartfit_referencias_provadas`). Duas suspeitas que só os dados do PC resolvem:
  - as colunas `v10d_*` (mercado da última observação conhecida) podem mudar sem célula do painel na referência da linha, se a `knowledge_date` da Smart Fit andou. A prova é refazer `select_statements` nos dois painéis, só para a 024260;
  - uma mudança só de rota ou de `component_documents` numa variável de regra não está em `fontes_mudadas.parquet`, que só registra valor, disponibilidade e escopos. Aceitá-la é decisão do pesquisador.
- **Um controle novo que reprova.** Confira cada caso antes de concluir que o defeito é do código.

## Como refazer

Cada passo grava saídas que um passo seguinte confere pelo sha256. Para refazer a partir de um passo, refaça todos os seguintes.

- `montar.py` não sobrescreve uma camada que já existe e difere do recalculado. Ele grava `diferencas_camadas.csv` e `relatorio.json` (com `tudo_ok` falso e a lista `saidas_existentes_diferentes`) e para. Confira as diferenças, apague da pasta `data/research/base_viva_rodada3_20261201` os arquivos listados e rode `montar.py` de novo.
- Para refazer a base, apague `C:/motor_execucoes/rodada3_base` (com autorização do pesquisador: é staging) e rode de novo `configurar_base.py`, `prepare-estimation` e `trava.py`.
- Para refazer as formações, apague `C:/motor_execucoes/rodada3_formacao` (com autorização) e recomece do passo 2.

## Versionar

A pasta `data/` é ignorada pelo git: versione com `git add -f`, um arquivo de cada vez, depois de apagar os `__pycache__` das duas pastas (`data/audits/base_rodada3_20261201/__pycache__` e `data/research/base_viva_rodada3_20261201/__pycache__`). Rodar os testes os recria.

Antes do `git add -f`, meça o tamanho de `formacao/celulas_painel.csv`, `formacao/celulas_A.csv` e `formacao/celulas_B.csv`. A regra `ebitda_dfc` nomeia 17 colunas sobre cerca de 19,5 mil linhas, e o GitHub recusa arquivos acima de 100 MB.

Os arquivos a versionar:

- Scripts: `data/audits/base_rodada3_20261201/{LEIA_ME.md, comum.py, preflight.py, configurar_formacao.py, comparar_formacao.py, configurar_base.py, trava.py, diagnostico_trava.py, copiar.py}` e `data/research/base_viva_rodada3_20261201/montar.py`.
- Saídas da cadeia: `preflight.json`, `formacao/{configuracao.json, comparacao.json, celulas_painel.csv, celulas_A.csv, celulas_B.csv, linhas_A.csv, linhas_B.csv}`, `base/{configuracao.json, correcoes_valor_rodada3.csv, correcoes_valor_retiradas.csv}`, `trava.json`, `trava/{configuracao.json, limites_acima_de_10pct.csv}`, `trava/causas/*.csv`, `trava/mestra/*` e `conferencia_kit.json`.
- Camadas: `data/research/base_viva_rodada3_20261201/{metadados.parquet, revisoes_conhecidas_por_linha.csv, equivalencia_escopo_b3.csv, equivalencia_escopo_b3_teste.csv, marcas.csv, diferencas_camadas.csv, relatorio.json, manifest.json}`.

Adicione-os antes de rodar a suíte, porque `test_docs_links.py` confere os links contra `git ls-files`.

## Resultado

Rodada no PC em 03/12/2026, do commit `3efd4b2`. A `rodada3_base` foi registrada às 09:33 UTC e agora é o `latest` do catálogo. A entrada anterior, `rodada3`, não mudou. O catálogo de antes do registro foi guardado em `data/audits/receita_apresentacao_20261129/base_rodada3_execucao_20261203/catalogo_live_antes_registro.json` (sha256 `ef8702f4…575e`).

- **Formação:** 65.378 células do painel mudaram, e todas têm causa:
  - regra: 64.825;
  - resumo: 275;
  - versão retirada da Smart Fit: 235;
  - entrada nova da Smart Fit: 43.
- **Camadas:** 3.097 diferenças, todas com causa. As marcas da frente 5c ficaram assim: `ttm_perimetro_misto` 1.458, `exercicio_nao_civil` 268 e `ttm_quebra_apresentacao` 139. Elas entram só como colunas e não tiram linha da amostra.
- **Correções da v17:** com `so_sobre_valor_corrigido`, nenhuma correção foi retirada.
- **Trava:** `tudo_ok` verdadeiro.
  - Nenhuma linha nova ou retirada. A amostra principal continua com 11.771 observações e 353 companhias.
  - Células com causa: 658 da regra das quebras de receita, 519 limites recalculados, 54 marcas de metadado, 51 trocas de referência da Smart Fit, 12 versões retiradas, 9 de resumo, 4 de linhagem, 2 entradas novas e 1 marca.
  - Oito exceções de limite e uma de cenário, descritas no passo 8.
  - `observacoes_auditadas` tem 64.460 células alteradas, todas com causa, e nenhuma linha só num lado.
- **Release:** 19.537 linhas e 430 companhias. Fora das regras, 0 reescritas do PIT. Por regra: EBITDA 24.291, quebras 1.754 e versões retiradas 126. `conferir_leitura` e `conferir_catalogo` deram ok. Os 77 arquivos da pasta da base não mudaram com o registro.
- **Kit (`conferir_kit --so-colunas`):** ok. A maior diferença de `roa_pct` é 1,8e-12.
- **sha256:**
  - `base_principal.parquet`: `8bed6539…5b11`
  - `observacoes_auditadas.parquet`: `691d3cb4…60e0`
  - `config_used.json`: `81be8ed3…2987`
  - `catalogo_live.json`: `cb39ca08…adc5`
- **Saídas:** [trava.json](trava.json) e [conferencia_kit.json](conferencia_kit.json). Os logs e as listas de sha256 ficam em `data/audits/receita_apresentacao_20261129/base_rodada3_execucao_20261203/`.
