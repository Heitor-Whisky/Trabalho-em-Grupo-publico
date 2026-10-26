# Exportações

| Pasta | Conteúdo |
|---|---|
| `v15_20261024` | **Painel contábil vigente** (19.217 observações de 428 companhias; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v15.xlsx` na raiz); rodada em [data/audits/v15_20261024](../audits/v15_20261024) |
| `mestrado_didatico_v15_20261025` | **Base didática vigente** (11.744 observações de 351 companhias; ampliado 11.458, mercado 9.443). [LEIA_ME](mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md) |
| `v14_1_20261019` | Painel contábil v14.1, entrega anterior preservada (19.211 observações de 428 companhias; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v14_1.xlsx` na raiz); registro em [data/audits/v14_1_20261019](../audits/v14_1_20261019/LEIA_ME.md) |
| `mestrado_didatico_v14_1_20261019` | Base didática v14.1, entrega anterior preservada (11.124 observações de 346 companhias; ampliado 10.891, mercado 9.002); a trava da v15 compara contra ela. [LEIA_ME](mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md) |
| `mestrado_didatico_v14_1_criterios_anteriores_20261019` | Cenário conjunto dos critérios anteriores da v14.1 (9.399 observações de 320 companhias), preservado; saiu da entrega na v15 por decisão do pesquisador |

As pastas `v12_20261017`, `v13_20261018`, `v14_20261019`, `mestrado_didatico_v12_20261017`, `mestrado_didatico_v12_1_20261017`, `mestrado_didatico_v12_2_20261017`, `mestrado_didatico_v12_3_20261018`, `mestrado_didatico_v12_4_20261018`, `mestrado_didatico_v13_20261018` e `mestrado_didatico_v14_20261019` não são entregas: guardam só os arquivos (a base principal, o painel e, na `v14_20261019`, a configuração e as orientações do release) que as travas e os geradores da v14.1 e da v15 e a cadeia de `extends` dos exemplos leem como versão anterior.

A seleção das 428 companhias do painel é `data/research/round17/selecao_v12.parquet`, lida pelas rodadas contábeis da v14.1 e da v15 ([universo](../../docs/pesquisa/UNIVERSO.md)).
