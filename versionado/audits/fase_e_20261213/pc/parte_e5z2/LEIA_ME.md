# E5z2: prova do PR 129 (head 468829bf, quatro chaves da tesouraria) contra a conjunta _r27

Este é o PR 129 do repositório público (branch `claude/project-thread-fsu1j0`, head 468829bf). Ele traz as quatro chaves decididas nos cartões de 21/12/2026:
- `TESOURARIA_ESCALA_PELOS_VIZINHOS`
- `TESOURARIA_NEGATIVA_PELO_MODULO`
- `TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR`
- `TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA`

## Como rodou

- **Controle:** a saída da conjunta _r27 do tópico da FF3. A _r27 rodou no código 6689df90, que tem `marketdata` e `config/ff3/v2_25_pacote.json` idênticos aos da master aaad690c. De aaad690c para 468829bf só mudam os arquivos do PR 129: config, `comum.py`, `e02_documentos_acoes.py`, `e04_capitalizacao.py`, docs e testes.
- **Config:** a mesma da _r27 (`v2_25_pacote_pc_r27.json`, com declaração larga, espelhos e `documentos_extra`), mais as quatro chaves ligadas. Assim a única diferença em relação ao controle é o código do PR 129. Os arquivos estão em `scripts/v2_25_pacote_pc_e5z2.json` e `scripts/insumos_v2_25_largo_r27_copia.csv`.
- **Rodada:** sobre uma cópia limpa da _r27 (`C:/motor_execucoes/ff3_pacote_v2_25_e5z2`, 197 arquivos, sha256 conferido), rodei sob a trava `cadeia --so-registrar --desde e02_documentos_acoes`, depois `conferir` e `linhas` (`scripts/sob_trava_e5z2.py`, `scripts/tudo_e5z2.sh`).
- **Tempos:** a trava foi obtida às 10:21:42 (esperou a r28b/r28x do FF3) e a cadeia terminou às 10:49.

| passo | saída | tempo | pico de memória |
|---|---|---|---|
| cadeia | 0 | 1.627 s (e02 1.567 s) | 2,87 GB |
| conferir | 1 | 40 s | 3,84 GB |
| linhas | 0 | 18 s | 3,53 GB |

- **e02:** levou 1.567 s. Na _r27 foram 1.758 s e na E5y3 2.441 s, então a conferência pelas vizinhas não pesa no tempo.
- **conferir:** saiu com `tudo_ok false`, com 57 tabelas iguais, 26 diferentes e 8 só no pacote. É o mesmo quadro da _r27, porque a comparação é com a 2.24.
- **Conferências finais:** a _r27 ficou intacta (sha256) e o e02 leu 0 arquivos fora da declaração.
- **Corridas anteriores, paradas sem apagar nada:**
  - No head f754288f a corrida começou às 08:19 e foi parada quando chegou o e81564d7. A parcial está em `ff3_pacote_v2_25_e5z2_parada_f754`.
  - No head e81564d7 a corrida começou às 08:51 e foi parada quando chegou o 468829bf. A parcial está em `ff3_pacote_v2_25_e5z2_parada_e815`.
  - Os logs de ambas estão em `fase_e_20261214/e5z2/parada_*`.

## Tabelas

Comparei as 62 tabelas da _r27 com as da E5z2: 49 são iguais, 9 diferem só na ordem e 4 mudam de conteúdo.

- **`acoes_docs_tesouraria`:** tem as mesmas 59.101 posições, mais a coluna nova `conferencia_tesouraria_vizinhos`.
- **`acoes_docs_tesouraria_temporal`:** passa de 59.199 para 59.214 linhas, porque as posições indeterminadas partem os intervalos.
- **`acoes_docs_tesouraria_fre_para_leitura`:** passa de 489 para 421 linhas.
- **`capitalizacao_documental`:** tem as mesmas 64.715 linhas. A causa de cada NA fica em `tesouraria_para_leitura_ON/PN`.

## (a) Posições com `conferencia_tesouraria_vizinhos`

São 117 posições em 23 companhias. A lista inteira está em `saidas/a_posicoes_conferidas.csv`.

