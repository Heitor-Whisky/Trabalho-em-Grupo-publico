# O que a fase F lê no PC (auditoria de 24/12/2026, master c13394a)

Só leitura de código e configuração na nuvem. "Prova" é o arquivo:linha que abre o caminho. Nada aqui foi conferido no disco do PC.
Regra de uso para a limpeza: só apagar o que está na terceira tabela ("não lido, com prova"). O que está em "não sei" fica.

## 1. Lido com certeza

### Projeto (pasta do OneDrive, `data/` só local)

| Caminho | Etapa que lê | Prova |
| --- | --- | --- |
| `data/audits/v17_20261030/{basic,legacy,current}_candidate_accounts_v17[_reapresentado].parquet` (6 arquivos) | F3, preparo `rodada6_0` | `marketdata/live/update.py:433-438` (`run.anchor(name)`) |
| `data/audits/v17_20261030/` configurações e contratos que o git não guarda, e `documentary_control_rules_v8.json` | F3, preparo `rodada6_0` | `update.py:86,146-153,490-512`; `marketdata/live/vintage.py` (`insumo("v17_catalogo_controles")`) |
| `data/audits/v17_20261030/{pit,restated}/reintegrado/analytical_long.parquet` | F3, `atualizar comparar rodada6` (compara com a v17) | `update.py:1173-1189` |
| `data/audits/v17_20261030/pit/lacunas_final/celulas.parquet`, `data/exports/v17_20261030/pit_vs_reapresentado.parquet`, `data/exports/mestrado_didatico_v17_20261030/observacoes_auditadas.parquet` | publicação e leitura (`release.py`, `fundamentals/release.py`), `conferir_fase_f.py --pc` | `config/insumos.json` (`v17_lacunas`, `v17.*`); `marketdata/live/release.py` (`insumo("v17_lacunas")`) |
| `data/research/round*/**/accounting_released/*.parquet` (com os de `versionado/`, 205 arquivos exatos) | F3, preparos `rodada6_0` (controles refeitos, B1) e `rodada6` (`--versao1`); para se não forem 205 | `update.py:92,95-106,501-505,339-341` |
| `data/research/round5/research_policy_v1.json`, `delivery_manifest.json`, `included_companies.parquet` | F3, safra (`rodada6_1`) | `marketdata/live/ingest.py:25-29` (caminho embutido, fora do registro) |
| `data/raw/safras/<data nova>` e `data/raw/safras/20261124` (safra da rodada5; `cad/cad_cia_aberta.csv` também é insumo declarado da FF3) | F0/F3; a de 20261124 só se a FF3 rodar de novo ou como `--safra-guardada` | `update.py:249-262`; `config/ff3/insumos_v2_25.csv` |
| `data/raw/cvm/cad/cad_cia_aberta.csv`, `data/raw/cvm/fca/` | cadastro e FCA (`fontes cvm`, situação do FCA na data) | `marketdata/live/companies.py:24-26` (embutido) |
| `data/raw/b3/cotahist/COTAHIST_A2010.ZIP` e `_A2023.ZIP`; `data/raw/cvm/dfp/dfp_cia_aberta_2010.zip` | F1 (FF3), só se rodar de novo; F2 `--cotahist` (diário de 2010 em diante) | `config/ff3/insumos_v2_25.csv`; `marketdata/ff3/etapas/comum.py:257` |
| `data/research/round3/raw/COTAHIST_A2011..A2022, A2024, A2025.ZIP`, `dfp_cia_aberta_2011..2019.zip`, `itr_cia_aberta_2011..2019.zip` (32 arquivos) | F1 (se rodar de novo); F2 `--cotahist`; séries da B3 | `config/ff3/insumos_v2_25.csv`; `marketdata/ff3/camada/comum.py:52` |
| `data/research/cotahist_vista_v11_20261004/anos` | `fontes b3`, companhias | `config/insumos.json`; `market_sources.py`, `companies.py` |
| `data/research/cotahist_b3_20261126/` (só o manifest está no git), `data/research/eventos_b3_20261002/`, `eventos_b3_20261126/` (parte só no PC) | séries canônicas da B3 (antes da F4), prova do B7 | `config/fase_f/series_canonicas.json`; `config/mercado/bloco8_prova.json` |
| Séries da B3 antigas: `serie_b3_v15_20261024/*`, `serie_b3_recuperadas_20261003`, `serie_b3_sucessoes_v11_20261004`, `serie_b3_fictor_v11_20261004`, `serie_b3_smiles_v11_2_20261005`, `serie_b3_v12_1_20261017` (o que não foi para `versionado/insumos/formacao/series_b3`) | séries canônicas; formação (pelo `formacao.json` da rodada5_base) | `config/fase_f/series_canonicas.json` ("series"); `versionado/audits/formacao_v17_20261030/formacao_v17.json` |
| `data/live/catalogo_live.json` | toda etapa da cadeia e a publicação | `marketdata/cadeia_base/config.py:47`; `insumos.py:125` |
| `data/live/rodada5/` inteiro (`painel_fundamentos.parquet`, `documentos.parquet`, `linhagem_pit.parquet`, `linhagem_reapresentado.parquet`, `lacunas_celulas.parquet`, `empresas_*.parquet`, `assinaturas_companhias.parquet`, `curadoria_pendente.parquet`, `release.json`) | F3 `publicar rodada6 --anterior rodada5`; F4 preflight, controle-marcas, recalcular-marcas | `release.py` (`build`: `previous[...]`); `cadeia_base/config.py:55`; `camadas.py:310-312`; `recalcular_marcas.py:78-79` |
| `data/live/rodada6/` (nasce na F3) | F4 inteira, F2 `--patrimonio rodada6`, F5 | `cadeia_base/config.py:54-60` |
| `data/live/bases/viva_20261125_rodada5/` inteiro (base, `base_rodada.json`, correções, camadas copiadas) e tudo o que `base_rodada.json` cita em `inputs` | F4 preflight (sha256), configurar-base, recontar-cenarios lado a, trava, decisões | `preflight.py:61-63`; `insumos.py:128,141`; `recontar_cenarios.py:36` |
| `data/audits/rodada5_base_20261212/` (`trava_aceitar_com_motivos_proprios.json`, `formacao/comparacao.json`, `camadas/relatorio.json`) | F4 preflight (o que a cadeia anterior aprovou) | `cadeia_base/comum.py:184-190`; `rodada6.json` `recibos_anterior`, `trava_anterior` |

