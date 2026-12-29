# Referência da linha de comando

Gerada por [scripts/gerar_referencia_cli.py](../../scripts/gerar_referencia_cli.py) do `argparse` de `marketdata/cli.py`. Não edite à mão: mude o código ou as notas do script e gere de novo.

```powershell
& C:/Users/hcarr/anaconda3/envs/P314/python.exe -m marketdata <comando> [argumentos]
```

## Ambiente

- **Reexecução automática:** `audit-gaps`, `cadeia-base`, `deliver-panel`, `estimate`, `ff3`, `formation`, `prepare-estimation`, `prepare-research`, `regenerate-derived`, `reintegrate`, `release-panel`, `research` rodam sempre com `PYTHONHASHSEED=0`, `MKL_THREADING_LAYER=sequential`, `MKL_CBWR=COMPATIBLE`. Sem essas variáveis, o comando chama a si mesmo com elas, porque a semente de hash não muda com o processo aberto.
- **Demais comandos:** o pacote define `MKL_THREADING_LAYER=sequential` ao ser importado, salvo escolha explícita. As tarefas da interface rodam com o ambiente completo.
- **Saídas:** os comandos da pesquisa escrevem JSON em stdout, e o log vai para stderr e para o arquivo de log.
- **Rodadas pesadas:** [regras de memória](ORGANIZACAO.md) e [roteiro de uma versão](COMO_FAZER_UMA_VERSAO.md).

## Pesquisa, na ordem de uma versão

### `research`

Isolated resumable research run with pilot gate

Extração isolada e retomável, com piloto obrigatório: o piloto passa pelo portão antes da etapa completa. Nunca publica a geração ativa. Sai com código 1 se uma partição falhar.

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<path>` | sim |  |  |
| `--start` | sim |  |  |
| `--end` | sim |  |  |
| `--output` | sim |  |  |
| `--pilot` | sim |  | External pilot case specification JSON |
| `--no-download` | não |  |  |
| `--historical-identifiers` | não |  |  |

### `prepare-research`

Treat completed local partitions using an external research policy; no downloads

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  |  |

### `regenerate-derived`

Recompute configured local analytical layers in an isolated output

Refaz as camadas analíticas configuradas de cada companhia selecionada a partir dos caches locais, sem download, em saída isolada. `--policy` é a política de comparabilidade, e `--scope-policy`, a de herança do individual. A retomada é por assinatura: código, configurações e entradas. Rodada completa: `executar_limitado.py`, com vigia de memória, e `REGEN_WORKERS=2` nesta máquina ([regras](ORGANIZACAO.md)).

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  |  |
| `--policy` | não |  | Versioned external comparability policy shared by every stage |
| `--scope-policy` | não |  | Versioned policy for explicit individual inheritance when consolidated is not located |

### `reintegrate`

Reintegrate TTM and derived layers of a regeneration run from a configuration

Reaplica um contrato de dependências versionado a partições analíticas congeladas, sem extrair nem reconstruir trimestres. O JSON declara `source_partitions`, `output`, `contract` e `workers` (1 a 4), com caminhos relativos a ele. É aqui que a soma aceita preenche o TTM ([consistência das séries](../pesquisa/consistencia_das_series.md)).

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  |  |

### `audit-gaps`

Per-cell gap states and closed-vocabulary causes of an integrated panel; optional release gate against a baseline

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  |  |
| `<output>` | sim |  |  |

### `audit-continuity`

Audit an external expected grid and selected local fundamentals; no imputation or downloads

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  |  |
| `<output>` | sim |  |  |
| `--no-resume` | não |  | Require a new output directory |

### `staging-copy`

Copy the final outputs of a staged run to the project and check every file by sha256

Copia as saídas finais de uma rodada de `C:/motor_execucoes` para o projeto e confere cada arquivo por sha256.

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<source>` | sim |  |  |
| `<destination>` | sim |  |  |
| `--record` | sim |  | JSON record of the verified copy |
| `--all-files` | não |  | Copy every file (default: the cut of a regeneration run) |

### `staging-remove`

Remove a staging folder after an identical verified copy (no junctions)

