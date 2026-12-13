# Base didática v15.1: scripts da cadeia

A base v15.1 usa as regras de seleção, as marcas, os cenários e a estimação da [v15](../didatico_v15_20261025/LEIA_ME.md). Mudam os insumos:
- o painel contábil v15.1 (`data/exports/v15_1_20261026`), sem as versões do RAD que não podem ser a informação de uma formação;
- a formação v15.1 (`data/audits/formacao_v15_1_20261026/resultado`), com o corte estrito dos sinais de mercado (`known_at_rolled_exit` falso).

A configuração é [prepare_didactic_panel_v15_1.json](../../../examples/prepare_didactic_panel_v15_1.json), que herda da v15. A saída vai para `data/exports/mestrado_didatico_v15_1_20261026`, e a comparação com a v15 está no [LEIA_ME da base](../../exports/mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md).

## Scripts da cadeia ([rodar_base_v15_1.sh](rodar_base_v15_1.sh), na ordem)

| Script | O que faz | Saídas |
|---|---|---|
| [preparar_metadados_v15_1.py](preparar_metadados_v15_1.py), [montar_marcas_v15_1.py](montar_marcas_v15_1.py), [equivalencia_escopo_b3_v15_1.py](equivalencia_escopo_b3_v15_1.py) | Fazem a linhagem das regressoras, as marcas e o catálogo B3 sobre o PIT e a formação v15.1. Usam os scripts da v15 por importação ([_v15.py](_v15.py)) | `metadados_v15_1.parquet`, `marcas_v15_1.csv`, `equivalencia_escopo_b3*.csv` |
| [gerar_config_v15_1.py](gerar_config_v15_1.py) | Gera a configuração da preparação | `examples/prepare_didactic_panel_v15_1.json` |
| [rastreabilidade_documental_v15_1.py](rastreabilidade_documental_v15_1.py) | Procura cada documento citado na linhagem no inventário ou no catálogo documental revisado, conferido com o pacote do RAD | `rastreabilidade_documental_v15_1.json`, `documentos_complementares_v15_1.csv` |
| [trava_v15_1.py](trava_v15_1.py) | Relatório de mudanças contra a v15 e validação das quatro colunas novas da v15. Falha só por problema estrutural | `trava_v15_1.json`, `trava_v15_1_diferencas.csv`, `trava_v15_1_linhas.csv` |
| [cobertura_v15_1.py](cobertura_v15_1.py) | Cobertura de 2011, companhias por observações finais e as três medidas de histórico | `cobertura_v15_1.json`, `cobertura_por_formacao_v15_1.csv`, `historico_por_companhia_v15_1.csv` |
| [recontar_lacunas_v15_1.py](recontar_lacunas_v15_1.py) | Recontagem das três camadas de lacunas na v14.1, na v15 e na v15.1 | `recontagem_camada_{1,2,3}_v15_1.csv` |
| [gerar_abrir_no_gretl_v15_1.py](gerar_abrir_no_gretl_v15_1.py) | Gera o script do Gretl, roda o `gretlcli` em lote e confere as contagens com a base | `abrir_no_gretl.inp` na entrega, `gretl_v15_1.{log,json}` |
| [montar_gerador_excel_v15_1.py](montar_gerador_excel_v15_1.py) e `gerar_excel_estudo_v15_1.py` | Montam a planilha do estudo | `BASE_ESTUDO_MESTRADO_v15_1.xlsx` na raiz |
| [selar_entrega_v15_1.py](selar_entrega_v15_1.py) | Último passo: confere byte a byte os manifestos da base e do painel e registra o sha256 dos arquivos posteriores ao manifesto | `selo_v15_1.json` |

## Comparação com a v15 e com a auditoria (depois da cadeia)

| Script | O que faz | Saídas |
|---|---|---|
| [corte_estrito_128_v15_1.py](corte_estrito_128_v15_1.py) | Confere as 128 observações do corte temporal, célula a célula, contra o valor com o corte estrito da auditoria | `corte_estrito_128_v15_1.{csv,json}` |
| [comparar_resultados_v15_1_v15.py](comparar_resultados_v15_1_v15.py) | Compara linhas, limites de winsorização, coeficientes (sinal e significância) e R² fora da amostra | `comparacao_resultados_v15_1_v15.json`, `comparacao_coeficientes_v15_1_v15.csv`, `comparacao_limites_winsorizacao_v15_1_v15.csv` |
| [conferir_manifesto_v15.py](conferir_manifesto_v15.py) | Confere de novo os manifestos da v15 depois do `.gitattributes` | `manifesto_v15_conferido.json` |

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

```
sh data/audits/didatico_v15_1_20261026/rodar_base_v15_1.sh
```

A preparação recusa uma entrega existente: afaste a pasta antes de rodar de novo. Depois de escrever o LEIA_ME da entrega, rode o selo de novo.