| causa | ITR | DFP | companhias |
|---|---|---|---|
| escala_do_documento_na_ordem_da_vizinha (vale o número sem ×1000) | 4 | 5 | 006505, 016101, 016390, 019615, 021440 |
| escala_x1000_na_ordem_da_vizinha (o ×1000 fica) | 10 | 3 | 011312, 027910 PN |
| indeterminada_escala_sem_vizinha | 46 | 11 | 002429 (3), 003549 (38), 004448 (1), 011991 (14), 016705 PN (1) |
| indeterminada_escala_fora_da_ordem_das_vizinhas | 2 | 0 | 021148, 027910 ON 09/2025 |
| negativa_pelo_modulo_igual_a_vizinha | 3 | 0 | 022349 06/2020, 023507 (2) |
| indeterminada_negativa_sem_vizinha_igual | 1 | 0 | 022349 09/2020 |
| especie_do_fre_da_mesma_referencia | 0 | 6 | 012653, 019569, 024112 (pares ON/PN) |
| especie_do_documento_anterior | 12 | 8 | 002453, 008656, 011258, 019569, 024112 (pares ON/PN) |
| **indeterminada_acima_de_10pct_sem_documento_que_confirme (chave nova)** | 3 | 3 | 011312 DFP 2013, 013986, 016705 ON, 022187, 027910 (2) |

**Na temporal:** a tabela temporal não tem a coluna. O estado vai em `estado_tesouraria` a cada corte, que usa só os documentos entregues até ali.
- 82 linhas ficam indeterminadas:
  - 14 pela chave nova (10 companhias);
  - 61 por escala sem vizinha (6 companhias);
  - 5 por escala fora da ordem (5 companhias);
  - 2 por negativa sem vizinha igual.
- São 77 posições em 18 companhias com algum corte indeterminado. Em 66 delas o estado final também é indeterminado.
- Em 9 posições, de 8 companhias, o NA dura só até chegar o documento que confirma (ver abaixo).

## (b) Linhas de `capitalizacao_documental` que mudam

São 231 linhas em 23 companhias. A lista está em `saidas/b_linhas_que_mudam.csv`.

| efeito | linhas | companhias |
|---|---|---|
| valor muda mais de 0,01% | 117 | 10 |
| tesouraria muda, valor muda 0,01% ou menos (troca de espécie) | 44 | 4 |
| ganha valor | 2 | 1 (012653) |
| vira NA | 68 | 13 |

**Valor muda, por companhia:**

| companhia | linhas | variação | o que muda |
|---|---|---|---|
| 006505 | 3 | +23,1% | número do documento |
| 016101 | 10 | +7,2% a +39,6% | número do documento |
| 016390 | 5 | +21% | número do documento |
| 019615 | 4 | +69,5% | número do documento |
| 002453 | 6 | +0,01% a +0,02% | espécie |
| 008656 | 4 | −0,07% a −0,14% | espécie |
| 012653 | 4 | −0,37% a +0,53% | espécie |
| 019569 | 66 | +0,04% a +0,77% | espécie |
| 022349 | 3 | −0,14% | sinal |
| 023507 | 12 | −0,67% | sinal |

**Viram NA, por causa (em `tesouraria_para_leitura_*`):**

| causa | linhas | companhias |
|---|---|---|
| chave nova (acima de 10%) | 18 | 6: ON de 013986 (4), 022187 (3) e 027910 (3); PN de 004537 (1), 006173 (4) e 016632 (3) |
| escala sem vizinha | 34 | 002429 (10), 011991 (23), 027910 (1) |
| escala fora da ordem | 12 | 011312 (1), 019615 (4), 021148 (3), 021440 (4) |
| negativa sem vizinha igual | 4 | 022349 |

## A chave nova: `TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA`

- **No estado final:** 6 posições em 5 companhias.
- **Na temporal:** 14 linhas em 10 companhias.
- **No painel:** 18 linhas viram NA, em 6 companhias.
- **Por que menos que no cartão:** o cartão falava em 26 posições em 18 companhias, as da cláusula 3 da E5z. Cruzei cada uma com o estado final e a temporal da E5z2 (`saidas/clausula3_e5z_contra_e5z2.csv`):