Remove a pasta temporária depois de uma cópia idêntica; recusa junções e registra o que saiu em CSV.

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<folder>` | sim |  |  |
| `--record` | sim |  |  |
| `--removed` | sim |  | CSV list of the removed files |

### `release-panel`

Deliver a new version of the wide panel from a configuration (previous panel, runs, gaps, locks)

Entrega uma versão do painel largo a partir do painel anterior e das rodadas, com a configuração (`marketdata/services/panel_release.py`). Compara cada coluna das chaves anteriores por companhia e para em mudança sem causa ou em falha na trava de lacunas. Com `quality_gate` na configuração, roda o portão sobre a entrega.

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  |  |

### `deliver-panel`

Deliver the wide panel from the previous panel, a reintegrated run and the gap cells

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<previous_panel>` | sim |  |  |
| `<run>` | sim |  |  |
| `<gap_cells>` | sim |  |  |
| `<output>` | sim |  |  |

### `formation`

Build the formation panel (common dates, instrument, liquidity, returns) from a configuration

Monta o painel de formação: datas comuns, instrumento, liquidez e retorno do trimestre seguinte, usando só informação datada até a formação (`marketdata/services/formation_panel.py`).

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  |  |
| `--esperar` | não |  | Wait for the heavy-work lock of the PC instead of refusing |

### `prepare-estimation`

Prepare a local estimation sample from a frozen panel using an explicit configuration

Prepara a base didática de um painel congelado por uma configuração achatada, sem `extends` (`examples/prepare_didactic_panel_*.json`). Filtra, winsoriza e grava a saída declarada; não escolhe regressoras por significância. Saída existente com outro conteúdo é recusada.

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  |  |
| `--esperar` | não |  | Wait for the heavy-work lock of the PC instead of refusing |

### `cadeia-base`

One step of the live-base chain (formation, layers, base, lock, copy) with declared inputs

A cadeia da base de uma rodada no pacote (`marketdata/cadeia_base`), configurada por um JSON (`config/cadeia_base/<rodada>.json`): preflight, células do painel, formação, camadas, configuração da base, trava, a capitalização nova (quando a configuração traz `capitalizacao_nova`: `configurar-capitalizacao`, as duas `formation`, `conferir-formacao-capitalizacao`, o `prepare-estimation` e `conferir-capitalizacao`), o mercado estendido (quando ela traz `mercado_estendido`: as mesmas cinco etapas, `configurar-mercado`, `conferir-formacao-mercado` e `conferir-mercado`), os retornos novos (quando ela traz `retornos_novos`: `configurar-retornos`, as duas `formation`, `conferir-formacao-retornos`, o `prepare-estimation` e `conferir-retornos`), o momento e os betas pela B3 (quando ela traz `sinais_b3`: `configurar-sinais`, `conferir-formacao-sinais` e `conferir-sinais`, com as mesmas etapas do motor), as decisões da base (quando a configuração liga `decisoes_da_base`: `configurar-decisoes`, o `prepare-estimation` da base com elas e `conferir-decisoes`) e cópia, na ordem de `plano`. Cada etapa declara seus insumos e grava em `<recibos>/aberturas/<etapa>.csv` o que leu; abrir arquivo de dados fora da lista interrompe a etapa, salvo com `--so-registrar`, que só lista. As etapas `formation` e `prepare-estimation` rodam pelos próprios comandos, com a configuração que a cadeia grava.

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  | a configuração da cadeia (config/cadeia_base/<rótulo>.json) |
| `<etapa>` | sim |  | a etapa a rodar; 'plano' imprime a ordem dos comandos Opções: `preflight`, `celulas-painel`, `configurar-formacao`, `comparar-formacao`, `controle-marcas`, `camadas`, `configurar-base`, `recontar-cenarios`, `recalcular-marcas`, `trava`, `configurar-capitalizacao`, `conferir-formacao-capitalizacao`, `conferir-capitalizacao`, `configurar-mercado`, `conferir-formacao-mercado`, `conferir-mercado`, `configurar-retornos`, `conferir-formacao-retornos`, `conferir-retornos`, `configurar-sinais`, `conferir-formacao-sinais`, `conferir-sinais`, `configurar-decisoes`, `conferir-decisoes`, `copiar`, `plano`. |
| `--retomar` | não |  | preflight: o staging pode existir (retomada) |
| `--esperar` | não |  | espera a trava de trabalho pesado do PC em vez de recusar |
| `--so-registrar` | não |  | a vigia registra as aberturas fora da declaração sem parar a etapa |
| `--lado` | não |  | recontar-cenarios: o lado (a = base anterior, b = base nova) Opções: `a`, `b`. |
| `--variante` | não |  | trava: variante de controle da linha que só muda de elegibilidade Opções: `aceitar`, `recusar`. |
| `--sem-motivos-proprios` | não |  | trava: variante de controle sem os motivos próprios dos cenários |
| `--sem-trilha` | não |  | trava: variante de controle sem o nome de regra pela trilha |
| `--so-conferir-trava` | não |  | copiar: só o portão da trava (opcional: outro resumo, para controle) |

