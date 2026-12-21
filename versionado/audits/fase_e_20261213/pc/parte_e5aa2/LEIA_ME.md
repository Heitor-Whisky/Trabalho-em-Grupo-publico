# E5aa2: prova do PR 132 (head bdfbef29) contra a _r29d

O PR 132 traz duas regras da tesouraria: `TESOURARIA_VIZINHA_DISTANTE_IGUAL` e `TESOURARIA_ITEM_15_1_CONFIRMA`. O PR 131 já está no master e entrou no head por merge.

## Como rodou

- **Código e config:**
  - O worktree `C:/motor_execucoes/repo_e5aa2_bdfb` foi criado no commit bdfbef29.
  - A config (`scripts/v2_25_pacote_pc_e5aa2.json`) parte do `v2_25_pacote.json` do branch e usa as 33 regras da _r29d, os mesmos espelhos e a mesma declaração de insumos (`insumos_v2_25_largo_r27`, copiada em `scripts/`).
  - As duas regras novas estão ligadas. Ficam 32 de 35 verdadeiras; as 3 falsas são as mesmas da _r29d.
  - O critério é o contemporâneo. A pasta `rad_conferencia` é a do repositório e traz o `tesouraria_item_15_1.csv` curado.
- **Saída:**
  - `C:/motor_execucoes/ff3_pacote_v2_25_e5aa2`, uma cópia da _r29d com 198 arquivos, conferida pelo sha256.
  - Depois rodaram `cadeia --so-registrar --desde e02_documentos_acoes`, `conferir` e `linhas`, sob a trava, de 19:35 a 20:06 no horário do PC.
- **Cuidados:**
  - O C: tinha 34 GB livres no início.
  - A _r29d continuou intacta, pelo sha256.
  - O e02 leu 0 arquivos fora da declaração.

| passo | saída | tempo | pico |
|---|---|---|---|
| cadeia | 0 | 1.815 s (e02 1.751 s) | 2,82 GB |
| conferir | 1 (`tudo_ok` false contra a 2.24: 57 iguais, 26 diferentes, 9 só no pacote; a última linha do `r29d_conferir.log` dá o mesmo) | 38 s | 4,29 GB |
| linhas | 0 | 18 s | 4,09 GB |

- **Memória:** os picos de 4,29 GB e 4,09 GB são dos passos do próprio pacote, dentro da rodada. As minhas consultas rodaram por `python -m marketdata conferir` e ficaram em até 2,1 GB. A primeira esperou a vez, porque a r30 da FF3 estava com a trava.
- **Tabelas:** das 63, só 3 diferem da _r29d: `acoes_docs_tesouraria`, `acoes_docs_tesouraria_temporal` e `capitalizacao_documental` (`saidas/e5aa2_comparar.txt`).

## (a) Posições que mudam (`saidas/a_tesouraria_principal_muda.csv`, `a_tesouraria_temporal_muda.csv`)

**Na tabela principal mudam 17 posições, todas de indeterminada_escala_sem_vizinha para positivo.** Nenhuma outra coluna e nenhuma outra posição muda.

| causa nova | posições | companhia | o que muda |
|---|---|---|---|
| escala_x1000_igual_a_vizinha_distante | 3 | 002429 PN, ITR 03, 06 e 09/2020 | 2.352.000 ações, já corrigidas por ×1000; o estado passa a positivo |
| escala_do_documento_igual_a_item_15_1_do_fre | 14 | 011991 ON e PN, ITR de 03/2020 a 09/2021 e DFP 2020 | 107.000 e 217.000 viram 107 e 217, a escala do documento, sem a correção ×1000 |

- Nenhuma posição sai com `escala_do_documento_igual_a_vizinha_distante`, `escala_x1000_igual_a_item_15_1_do_fre` ou `acima_de_10pct_igual_a_*`.
- Na tabela temporal, as mesmas 17 posições mudam, cada uma com o seu corte.

## (b) Linhas que mudam (`saidas/b_linhas_mudam.csv`): 33, exatamente as esperadas

**002429, 10 linhas:**
- 9 mensais, de 2020-05 a 2021-01, e a de dezembro de 2019 (finalidade dezembro_formacao).
- Todas passam de NA para valor.
- Por exemplo, 2020-05 fica com 586,05 mi e 2020-11 com 1,321 bi.

**011991, 23 linhas:**
- 21 mensais, de 2020-06 a 2022-02, e as de dezembro de 2019 e de 2020.
- Todas passam de NA para valor.
- Por exemplo, 2020-06 fica com 8,75 mi e 2021-07 com 74,08 mi.

Nenhuma outra linha muda, em nenhuma coluna.

## (c) Fontes de cada confirmação (`saidas/c_confirmacoes_fontes.csv`)

Reconstruí a posição mais próxima de cada lado, como na regra, com o valor cru, sem levar os eventos.

**002429 PN, pela posição distante** (`saidas/c_002429_fontes_r29d.csv`):