### `C:/motor_execucoes`

| Caminho | Etapa que lê | Prova |
| --- | --- | --- |
| `ff3_pacote_v2_25/` (rodada definitiva e8307ebf): `variantes/contemporanea/.../capitalizacao_documental.parquet`, `camada_dados/dados`, `dados`, `codigo_da_rodada.json`, `conferencia/` | F2 (`--base-capitalizacao`), controle dos eventos fora do razão, manifest da base inteira | roteiro F1/F2; `rodada6.json` `f1_ff3` |
| `fre_versoes_rad_20261207/` (declarado por PASTA, sem sha256 por arquivo), `ff3_documentos_extra_20261220/` (10), `ff3_documentos_bal2/` (7.687), `ff3_documentos_4295/` (4.295) | F1, só se a FF3 rodar de novo | `config/ff3/v2_25_pacote.json`; `config/ff3/insumos_v2_25.csv` |
| `itr_dfp_versao1_rad_20261208/` | F3, preparo `rodada6 --versao1` | `config/insumos.json` `rad_versao1.pacotes`; `update.py:342,345` |
| `fre_capital_<data nova>/` (download da F0) | F2 `--fre-capital` | roteiro F0/F2 |
| `ebitda_divulgado_<data>/catalogo_ebitda_divulgado.json` e a pasta dos PDFs que ele cita | F0, F3 preparo `rodada6_0` (`DisclosedValues.load` confere o sha256 de cada PDF) | `update.py:399-402,515-531` |
| `vivo_rodada5/pit/reintegrado/analytical_long.parquet` | F4 controle-marcas e recalcular-marcas | `camadas.py:309`; `recalcular_marcas.py:78`; `insumos.py:138` |
| `vivo_rodada5/{pit,restated}/reintegrado/partitions/*.parquet` | F3 `atribuir rodada6 --a-partir rodada5` (para se faltar: "rodada sem partições finais") | `marketdata/live/atribuicao.py:244-247` |
| `vivo_rodada5/{pit,restated}/reintegrado/integration_partitions/` (ou, se não houver, `.../regeneracao/integration_partitions/`) | F3 `atribuir` | `atribuicao.py:249`; `release.py:475-478` |
| `vivo_rodada5/configs/run_pit.json`, `run_restated.json` e a lista de documentos que cada uma cita (em geral em `vivo_rodada5/insumos/`) | F3 `atribuir` (documentos que entraram e saíram) | `atribuicao.py:92-97` |
| `vivo_rodada5/configs/*_config*.json`, `current_config_v17.json`, o dicionário e o catálogo de contas documentais que elas citam | F0 `conferir_fase_f.py --pc` (dicionário e B6) | `scripts/conferir_fase_f.py:233-285` |
| `vivo_rodada5_base/formacao/{A,B}/formacao.json`, `.../resultado/painel_formacao.parquet`, `.../resultado/manifest.json` e todo insumo que os dois `formacao.json` citam (preços, séries, CDI, fatores, capitalização vigente) | F4 preflight (sha256), configurar-formacao, comparar-formacao, passos próprios; F2 `--comparar` (a tabela que a formação leu) | `preflight.py:64,80-81`; `formacao.py:49,132`; `insumos.py:140` |
| `vivo_rodada5_base/camadas/` (`metadados.parquet`, `equivalencia_escopo_b3*.csv`, `revisoes_conhecidas_por_linha.csv`, `marcas.csv`) | F4 preflight, camadas, controle-marcas, recalcular-marcas | `camadas.py:204-236,316`; `preflight.py:66` |
| `vivo_rodada6_0/`, `vivo_rodada6_1/` (nascem na F3) | cada preparo lê as configurações e os insumos do anterior | `update.py:253,256,266-270,343,352` |
| `vivo_rodada6/`, `vivo_rodada6_base/`, `capitalizacao_rodada6/`, `mercado_rodada6/`, `<pasta dos cenários>/` (nascem na rodada) | F3 a F6 | `rodada6.json` `f4_base` |
| `rad_versoes_20261024/pacotes` (635 pacotes da lista) | F6, conferência do documento substituído | `versionado/audits/auditoria_base40_20261224` (memória do projeto; não reli o script) |
| `pesado.lock` (não apagar à mão durante trabalho) | toda etapa pesada | `cadeia_base/cli.py:76-78` |