### `ff3`

The FF3 capitalization chain (share layer, documents, documental capitalization) with declared inputs

A cadeia da capitalização da FF3 no pacote (`marketdata/ff3`), configurada por um JSON (`config/ff3/<rodada>.json`): a camada de quantidades e as etapas até a capitalização documental, com os scripts do FF3 2.24 sem mudança de cálculo. Cada etapa roda num processo próprio, no interpretador da configuração, e grava em `<saída>/aberturas/<etapa>.csv` o que leu; abrir arquivo fora de `insumos_declarados` interrompe a etapa, salvo com `--so-registrar`. `cadeia` roda todas na ordem (`--desde` retoma), e `conferir` compara cada tabela com a da rodada de referência pelo sha256 de conteúdo do FF3 ([FF3.md](FF3.md)).

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  | a configuração da rodada (config/ff3/<rótulo>.json) |
| `<etapa>` | sim |  | uma etapa; 'insumos' confere o sha256 de cada insumo declarado; 'cadeia' roda insumos e todas as etapas na ordem; 'plano' imprime os comandos; 'conferir' compara com a referência; 'linhas' lista as linhas que diferem; 'declarar' lista com sha256 o que a rodada leu Opções: `insumos`, `v2_01_universo`, `v2_03_pregoes`, `v2_04_fontes_cvm`, `v2_05_eventos`, `v2_06_acoes`, `v2_07_montar`, `eB2_cotahist_todos_mercados`, `eA2_inventario_b3`, `eA4_base_mestre`, `eA5_recuperacoes`, `e01_eventos`, `e02_documentos_acoes`, `v2_08_serie_referencia`, `e03_instrumentos`, `e05_sucessoes`, `e04_capitalizacao`, `cadeia`, `plano`, `conferir`, `linhas`, `declarar`. |
| `--desde` | não |  | cadeia: começa nesta etapa (retomada) Opções: `v2_01_universo`, `v2_03_pregoes`, `v2_04_fontes_cvm`, `v2_05_eventos`, `v2_06_acoes`, `v2_07_montar`, `eB2_cotahist_todos_mercados`, `eA2_inventario_b3`, `eA4_base_mestre`, `eA5_recuperacoes`, `e01_eventos`, `e02_documentos_acoes`, `v2_08_serie_referencia`, `e03_instrumentos`, `e05_sucessoes`, `e04_capitalizacao`. |
| `--so-registrar` | não |  | a vigia registra as aberturas fora da declaração sem parar a etapa |

### `quality-gate`

Quality checks of an estimation base and/or a panel delivery (ok / alerta / falha); no data is changed