Reconstruí as fontes a partir da _r29d, como a regra as vê. Nela, as três ITR ainda estavam indeterminadas, então não contam umas para as outras. A versão anterior deste quadro foi montada a partir da tabela final e mostrava as ITR confirmando umas às outras, o que estava errado.

| posição | fonte anterior (a que confirma) | fonte seguinte |
|---|---|---|
| ITR 92772 (ref 31/03/2020, entregue 06/05/2020) | FRE_tesouraria 89988 v4: ref 31/12/2018, entregue 09/12/2019, a 456 dias, 2.352.100 ações (razão 0,99996) | DFP 100486 (31/12/2020): 0, não confirma |
| ITR 95270 (30/06/2020, entregue 31/07/2020) | o mesmo FRE_tesouraria 89988, a 547 dias | o mesmo zero |
| ITR 97967 (30/09/2020, entregue 30/10/2020) | o mesmo FRE_tesouraria 89988, a 639 dias | o mesmo zero |

O FRE que confirma foi entregue antes de cada uma das três posições.

**011991 ON e PN, pelo item 15.1 do FRE:**
- Os FRE entregues mais perto, de cada lado, trazem 107 ações ON e 217 PN, igual à posição em todas as 14 posições (razão 1,0).
- As distâncias vão de 0 a 335 dias.
- Os FRE são 84472/85968, 92796, 95205, 97355, 98830, 99581, 105335 e 116179.

## (d) Nenhum corte usa fonte entregue depois dele (`saidas/d_por_corte_independente.csv`)

Para cada uma das 17 linhas da temporal que mudam, procurei fontes que batem a até 2% e que estavam disponíveis no corte (`estado_desde`). Usei só fontes independentes da regra nova: as posições da _r29d, onde as 17 ainda estavam indeterminadas, e o item 15.1 entregue até o corte.

- **002429:** nos 3 cortes, a fonte usada é o FRE_tesouraria 89988, entregue em 09/12/2019. Antes dele já havia FRE_tesouraria com 2,352 mi desde 2014.
- **011991:** nos 14 cortes, há pelo menos um FRE com item 15.1 entregue até o corte e a até 400 dias da referência.
  - Por exemplo, o ITR 03/2020, no corte de 30/06/2020, tem os FRE 84472, 85968 e 92796, entregues entre 31/05/2019 e 07/05/2020.
  - FRE entregues depois do corte, como o 116179 (31/05/2022) no corte de 31/08/2021, existem, mas não são necessários. O código só aceita os entregues até o corte (`_item_15_1(corte)`).
- **Sem nenhuma fonte até o corte: 0 linhas.**

## (e) 002429 e 011991

**002429:** as 10 linhas na E5aa2 (`saidas/e_002429_10_linhas.csv`). Na _r29d, todas eram NA.

| linha | valor | emitidas ON | tes ON | emitidas PN | tes PN | circulação PN |
|---|---|---|---|---|---|---|
| dez/2019 (formação) | 660,5 mi | 153,9 mi | 24 mil | 12,81 mi | 2,352 mi | 10,46 mi |
| 2020-05 | 586,1 mi | 153,9 mi | 24 mil | 12,81 mi | 2,352 mi | 10,46 mi |
| 2020-06 | 780,4 mi | 153,9 mi | 24 mil | 12,81 mi | 2,352 mi | 10,46 mi |
| 2020-07 | 1.075,0 mi | 243,9 mi | 24 mil | 12,81 mi | 2,352 mi | 10,46 mi |
| 2020-08 | 1.209,9 mi | 243,9 mi | 24 mil | 12,81 mi | 2,352 mi | 10,46 mi |
| 2020-09 | 1.205,5 mi | 243,9 mi | 24 mil | 12,81 mi | 2,352 mi | 10,46 mi |
| 2020-10 | 1.161,8 mi | 243,9 mi | 24 mil | 12,81 mi | 2,352 mi | 10,46 mi |
| 2020-11 | 1.321,0 mi | 243,9 mi | 24 mil | 12,81 mi | 2,352 mi | 10,46 mi |
| 2020-12 | 1.370,9 mi | 256,7 mi | 2,376 mi | 0 | 0 | 0 |
| 2021-01 | 1.416,7 mi | 256,7 mi | 2,376 mi | 0 | 0 | 0 |

- **8 linhas** têm 2,352 mi de PN em tesouraria.
- **Em 2020-12 e 2021-01** a PN já foi convertida: a ON fica com 2,376 mi em tesouraria, que são os 2,352 mi mais 24 mil.
- **O zero da PN da DFP 2020 em diante não muda.** As 25 posições PN, da DFP 100486 (31/12/2020) à de 30/09/2026, são todas zero, com o mesmo valor e o mesmo estado na _r29d e na E5aa2.

**011991:** as 23 linhas têm tesouraria de 107 ON e 217 PN, com emitidas de 686.000 ON e 1.372.000 PN.