| destino na E5z2 | posições | quais |
|---|---|---|
| NA no estado final | 13 | 003549 (2), 004448, 011991 (2) e 016705 PN, por escala sem vizinha; 021148 e 027910 ON 09/2025, por escala fora da ordem; 013986, 016705 ON, 022187 e 027910 ON 06/2025 e 06/2026, pela chave nova |
| a escala resolve: vale o número do documento | 6 | 016101 (2), 016390, 019615 (2), 021440. A 019615 ITR e a 021440 ficam NA nos cortes até a vizinha confirmar. |
| real, NA só até o documento seguinte (chave nova) | 4 | 005983, 006173, 009539, 016632 |
| o ×1000 fica, depois de NA nos cortes | 2 | 011312 DFP 2021 (corte 2022-05), 027910 PN 06/2025 (ver o caso 027910 abaixo) |
| nenhuma marca: outro documento traz o mesmo número a 2% | 1 | 025399 PN ITR 06/2020 (4,94 mi) |

  A chave nova só alcança o que a escala e o sinal deixaram, e conta só as posições do estado final. As outras 4 das 26 aparecem apenas na temporal.

**Pega os três casos pedidos:**
- 013986 ITR 156475 (280,2 mi, um dígito a mais): fica NA nas linhas de 2026-04 a 2026-07.
- 027910 06/2025 (ON 82,2 mi): NA pela chave nova.
- 027910 09/2025 (ON 315 mi): NA pela regra de escala, por estar fora da ordem das vizinhas.
- 027910 06/2026 (ON 17,9 mi) também fica NA pela chave nova, nas linhas de 2026-08 a 2026-10.

**Erros que a chave nova pega:**
- 013986 e 022187 (DFP 2022, 391,5 mi contra 38,7 a 40,2 mi nas vizinhas, exatamente ×10).
- 027910.
- 016705 DFP 2025 v2: ON 57,1 mi, que seriam 96% das 59,5 mi emitidas. Não mexe em linha: a companhia não tem linha no painel em 2026.
- 004537 ITR 2020-03 v1: PN 7,35 mi, 62% das emitidas. A v2, entregue em 09/07/2020, traz 297.600. Só a linha de 2020-06 fica NA.

**Posições reais que ficam NA só até o documento seguinte** (`saidas/temporal_na_ate_confirmar.csv`):

| companhia | posição | NA nos cortes | documento que confirma | linhas do painel |
|---|---|---|---|---|
| 006173 | PN ITR 09/2011, 9,61 mi (10,2% das emitidas) | 2011-11 a 2012-02 | DFP 2011, entregue em 27/03/2012, e depois os FRE | 4 |
| 016632 | PN ITR 06/2026, 758.622 (11,7%; antes 387.170) | 2026-08 a 2026-10 | ITR 09/2026, entregue em 10/11/2026 | 3 |
| 005983 | ON ITR 03/2020, 948 de 4.500 emitidas | 2020-05 a 2020-07 | ITR 06/2020 | 0 |
| 009539 | PN DFP 06/2026, 10,1 mi (32%) | 2026-09 a 2026-10 | ITR 09/2026 | 0 |
A 016705 PN ITR 06/2023 v1 (34,97 mi) também fica NA nos cortes de 2023-08 a 2023-11, até a v2 e o ITR 09/2023, entregues em 15/12/2023, trazerem o mesmo número. As linhas de 2023-10 e 2023-11 já eram NA no controle, então nada muda no painel.

**As 14 linhas da chave nova na temporal, por posição** (`saidas/e5z2_consulta4.txt`):

| posição | cortes NA | estado final |
|---|---|---|
| 004537 PN ITR 03/2020 v1 (94518) | 2020-06 | sem linha final: a v2 substitui o documento |
| 005983 ON ITR 03/2020 | 2020-05 a 2020-07 | positivo |
| 006173 PN ITR 09/2011 | 2011-11 a 2012-02 | positivo |
| 009539 PN DFP 06/2026 | 2026-09 a 2026-10 | positivo |
| 011312 ON DFP 2013 | de 2015-04 em diante | chave nova |
| 013986 ON ITR 03/2026 | de 2026-04 em diante | chave nova |
| 016632 PN ITR 06/2026 | 2026-08 a 2026-10 | positivo |
| 016705 PN ITR 06/2023 v1 (130588) | 2023-08 a 2023-11 | sem linha final: a v2 substitui o documento |
| 016705 ON DFP 2025 v2 | de 2026-04 em diante | chave nova |
| 022187 ON DFP 2022 | de 2023-03 em diante | chave nova |
| 027910 ON ITR 06/2025 (2 intervalos) | 2025-09, e de 2026-03 em diante | chave nova |
| 027910 PN ITR 06/2025 | 2025-09 | aceito ×1000 (ver o caso 027910) |
| 027910 ON ITR 06/2026 | de 2026-08 em diante | chave nova |

