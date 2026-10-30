# Scripts da base v16.1 (29/10/2026)

A v16.1 é a v16 refeita sobre o painel contábil v16.1, em que 12 entradas antigas de equivalência individual foram estendidas da DRE
aos fluxos ([v16_1_20261029](../v16_1_20261029/LEIA_ME.md)). O relatório está no
[LEIA_ME da base](../../exports/mestrado_didatico_v16_1_20261029/LEIA_ME_BASE_DIDATICA_V16_1.md).

Os scripts são invólucros dos da v16 ([didatico_v16_20261028](../didatico_v16_20261028/LEIA_ME.md)): cada um carrega o da v16 como
módulo e troca as constantes (pastas, versão anterior, saídas). Nenhum script da v16 é editado. Os alertas de comparabilidade e as
correções de valor são os da v16, sem cópia.

**Duas formas de rodar.**

- **Cadeia inteira**, da política de escopo ao selo: `python scripts/rodar_entrega.py data/audits/didatico_v16_1_20261029/cadeia_v16_1.json`.
  `--desde copia` refaz tudo menos a política e a rodada contábil, que leva cerca de 3 horas.
- **Cadeia em sh**, que a máquina rodou nesta entrega: [cadeia_v16_1.sh](../v16_1_20261029/cadeia_v16_1.sh). Para retomar a partir de um
  passo, use `DESDE=<log do passo>`.

| Script | O que faz | Saídas |
|---|---|---|
| `_v16_1.py` | Caminhos comuns da versão e a carga dos scripts da v16 como módulo (põe `didatico_v16_20261028` no `sys.path`) | — |
| `preparar_metadados_v16_1.py` | Metadados de linhagem sobre a formação v16.1, contra os da v16: nenhuma companhia inesperada, nenhuma chave nova ou ausente | `metadados_v16_1.parquet`, `resumo_metadados_v16_1.json` |
| `revisoes_conhecidas_v16_1.py` | Revisões conhecidas e não usadas, contra as da v16 | `revisoes_conhecidas_v16_1.json`, `revisoes_conhecidas_por_linha_v16_1.csv` |
| `montar_marcas_v16_1.py` | As marcas por linha, com as mesmas chaves da v16; as marcas fixas e as de mercado não podem mudar | `marcas_v16_1.csv`, `resumo_marcas_v16_1.json` |
| `equivalencia_escopo_b3_v16_1.py` | A regra de equivalência de escopo da B3 sobre o painel v16.1 (288 equivalentes de 503 testadas; o catálogo fica com as mesmas 576 entradas da v16) | `equivalencia_escopo_b3.csv`, `equivalencia_escopo_b3_teste.csv` |
| `gerar_config_v16_1.py` | `examples/prepare_didactic_panel_v16_1.json`, a da v16 com 8 insumos trocados (painel, retornos, reserva, linhagem, marcas, regra B3, escala, amostra anterior), `method_version` `didactic-panel-16.1` e a errata do dicionário (beta_capm) | a configuração |
| `python -m marketdata prepare-estimation ...` | Prepara a base | `data/exports/mestrado_didatico_v16_1_20261029` |
| `trava_v16_1.py` | Contra a v16 (nos rótulos herdados, "v15_5" é a v16 e "v16" é a v16.1): cada linha e cada célula diferente tem causa lida fora da base; nenhuma coluna nova; `source_entry/exit_snapshot` comparados pelo caminho resolvido | `trava_v16_1.json`, `celulas_alteradas_v16_1.csv` |
| `gerar_abrir_no_gretl_v16_1.py` | O Gretl com a pasta da v16.1; executa o `gretlcli` e confere as contagens | `gretl_v16_1.{log,json}`, `abrir_no_gretl_v16_1.inp` |
| `comparar_resultados_v16_1_v16.py` | A estimação v16.1 contra a v16; a decomposição passa a ser a completa da v16.1 contra a completa da v16 | `comparacao_resultados_v16_1_v16.json`, `t_agrupamentos_principais_v16_1.csv` |
| `gerar_excel_estudo_v16_1.py` | A planilha `BASE_ESTUDO_MESTRADO_v16_1.xlsx`, gerador copiado do da v16 e editado | a planilha |
| `selar_entrega_v16_1.py` | Confere byte a byte a base, a formação, a estimação e o painel v16.1, além da base e do painel v16 e da capitalização v15.3 | `selo_v16_1.json` |

**Duas correções feitas durante a cadeia** (as tentativas estão em `../v16_1_20261029/cadeia_v16_1.tentativa*.log`):

- **Comparador do painel:** passou a procurar os 12 documentos também em `hypotheses_json` (a célula da Unipar de 2016-12 cujo
  documento só aparece na hipótese da versão sobrevivente entregue depois do corte).
- **Trava da base:** a formação v16.1 lê a série B3 da pasta da v16, e as colunas de proveniência guardam o caminho como escrito na
  configuração (`series_b3_formacao_v16.parquet` na v16, `..\formacao_v16_20261028\series_b3_formacao_v16.parquet` na v16.1). Texto
  igual conta como o mesmo arquivo; texto diferente é comparado pelo caminho resolvido a partir da pasta de cada formação.

**Errata da v16 (dicionário):** o texto de `beta_capm` da v16 cita a Méliuz entre as sucessoras da correção 5; a sucessora é a IMC
(International Meal Company). A v16.1 corrige o texto; a v16 fica como entregue.

Depois de escrever o LEIA_ME da base, rode o selo de novo.
