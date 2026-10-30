# Formação v16.1 (29/10/2026)

A formação da v16 refeita sobre o painel contábil v16.1 (`data/exports/v16_1_20261029`), com as mesmas chaves, a mesma série B3 e os
mesmos insumos de mercado. Muda só o que vem do painel: as 12 entradas de equivalência estendidas aos fluxos
([v16_1_20261029](../v16_1_20261029/LEIA_ME.md)).

| Passo | Script | Resultado |
|---|---|---|
| Configuração | [preparar_formacao_v16_1.py](preparar_formacao_v16_1.py) | `formacao_v16_1.json`: a de [formacao_v16](../formacao_v16_20261028/LEIA_ME.md) com os caminhos rebaseados e o painel trocado; a série B3 é lida da pasta da v16 (`../formacao_v16_20261028/series_b3_formacao_v16.parquet`) |
| Formação | `python -m marketdata formation data/audits/formacao_v16_1_20261029/formacao_v16_1.json` | `resultado/`: 61 datas, 18.629 linhas de 429 companhias |
| Variantes | [gerar_variantes_v16_1.py](gerar_variantes_v16_1.py) | `variantes/limiar_3pp` e `variantes/limiar_10pp` |
| Trava | [trava_formacao_v16_1.py](trava_formacao_v16_1.py) | `trava_formacao_v16_1.json` e `linhas_alteradas_formacao_v16_1.csv` |

## Trava contra a formação v16

É a trava da v16 com as constantes trocadas (nos rótulos herdados da saída, "v15_5" é a v16 e "v16" é a v16.1), sem companhia nova
nem sucessão nova, e falha com qualquer linha nova.

- **Painel da formação:** as mesmas 18.629 linhas, colunas e tipos. As 37.524 células alteradas têm todas a causa `contabil` (linha com
  célula alterada no painel): 37.258 são as duas colunas da política de escopo e 266 são do fluxo de caixa operacional, das variáveis
  que dependem dele e das contagens de lacunas internas.
- **Demonstrações anteriores:** idem, 17.806 linhas.
- **Retornos, calendário, datas, candidatos de liquidez, correções de retorno e seleção de instrumentos:** idênticos. Nos retornos, a
  proveniência da série B3 de 2.551 linhas guarda o caminho do mesmo arquivo da v16 (sha256 `9c691f2af042…`), lido de outra pasta.
- **Variantes de limiar:** como o painel da formação.
