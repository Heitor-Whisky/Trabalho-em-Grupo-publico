# Formação v16.2 (30/10/2026)

A formação da v16.1 refeita sobre o painel contábil v16.2 (`data/exports/v16_2_20261030`), com as mesmas chaves, a mesma série B3 e os
mesmos insumos de mercado. Muda só o que vem do painel: as 7 entradas de equivalência estendidas aos fluxos e a entrada nova da Raia
Drogasil ([v16_2_20261030](../v16_2_20261030/LEIA_ME.md)).

| Passo | Script | Resultado |
|---|---|---|
| Configuração | [preparar_formacao_v16_2.py](preparar_formacao_v16_2.py) | `formacao_v16_2.json`: a de [formacao_v16_1](../formacao_v16_1_20261029/LEIA_ME.md) com os caminhos rebaseados e o painel trocado; a série B3 continua lida da pasta da v16 (`../formacao_v16_20261028/series_b3_formacao_v16.parquet`) |
| Formação | `python -m marketdata formation data/audits/formacao_v16_2_20261030/formacao_v16_2.json` | `resultado/`: 61 datas, 18.629 linhas de 429 companhias |
| Variantes | [gerar_variantes_v16_2.py](gerar_variantes_v16_2.py) | `variantes/limiar_3pp` e `variantes/limiar_10pp` |
| Trava | [trava_formacao_v16_2.py](trava_formacao_v16_2.py) | `trava_formacao_v16_2.json` e `linhas_alteradas_formacao_v16_2.csv` |

## Trava contra a formação v16.1

É a trava da v16 com as constantes trocadas (nos rótulos herdados da saída, "v15_5" é a v16.1 e "v16" é a v16.2), sem companhia nova
nem sucessão nova, e falha com qualquer linha nova.

- **Painel da formação:** as mesmas 18.629 linhas, colunas e tipos. As 37.506 células alteradas têm todas a causa `contabil` (linha com
  célula alterada no painel): 37.258 são as duas colunas da política de escopo e 248 são do fluxo de caixa operacional, das variáveis
  que dependem dele e das contagens de lacunas internas.
- **Demonstrações anteriores:** idem, 17.806 linhas e 35.860 células.
- **Retornos, calendário, datas, candidatos de liquidez, correções de retorno e seleção de instrumentos:** passam na trava.
- **Variantes de limiar:** como o painel da formação.
