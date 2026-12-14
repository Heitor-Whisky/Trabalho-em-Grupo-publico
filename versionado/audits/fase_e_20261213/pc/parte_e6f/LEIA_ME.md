# E6f: GOL (BR_CVM_019569), ON e PN do documento em 2015-03 a 2016-03

Conferência de 14/12/2026, continuação da E6e. Segue a regra "valor sem documento não entra". Só li dados: os downloads ficaram em `C:/motor_execucoes/provas_e6e_20261214/BR_CVM_019569` e foram lidos com `python -I`. Nada foi gravado em `versionado/live` e nada foi apagado. Validei no master d6f3b80, que é o mais recente do remoto publico.

## O mecanismo, em português simples

A linha do FF3 leva duas quantidades que nenhum documento de 2015 traz:

- **ON: 141.711.479.** É a quantidade de antes do desdobramento de 1 em 35 (143.858.204) menos **2.146.725 ON em tesouraria do ITR 1T14** (documento 37633, posição de 31/03/2014, entregue em 14/05/2014). A tabela chama essas ON de `tes_ON` e aponta `tes_doc_ON` = 37633.
- **PN: 139.318.357.** É a PN do capital sem tirar a tesouraria.

## O que os documentos trazem

A tesouraria de ON aparece só até 2014:
- ITR 1T14: 2.146.725 ON;
- ITR 3T14: 2.083.875 ON.

**Nenhum documento de 2015 ainda traz ON em tesouraria.** A DFP 2014, entregue em 30/03/2015 e já depois do desdobramento, mostra 5.035.037.140 ON com tesouraria zero e 2.083.875 PN em tesouraria.

Composição do capital, lida do XML de cada documento do RAD (`composicao_capital_gol_2014_2016.csv`):

| documento | posição | entrega | ON (tesouraria) | PN (tesouraria) |
|---|---|---|---|---|
| ITR 1T14 37633 | 31/03/2014 | 2014-05-14 | 143.858.204 (2.146.725) | 135.003.122 (0) |
| ITR 3T14 42249 | 30/09/2014 | 2014-11-11 | 143.858.204 (2.083.875) | 139.257.602 (0) |
| DFP 2014 45596 | 31/12/2014 | 2015-03-30 | 5.035.037.140 (0) | 139.315.357 (2.083.875) |
| ITR 1T15 46992 | 31/03/2015 | 2015-05-12 | 5.035.037.140 (0) | 139.318.357 (2.064.782) |
| ITR 2T15 49896 v1 / 50551 v2 | 30/06/2015 | 2015-08-13 / 2015-09-11 | 5.035.037.140 (0) | 139.318.357 (1.606.596) |
| ITR 3T15 51551 | 30/09/2015 | 2015-11-11 | 5.035.037.140 (0) | 203.383.968 (1.550.671) |
| DFP 2015 54661 | 31/12/2015 | 2016-03-29 | 5.035.037.140 (0) | 203.383.968 (1.526.769) |
| ITR 1T16 56098 v1 / 56516 v2 | 31/03/2016 | 2016-05-11 / 2016-05-13 | 5.035.037.140 (0) | 203.383.968 (31.649) |

## A regra das linhas

Para cada mês uso a composição do capital do documento cuja data de referência é a última até o fim do mês, na primeira versão entregue (as versões seguintes trazem a mesma composição). Com isso:
- **ON em circulação** = ON do capital menos a tesouraria de ON. Seria × 35 se o documento fosse anterior ao desdobramento, mas isso não acontece: o primeiro documento usado é o ITR 1T15.
- **PN em circulação** = PN do capital menos a tesouraria de PN. As PN novas homologadas em 04/09/2015 entram pela regra "Contar desde a entrega", e o ITR 3T15 já as traz.
- **depois** = ON × p_PN / 35 + PN × p_PN, com o preço da linha.
- **antes** = a linha da 2.24 bruta, igual à v15.3 nesses meses.
- **Camada:** `conferencia_e6e_20261214`. As 13 linhas substituem, nesses meses, as linhas neutras da camada `conferencia_gol_20261214`.
- **Documentos citados:** a ata da AGE de 23/03/2015, o estatuto de 23/03/2015, a ata da RCA de 04/09/2015 (a partir de 2015-09) e a composição da posição. A data da prova é a entrega da composição, que é o último documento citado.

## Os 13 meses

