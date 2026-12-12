# Scripts da base v15.5 (28/10/2026)

A v15.5 executa as correções da revisão geral de 28/10/2026 e adota a especificação principal decidida pelo pesquisador: desde 2012, com o t agrupado por companhia e data. O relatório está no [LEIA_ME da base](../../exports/mestrado_didatico_v15_5_20261028/LEIA_ME_BASE_DIDATICA_V15_5.md).

A cadeia inteira, da formação ao selo, está em `cadeia_v15_5.json` e roda com `python scripts/rodar_entrega.py data/audits/didatico_v15_5_20261028/cadeia_v15_5.json`, com `--desde` e `--ate` para um trecho.

| Script | O que faz | Saídas |
|---|---|---|
| `gerar_config_v15_5.py` | Gera `examples/prepare_didactic_panel_v15_5.json` **achatada**: a v15.4 resolvida, sem `extends`, com caminhos relativos e as chaves novas (`inconsistent_flags` no crescimento, `source_columns_as_na` no Gretl, `collinearity_sets`, textos do dicionário) | a configuração |
| `python -m marketdata prepare-estimation ...` | Prepara a base | `data/exports/mestrado_didatico_v15_5_20261028` |
| `trava_v15_5.py` | Contra a v15.4: cada célula diferente tem uma das duas causas (beta das sucessões e crescimento irregular). Confere também limites, dicionário e cenários, e o Gretl contra a base | `trava_v15_5.json`, `celulas_alteradas_v15_5.csv` |
| `gerar_abrir_no_gretl_v15_5.py` | O gerador do Gretl da v15.3 com a pasta e o cabeçalho da v15.5; executa o `gretlcli` e confere as 23 contagens | `gretl_v15_5.{log,json}`, `abrir_no_gretl_v15_5.inp` |
| `comparar_resultados_v15_5_v15_3.py` | A estimação contra a v15.3 (o básico tem de ser idêntico), os cruzamentos de 5%, o agrupamento com p pela t de Student e o resumo fora da amostra | `comparacao_resultados_v15_5_v15_3.json`, `t_agrupamentos_principais_v15_5.csv` |
| `gerar_excel_estudo_v15_5.py` | A planilha `BASE_ESTUDO_MESTRADO_v15_5.xlsx`. Gerador próprio, congelado a partir do da v15.4: as versões seguintes editam este arquivo diretamente | a planilha |
| `selar_entrega_v15_5.py` | Confere byte a byte os manifestos da base v15.5, da formação v15.5, da estimação, da base v15.4, da capitalização v15.3 e do painel v15.1 | `selo_v15_5.json` |

Depois de escrever o LEIA_ME da base, rode o selo de novo.