As outras posições desse tipo vêm da regra de escala:
- 011312 DFP 2021: NA no corte 2022-05.
- 019615 ITR 09/2019: NA de 2019-10 a 2020-04; nas linhas, de 2019-10 a 2020-01.
- 021440 DFP 2012: NA de 2013-03 a 2014-05, até o FRE de 26/06/2014 trazer 25.599.

## (c) Os casos lidos na E5z (quatro chaves)

| caso | resultado | certo pelo documento? |
|---|---|---|
| 006505 ITR 06/2021 | 300.000 (o número do documento) no lugar de 300 mi; +23,1% em 3 linhas | Sim (lido na E5z). |
| 019615 ITR 09/2019 e DFP 2019 | 130.000 e 370.000, sem ×1000; linhas de 2019-12 e 2020-02 a 2020-04 com +69,5%; 2019-10 a 2020-01 ficam NA | O valor final está certo. Na entrega do ITR, a única vizinha era o FRE 2018, com 1,905 mi; o ITR traz 130.000, uma distância de 14,6 vezes, fora da ordem. Por isso fica NA até chegar o DFP. |
| 011312 | O ×1000 fica nas posições de 2013, 2016-17 e 2021-22, pela ordem das vizinhas. O FRE de 2012 e 2013 traz 84,25 mi, igual. O DFP 2013 passa a NA pela chave nova a partir de 2015-04, quando o FRE revisado diz 55,86 mi; sem efeito em linhas. A linha de 2022-05 fica NA, por escala fora da ordem, até o ITR 03/2022. | 2013: certo. 2021-22 fica em aberto. Os documentos se alternam: os ITR 03/2021 e 09/2021 trazem tesouraria de 30.000 e emitidas de 5,7965 bi; o ITR 06/2021 e o DFP 2021 trazem 644 mi e 6,4405 bi. O ledger não tem evento em 2021, e o FRE 2020 traz 30.595. Em 2023-03 as emitidas caem para 644,5 mi e a tesouraria para 64,4 mi. A regra aceita o 644 mi porque o ITR 06/2021 (644,02 mi contra 6,4405 bi) fica abaixo de 10% e serve de vizinha. Qual série está certa precisa da leitura dos documentos. |
| 002429 PN 2020 | 3 ITR com 2,352 mi ×1000, escala sem vizinha; 10 linhas NA | **A regra perde uma posição real.** A E5z leu os FRE de 2013 a 2018 com 2.352.100 PN. O último FRE (12/2018) fica a mais de 400 dias do ITR 03/2020. Depois, o DFP 2020 traz ON 2.376.000 = 24.000 + 2.352.000, com as emitidas PN zeradas: o saldo passou de PN para ON numa conversão que não está no ledger. Como a busca é na mesma espécie, a PN não tem vizinha nem antes nem depois. É limitação da regra, com custo de 10 linhas. |
| 006173 PN ITR 09/2011 | NA de 2011-11 a 2012-02 pela chave nova, depois volta | É real (DFP e FRE trazem 9.608.901); fica NA só até confirmar. |
| 022349 | 06/2020: 65.000, sem o sinal, −0,14%. 09/2020: −4.000 fica NA, 4 linhas | Sim. Nenhuma vizinha traz 4.000. |
| 023507 06 e 09/2023 | 181.400, sem o sinal; −0,67% em 12 linhas | Sim. |
| 024112 DFP 2020 | Passa para PN pela espécie do FRE da mesma data; valor igual | Sim. |
| 024112 ITR 03/2026 | Passa para PN pela espécie do documento anterior (DFP 2025, PN 88.679) | **Não: a regra põe a posição numa espécie que já não existe.** O próprio ITR traz emitidas PN zero (896 mi na DFP 2025), e as emitidas ON vêm quebradas (5,47e13). O ledger tem grupamentos ON em 19/02 e 20/04/2026, e o ITR 06/2026 traz 368,6 mi ON e PN zero. O mais provável é que a PN tenha virado ON e a ON do documento esteja certa. Nas linhas de 2026-05 a 2026-07 a tesouraria some (ON de 0,59 para 0, já pelo grupamento; PN fica 0), e o efeito no valor é de 1,6e-7%. A regra de espécie precisaria não mudar para uma espécie com emitidas zero no mesmo documento. |
| 012653 DFP 2013 | Passa para PN pelo FRE; −0,37% a +0,53%, e 2014-05 e 2014-06 ganham valor | Sim. |
| 002453 | DFP 2024 e ITR 03/2025 passam para PN | Sim (cadeia). |
| 008656 | DFP 2016 passa para PN | Sim (cadeia). |
| 011258 | ITR 09/2013 volta para ON | Sim (cadeia). |
| 019569 | DFP e ITR de 2013-14 e de 2024-26 passam para PN. No controle, a ON de 2,15 mi do ITR 03/2014 ficava junto com a PN de 2014-12 a 2020-05 (66 linhas), e agora sai. | Sim. |
| 014826, 019909 | Nenhuma posição marcada, nenhuma linha muda | **Fica em aberto, como na E5z.** A E5z leu que nas duas a posição em unidades é a anterior (014826 PN: 233 no bruto antes, 233 mil ×1000 depois; 019909 ON: 29.604 em 2018 contra 29,6 mi em 2019) e que não está provado qual está certa. As quatro chaves não alcançam esses casos: o ×1000 fica abaixo de 10% das emitidas (014826: 233 mil; 019909: 29,6 mi), e a regra de escala só olha posições acima disso. Não mudar não é acerto nem erro: o caso continua sem regra. |
| 027910 | ON 06/2025 e 06/2026 NA pela chave nova; ON 09/2025 NA por escala fora da ordem; PN 06 e 09/2025 de 35 mi ×1000 aceito pela ordem da DFP 2025 (13,7 mi) | Sim nas três ON. **No PN, a regra erra:** a E5z leu que os ITR 06 e 09/2025 têm os campos trocados (35 mi PN, com emitidas PN de 315 mi no ITR 06 e de 82,2 mi no ITR 09) e que nenhuma escala bate. A regra aceita porque 35 mi fica dentro de 10 vezes dos 13,7 mi da DFP. Sem efeito hoje: a linha de 2025-10 fica NA (escala sem vizinha naquele corte), as de 2025-11 a 2026-02 já eram NA, e de 2026-03 em diante vale a DFP 2025. |
| 013986 ITR 156475 | NA pela chave nova; 4 linhas | Sim (um dígito a mais). |

