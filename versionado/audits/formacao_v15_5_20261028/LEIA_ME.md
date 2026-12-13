# Formação v15.5 (28/10/2026)

A formação v15.5 é a da [v15.1](../formacao_v15_1_20261026/formacao_v15_1.json) refeita com o código corrigido na revisão geral de 28/10/2026 e com a [capitalização v15.3](../../research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md), que a formação v15.3 aplicava depois. A base v15.5 lê esta formação; o relatório está no [LEIA_ME da base](../../exports/mestrado_didatico_v15_5_20261028/LEIA_ME_BASE_DIDATICA_V15_5.md).

| Script | O que faz |
|---|---|
| `preparar_formacao_v15_5.py` | Gera `formacao_v15_5.json` a partir da v15.1. Muda a capitalização para a v15.3 e liga `market_signals.signal_successions_single_month` (o mês do sucessor que atravessa a data da sucessão sai da série do beta) e `event_corrections.chain_same_bar_rules` (o momento encadeado com as regras do momento) |
| `python -m marketdata formation formacao_v15_5.json` | Refaz a formação em `resultado/` |
| `trava_formacao_v15_5.py` | Confere o painel contra o da formação v15.3: mudam só o beta e os retornos ajustados por fatores de 28 linhas de 2 companhias, ELPL3 e PCAR3. As demais saídas são iguais às da v15.1 (`trava_formacao_v15_5.json`, `linhas_alteradas_formacao_v15_5.csv`) |
| `gerar_variantes_v15_5.py` | Variantes de limiar de 3 e 10 pp, pelo gerador da v15 (`variantes/`) |
| `conferir_variantes_v15_5.py` | Confere as variantes contra as da v15.1: o mesmo beta corrigido e o valor de mercado das 39 linhas da capitalização v15.3, que faltava nas variantes da v15.1 (`conferencia_variantes_v15_5.json`) |

Os Parquet de `resultado/` (o painel, os retornos e as demonstrações anteriores) entram no git desde a v15.5, para que um clone refaça a base. Os das variantes ficam só na máquina.
