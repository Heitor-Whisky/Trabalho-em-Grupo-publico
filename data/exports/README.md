# Exportações

| Pasta | Conteúdo |
|---|---|
| `v15_1_20261026` | **Painel contábil vigente**, também o das bases v15.2 a v15.5 (19.217 observações de 428 companhias; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx` na raiz); rodada em [data/audits/v15_1_20261026](../audits/v15_1_20261026/LEIA_ME.md) |
| `mestrado_didatico_v15_5_20261028` | **Base didática vigente** (11.762 observações de 351 companhias; ampliado 11.490, mercado 9.498; beta das sucessões e crescimento irregular corrigidos; período principal desde 2012). [LEIA_ME](mestrado_didatico_v15_5_20261028/LEIA_ME_BASE_DIDATICA_V15_5.md) |
| `mestrado_didatico_v15_4_20261028` | Base didática v15.4, preservada (os dados da v15.3, com o dicionário e a documentação da versão do documento da observação corrigidos); a trava da v15.5 compara contra ela. [LEIA_ME](mestrado_didatico_v15_4_20261028/LEIA_ME_BASE_DIDATICA_V15_4.md) |
| `mestrado_didatico_v15_3_20261027` | Base didática v15.3, preservada (as 11.762 observações da v15.2, com a escala do valor de mercado de 8 linhas corrigida e o B/M winsorizado das 5 datas afetadas); a trava da v15.4 compara contra ela. [LEIA_ME](mestrado_didatico_v15_3_20261027/LEIA_ME_BASE_DIDATICA_V15_3.md) |
| `mestrado_didatico_v15_2_20261026` | Base didática v15.2, preservada (as 11.762 observações da v15.1, com o calendário civil no Gretl, marcas e documentação da v15.2); a trava da v15.3 compara contra ela. [LEIA_ME](mestrado_didatico_v15_2_20261026/LEIA_ME_BASE_DIDATICA_V15_2.md) |
| `mestrado_didatico_v15_1_20261026` | Base didática v15.1, preservada (11.762 observações de 351 companhias; ampliado 11.496, mercado 9.501); a trava da v15.2 compara contra ela. [LEIA_ME](mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md) |
| `v15_20261024` | Painel contábil v15, entrega anterior preservada (19.217 observações de 428 companhias); o release e o comparador da v15.1 comparam contra ela; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v15.xlsx` |
| `mestrado_didatico_v15_20261025` | Base didática v15, entrega anterior preservada (11.744 observações de 351 companhias; ampliado 11.458, mercado 9.443); a trava e a comparação de resultados da v15.1 comparam contra ela. [LEIA_ME](mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md) |
| `v14_1_20261019` | Painel contábil v14.1 (19.211 observações de 428 companhias); o release e o comparador da v15 comparam contra ela; registro em [data/audits/v14_1_20261019](../audits/v14_1_20261019/LEIA_ME.md) |
| `mestrado_didatico_v14_1_20261019` | Base didática v14.1, preservada (11.124 observações de 346 companhias; ampliado 10.891, mercado 9.002); a trava da v15 compara contra ela. [LEIA_ME](mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md) |

As pastas `v12_20261017`, `v13_20261018`, `v14_20261019`, `mestrado_didatico_v12_20261017`, `mestrado_didatico_v12_1_20261017`, `mestrado_didatico_v12_2_20261017`, `mestrado_didatico_v12_3_20261018`, `mestrado_didatico_v12_4_20261018`, `mestrado_didatico_v13_20261018` e `mestrado_didatico_v14_20261019` não são entregas: guardam só os arquivos (a base principal, o painel e, na `v14_20261019`, a configuração e as orientações do release) que as travas e os geradores da v14.1 e da v15 e a cadeia de `extends` dos exemplos leem como versão anterior.

A seleção das 428 companhias do painel é `data/research/round17/selecao_v12.parquet`, lida pelas rodadas contábeis da v14.1, da v15 e da v15.1 ([universo](../../docs/pesquisa/UNIVERSO.md)).