**FRE para leitura (item 4):** 024112 PN 2020-12 e 012653 PN 2013-12 saíram de `mesmo_saldo_na_outra_especie`, e 019569 PN 2013-12 também.
- **Antes:** 101 linhas em 5 companhias.
- **Agora:** 33 linhas em 3 companhias.
- **O que ficou:** 004820 ON 2020-12, 011258 PN 2012-12 e 2019-12, e 024112 ON 2018-12, todos fora do alcance das quatro chaves.

## (d) Fora da lista

Fora da lista há 63 posições marcadas em 9 companhias, e 52 linhas mudam em 8 companhias. Olhei todas as companhias, 11 com a 004537 e a 016632 (`saidas/e5z2_consulta2.txt` e `e5z2_consulta3.txt`).

**A leitura abaixo é pelas posições vizinhas no pacote** (ITR, DFP e FRE da tabela de tesouraria, com as emitidas de cada documento). Não abri os arquivos da CVM nesta parte; as linhas que citam a E5z vêm da leitura dos documentos feita lá. A 016101, a 011991 e a 021148 não têm FRE que confirme o número exato.

| companhia | o que muda | leitura |
|---|---|---|
| 016101 | ITR 09/2024 e DFP 2024: 32.913; DFP 2025: 1.646, sem ×1000; +7,2% a +39,6% em 10 linhas | Certo pela ordem: as vizinhas trazem 33.000, e 2.000 depois do grupamento de 2025. O número ×1000, 32,9 mi, seria 28% das emitidas. Não há FRE na janela para o número exato. |
| 016390 | ITR 03/2012 PN 27.151 no lugar de 27,2 mi; +21% em 5 linhas | Certo: o FRE 2011 traz 80.255 e o ITR 09/2011 traz 42.000. |
| 021440 | DFP 2012: 25.599; 4 linhas NA de 2012-12 a 2013-05 | Certo no fim: o FRE de 26/06/2014 traz 25.599. Antes disso as vizinhas (355.000 e 853.000) estavam a mais de 10 vezes, então fica NA até a confirmação. |
| 021148 | ITR 06/2026 ON 65,1 mi (53% das emitidas): NA por escala fora da ordem; 3 linhas | Certo: as vizinhas são 1,396 mi e zero, e o ITR 09/2026 volta a zero. |
| 022187 | DFP 2022 ON 391,5 mi: NA pela chave nova; 3 linhas | Certo: ×10 das vizinhas. |
| 004537 | ITR 03/2020 v1 PN 7,35 mi: NA no corte 2020-06; 1 linha | Certo: a v2 corrige para 297.600. |
| 016632 | PN ITR 06/2026, 758.622: NA até o ITR 09/2026; 3 linhas | É real e fica NA só até confirmar. |
| 011991 | 14 posições de 2020-21 (ON 107.000 e PN 217.000 ×1000; 15,6% das emitidas de 686.000): escala sem vizinha; 23 linhas NA | Segue o cartão. Não há FRE nem posição limpa: os zeros a partir do DFP 2021 também são ×1000. O número certo não dá para decidir com os documentos do pacote. |
| 003549 | 38 posições ON e PN de 2022-26 (19 documentos), com 460.000 ×1000, escala sem vizinha | Nenhuma linha muda: no controle, as linhas da companhia vão só de 2010-01 a 2017-04. |
| 004448 | ITR 06/2026 PN 1.000 ×1000, sem vizinha | Nenhuma linha muda. As emitidas de PN no documento são 2.000, uma leitura estranha do próprio ITR. |
| 016705 | DFP 2025 v2: ON pela chave nova e PN sem vizinha; PN ITR 06/2023 v1 NA nos cortes de 2023-08 a 2023-11 | Nenhuma linha muda: 2023-10 e 2023-11 já eram NA no controle, e não há linha em 2026. |