### Fora das duas árvores

| Caminho | Etapa | Prova |
| --- | --- | --- |
| `.../CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_25/fontes/` (17.960 arquivos), `.../ff3_v2_25/insumos_corte_20261130/` (843), `ff3_v2/fontes` (80), `ff3_v2_1/fontes` (17) e `dados` (2), `ff3_v2_2/dados/continuidade_v22.parquet`, `ff3_v2_4/dados/eventos_ledger.parquet`, `ff3_v2_24/dados/quantidades_implausiveis.parquet` | F1, só se a FF3 rodar de novo | `config/ff3/insumos_v2_25.csv` (30.934 linhas, as mesmas que a rodada definitiva conferiu: `final3_insumos.log`, 30934 ok) |
| `.../Trabalho Fama 3 Fatores/ff3_v2_24/camada_dados/dados` e `variantes/contemporanea/dados` | F1 `conferir` (contra a 2.24) | `v2_25_pacote.json` `referencia`; `marketdata/ff3/executar.py:194-195,252` |

## 2. Não sei (não apagar sem conferir no PC)

| Caminho | Por quê |
| --- | --- |
| `C:/motor_execucoes/v17_20261030` | O preparo só usa o texto do caminho para trocá-lo pela pasta nova (`update.py:87,391`), mas `conferir_fase_f.py --pc` confere que ele existe (`config/insumos.json`, `v17_rodada_motor`) e marca `pendente` se faltar. Não vi leitura de arquivo dentro dele; não descartei que uma configuração da v17 cite arquivo de lá que nenhuma troca alcance. |
| `vivo_rodada5/insumos/` além do que as configurações citam | `atribuir` e o `conferir_fase_f --pc` leem o que as configurações citam; não vi a lista no PC. |
| `vivo_rodada5/{pit,restated}/regeneracao/` | Só é lido se `reintegrado/integration_partitions` não existir (`release.py:477`). Conferir no PC qual das duas pastas existe antes de apagar. |
| `C:/motor_execucoes/rodada5_base_cenarios_4` | A cadeia da rodada6 não deve lê-la, mas hoje a configuração herdada aponta para ela (ver achado A1). Só apagar depois de a `rodada6_base.json` ter `trava.pasta_dos_cenarios` própria. |
| `C:/motor_execucoes/fre_capital_20261207`, `capunica_repro_20261207` | A memória do projeto diz que são a única cópia de documentos citados por sha256 no erro provado. Não achei leitura direta na F2 (a F2 usa a pasta nova de `--fre-capital`), mas não descartei. |
| `C:/motor_execucoes/vivo_rodada4`, `vivo_rodada4_base`, `data/live/bases/viva_20261125_rodada4`, `data/live/rodada4*` | Só a cadeia da rodada5_base e a prova dela (`rodada5_base_prova.json`) os leem. A rodada6 não os cita; `formacao.json` e `base_rodada.json` da rodada5_base podem citar arquivo de lá em `inputs` (só o PC mostra). |
| `C:/motor_execucoes/ff3_pacote_v2_25_d91bc286`, `ff3_pacote_v2_25_b05ba7c6` | Não são lidas pela fase F; a memória pede para manter a d91bc286 (a lista do erro provado foi lida sobre ela, e o PR 209 a refaz sobre a definitiva). |
| PDFs do EBITDA divulgado depois do preparo | Conferidos no preparo; não verifiquei se cada processo do motor os abre de novo na rodada. |