Só confere; nenhum dado muda. Grava `qualidade.json` e as tabelas dos casos em `--saida`. Cada checagem dá `ok`, `alerta` ou `falha`; com `--exigir`, o comando sai com erro numa `falha`.

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `--base` | não |  | Folder of a prepare-estimation delivery |
| `--painel` | não |  | Folder of a panel delivery (painel_fundamentos.parquet, dicionario.parquet) |
| `--saida` | sim |  | Output folder for qualidade.json and the case tables |
| `--contas` | não |  | Candidate accounts (Parquet) for the document scale transitions |
| `--controles` | não |  | Reviewed account controls (Parquet with treatment_timeline) |
| `--lacunas` | não |  | Gap cells of the panel (celulas.parquet) |
| `--ff3` | não |  | Daily returns of the Fama-French project (third source of the returns) |
| `--causas` | não |  | Causes registry of the stress controls (default: versionado/live/causas_controles_estresse.json) |
| `--eventos-b3` | não |  | Folder of a B3 events collection (eventos_dinheiro.parquet, emissores.parquet), for the ex-date control |
| `--precos-yahoo` | não |  | Daily Yahoo closes the formation read (precos.parquet), for the ex-date control |
| `--exigir` | não |  | Exit with an error when a check fails |

### `estimate`

Estimate a frozen base (grid, same-sample comparison, analyses) from a configuration; run with MKL_THREADING_LAYER=sequential

Estima uma base congelada em um comando: `grade`, `mesma_amostra` e `analises`, conforme `stages` (`examples/estimate_*.json`). Grava em `<saida>.partial` e publica no fim. Recusa uma pasta de saída que já exista. O `manifest.json` da saída guarda o sha256 da base, da configuração, do código e de cada saída.

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<config>` | sim |  |  |
| `--output` | não |  | Output folder in place of the configuration output |

### `conferir`

Run a conference script on the PC: one at a time (not during a run), under a memory ceiling

Roda o script de uma conferência no PC com a trava de trabalho pesado (uma conferência por vez, e nunca durante `atualizar rodar`, que pega a mesma trava) e com teto de memória na árvore de processos do script: acima do teto, encerra e sai com código 4; ocupado, sai com código 3, ou espera a vez com `--esperar`. Cada execução vai a `conferencias.jsonl`, com o pico. Nos scripts, `aplicar_contrato`, `tarefa` e `comparar_celulas` de `marketdata/live/conferencia.py` chamam o motor como a rodada, um processo por companhia ([ORGANIZACAO.md](ORGANIZACAO.md)).

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<script>` | sim |  | o script da conferência |
| `<argumentos>` | sim |  | os argumentos do script |
| `--teto` | não |  | teto de memória da árvore do script, em GB (padrão 4.0, ou MARKETDATA_TETO_CONFERENCIA_GB) |
| `--esperar` | não |  | esperar a vez quando outra conferência ou rodada tem a trava, em vez de recusar |
| `--log` | não |  | arquivo jsonl do registro (padrão: conferencias.jsonl ao lado da trava) |

### `backup`

Copy outputs and sources to the Google Drive folder with a sha256 index; check the copy

Guarda fora do git, no Google Drive (pasta do app, unidade `G:`), as saídas das rodadas e as fontes, com um índice sha256 por arquivo que entra no git em `versionado/indices_drive/`. `inventario` não segue junção e, com `--repo`, pula o que o git rastreia; `copiar` anda em lotes, recomeça de onde parou, não copia origem que mudou desde o inventário e para (código 3) durante rodada pesada ou com o disco abaixo do piso; `conferir` relê o destino inteiro e sai com código 1 se faltar ou diferir um arquivo. Nada é apagado na origem ([BACKUP_DRIVE.md](BACKUP_DRIVE.md)).

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<acao>` | sim |  | Opções: `inventario`, `copiar`, `conferir`. |

## Extrator

### `consulta`

Read a delivered panel: value, series, cross-section, company sheet, cell source or dictionary; no downloads

Lê um painel entregue: valor, série, corte, ficha, origem da célula ou dicionário, com `--as-of` sem look-ahead e razões livres. Guia: [CONSULTA.md](CONSULTA.md).

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<tipo>` | sim |  | Opções: `valor`, `serie`, `corte`, `ficha`, `origem`, `dicionario`, `multiplos`, `planilha`. |
| `<termos>` | sim |  | empresa e variáveis, conforme o tipo |
| `--release` | não | `v17` | v17 (âncora) ou latest |
| `--as-of` | não |  | só o que era conhecido nesta data |
| `--referencia` | não |  | data de referência do demonstrativo |
| `--inicio` | não |  |  |
| `--fim` | não |  |  |
| `--max-idade` | não |  | no corte, descarta demonstrativos mais velhos que isso, em dias |
| `--limite` | não |  | no dicionário, quantas linhas mostrar; o padrão é 30 |
| `--saida` | não |  | grava CSV em vez de imprimir |

