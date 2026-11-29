# Versões com erro provado: Smart Fit (BR_CVM_024260)

Regra (`marketdata/live/versions.py`, `proven`): na versão 1, a receita consolidada (3.01) de uma janela do período atual é igual à individual e não é zero; uma versão posterior do mesmo documento traz a receita consolidada da mesma janela diferente da individual e da versão 1. Decisão 3 do pesquisador (28/11/2026): com o erro provado, a reapresentação toma o lugar da primeira versão, com a data de conhecimento dela.

Busca em `vivo_bloco7_1` (20.937 documentos), feita no PC em 29/11/2026 com `buscar_versoes.py` e a regra sem o comparativo: 35 versões com receita igual nos dois escopos e versão posterior; duas provadas.

| Versão retirada | Documento | Entrega | Janela | Consolidado v1 | Individual v1 | Substituta | Entrega | Consolidado substituta |
|---|---|---|---|---:|---:|---|---|---:|
| 160180 (v1) | ITR 2T26 | 05/08/2026 | jan–jun/2026 | 1.394,701 mi | 1.394,701 mi | 160235 (v2) | 06/08/2026 | 4.279,188 mi |
| 160180 (v1) | ITR 2T26 | 05/08/2026 | abr–jun/2026 | 702,813 mi | 702,813 mi | 160235 (v2) | 06/08/2026 | 2.177,084 mi |
| 124210 (v1) | DFP 2022 | 16/03/2023 | 2022 | 1.080,956 mi | 1.080,956 mi | 127471 (v2) | 30/05/2023 | 2.930,438 mi |

Na 124210 o comparativo de 2021 também repete a individual (633,843 mi; a v2 traz 1.706,851 mi consolidado). A individual não muda em nenhuma das substitutas.

Efeito no passado: a formação de 31/03/2023 da base viva usava a 124210. Sem ela, essa linha usa o documento anterior ou fica sem o dado até 30/05/2023, quando a v2 foi entregue.
