# Base didática v15.2: scripts da cadeia

A v15.2 é uma entrega da base sobre o painel e a formação da v15.1, sem mudança de regra, linha ou valor. Ela responde à [auditoria independente da v15.1](../auditoria_independente_v15_1_20261026/RELATORIO_AUDITORIA_V15_1.md). O que mudou, os números e a errata da v15.1 estão no [LEIA_ME da base](../../exports/mestrado_didatico_v15_2_20261026/LEIA_ME_BASE_DIDATICA_V15_2.md).

A configuração é [prepare_didactic_panel_v15_2.json](../../../examples/prepare_didactic_panel_v15_2.json), que herda da v15.1. A saída vai para `data/exports/mestrado_didatico_v15_2_20261026`.

## Scripts ([rodar_base_v15_2.sh](rodar_base_v15_2.sh), na ordem)

| Script | O que faz | Saídas |
|---|---|---|
| [revisoes_conhecidas_v15_2.py](revisoes_conhecidas_v15_2.py) | Por linha da formação, marca as regressoras contábeis que usam um trimestre de versão já revisada antes da formação. Classifica os 226 pares da auditoria em erro comprovado ou escolha metodológica | `revisoes_conhecidas_por_linha_v15_2.csv`, `classificacao_226_pares_v15_2.csv`, `revisoes_conhecidas_v15_2.json` |
| [montar_marcas_v15_2.py](montar_marcas_v15_2.py) | Junta às marcas da v15.1 as marcas `formacao_2011` e `revisao_conhecida_nao_usada` | `marcas_v15_2.csv`, `resumo_marcas_v15_2.json` |
| [gerar_config_v15_2.py](gerar_config_v15_2.py) | Gera a configuração: marcas, cenário `sem_revisao_conhecida_nao_usada`, nomes no Gretl e dicionário harmonizado (`dictionary_overrides`) | `examples/prepare_didactic_panel_v15_2.json` |
| [trava_v15_2.py](trava_v15_2.py) | Confere a igualdade com a v15.1 (chaves, células, limites, dicionário e cenários). Falha com qualquer outra diferença | `trava_v15_2.json` |
| [gerar_abrir_no_gretl_v15_2.py](gerar_abrir_no_gretl_v15_2.py) | Faz o script do Gretl com o calendário civil (`calendario_gretl.csv` antes de `setobs`), roda o `gretlcli` e confere 20 contagens, entre elas períodos, alinhamento, defasagens e diferenças | `abrir_no_gretl.inp` e `calendario_gretl.csv` na entrega, `gretl_v15_2.{log,json}` |
| [comparar_resultados_v15_2_v15_1.py](comparar_resultados_v15_2_v15_1.py) | Confere que as especificações comuns reproduzem a v15.1 e resume o fora da amostra | `comparacao_resultados_v15_2_v15_1.json` |
| [periodo_e_cobertura_v15_2.py](periodo_e_cobertura_v15_2.py) | Mede o impacto do recorte desde 2012 (incluindo a winsorização por data em 2011) e o peso da convenção das revisões. Classifica as companhias com poucas observações | `periodo_desde_2012_v15_2.json`, `periodo_desde_2012_coeficientes_v15_2.csv`, `revisoes_efeito_v15_2.json`, `companhias_poucas_observacoes_v15_2.{csv,json}` |
| [montar_gerador_excel_v15_2.py](montar_gerador_excel_v15_2.py) e `gerar_excel_estudo_v15_2.py` | Montam a planilha do estudo | `BASE_ESTUDO_MESTRADO_v15_2.xlsx` na raiz |
| [selar_entrega_v15_2.py](selar_entrega_v15_2.py) | Último passo: confere byte a byte os manifestos da base v15.2 e do painel v15.1 e registra o sha256 dos arquivos posteriores ao manifesto | `selo_v15_2.json` |

## Como rodar (da raiz, ambiente P314)

```
sh data/audits/didatico_v15_2_20261026/rodar_base_v15_2.sh
```

Também aceita `ate_estimacao` ou `depois_da_estimacao`. Depois de escrever o LEIA_ME da entrega, rode o selo de novo.