## 3. Não lido pela fase F, com prova

| Caminho | Prova |
| --- | --- |
| `vivo_rodada5/icpc09/`, `vivo_rodada5/*/lacunas*/`, `vivo_rodada5/publicacao/` | Nenhuma etapa da F3 à F6 os abre: `atribuir` lê só `reintegrado/partitions` e `integration_partitions` (`atribuicao.py:244-249`); a cadeia lê só `pit/reintegrado` da rodada anterior (`insumos.py:137-138`); a publicação lê o release em `data/live/rodada5`, não a pasta da rodada (`release.py`, `build`). |
| `vivo_rodada5/restated/reintegrado/analytical_long.parquet` e `analytical_wide.parquet` das duas visões | Idem: a cadeia lê só o `analytical_long.parquet` da visão `pit`; `atribuir` lê as partições, não o arquivo inteiro. |
| `vivo_rodada5_base/base/` (resultado) | A base anterior é lida em `data/live/bases/viva_20261125_rodada5` (`config.py:61`), não no staging; do staging anterior só `formacao/` e `camadas/` (`config.py:63`). Ressalva: confirme que `base_rodada.json` não cita o staging em `inputs`. |

A rodada6 é inteira (`rodar rodada6 --destacado`, sem `--a-partir`): não reaproveita partições da rodada5 (`update.py:1059`, `plan_reuse` só com `--a-partir`).