## (f) 011312 de 2020-10 a 2023-06 (`saidas/f_011312.csv`)

**Linha a linha, mensal:**

| meses | emitidas ON (documento) | tesouraria ON (documento) | série |
|---|---|---|---|
| 2020-10 a 2021-04 | 5,7965 bi | 30 mil | 5,7965 bi / 30 mil |
| **2021-05 a 2021-07** | **6,4405 bi** (ITR 105574 a 106730) | **30 mil** (ITR 103972 e 106352) | **mistura** |
| 2021-08 a 2021-10 | 6,4405 bi | 644,02 mi (ITR 107583) | 6,4405 bi / 644 mi |
| **2021-11 a 2022-04** | **6,4405 e 6,4453 bi** | **30 mil** (ITR 109727) | **mistura** |
| 2022-05 | NA (indeterminada_escala_fora_da_ordem_das_vizinhas) | | |
| 2022-06 a 2022-12 | 6,4453 bi | 644,05 mi | 6,4405 bi / 644 mi |
| 2023-01 a 2023-06 | 644,5 mi | 64,4 mi | 6,4405 bi / 644 mi, depois do grupamento de 10 para 1 |

- **Sim, 9 linhas mensais misturam as séries:** 2021-05, 2021-06, 2021-07 e de 2021-11 a 2022-04.
  - Nelas, a emitida vem da série de 6,44 bi e a tesouraria da série de 30 mil.
  - A circulação fica em 6,4405 bi; nos meses de 644 mi, ela é 5,79 bi.
- **De dezembro,** 2020 é coerente na série de 5,7965 bi e 30 mil, e 2021 e 2022 são coerentes na de 6,44 bi e 644 mi.
- **De 2023 em diante, não é uma terceira escala.** É o grupamento de 10 para 1, com data ex em 09/01/2023, que está no `eventos_ledger` para ON e PNA. A fonte é o FRE, e a data ex foi estimada pelo salto de preço.
  - Emitidas e tesouraria são as da série de 6,44 bi e 644 mi, levadas pelo evento.
  - A PN vai de 1,812 mi para 181,2 mil, também levada pelo evento.
- **Nada disso vem do PR 132:** essas linhas são iguais na _r29d. Não conclui que é erro do código; o caso precisa ser lido nos documentos.

## (g) Linhas que seguem NA por indeterminada_* (`saidas/g_na_indeterminada_por_companhia.csv`)

**São 41 linhas, em 12 companhias: 38 mensais e 3 de dezembro.** Todas estão com `me_documental` nulo.

A versão anterior deste quadro somava 46, porque contava duas vezes a linha em que ON e PN têm causa. Agora conto cada linha uma vez.

| companhia | causa | linhas (mensais + dezembro) | meses |
|---|---|---|---|
| 004537 | PN acima_de_10pct_sem_documento_que_confirme | 1 | 2020-06 |
| 006173 | PN acima_de_10pct | 4 | 2011-11 a 2012-02 |
| 011312 | ON escala_fora_da_ordem_das_vizinhas | 1 | 2022-05 |
| 013986 | ON acima_de_10pct | 4 | 2026-04 a 2026-07 |
| 016632 | PN acima_de_10pct | 3 | 2026-08 a 2026-10 |
| 016705 | PN acima_de_10pct | 2 | 2023-10 e 2023-11 |
| 019615 | ON escala_fora_da_ordem_das_vizinhas | 4 | 2019-10 a 2020-01 |
| 021148 | ON escala_fora_da_ordem_das_vizinhas | 3 | 2026-08 a 2026-10 |
| 021440 | ON escala_fora_da_ordem_das_vizinhas | 4 (3 + 1) | 2012-12 a 2013-05 |
| 022187 | ON acima_de_10pct | 3 (2 + 1) | 2022-12 a 2023-04 |
| 022349 | ON negativa_sem_vizinha_igual | 4 | 2020-11 a 2021-02 |
| 027910 | acima_de_10pct e escala_sem_vizinha, em ON e PN | 8 | 2025-10 a 2026-10 |

## Arquivos e pastas

- **`scripts/`:**
  - a config e a declaração;
  - `tudo_e5aa2.sh` e `sob_trava_e5aa2.py`;
  - `rodar.sh`, que agora roda a partir do `repo_e5aa2_bdfb`, porque o `wt_e5f_codigo` foi removido na limpeza;
  - `e5aa2_comparar.py`, `e5aa2_consulta2.py` e `e5aa2_consulta3.py`. A consulta 3 é a da revisão: fontes da 002429 tiradas da _r29d, linhas únicas em (g) e eventos da 011312.
- **`saidas/`:** os CSVs e os textos de saída.
- **`logs/`:** os logs da rodada e `tempo_memoria.json`.
- **Pastas novas no PC:** `repo_e5aa2_bdfb`, `ff3_pacote_v2_25_e5aa2` e `fase_e_20261214/e5aa2`. Nada foi apagado.