### `estudo`

A research study on a frozen release: new, prepare, estimate, read, compare

Cria, prepara, estima e lê um estudo sobre um release fixado, com indicadores novos como regressoras e a declaração travada antes do resultado.

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<acao>` | sim |  | Opções: `novo`, `preparar`, `estimar`, `ler`, `comparar`. |
| `<alvo>` | sim |  | nome do estudo, em novo; pasta do estudo, nas outras; em comparar, duas ou três pastas de resultado, da mais antiga à mais nova |
| `--amostra` | não |  | em comparar, a amostra lida nas pastas; o padrão é desde_2012 |

### `fontes`

Keep a dated vintage of an outside series (NEFIN, BCB CDI, CVM, market), or download a list of RAD documents

Guarda uma safra datada do NEFIN ou do CDI, com sha256. Uma safra existente nunca é sobrescrita. `fontes rad` baixa os documentos de uma lista do RAD da CVM, com retomada ([ATUALIZACAO.md](ATUALIZACAO.md)). Sai com 0 quando nada falta pedir, 1 quando falta rodar de novo, 2 quando a lista não serve e 3 quando parou (recusa, disco ou falhas seguidas).

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<fonte>` | sim |  | rad: os documentos de uma lista, do RAD da CVM (--lista e --saida); cotahist: a safra do COTAHIST a partir dos ZIPs baixados no navegador (--zips); cvm: os ZIPs de DFP e ITR deste ano e dos seis anteriores, o cadastro e o FCA, numa safra datada em data/raw/safras; b3: o COTAHIST do ano e os eventos B3 dos emissores das séries da formação v17; yahoo: o gráfico diário dos símbolos do Yahoo da formação v17 Opções: `nefin`, `cdi`, `cvm`, `cotahist`, `b3`, `yahoo`, `rad`. |
| `--fim` | não |  | em yahoo, o último pregão pedido (AAAA-MM-DD); padrão, o último pregão da safra mais recente do COTAHIST |
| `--zips` | não |  | em cotahist, a pasta com os COTAHIST_A<ano>.ZIP baixados no navegador |
| `--lista` | não |  | em rad, o CSV com o número sequencial de cada documento (coluna id_rad, doc_id, document_id, documento, sequencia ou sequence; ou só os números, sem cabeçalho) |
| `--saida` | não |  | em rad, a pasta que recebe os pacotes e o registro.csv; a mesma pasta retoma de onde parou |
| `--mais` | não |  | em yahoo, um símbolo além dos da formação v17, como o código novo de uma companhia (RAIZ55.SA); só fica guardado na safra. Pode repetir Pode repetir. |
| `--aceitar-faltas` | não |  | em yahoo, publica a safra mesmo com pedidos que falharam ou sem o último pregão, com a lista no manifesto |

### `atualizar`

The accounting run as one command: prepare, run, compare against v17

