# Base didática v15.3: scripts da cadeia

A v15.3 é a base v15.2 com a escala do valor de mercado corrigida. Ela responde à auditoria da base v15.2 de 27/10/2026, que achou 8 linhas com a quantidade de ações lida em unidades quando o documento estava em milhares (ou 100 vezes fora). A causa e a regra estão no [LEIA_ME da capitalização v15.3](../../research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md).

Na base, mudam só:

- o valor de mercado, o `ln_me`, o `bm` e a marca `capitalizacao_corrigida` de 8 linhas, que estão fora do conjunto mercado;
- o `bm_winsor` e o `bm_winsor_w25` das datas com linha da formação alterada, porque os limites de winsorização são por data e sobre a população elegível da formação, que inclui linhas fora da base.

Nenhuma linha, regra, filtro ou coluna muda. A estimação acrescenta o t agrupado por data e por companhia e data (ver [estimacao_v15_3](../estimacao_v15_3_20261027/LEIA_ME.md)), e o portão de qualidade ganha a checagem `escala_valor_mercado`.

A configuração é [prepare_didactic_panel_v15_3.json](../../../examples/prepare_didactic_panel_v15_3.json), que herda da v15.2. A saída vai para `data/exports/mestrado_didatico_v15_3_20261027`.

## Scripts ([rodar_base_v15_3.sh](rodar_base_v15_3.sh), na ordem)

| Script | O que faz | Saídas |
|---|---|---|
| [corrigir.py](../../research/ff3_capitalizacao_v15_3_20261027/corrigir.py) | Corrige a capitalização (já vem no repositório; idempotente) | `data/research/ff3_capitalizacao_v15_3_20261027` |
| [formacao_v15_3.py](../formacao_v15_3_20261027/formacao_v15_3.py) | Troca o valor de mercado do painel da formação v15.1 pelo da capitalização v15.3, com travas | `data/audits/formacao_v15_3_20261027/resultado` |
| [montar_marcas_v15_3.py](montar_marcas_v15_3.py) | Marca `capitalizacao_corrigida` nas linhas dos meses corrigidos (39 da tabela de marcas, 8 na base) | `marcas_v15_3.csv`, `resumo_marcas_v15_3.json` |
| [gerar_config_v15_3.py](gerar_config_v15_3.py) | Gera a configuração: o painel da formação v15.3, as marcas, o dicionário de `market_value`, `ln_me`, `bm` e `capitalizacao_corrigida` e o texto do cenário `sem_capitalizacao_corrigida` | `examples/prepare_didactic_panel_v15_3.json` |
| [trava_v15_3.py](trava_v15_3.py) | Confere, contra a v15.2, que só muda o que a correção explica. Nas 8 linhas, cada coluna muda pelo fator exato; o `bm_winsor` muda só nas datas afetadas; o dicionário muda só nas quatro entradas, e os cenários só em `sem_capitalizacao_corrigida`, com 8 linhas a menos. O portão de qualidade não pode achar nenhuma quebra de escala. Falha com qualquer outra diferença | `trava_v15_3.json` |
| [gerar_abrir_no_gretl_v15_3.py](gerar_abrir_no_gretl_v15_3.py) | Faz o script do Gretl (o da v15.2, mais a conferência da escala do valor de mercado), roda o `gretlcli` e confere as contagens | `abrir_no_gretl.inp` e `calendario_gretl.csv` na entrega, `gretl_v15_3.{log,json}` |
| [comparar_resultados_v15_3_v15_2.py](comparar_resultados_v15_3_v15_2.py) | Confere que os conjuntos básico e ampliado e o número de observações reproduzem a v15.2, registra quanto o conjunto mercado muda e resume os t por agrupamento e o fora da amostra | `comparacao_resultados_v15_3_v15_2.json`, `t_agrupamentos_principais_v15_3.csv` |
| [montar_gerador_excel_v15_3.py](montar_gerador_excel_v15_3.py) e `gerar_excel_estudo_v15_3.py` | Montam a planilha do estudo, com a tabela dos t por agrupamento na aba Resultados | `BASE_ESTUDO_MESTRADO_v15_3.xlsx` na raiz |
| [selar_entrega_v15_3.py](selar_entrega_v15_3.py) | Último passo: confere byte a byte os manifestos da base v15.3, da formação v15.3, da capitalização v15.3 e do painel v15.1 | `selo_v15_3.json` |

As análises de período (desde 2012), de companhias com poucas observações e da convenção das revisões continuam as da [v15.2](../didatico_v15_2_20261026/LEIA_ME.md): a v15.3 não muda linhas nem valores contábeis.

## Como rodar (da raiz, ambiente P314)

```
sh data/audits/didatico_v15_3_20261027/rodar_base_v15_3.sh
```

Também aceita `ate_estimacao`, `depois_da_estimacao` ou `desde_a_estimacao` (com a entrega já preparada e travada, roda da estimação ao selo). Depois de escrever o LEIA_ME da entrega, rode o selo de novo.

## Como foi testado antes da rodada no Windows

O painel da formação v15.1 e parte dos insumos da base só existem no Windows. No Linux, a trava e a comparação foram exercitadas com uma v15.3 simulada (a base v15.2 com as 8 linhas corrigidas e um limite de `bm` alterado). A trava aceitou a correção esperada e recusou três erros: um limite de outra data, um `ln_me` alterado fora das 8 linhas e um fator de escala errado. A comparação recusou uma mudança no conjunto básico.
