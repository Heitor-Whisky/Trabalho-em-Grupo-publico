# Scripts da base v16 (29/10/2026)

A v16 é a entrega única do plano v16. Ela traz:

- a Rumo Logística (BR_CVM_023450) no painel contábil;
- as correções contábeis da Fase 1, entre elas o achado dos comparativos zerados;
- a estimação pelo módulo `marketdata/estimation`, com o bootstrap selvagem também nos efeitos fixos.

O relatório está no [LEIA_ME da base](../../exports/mestrado_didatico_v16_20261028/LEIA_ME_BASE_DIDATICA_V16.md).

**Duas formas de rodar.**

- **Cadeia inteira**, da rodada contábil ao selo: `python scripts/rodar_entrega.py data/audits/didatico_v16_20261028/cadeia_v16.json`. Use `--desde` e `--ate` para rodar só um trecho; `--desde universo` refaz tudo menos a rodada contábil, que leva cerca de 3 horas.
- **Cadeia em sh**, que a máquina rodou nesta entrega: [cadeia_v16.sh](../v16_20261028/cadeia_v16.sh). Para retomar a partir de um passo, use `DESDE=<log do passo>`.

| Script | O que faz | Saídas |
|---|---|---|
| `_v16.py` | Caminhos comuns da versão (rodada contábil, painel, formação), a companhia nova, a data do cancelamento do registro dela e a carga dos scripts das versões anteriores como módulo | — |
| `preparar_metadados_v16.py` | Roda o procedimento de metadados da v15 sobre a formação v16 e aceita só a Rumo Logística como companhia nova: nenhuma chave some, e as chaves novas são só as dela | `metadados_v16.parquet`, `resumo_metadados_v16.json` |
| `revisoes_conhecidas_v16.py` | Revisões conhecidas e não usadas, por linha | `revisoes_conhecidas_v16.json`, `revisoes_conhecidas_por_linha_v16.csv` |
| `montar_marcas_v16.py` | Refaz as camadas v15 → v15.2 → v15.3 das marcas (sobre os insumos da v15.5, reproduz as marcas v15.3 byte a byte). Marca `janela_apos_cancelamento_registro` nas formações da Rumo Logística depois de 19/12/2016 | `marcas_v16.csv`, `resumo_marcas_v16.json` |
| `equivalencia_escopo_b3_v16.py` | A regra de equivalência de escopo da B3 (sobre os insumos da v15.1, reproduz o catálogo da v15.1) | `equivalencia_escopo_b3.csv` |
| `alertas_comparabilidade_v16.py` | Os alertas de comparabilidade, com o espelho da Cosan Logística para a Rumo Logística, conferido pela regra escrita `event_breaks` | `alertas_comparabilidade_v16.csv` |
| `correcoes_valor_v16.py` | As correções de valor da base: giro do ativo da Padtec em 2016-12; FCO TTM e FCO/ativo da RJ Capital em 2013-03 (NA) | `correcoes_valor_v16.csv` |
| `gerar_config_v16.py` | `examples/prepare_didactic_panel_v16.json`, achatada a partir da v15.5, com `new_v16`, a amostra `sem_novas_v16` e os 3 pares de maturação | a configuração |
| `python -m marketdata prepare-estimation ...` | Prepara a base | `data/exports/mestrado_didatico_v16_20261028` |
| `trava_v16.py` | Contra a v15.5: cada linha nova ou retirada e cada célula diferente tem uma causa lida fora da base. As causas de linha são `rumo`, `contabil`, `correcao_valor` e `selecao_previa`. No CSV das células, as causas são `contabil_ou_correcao`, `selecao_previa`, `limites_por_data`, `historico_da_companhia`, `renumeracao` e `proveniencia_serie_b3`. Confere também os limites, o dicionário, os cenários e o Gretl | `trava_v16.json`, `celulas_alteradas_v16.csv` |
| `gerar_abrir_no_gretl_v16.py` | O gerador do Gretl da v15.5 com a pasta da v16. Executa o `gretlcli` e confere as contagens | `gretl_v16.{log,json}`, `abrir_no_gretl_v16.inp` |
| `comparar_resultados_v16_v15_5.py` | A estimação contra a v15.5: mudanças de t, cruzamentos de 5%, agrupamentos e resumo fora da amostra. Compara também a amostra sem a Rumo com a completa da v15.5 | `comparacao_resultados_v16_v15_5.json`, `t_agrupamentos_principais_v16.csv` |
| `gerar_excel_estudo_v16.py` | A planilha `BASE_ESTUDO_MESTRADO_v16.xlsx`. Gerador próprio, copiado do da v15.5 e editado | a planilha |
| `selar_entrega_v16.py` | Confere byte a byte os manifestos da base, da formação, da estimação e do painel v16, além da base v15.5, do painel v15.1 e da capitalização v15.3 | `selo_v16.json` |

**Como `contabil` e `proveniencia_serie_b3` são separadas na trava.**

- **Colunas de política de escopo** (`scope_policy_version`, `scope_policy_sha256`): mudam em todas as linhas, porque a política de escopo da v16 tem outro sha. Uma linha só conta como mudança contábil quando outra coluna também muda ou quando a demonstração escolhida é outra.
- **Proveniência da série B3** (snapshot e sha256 do gráfico de entrada e de saída): muda porque o arquivo de séries v16 é o da v15 com a RUMO3.B3 acrescentada. A trava da formação confere que o arquivo v16 sem a RUMO3.B3 é igual ao da v15.

Depois de escrever o LEIA_ME da base, rode o selo de novo.
