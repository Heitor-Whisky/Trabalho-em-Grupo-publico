# Indicadores de pesquisa configuráveis

A extração genérica CVM continua exportando todas as contas disponíveis, inclusive customizadas, DMPL, DRA e DVA, com modos `all`, `latest` e `as_of`. A projeção analítica não filtra o armazenamento bruto.

O serviço `marketdata.services.advanced_research.AdvancedResearch` lê uma camada contábil canônica, um cadastro documental, seleção externa, dicionário de componentes e quebras configuradas. Reutiliza `KnowledgeQuarters`; grava partições por companhia com assinatura de entradas/código e retomada idempotente. O dicionário não é uma promessa de disponibilidade de todos os componentes.

Exemplo da execução congelada:

```powershell
$py = 'C:\Users\hcarr\anaconda3\python.exe'
& $py -B -m marketdata.services.advanced_research data/research/round9/research_config_v1.json
& $py -B -m marketdata.services.analytical_export data/research/round9/analytics/full_fundamentals.parquet data/research/round9/exportacao.parquet --company BR_CVM_005410 --start 2023-01-01 --end 2023-12-31
```

Para outro estudo, copie as configurações para uma nova execução e ajuste caminhos, seleção e contas/fonte. Não edite as referências congeladas. Regras específicas pertencem ao JSON externo; o motor não contém nomes ou tickers.

Na interface, abra **Exportação → Pesquisa: indicadores e componentes**, informe o Parquet da execução e selecione companhias, variáveis, encerramentos e formato. CSV e Parquet utilizam o mesmo serviço da CLI. Nulos, proxies, restrições e linhagem são preservados. Opcionalmente defina `MARKETDATA_ANALYTICAL_FILE` para sugerir o arquivo ao abrir a página. As opções existentes de contas contábeis e indicadores anteriores continuam disponíveis.

ROIC proxy não é ROIC operacional. FCF após Capex não é automaticamente FCFF/FCFE. A configuração da rodada9 adota dívida principal com arrendamentos e disponibilidades restritas a caixa/equivalentes; não existe ajuste histórico universal IFRS16.

Detalhamento das fórmulas e limitações: `data/research/round9/INDICATOR_DICTIONARY.md`. Resultados e comandos completos: `data/research/round9/REFERENCE_ROUND9.md`.