**Achados de regra:**
- **002429:** perde uma posição real (10 linhas), porque a vizinha fica a mais de 400 dias e o saldo muda de espécie numa conversão que não está no ledger.
- **024112 ITR 03/2026:** a regra de espécie põe a posição numa espécie com emitidas zero no próprio documento. Efeito de 1,6e-7%.
- **027910 PN 06 e 09/2025:** aceita 35 mi que a E5z leu como erro de campo. Sem efeito em linhas hoje.

**Em aberto:**
- 011312, 2021-22: os documentos alternam entre duas séries (30.000 e 5,80 bi contra 644 mi e 6,44 bi), sem evento no ledger.
- 011991: NA sem prova possível com os documentos do pacote.
- 014826 e 019909: fora do alcance das quatro chaves.

## Arquivos

- **`scripts/`:** a config da prova, a declaração (cópia da _r27), as configs das duas corridas paradas, os scripts da rodada e as três consultas, que rodaram só por `conferir`. Os scripts de consulta são:
  - `e5z2_comparar.py`
  - `e5z2_consulta2.py`
  - `e5z2_consulta3.py`
  - `e5z2_consulta4.py`, com os pedidos da revisão: as 26 posições da cláusula 3, a temporal da chave nova, 024112, 011312, 002429, 027910 PN, 014826, 019909 e as linhas do controle da 003549 e da 016705
- **`saidas/`:** as saídas das consultas e os CSV `a_posicoes_conferidas`, `b_linhas_que_mudam`, `temporal_na_ate_confirmar` e `clausula3_e5z_contra_e5z2`.
- **`logs/`:** os logs da rodada e `tempo_memoria.json`.

**Pastas novas no PC, nada apagado:**
- worktrees `ff3_fonte_20261213/repo_e5z2_f754`, `repo_e5z2_e815` e `repo_e5z2_4688`;
- pacotes `ff3_pacote_v2_25_e5z2`, `_e5z2_parada_f754` e `_e5z2_parada_e815`;
- logs em `fase_e_20261214/e5z2`.

As cópias _e5y, _e5y_controle, _e5y2* e _e5y3 continuam no lugar.
