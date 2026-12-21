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
| indeterminada_escala_sem_vizinha | 46 | 11 | 002429, 003549 (44), 004448, 011991 (14), 016705 PN |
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
- **Por que menos que no cartão:** o cartão falava em 26 posições em 18 companhias. A conta aqui é menor porque a regra roda depois da escala e do sinal: 006505, 019615, 016101 e 021440 já foram resolvidas pela escala. Além disso, no estado final as vizinhas posteriores confirmam várias posições.

**Pega os três casos pedidos:**
- 013986 ITR 156475 (280,2 mi, um dígito a mais): fica NA nas linhas de 2026-04 a 2026-07.
- 027910 06/2025 (ON 82,2 mi): NA pela chave nova.
- 027910 09/2025 (ON 315 mi): NA pela regra de escala, por estar fora da ordem das vizinhas.
- 027910 06/2026 (ON 17,9 mi) também fica NA pela chave nova, nas linhas de 2026-08 a 2026-10.

**Erros que a chave nova pega:**
- 013986 e 022187 (DFP 2022, 391,5 mi contra 38,7 a 40,2 mi nas vizinhas, exatamente ×10).
- 027910.
- 016705 DFP 2025 v2: ON 57,1 mi, que seriam 96% das 59,5 mi emitidas. Não mexe em linha, porque a linha já era NA no controle.
- 004537 ITR 2020-03 v1: PN 7,35 mi, 62% das emitidas. A v2, entregue em 09/07/2020, traz 297.600. Só a linha de 2020-06 fica NA.

**Posições reais que ficam NA só até o documento seguinte** (`saidas/temporal_na_ate_confirmar.csv`):

| companhia | posição | NA nos cortes | documento que confirma | linhas do painel |
|---|---|---|---|---|
| 006173 | PN ITR 09/2011, 9,61 mi (10,2% das emitidas) | 2011-11 a 2012-02 | DFP 2011, entregue em 27/03/2012, e depois os FRE | 4 |
| 016632 | PN ITR 06/2026, 758.622 (11,7%; antes 387.170) | 2026-08 a 2026-10 | ITR 09/2026, entregue em 10/11/2026 | 3 |
| 005983 | ON ITR 03/2020, 948 de 4.500 emitidas | 2020-05 a 2020-07 | ITR 06/2020 | 0 |
| 009539 | PN DFP 06/2026, 10,1 mi (32%) | 2026-09 a 2026-10 | ITR 09/2026 | 0 |
| 027910 | PN ITR 06/2025, 35 mi | 2025-09 (chave nova), depois escala sem vizinha até 2026-02 | DFP 2025 | 1 (2025-10) |

As outras posições desse tipo vêm da regra de escala:
- 011312 DFP 2021: NA no corte 2022-05.
- 019615 ITR 09/2019: NA de 2019-10 a 2020-04; nas linhas, de 2019-10 a 2020-01.
- 021440 DFP 2012: NA de 2013-03 a 2014-05, até o FRE de 26/06/2014 trazer 25.599.

## (c) Os casos lidos na E5z (quatro chaves)