| mês | documento (entrega) | ON / PN em circulação | antes | depois | variação | prova posterior? já entregue no fim do mês |
|---|---|---|---|---|---|---|
| 2015-03 | ITR 1T15 46992 (2015-05-12) | 5.035.037.140 / 137.253.575 | 2.163.908.180 | 2.198.294.112 | +1,59% | sim: DFP 2014, de 30/03/2015 |
| 2015-04 | ITR 1T15 46992 (2015-05-12) | 5.035.037.140 / 137.253.575 | 2.103.030.968 | 2.136.449.520 | +1,59% | sim: DFP 2014 |
| 2015-05 | ITR 1T15 46992 (2015-05-12) | 5.035.037.140 / 137.253.575 | 2.189.222.422 | 2.189.860.758 | +0,03% | não |
| 2015-06 | ITR 2T15 49896 (2015-08-13) | 5.035.037.140 / 137.711.761 | 2.071.189.891 | 2.075.170.642 | +0,19% | sim: ITR 1T15 |
| 2015-07 | ITR 2T15 49896 (2015-08-13) | 5.035.037.140 / 137.711.761 | 1.596.249.468 | 1.599.317.401 | +0,19% | sim: ITR 1T15 |
| 2015-08 | ITR 2T15 49896 (2015-08-13) | 5.035.037.140 / 137.711.761 | 1.169.084.118 | 1.171.331.054 | +0,19% | não |
| 2015-09 | ITR 3T15 51551 (2015-11-11) | 5.035.037.140 / 201.833.297 | 1.031.379.498 | 1.268.687.809 | +23,01% | sim: ITR 2T15 v2 (sem as PN novas) e RCA de 04/09 (capital, sem a tesouraria) |
| 2015-10 | ITR 3T15 51551 (2015-11-11) | 5.035.037.140 / 201.833.297 | 997.655.918 | 1.227.204.829 | +23,01% | sim: idem |
| 2015-11 | ITR 3T15 51551 (2015-11-11) | 5.035.037.140 / 201.833.297 | 958.311.741 | 1.178.808.018 | +23,01% | não |
| 2015-12 | DFP 2015 54661 (2016-03-29) | 5.035.037.140 / 201.857.199 | 708.195.187 | 871.202.816 | +23,02% | sim: ITR 3T15 |
| 2016-01 | DFP 2015 54661 (2016-03-29) | 5.035.037.140 / 201.857.199 | 429.975.649 | 528.944.567 | +23,02% | sim: ITR 3T15 |
| 2016-02 | DFP 2015 54661 (2016-03-29) | 5.035.037.140 / 201.857.199 | 649.178.921 | 798.602.581 | +23,02% | sim: ITR 3T15 |
| 2016-03 | ITR 1T16 56098 (2016-05-11) | 5.035.037.140 / 203.352.319 | 778.452.646 | 961.773.149 | +23,55% | sim: DFP 2015 |

Em 10 dos 13 meses a prova é posterior ao fim do mês. Só 2015-05, 2015-08 e 2015-11 têm a composição entregue até o fim do mês.

A coluna `conhecido_no_fim_do_mes` de `gol_on_pn_antes_depois_e6f.csv` diz qual documento já estava entregue no fim de cada mês. Em todos os meses, esse documento também traz ON em tesouraria igual a zero.

## Validação

Usei o master d6f3b80 (`git fetch publico master`; não avançou). Fiz uma cópia de `versionado/live/capitalizacao` e troquei as 13 linhas da GOL de 2015-03 a 2016-03 e as datas delas. Sobre a cópia:
- `validar_erro_provado`, `ler_erro_provado`, `ler_erro_provado_dezembro` e `ler_erro_provado_datas` passam (1.026 linhas antes e depois da troca);
- `erro_provado_base_inteira` decide e muda os 13 meses nas duas tabelas;
- na 2.24 bruta não há divergência;
- na v15.3 há só as 4 divergências conhecidas de 2025-07 a 2025-10, porque o antes delas é da 2.24 bruta.

Esta proposta substitui as 7 linhas da E6e (`parte_e6e`), que mantinham a ON da linha.

## Arquivos

| arquivo | o que é |
|---|---|
| `erro_provado_proposto_e6f.csv` | As 13 linhas propostas. |
| `erro_provado_datas_proposto_e6f.csv` | A data da prova dessas linhas. |
| `gol_on_pn_antes_depois_e6f.csv` | Por mês: documento (id, versão, entrega, sha256 do zip do RAD), q_ON e q_PN da linha e do documento, tesouraria de cada classe, antes, depois, variação, prova posterior e documento conhecido no fim do mês. |
| `composicao_capital_gol_2014_2016.csv` | A composição dos 10 documentos. |
| `validacao_e6f.json` | O resultado dos leitores do master sobre a cópia. |
| `registro_downloads_e6f.txt` | Os 18 downloads da E6e e da E6f, com sha256 e link. |
| `scripts/e6f_1_composicao.py` | Rodar com `python -I`. |
| `scripts/e6f_2_linhas.py` | Rodar pelo `python -m marketdata conferir --esperar --teto 4`. |