A rodada contábil como um comando: prepara insumos e configurações, roda com o vigia de memória e compara com a v17. `capitalizacao` aplica as partes A, B e C da capitalização única com as regras de `versionado/live/capitalizacao` ([ATUALIZACAO.md](ATUALIZACAO.md)).

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<acao>` | sim |  | Opções: `preparar`, `rodar`, `comparar`, `reescrita`, `atribuir`, `publicar`, `mercado`, `base`, `capitalizacao`, `fre-capital`, `ebitda-divulgado`, `versao`. |
| `<rotulo>` | sim |  | nome da rodada, como 20261116 |
| `--a-partir` | não |  | rodada anterior: reaproveita as companhias sem mudança, e em reescrita e atribuir é a rodada de referência |
| `--ate` | não |  | em preparar, tira os documentos entregues depois desta data |
| `--regra` | não |  | em publicar, um arquivo de mudança de regra (marketdata/live/rules.py): aceita as mudanças que a regra cobre em todas as companhias; repita para mais de uma; em atribuir, cada regra nova desde a rodada anterior Pode repetir. |
| `--textos` | não |  | em publicar, o arquivo dos textos novos do dicionário (versionado/live/dicionario_base/<arquivo>.json, bloco painel): troca o texto de variáveis que o dicionário já tem |
| `--dicionario` | não |  | em preparar, o dicionário da etapa current no lugar do v10d da v17; a rodada é inteira |
| `--quebras-receita` | não |  | em preparar, põe nos contratos a trava das quebras de apresentação da receita (5a): o TTM somado que cruza uma quebra usa a rota do acumulado, marcada, ou fica vazio |
| `--contratos-v17` | não |  | em preparar sem --quebras-receita, confirma os contratos da v17: as regras de contrato registradas em versionado/live (companhia-veículo, identidade do lucro, conflito de rotas) ficam desligadas; sem esta opção nem --quebras-receita, o preparo para |
| `--versoes-fora` | não |  | em preparar, tira das entradas as versões de versionado/live/versoes_fora.json (primeira versão com erro provado, trocada pela reapresentação) |
| `--juiz-ebitda` | não |  | em preparar, o catálogo do EBITDA divulgado (atualizar ebitda-divulgado) que o juiz entre a D&A da DVA e a da DFC e o último recurso leem; pede --dicionario com disclosed_ebitda_judge ou disclosed_ebitda_last_resort ligado, e a rodada é inteira |
| `--versao1` | não |  | em preparar com --a-partir, soma às entradas da rodada anterior a versão 1 e as intermediárias do RAD dos documentos reapresentados (A2, marketdata/live/versao1.py) |
| `--safra-guardada` | não |  | em preparar --versao1, pasta de safra cujos arquivos trazem versões guardadas entregues depois da v17; repita para mais de uma Pode repetir. |
| `--safra` | não |  | em preparar, pasta de uma safra datada: soma os documentos novos às entradas da rodada de --a-partir |
| `--piloto` | não |  | em rodar e comparar, só as companhias do piloto |
| `--destacado` | não |  | em rodar, entrega a rodada a uma tarefa que sobrevive ao fim da sessão |
| `--anterior` | não | `latest` | em publicar, o release sobre o qual a rodada é publicada: v17 ou um release vivo; em mercado e base, o release vivo copiado; padrão, o mais recente; em capitalizacao, o parquet da tabela vigente: liga o mês novo (os meses até o último mês completo ficam congelados e só entram os posteriores da linha-base nova, --base-capitalizacao); sem ele, a reprodução de 03/12/2026 |
| `--so-montar` | não |  | em publicar, mercado e base, monta e confere na pasta da rodada, sem copiar para data/live nem registrar |
| `--mercado` | não |  | em mercado, a pasta com mercado.json: o release novo tem os arquivos do release --anterior e os símbolos da leitura desta pasta |
| `--base` | não |  | em base, a pasta da base viva (saída do prepare-estimation, dentro do projeto): o release novo tem os arquivos do release --anterior e as linhas auditadas da base como linhas de formação (múltiplos) |
| `--cadeia` | não |  | em base, a configuração da cadeia que montou a base (config/cadeia_base/<rótulo>.json): entra no método da versão; sem ela, o método da base é desconhecido e a versão sobe o X |
| `--reclassificar` | não |  | em versao (rótulo todas), dá às releases do catálogo as versões do registro curado versionado/live/versoes_base.json |
| `--marcar` | não |  | em versao, cria a tag git base-X.Y (ou base-X.Y-painel) no commit registrado da release; recusa checkout com mudança local |
| `--base-capitalizacao` | não |  | em capitalizacao, o parquet da capitalização sobre o qual A, B e C são aplicados (obrigatório) |
| `--regras` | não |  | em capitalizacao, a pasta com regras.json e conferidos.json, como versionado/live/capitalizacao (obrigatório) |
| `--esperado` | não |  | em capitalizacao, as contagens esperadas, como versionado/live/capitalizacao/esperado/<safra>.json; contagem diferente para (obrigatório na reprodução; não se aplica com --anterior) |
| `--saida` | não |  | em capitalizacao, a pasta das saídas; existente, só é aceita com saídas iguais (obrigatório); em fre-capital, a pasta nova dos pacotes do FRE (fora do projeto; existente, é recusada); em atribuir, a pasta das tabelas (padrão, atribuicao_<anterior> na pasta da rodada) |
| `--revisao` | não |  | em capitalizacao, a revisão com os vereditos erro_provado da parte A; padrão, a de 03/12/2026 (revisao_36.csv) |
| `--fre` | não |  | em capitalizacao, uma pasta com fre_capital_lido.csv e fre_capital_documentos.csv, na ordem da união; padrão, o lote do 7d e o complemento de 03/12/2026 Pode repetir. |
| `--eventos` | não |  | em capitalizacao, a pasta com eventos_acoes.parquet e emissores.parquet da B3; padrão, a de 26/11/2026 |
| `--extremos` | não |  | em capitalizacao, casos_extremos.csv da parte C (capital e patrimônio das linhas com razão acima de 100); padrão, o de 03/12/2026 |
| `--log-auditoria` | não |  | em capitalizacao, o log da auditoria de 28/11/2026, que entra no log da marca; padrão, o da auditoria |
| `--log-anterior` | não |  | em capitalizacao, um log já lido pela marca, listado em logs_marca.json antes do novo; padrão, Bloco 8, auditoria e capitalização única Pode repetir. |
| `--mes-cobertura` | não |  | em capitalizacao, o mês da formação (AAAA-MM) da trava de cobertura (obrigatório; repetível) Pode repetir. |
| `--ultimo-mes-congelado` | não |  | em capitalizacao, com --anterior, o último mês (AAAA-MM) que fica igual à tabela vigente; tem de ser completo; padrão, o último mês completo da vigente (o preço é do último pregão do mês) |
| `--fre-capital` | não |  | em capitalizacao, com --anterior, a pasta do FRE baixada por atualizar fre-capital (com fre_baixados.json, de 2010 ao ano da última data, baixada depois dela): o capital social da parte C nas linhas novas |
| `--patrimonio` | não |  | em capitalizacao, com --anterior, o release (nome ou pasta com release.json) do patrimônio líquido da parte C nas linhas novas, com a data de conhecimento até a data da linha |
| `--sem-teste-c` | não |  | em capitalizacao, com --anterior, roda sem a parte C nas linhas novas; o manifest registra |
| `--base-inteira` | não |  | em capitalizacao, sem --anterior, aplica o erro provado, a estrutura, B e C a todos os meses da linha-base nova do FF3 (--base-capitalizacao), sem congelar nada (decisão de 07/12/2026); C pede --fre-capital e --patrimonio, ou --sem-teste-c |
| `--comparar` | não |  | em capitalizacao, com --base-inteira, a tabela vigente: diferencas_vigente.csv lista o que a base inteira muda |
| `--cotahist` | não |  | em capitalizacao, com --base-inteira, o parquet (ou os parquets) das cotações diárias do mercado à vista da B3 (COTAHIST) que cobrem todos os meses da tabela e os onze anteriores à primeira linha (a de 2010-01 olha 2009; decisão de 10/12/2026): a liquidez da classe (versionado/live/capitalizacao/liquidez_classe.json, decisão de 08/12/2026) |
| `--sem-liquidez-classe` | não |  | em capitalizacao, com --base-inteira, roda sem a regra da liquidez da classe; o manifest registra |
| `--coleta` | não |  | em ebitda-divulgado, a coleta no contrato de FORMATO_COLETA.md da 6a, como coleta_final/coleta.csv (obrigatório) |
| `--documentos` | não |  | em ebitda-divulgado, documentos_candidatos.csv, com a data de entrega de cada documento no RAD (obrigatório) |
| `--pdfs` | não |  | em ebitda-divulgado, a pasta dos PDFs baixados, procurados pelo sha256 da coleta (obrigatório; dados não confiáveis, só lidos como bytes) |
| `--revisado-em` | não |  | em ebitda-divulgado, a data (AAAA-MM-DD) em que a coleta foi fechada (obrigatório) |
| `--exercicio-nao-civil` | não |  | em ebitda-divulgado, um CSV com company_id das companhias cujo exercício não é civil: as linhas delas ficam fora, com a causa |

### `extract`

Standalone CVM/B3/Yahoo request; no research reference needed

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<request>` | sim |  | JSON source/identifiers/start/end/options |
| `--workspace` | não | `data/extractions` |  |
| `--raw-dir` | não |  | Pode repetir. |
| `--offline` | não |  |  |
| `--refresh` | não |  | New Yahoo snapshot; previous responses preserved |
| `--output` | não |  |  |
| `--format` | não | `parquet` | Opções: `csv`, `parquet`, `xlsx`. |