| caso | resultado | certo pelo documento? |
|---|---|---|
| 006505 ITR 06/2021 | 300.000 (o número do documento) no lugar de 300 mi; +23,1% em 3 linhas | Sim (lido na E5z). |
| 019615 ITR 09/2019 e DFP 2019 | 130.000 e 370.000, sem ×1000; linhas de 2019-12 e 2020-02 a 2020-04 com +69,5%; 2019-10 a 2020-01 ficam NA | O valor final está certo. Na entrega do ITR, a única vizinha era o FRE 2018, com 1,905 mi; o ITR traz 130.000, uma distância de 14,6 vezes, fora da ordem. Por isso fica NA até chegar o DFP. |
| 011312 | O ×1000 fica nas posições de 2013, 2016-17 e 2021-22, pela ordem das vizinhas. O FRE de 2012 e 2013 traz 84,25 mi, igual. O DFP 2013 passa a NA pela chave nova a partir de 2015-04, quando o FRE revisado diz 55,86 mi; sem efeito em linhas. A linha de 2022-05 fica NA, por escala fora da ordem, até o ITR 03/2022. | 2013: certo. Em 2021-22 fica em aberto, porque a série tem tesouraria de 644 mi com emitidas de 6,44 bi (exatamente 10%). O FRE 2020 traz 30.595, e em 2023-03 as emitidas caem para 644,5 mi e a tesouraria para 64,4 mi. A escala da companhia nesses anos precisa de leitura; a regra aceita porque o ITR 06/2021 (644,02 mi contra 6,4405 bi de emitidas) fica abaixo de 10% e serve de vizinha. |
| 002429 PN 2020 | 3 ITR com 2,352 mi ×1000, escala sem vizinha; 10 linhas NA | Segue o cartão: não há FRE nem posição limpa a 400 dias, então fica NA com causa. |
| 006173 PN ITR 09/2011 | NA de 2011-11 a 2012-02 pela chave nova, depois volta | É real (DFP e FRE trazem 9.608.901); fica NA só até confirmar. |
| 022349 | 06/2020: 65.000, sem o sinal, −0,14%. 09/2020: −4.000 fica NA, 4 linhas | Sim. Nenhuma vizinha traz 4.000. |
| 023507 06 e 09/2023 | 181.400, sem o sinal; −0,67% em 12 linhas | Sim. |
| 024112 DFP 2020 e ITR 03/2026 | Passa para PN: no DFP 2020 pela espécie do FRE da mesma data, no ITR 2026 pela do documento anterior; valor igual | Sim. |
| 012653 DFP 2013 | Passa para PN pelo FRE; −0,37% a +0,53%, e 2014-05 e 2014-06 ganham valor | Sim. |
| 002453 | DFP 2024 e ITR 03/2025 passam para PN | Sim (cadeia). |
| 008656 | DFP 2016 passa para PN | Sim (cadeia). |
| 011258 | ITR 09/2013 volta para ON | Sim (cadeia). |
| 019569 | DFP e ITR de 2013-14 e de 2024-26 passam para PN. No controle, a ON de 2,15 mi do ITR 03/2014 ficava junto com a PN de 2014-12 a 2020-05 (66 linhas), e agora sai. | Sim. |
| 014826, 019909 | Nenhuma posição marcada, nenhuma linha muda | Nada a aplicar com estas chaves. |
| 027910 | ON 06/2025 e 06/2026 NA pela chave nova; ON 09/2025 NA por escala fora da ordem; PN de 35 mi ×1000 mantido | Sim nas três ON. O PN segue o que a E5z leu. |
| 013986 ITR 156475 | NA pela chave nova; 4 linhas | Sim (um dígito a mais). |

**FRE para leitura (item 4):** 024112 PN 2020-12 e 012653 PN 2013-12 saíram de `mesmo_saldo_na_outra_especie`, e 019569 PN 2013-12 também.
- **Antes:** 101 linhas em 5 companhias.
- **Agora:** 33 linhas em 3 companhias.
- **O que ficou:** 004820 ON 2020-12, 011258 PN 2012-12 e 2019-12, e 024112 ON 2018-12, todos fora do alcance das quatro chaves.

## (d) Fora da lista

Fora da lista há 63 posições marcadas em 9 companhias, e 52 linhas mudam em 8 companhias. Li todas as companhias, 11 com a 004537 e a 016632 (`saidas/e5z2_consulta2.txt` e `e5z2_consulta3.txt`):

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
| 003549 | 44 posições ON e PN de 2022-26, com 460.000 ×1000, escala sem vizinha | Nenhuma linha muda: a companhia não tem linha no painel nesses meses. |
| 004448 | ITR 06/2026 PN 1.000 ×1000, sem vizinha | Nenhuma linha muda. As emitidas de PN no documento são 2.000, uma leitura estranha do próprio ITR. |
| 016705 | DFP 2025 v2: ON pela chave nova e PN sem vizinha | Nenhuma linha nova, porque a linha já era NA. |

Nenhuma das linhas lidas mostra um valor que o documento desminta. O que fica em aberto:
- 011312, 2021-22: a escala da série precisa de leitura.
- 011991: NA sem prova possível com os documentos do pacote.

## Arquivos

- **`scripts/`:** a config da prova, a declaração (cópia da _r27), as configs das duas corridas paradas, os scripts da rodada e as três consultas, que rodaram só por `conferir`. Os scripts de consulta são:
  - `e5z2_comparar.py`
  - `e5z2_consulta2.py`
  - `e5z2_consulta3.py`
- **`saidas/`:** as saídas das consultas e os CSV `a_posicoes_conferidas`, `b_linhas_que_mudam` e `temporal_na_ate_confirmar`.
- **`logs/`:** os logs da rodada e `tempo_memoria.json`.

**Pastas novas no PC, nada apagado:**
- worktrees `ff3_fonte_20261213/repo_e5z2_f754`, `repo_e5z2_e815` e `repo_e5z2_4688`;
- pacotes `ff3_pacote_v2_25_e5z2`, `_e5z2_parada_f754` e `_e5z2_parada_e815`;
- logs em `fase_e_20261214/e5z2`.

As cópias _e5y, _e5y_controle, _e5y2* e _e5y3 continuam no lugar.
