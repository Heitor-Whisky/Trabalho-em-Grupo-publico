# Indicadores de pesquisa configuráveis

A extração genérica CVM continua exportando todas as contas disponíveis, inclusive customizadas, DMPL, DRA e DVA, com modos `all`, `latest` e `as_of`. A projeção analítica não filtra o armazenamento bruto.

O serviço `marketdata.services.advanced_research.AdvancedResearch` lê uma camada contábil canônica, um cadastro documental, seleção externa, dicionário de componentes e quebras configuradas. Reutiliza `KnowledgeQuarters`; grava partições por companhia com assinatura de entradas/código e retomada idempotente. O dicionário não é uma promessa de disponibilidade de todos os componentes.

Execução isolada, com uma configuração própria:

```powershell
$py = 'C:/Users/hcarr/anaconda3/envs/P314/python.exe'
& $py -B -m marketdata.services.advanced_research CAMINHO_CONFIG.json
& $py -B -m marketdata.services.advanced_research CAMINHO_CONFIG.json --companies ID_INTERNO
& $py -B -m marketdata.services.analytical_export ENTRADA.parquet SAIDA.parquet --company BR_CVM_005410 --start 2023-01-01 --end 2023-12-31
```

Sem `--companies`, os fundamentos ficam em `full_fundamentals.parquet` na pasta `output` da configuração; com `--companies`, em `pilot_fundamentals.parquet`. Na regeneração completa, o serviço é a etapa de motor `advanced` (ver [DOCUMENTED_DELIVERY.md](DOCUMENTED_DELIVERY.md)). A configuração vigente dessa etapa é `data/audits/v15_20261024/legacy_config_v15.json`, chamada por `data/audits/v15_20261024/configs/run_pit_v15.json`; a camada integrada correspondente da v14.1, que `analytical_export` lê, é `data/audits/v14_1_20261019/pit/reintegrado/analytical_long.parquet`.

Para outro estudo, copie as configurações para uma nova execução e ajuste caminhos, seleção e contas/fonte. Não edite as configurações de uma entrega. Regras específicas pertencem ao JSON externo; o motor não contém nomes ou tickers.

Na interface, abra **Ferramentas da pesquisa → Exportação de dados → Pesquisa: indicadores e componentes**, informe o Parquet da execução e selecione companhias, variáveis, encerramentos e formato. CSV e Parquet utilizam o mesmo serviço da CLI. Nulos, proxies, restrições e linhagem são preservados. Opcionalmente defina `MARKETDATA_ANALYTICAL_FILE` para sugerir o arquivo ao abrir a página. As opções de contas contábeis e indicadores da mesma página continuam disponíveis.

ROIC proxy não é ROIC operacional. FCF após Capex não é automaticamente FCFF/FCFE. A dívida principal é escolhida no dicionário por `principal_debt_variant` (`with_leases` ou `without_leases`); o dicionário vigente adota `with_leases`. As disponibilidades elegíveis são o caixa e equivalentes; uma subconta cuja descrição contenha uma das palavras de `restricted_cash_words` (restrito, vinculado, bloqueado) torna o valor indisponível até a revisão da composição. Não existe ajuste histórico universal IFRS16.