### `export-snapshot`

Export an existing immutable extraction snapshot without network

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<snapshot>` | sim |  |  |
| `<output>` | sim |  |  |
| `--format` | não | `parquet` | Opções: `csv`, `parquet`, `xlsx`. |

### `reported-query`

Filter reported concepts from a verified CVM snapshot; no derivation or downloads

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<snapshot>` | sim |  |  |
| `<output>` | sim |  |  |
| `--concept` | não |  | Pode repetir. |
| `--regime` | não | `both` | Opções: `both`, `consolidated`, `individual`. |
| `--format` | não | `parquet` | Opções: `csv`, `parquet`. |

### `reference`

Reconcile external XLSX; dry run by default, no downloads

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `<path>` | sim |  |  |
| `--start` | sim |  | YYYY-MM-DD |
| `--end` | sim |  | YYYY-MM-DD |
| `--selection-column` | não | `incluir_amostra_principal` |  |
| `--output` | não |  | Export local research tables to a new ZIP file |
| `--format` | não | `Parquet` | Opções: `Parquet`, `CSV internacional`, `Excel`. |
| `--versions` | não | `all` | Opções: `all`, `latest`, `as_of`. |
| `--as-of-date` | não |  |  |
| `--historical-identifiers` | não |  | External validated historical CVM aliases JSON |
| `--treated` | não |  | Include canonical analytical values, restrictions and origin lineage |
| `--raw-manifest` | não |  | Reuse validated files from a separate completed research run |
| `--documents` | não | `['ITR', 'DFP']` | Opções: `ITR`, `DFP`. |
| `--details` | não |  | Include complete task and identifier lists in JSON |
| `--from-raw` | não |  | Extract selected records from existing local ZIPs instead of the active generation |

