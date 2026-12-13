# E1R: registro preenchido e medição da regra de saída (PC, 13/12/2026, sobre ce55892e)

## Preenchimentos do registro (`versionado/live/deslistagem/registro_deslistagem.csv`)

- **Biosev (BR_CVM_022845): `cambio_brl` = 5,27010, com data por convenção.**
  - O FR de 08/04/2021 (protocolo 852127, item 2) diz que, para acionista no Brasil, o pagamento da opção é convertido pela taxa de venda do Banco Central do dia útil anterior a cada pagamento.
  - Mas o pagamento sai em parcelas: 20% até 10 dias úteis depois do fechamento da opção, que é a transferência das ações da Hédera, e o resto depois. Nenhum documento baixado dá a data.
  - Por isso usei a PTAX de venda do último pregão de BSEV3 (14/05/2021), do serviço Olinda do BCB (`CotacaoDolarDia`: compra 5,26950, venda 5,27010). **Essa data é convenção**, e `cambio_documento` diz isso.
  - O JSON fica fora do git, em `C:/motor_execucoes/deslistagem_docs_20261213/BR_CVM_022845/ptax/ptax_20210514.json`, com sha256 972999b697cdeeb8308be81e4a03d546b496e386485d14c0eefe05ce15adeddb.
- **Mosaico (BR_CVM_025470): `simbolo_incorporadora_2` = BPAN12.B3.**
  - Na COTAHIST: "BANCO PAN", "BNS PRE N1", ISIN BRBPANN01PR5.
  - O primeiro pregão é 21/03/2022, o dia seguinte ao último de MOSI3, como diz o FR de 11/03/2022 (protocolo 953393).
- `registry_pending` está vazio. O teste passou a ser `test_versioned_registry_is_complete`; `tests/test_return_rules.py` roda 12 testes, todos passam.

## Parte 1: medição contra o último fechamento (`medicao_ultimo_fechamento.csv`)

Rodei `medir_saida.py` de ce55892e por `python -m marketdata conferir`. O pico de memória foi 0,32 GB e a execução levou 2,4 s. A COTAHIST usada foi a vista v11 de 2010 a 2025 mais a de 2026 da cotahist_b3_20261207.

**As 58 linhas saem "ok"; nenhuma é recusada.** Nenhuma tem mais de 4 dias entre o último pregão e o dia do valor; o maior intervalo é o da Terra Santa, 3 dias.

Nove ficam fora de ±4%:

| companhia | tipo | razão | por quê |
|---|---|---|---|
| BR_CVM_006815 IGBR3 | dinheiro | 0,693 | O último fechamento (175,99) é de um mercado raso depois da OPA; a OPA pagou R$ 121,95. |
| BR_CVM_020168 OGXP3 | troca | 0,590 | OGXP3 era pouco negociada. A relação 1,0801817020 é a do protocolo, confirmada no comunicado do recesso. |
| BR_CVM_020842 MAGG3 | dinheiro_alternativo | 0,599 | A alternativa em dinheiro, R$ 35,56, contra o fechamento de 59,40, que refletia o padrão: R$ 19,85 mais ações da RHI Magnesita (decisão 3). |
| BR_CVM_022845 BSEV3 | dinheiro_alternativo | 1,171 | US$ 2 × 5,2701 = R$ 10,54, contra o fechamento de 9,00. |
| BR_CVM_019569 GOLL54 | dinheiro_alternativo | 1,174 | OPA a R$ 0,01145 contra o fechamento de 0,00975. |
| BR_CVM_020354 TESA3 | troca | 1,121 | Ver abaixo. |
| BR_CVM_024783 NTCO3 | troca | 0,944 | A troca é 1 para 1. NATU3 estreou em 02/07/2025 a 10,19, contra o último NTCO3 a 10,80. |
| BR_CVM_025488 POWE3 | troca | 0,954 | A parcela contingente da Focus, que depende de arbitragem, ficou de fora. |
| BR_CVM_022551 SEDU3 | dinheiro | 1,040 | 24,76 com a parcela contingente de 2,44, contra 23,80. Está no limite. |

**Terra Santa (1,121): não é defeito da regra nem do registro.**
- As duas relações são as do FR de conclusão de 02/08/2021 (protocolo 888213): 3,32367074 ações da TS Agro (LAND3) por ação, pela redução de capital, e 0,08588495 SLCE3 por ação, pela incorporação. A eficácia foi em 01/08/2021, e as duas começaram a negociar em 02/08.
- O último fechamento de TESA3, em 30/07/2021, foi 48,00, com 41.100 ações negociadas. Ele ainda carregava os dois ativos: a ação não caiu antes da saída.
- LAND3 estreou a 15,01 (94.600 ações) e fechou 14,66 em 03/08 e 14,20 em 13/08. Pelo primeiro pregão, o acionista recebeu 3,32367074 × 15,01 + 0,08588495 × SLCE3, cerca de 53,8, ou 12% acima do último negócio de TESA3. Com LAND3 a 14,66, a razão seria cerca de 1,09.
- A distância vem do preço de estreia de LAND3 contra uma TESA3 pouco negociada.

## Parte 2: janelas da rodada5_base, não rodada

A parte 2 precisa das séries B3 de retorno total dos ativos recebidos, e a rodada5_base não as tem:
- a série congelada da formação (`data/research/formacao_viva_bloco8_20261126/congelado/series_b3_formacao.parquet`) só cobre os instrumentos da formação: TESA3, por exemplo, mas não AURE3, LAND3 ou BPAN12;
- as séries B3 avulsas da pasta de pesquisa (`serie_b3_*`) têm ABEV3, NATU3, SLCE3, MBRF3, AURE3 e LAND3, mas não BPAN12, EVTC31 nem JBSS32, e terminam em 02/10/2026.

Rodar com séries de procedências misturadas faria a regra recusar linhas por falta de série, não por defeito dela. As séries dos ativos recebidos precisam ser montadas na rodada que aplicar a regra; então a parte 2 pode rodar com as séries dela.

## E1M: Magnesita pela cotação de Londres (13/12/2026, regra C1 do commit 8adaa29)

- Saída da janela da formação de 31/12/2018 (retornos da formação da rodada5_base, A e B): 01/04/2019.
- RHIM.L na LSE em 01/04/2019: 4.650 pence = £ 46,50 (Yahoo, `v8/finance/chart`, 20/03 a 05/04/2019; sha256 840cab91b9d8…).
- PTAX de venda GBP de 01/04/2019, boletim de fechamento: R$ 5,0847 (BCB Olinda `CotacaoMoedaDia`; sha256 93339d796ee2…).
- Os dois JSON estão em `C:/motor_execucoes/deslistagem_docs_20261213/BR_CVM_020842/externo/`.
- Valor recebido: R$ 19,85 + 0,1998 × 46,50 × 5,0847 = R$ 67,09. Contra o último fechamento de MAGG3 (59,40 em 22/01/2019), a razão é 1,1295.
- Parte 1 de novo: 58 de 58 linhas ok, nenhuma recusada; `pendencias_registro.csv` vazio; `tests/test_return_rules.py` com 13 testes passando.
