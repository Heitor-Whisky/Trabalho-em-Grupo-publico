# Scripts da base v16.2 (30/10/2026)

A v16.2 é a v16.1 refeita sobre o painel contábil v16.2, em que mais 7 entradas antigas de equivalência individual foram estendidas da
DRE aos fluxos e o ITR 1T16 da Raia Drogasil ganhou entrada nova ([v16_2_20261030](../v16_2_20261030/LEIA_ME.md)). O relatório está no
[LEIA_ME da base](../../exports/mestrado_didatico_v16_2_20261030/LEIA_ME_BASE_DIDATICA_V16_2.md).

Os scripts são invólucros dos da v16 ([didatico_v16_20261028](../didatico_v16_20261028/LEIA_ME.md)), derivados dos da v16.1 por
substituição de texto conferida: cada um carrega o da v16 como módulo e troca as constantes (pastas, versão anterior, saídas). Nenhum
script da v16 ou da v16.1 é editado. Os alertas de comparabilidade e as correções de valor são os da v16, sem cópia.

**Duas formas de rodar.**

- **Cadeia inteira**, da política de escopo ao selo: `python scripts/rodar_entrega.py data/audits/didatico_v16_2_20261030/cadeia_v16_2.json`.
  `--desde copia` refaz tudo menos a política e a rodada contábil, que leva cerca de 2 horas e meia.
- **Cadeia em sh**, que a máquina rodou nesta entrega: [cadeia_v16_2.sh](../v16_2_20261030/cadeia_v16_2.sh). Para retomar a partir de um
  passo, use `DESDE=<log do passo>`.

| Script | O que faz | Saídas |
|---|---|---|
| `_v16_2.py` | Caminhos comuns da versão e a carga dos scripts da v16 como módulo (põe `didatico_v16_20261028` no `sys.path`) | — |
| `preparar_metadados_v16_2.py` | Metadados de linhagem sobre a formação v16.2, contra os da v16.1: nenhuma companhia inesperada, nenhuma chave nova ou ausente; 14 chaves alteradas | `metadados_v16_2.parquet`, `resumo_metadados_v16_2.json` |
| `revisoes_conhecidas_v16_2.py` | Revisões conhecidas e não usadas, contra as da v16.1: as mesmas 524 linhas marcadas | `revisoes_conhecidas_v16_2.json`, `revisoes_conhecidas_por_linha_v16_2.csv` |
| `montar_marcas_v16_2.py` | As marcas por linha, com as mesmas chaves da v16.1; as marcas fixas e as de mercado não podem mudar | `marcas_v16_2.csv`, `resumo_marcas_v16_2.json` |
| `equivalencia_escopo_b3_v16_2.py` | A regra de equivalência de escopo da B3 sobre o painel v16.2 (288 equivalentes de 503 testadas; o catálogo fica com as mesmas 576 entradas) | `equivalencia_escopo_b3.csv`, `equivalencia_escopo_b3_teste.csv` |
| `gerar_config_v16_2.py` | `examples/prepare_didactic_panel_v16_2.json`, a da v16.1 com 8 insumos trocados e `method_version` `didactic-panel-16.2` | a configuração |
| `python -m marketdata prepare-estimation ...` | Prepara a base | `data/exports/mestrado_didatico_v16_2_20261030` |
| `trava_v16_2.py` | Contra a v16.1 (nos rótulos herdados, "v15_5" é a v16.1 e "v16" é a v16.2): cada linha e cada célula diferente tem causa lida fora da base; nenhuma coluna nova; dicionário sem mudança | `trava_v16_2.json`, `celulas_alteradas_v16_2.csv` |
| `gerar_abrir_no_gretl_v16_2.py` | O Gretl com a pasta da v16.2; executa o `gretlcli` e confere as contagens | `gretl_v16_2.{log,json}`, `abrir_no_gretl_v16_2.inp` |
| `comparar_resultados_v16_2_v16_1.py` | A estimação v16.2 contra a v16.1; a decomposição passa a ser a completa da v16.2 contra a completa da v16.1 | `comparacao_resultados_v16_2_v16_1.json`, `t_agrupamentos_principais_v16_2.csv` |
| `gerar_excel_estudo_v16_2.py` | A planilha `BASE_ESTUDO_MESTRADO_v16_2.xlsx`, gerador copiado do da v16.1 e editado | a planilha |
| `selar_entrega_v16_2.py` | Confere byte a byte a base, a formação, a estimação e o painel v16.2, além da base e do painel v16.1 e da capitalização v15.3 | `selo_v16_2.json` |

**Leitura do log da trava.** `trava_v16_2.log` tem duas linhas. A primeira, com `tudo_ok` falso, é da trava da v16, que exige `new_v16`
como coluna nova; a segunda é a do invólucro, que refaz o veredito exigindo nenhuma coluna nova, e é a que vale. A v16.1 tem o mesmo
padrão. `correcao_valor: 2` em `linhas_com_causa` são as duas correções fixas da v16 (Padtec e RJ Capital), que não mudam nesta versão.

**Correção depois da cadeia.** A primeira planilha saiu com a data da v16.1 (29/10/2026) e "20 entradas estendidas" na Apresentação (são
19 estendidas e 1 nova). O gerador foi corrigido, a planilha refeita e o selo rodado de novo. A cadeia não falhou em nenhum passo.

Depois de escrever o LEIA_ME da base, rode o selo de novo.