## Geração local e interface

### `gui`

Launch Streamlit Web Graphical User Interface

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `--port` | não | `8501` | Port to run Streamlit on (default: 8501) |
| `--headless` | não |  | Run in headless mode without opening browser |

### `status`

Show infrastructure storage and database status

### `validate`

Run automated data sanity and accounting validation checks

### `rebuild-local`

Rebuild existing raw data as a verified generation, without downloading

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `--sample-only` | não |  |  |

### `update`

Run full incremental update (download, bronze, silver, gold)

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `--start-year` | não |  | Starting year |
| `--end-year` | não |  | Ending year |
| `--sample-only` | não |  | Filter COTAHIST for sample tickers only |
| `--force` | não |  | Force reprocessing |

### `download-cvm`

Download CVM open data files

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `--year` | não |  | Single year to download |
| `--start-year` | não |  | Starting year |
| `--end-year` | não |  | Ending year |
| `--force` | não |  | Force re-download |

### `download-b3`

Download B3 COTAHIST quotation files

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `--year` | não |  | Single year to download |
| `--start-year` | não |  | Starting year |
| `--end-year` | não |  | Ending year |
| `--force` | não |  | Force re-download |

### `build-financials`

Process and consolidate financial statements

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `--force` | não |  | Force reprocessing |

### `build-prices`

Process and consolidate quotation prices

| Argumento | Obrigatório | Padrão | Descrição |
|---|---|---|---|
| `--sample-only` | não |  | Filter COTAHIST for sample tickers only |
| `--force` | não |  | Force reprocessing |

### `build-fundamentals`

Build quarterly standalone and derived fundamentals
