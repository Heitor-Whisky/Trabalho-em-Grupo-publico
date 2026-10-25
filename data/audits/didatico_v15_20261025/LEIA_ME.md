# Base didática v15: scripts da cadeia

A base v15 substitui a v14.1 e é a amostra principal do estudo. As regras de seleção são as da [v14.1](../../exports/mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md). Mudam os insumos:
- o painel contábil v15 (`data/exports/v15_20261024`), com as versões originais do RAD no PIT, a curadoria documental e as regras B1–B11;
- a formação v15 (`data/audits/formacao_v15_20261024/resultado`), com as séries B3 v15 e a capitalização da Azul.

Por decisão do pesquisador, saem o cenário dos critérios anteriores e o seletor de amostra da interface. Não há configuração, entrega nem estimação desse cenário.

- Configuração: [prepare_didactic_panel_v15.json](../../../examples/prepare_didactic_panel_v15.json), que herda da v14.1.
- Saída: `data/exports/mestrado_didatico_v15_20261025`.

## Scripts

| Script | O que faz | Saídas |
|---|---|---|
| [preparar_metadados_v15.py](preparar_metadados_v15.py) | Linhagem das regressoras a partir do PIT v15 (`data/audits/v15_20261024/pit/reintegrado`). A trava contra `metadados_v14_1.parquet` aceita chaves ausentes, novas e alteradas só nas companhias de `allowed_changes` do release-panel v15. | `metadados_v15.parquet`, `resumo_metadados_v15.json` |
| [montar_marcas_v15.py](montar_marcas_v15.py) | As marcas da v14.1, refeitas sobre a formação e o PIT v15, mais as marcas da Azul descritas em [marcas_pendentes_v15.md](../../research/ff3_capitalizacao_v15_20261024/marcas_pendentes_v15.md): `capitalizacao_direitos_economicos` (por OU lógico) e a coluna nova `capitalizacao_quantidade_documental`. Falha se as chaves do CSV v15 não acharem exatamente as 2 linhas da Azul. | `marcas_v15.csv`, `resumo_marcas_v15.json` |
| [gerar_config_v15.py](gerar_config_v15.py) | Gera a configuração com os insumos v15 e os documentos do painel v15. Tira o cenário `criterios_anteriores` e acrescenta `sem_capitalizacao_quantidade_documental`, com a entrada do dicionário e o nome `cap_qtd_doc` no Gretl. | `examples/prepare_didactic_panel_v15.json` |
| [historico_v15.py](historico_v15.py) | Compara três medidas de histórico: tempo de listagem, histórico disponível na formação e observações finais. Lista também as companhias novas em relação à v13 e à v14.1. | `historico_por_companhia_v15.csv`, `historico_resumo_v15.json` |
| [trava_v15.py](trava_v15.py) | Relatório de mudanças contra a v14.1: as linhas que entram e saem, cada uma com a primeira exclusão na entrega em que não está, e as células alteradas por coluna. Falha só por chave duplicada ou nula, ou por coluna da v14.1 ausente. | `trava_v15.json`, `trava_v15_diferencas.csv`, `trava_v15_linhas.csv` |
| [gerar_abrir_no_gretl_v15.py](gerar_abrir_no_gretl_v15.py) | Parte do script do Gretl da v14.1 e troca o cabeçalho pelo da v15 e acrescenta a marca `cap_qtd_doc`. | `abrir_no_gretl_v15.inp` e `abrir_no_gretl.inp` na entrega |
| [montar_gerador_excel_v15.py](montar_gerador_excel_v15.py) | Gera `gerar_excel_estudo_v15.py` a partir do gerador da v14.1, por substituições conferidas: cada trecho tem de aparecer uma única vez. | `gerar_excel_estudo_v15.py` |
| `gerar_excel_estudo_v15.py` | Monta a planilha do estudo, sem o cenário conjunto. | `BASE_ESTUDO_MESTRADO_v15.xlsx` na raiz |

A estimação está em [estimacao_v15_20261025](../estimacao_v15_20261025/LEIA_ME.md).

## Como rodar (da raiz, ambiente P314)

```
sh data/audits/didatico_v15_20261025/rodar_base_v15.sh
```

O [rodar_base_v15.sh](rodar_base_v15.sh) exporta `PYTHONUTF8=1` e `MKL_THREADING_LAYER=sequential`. Antes de começar, confere se os insumos v15 existem. Depois roda os passos na ordem abaixo e para no primeiro erro. Cada passo grava o seu log.

1. metadados;
2. marcas;
3. configuração;
4. `python -m marketdata prepare-estimation examples/prepare_didactic_panel_v15.json`;
5. histórico;
6. trava;
7. estimação;
8. mesmas observações;
9. Gretl;
10. montagem do gerador da planilha;
11. planilha.
