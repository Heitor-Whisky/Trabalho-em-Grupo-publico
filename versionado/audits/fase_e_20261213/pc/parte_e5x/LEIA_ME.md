# E5x: comparadores entregues depois da aprovação do evento e quadros já na base nova (consulta, sem mudar código)

Pedida pela revisão do PR 124, depois da E5w (caso 025399). Esta versão substitui a do commit 92869d01. Mudou o seguinte:

- N1 passa a contar as posições sem documento anterior à aprovação;
- o M1 testa três escolhas do documento "anterior";
- a estimativa inclui as classes PN;
- há uma lista de linhas depois da data ex.

## Como medi

- **Base consultada:** o controle da E5w, `C:/motor_execucoes/ff3_pacote_v2_25_e5w_controle`. É o código do PR 124 em `7fe9dd5f`, com a chave `TESOURARIA_BASE_DAS_EMITIDAS` desligada e as três chaves do master ligadas. A consulta só lê; não rodei cadeia.
- **Script:** `scripts/e5x_consulta.py`, rodado por `marketdata conferir --teto 4` (pico 0,34 GB). Log em `saidas/log_e5x_consulta_controle.txt`.
- **Eventos:** os mesmos que o e02 usa (`eventos_composicao`; razão da espécie = média das classes PN, como em `eventos_especie`).
- **Data de "aprovação ou divulgação":** a menor entre duas datas:
  - `data_aprovacao` do razão (`eventos_ledger`);
  - `ipe_evento_data` (`eventos_comprovacao`), que é a data de entrega do IPE que comunica o evento. Pode ser a convocação, antes da aprovação: no 017671 o IPE é de 11/03/2025 e a aprovação, de 13/03.

  Todas as 183 posições têm pelo menos uma das duas. Só pela `data_aprovacao` do razão, 152 têm data, e em 20 o comparador foi entregue depois dela.
- **Comparador:** refeito como o `alinhar_base`:
  - mesma espécie, data_ref anterior, entregue até a entrega do documento, quantidade positiva, ordem data_ref, data_pub, e uso o último (`ant[-1]`);
  - comparador corrigido pela D10 entra dividido pelo fator, na referência efetiva;
  - a regra de 1% decide: pré, senão pós, senão indeterminada. Sem comparador, o resultado é indeterminada.

  O comparador refeito reproduz o ln e a base da cadeia nas 183 posições.

## N1. Posições cuja base o `alinhar_base` decidiu, com comparador entregue depois da aprovação ou divulgação

- **Universo:** 183 posições ITR/DFP de 84 companhias. A base é `pre_evento`, `pos_evento` ou `indeterminada`, e há evento entre data_ref e data_pub.
- **Comparador entregue no dia da aprovação ou divulgação, ou depois:** **50 posições / 30 companhias**. São 35 pré, 13 pós e 2 indeterminadas (`saidas/n1_posicoes.csv`).
  - Em 9 delas, a cadeia já tratou o comparador como antecipado (FRE `pos_evento_quadro_17_1_antecipado*` ou `fre_quadro_17_1_base_anterior_reconciliada`).
  - As outras 41 usam comparador sem marca.

**Refazendo com o último documento entregue antes da aprovação ou divulgação, mudam de base 6 posições.** Em 3 delas não existe documento anterior, e o resultado vira indeterminada.

| posição | evento | base hoje (comparador) | sem o comparador posterior | quem está certo |
|---|---|---|---|---|
| 025399 ON ITR 142510 (30/09/2024) | grupamento 25:1, ex 08/10/2024, IPE 28/08 | pré (FRE 141742, 16/09, 9.140.944, já agrupado) | **pós** (ATA 1263840, 29/07, 228.523.689) | **a nova**: 9.140.948 = 228.523.689 × 0,04 |
| 012572 ON ITR 130490 (30/06/2023) | grupamento 2:1, ex 10/07/2023, aprovação 15/05 | pós (FRE 128669, 29/06, 85.311.011) | indeterminada (ITR 126511, 12/05, 12.704.000) | **a de hoje**: 85,3 mi × 0,5 = 42,66 mi; o capital subiu de 12,7 para 85,3 mi entre 12/05 e 29/06 |
| 027626 ON ITR 160887 (30/06/2026) | grupamento 10:1, ex 09/07/2026, aprovação 15/05 | pós (FRE 159246, 26/06, 400.115.142) | indeterminada (FRE 156922, 08/05, 359.103.340) | **a de hoje**: 400,1 mi × 0,1 = 40,01 mi; o capital subiu entre 08/05 e 26/06 |
| 025690 ON ITR 104136 (31/03/2021) | desdobramento 2,5, ex 09/04/2021, aprovação 19/03 | pós (DFP 100167, 22/03, 114.620.829) | indeterminada (nenhum documento antes) | **a de hoje**: 114,62 mi × 2,5 = 286,55 mi = o ITR |
| 012696 ON ITR 96120 (30/06/2020) | desdobramento 1:40, ex 28/07/2020, aprovação 25/06 | pré (ITR 94279, 25/06, 66.448) | indeterminada (nenhum documento antes) | **a de hoje**: o ITR repete 66.448; depois da data ex a linha tem 2.657.920 = 66.448 × 40 |
| 012696 PN ITR 96120 | idem | pré (ITR 94279, 126.462) | indeterminada | **a de hoje**, pelo mesmo motivo |

**Linhas afetadas** (`saidas/n1_linhas.csv`, 19 linhas):

- **025399:** 4 linhas mensais, 2024-11 a 2025-02. Usam só a tesouraria. No controle não mudam. Com o PR 124 ligado, a base pós desfaz o erro da E5w (2024-11: R$ 248,9 mi em vez de R$ 250,4 mi).
- **012572:** 3 linhas mensais, 2023-08 a 2023-10, que usam as emitidas do ITR. Com indeterminada, a quantidade ON cairia à metade depois da data ex. Estimativa (vizinhos: R$ 164,6 mi em 2023-07 e R$ 158,4 mi em 2023-11):

  | linha | hoje | estimado |
  |---|---|---|
  | 2023-08 | R$ 137,3 mi | ≈ R$ 93,4 mi (−32%) |
  | 2023-09 | R$ 143,4 mi | ≈ R$ 102,4 mi |
  | 2023-10 | R$ 103,9 mi | ≈ R$ 70,6 mi |

- **025690** (3 linhas, 2021-05 a 2021-07), **012696** (6 linhas, ON e PN, 2020-08 a 2020-10) e **027626** (3 linhas, 2026-08 a 2026-10): usam só a tesouraria do ITR, então nada muda no controle.
  - Com o PR 124, a base indeterminada levaria a tesouraria à data do balanço.
  - No 012696, a data é a mesma: sem efeito.
  - No 027626, a tesouraria é 0.
  - No 025690, a tesouraria ITR passaria a pré (× 2,5 depois da data ex). Não estimei esse valor.

**Conclusão N1.** "Usar só comparador entregue antes da aprovação" acerta 1 caso (025399) e erra 5 (012572, 027626, 025690 e 012696 ON/PN). Os erros vêm de duas causas: o capital mudou depois da aprovação, ou não existe documento anterior. Não serve como regra igual para todas as companhias.

## M1. Documentos entregues entre a aprovação ou divulgação e a data ex, já na base nova

**Critério.** Documento ITR, DFP ou FRE entregue nesse intervalo, com evento de |ln razão| > 1%. A quantidade tem de bater a 1% com a do documento "anterior" vezes a razão, e não bater sem a razão. Testei três escolhas do anterior, todas entre os entregues antes da aprovação ou divulgação:

- **A:** o último entregue;
- **B:** o de referência mais recente;
- **C:** qualquer um com referência até 400 dias antes da aprovação.

**Resultado (união das três):** **58 documentos / 34 companhias** (`saidas/m1_documentos.csv`, colunas `pega_A/B/C`).
- 46 a cadeia já corrige como antecipados: 39 `pos_evento_quadro_17_1_antecipado_sem_17_3`, 5 `pos_evento_quadro_17_1_antecipado`, 2 `pos_evento_antecipado_confirmado`.
- **12** não são corrigidos: 10 FRE e 2 ITR, com `sem_evento_no_intervalo`, em **6 companhias**.

**Sensibilidade à escolha do anterior:**

| escolha | dos 58 | dos 12 sem correção |
|---|---|---|
| A (último entregue) | 49 | 4 |
| B (referência mais recente) | 51 | 5 |
| C (qualquer, 400 dias) | 54 | 10 |

- O 025399 FRE 141742 só aparece com B ou C. Com A, o anterior é o ITR do 2º trimestre (entregue em 06/08, depois da ATA de 29/07), que ainda não tinha o cancelamento de 10,1 mi de ações em tesouraria.
- 000094, 010456 e 021091 só aparecem com C.
- 011975 só aparece com A ou B, porque o anterior tem mais de 400 dias.

Os 12 documentos sem correção:

| documento | entregue | quantidade | evento (ex) | aprovação/IPE | anterior | pega |
|---|---|---|---|---|---|---|
| 000094 ON/PN FRE 36484 v8 | 29/04/2014 | 11.841.369 / 745.893 | razão 1,1066 (15 e 20/05/2014) | IPE 03/04/2014 | FRE 31493 | C (ln −0,78%) |
| 000094 ON/PN ITR 37386 | 13/05/2014 | 11.841.000 / 746.000 | idem | idem | FRE 31493 | C |
| 010456 ON/PN FRE 25197 v5 | 22/03/2013 | 199.676.488 / 189.124.980 | 1,1 (25/04/2013) | IPE 15/03/2013 | FRE 15421 | C |
| 011975 ON/PN FRE 84053 v12 | 27/05/2019 | 1.800.000 / 3.600.000 | 0,2 (10/06/2019) | IPE 17/04/2019 | FRE 66085 | A, B |
| 012653 ON FRE 34021 v6 e 34988 v7 | 16/01 e 05/03/2014 | 345.102.174 | 1,0892 (26/03/2014) | aprovação 07/01/2014 | FRE 33482 | A, B, C |
| 021091 ON FRE 35472 v13 | 24/03/2014 | 605.059.489 | 1,1 (23/04/2014) | IPE 21/03/2014 | FRE 24740 | C |
| 025399 ON FRE 141742 v6 | 16/09/2024 | 9.140.944 | 0,04 (08/10/2024) | IPE 28/08/2024 | ATA 1263840 | B, C |

**Linhas com essas quantidades e preço de antes da data ex** (`saidas/m1_linhas.csv`). A estimativa divide pela razão a parte das espécies afetadas, PN com as classes:

| cia | linha | hoje | estimado | mês anterior | mês seguinte |
|---|---|---|---|---|---|
| 025399 | mensal 2024-09 | R$ 10,4 mi | R$ 260,5 mi | R$ 299,4 mi | R$ 218,6 mi |
| 011975 | dezembro_formacao 2018-12 (ON + PN) | R$ 19,7 mi | ≈ R$ 98,5 mi | R$ 106,7 mi | R$ 79,9 mi |
| 011975 | mensal 2019-05 (ON + PN) | R$ 5,3 mi | ≈ R$ 26,4 mi | R$ 39,3 mi | R$ 3,2 mi |
| 000094 | mensal 2014-04 (ON + PN) | R$ 249,0 mi | ≈ R$ 225,0 mi | R$ 245,5 mi | R$ 271,4 mi |
| 010456 | mensal 2013-03 (ON + PN) | R$ 5,09 bi | ≈ R$ 4,63 bi | R$ 5,14 bi | R$ 5,40 bi |
| 021091 | mensal 2014-03 | R$ 6,97 bi | ≈ R$ 6,34 bi | R$ 6,56 bi | R$ 6,41 bi |
| 012653 | mensal 2014-01 | R$ 11,36 bi | ≈ R$ 11,00 bi | R$ 10,48 bi | R$ 10,91 bi |
| 012653 | mensal 2014-02 | R$ 10,91 bi | ≈ R$ 10,59 bi | R$ 11,36 bi | R$ 10,94 bi |

Notas sobre a tabela:
- **011975:** a correção da primeira versão foi feita. A PN entra pela classe (R$ 3,49 mi em 2018-12 = 3,6 mi × 0,97). A linha de 2019-06 (R$ 3,2 mi) não usa estes documentos e fica fora desta consulta.
- **000094:** o ln com a razão é −0,78%, perto do limite de 1%. É o caso menos seguro.

**Linhas depois da data ex que ainda usam esses documentos** (`saidas/m1_linhas_depois_do_ex.csv`, 3 linhas):
- **010456, 2013-04:** q_ON = 219.644.137 = 199.676.488 × 1,1. A razão foi aplicada **de novo** sobre uma quantidade que já era pós. Vale o mesmo para a PN. O erro é de cerca de +10%: R$ 5,40 bi, contra ≈ R$ 4,91 bi.
- **012653, 2014-03:** q_ON = 1.712,8 mi para um FRE de 345,1 mi. Há outro fator além da bonificação de 8,9%, provavelmente um desdobramento no mesmo mês. Não confirmei se a razão foi aplicada duas vezes.

**Por que a cadeia não pegou esses documentos.** Nos 12, `evento_pos_razao` e `evento_pos_aprovado_em` estão vazios, e a `data_autorizacao_17_1` é antiga:
- 025399: 15/12/2020;
- 011975: 30/04/2014;
- 010456: 25/04/2012;
- 021091: 22/04/2013;
- 000094: 19/11/2013 no FRE; no ITR não há.

As regras do quadro 17.1 antecipado (e02, perto das linhas 1157 e 1204) dependem dessa data. Pela D41, um FRE com o 17.1 autorizado mais de 120 dias antes da data ex é tratado como defasado. Ou seja, o FRE atualizou a quantidade sem atualizar a data de autorização, e a cadeia não o reconhece.

O 012653 é a exceção: autorização em 07/01/2014, igual à aprovação. Não li por que ele escapou.

Para o 025399, falta também a `data_aprovacao` no razão (o evento é CURADO); só há o IPE.

A D35 (`pos_evento_antecipado_confirmado`) também não pega o 025399. Ela exige um só evento entre o documento e o seguinte, e o seguinte é o ITR de 30/09, antes da data ex.

## Leitura conjunta

- Dos 41 comparadores sem marca de N1, **só um** está na lista do M1 sem correção: o FRE 141742 do 025399, comparador do ITR 142510.
- Portanto, um teste do tipo M1 corrigiria o 025399 (a linha 2024-09 e a prova "pré" que a tesouraria herda no PR 124) sem mexer em 012572, 027626, 025690 e 012696.
- O teste: tratar como antecipado o documento entregue depois da aprovação ou divulgação cuja quantidade é a anterior × razão a 1%, e não a anterior. Isso quer dizer dividir pela razão até a véspera da data ex e não aceitá-lo como prova pré.
- Ele atingiria 12 documentos de 6 companhias, 8 linhas antes da data ex e as linhas depois da data ex com dupla aplicação (010456).
- Isso é estimado, não rodado. A propagação pelas cadeias (e03/e04) não foi refeita, e a escolha do anterior muda o alcance (tabela de sensibilidade).
- Não mexi no código; é decisão.

## Arquivos

- `saidas/n1_posicoes.csv`: as 183 posições, com o comparador da cadeia, o anterior à aprovação, as duas bases, `sem_comp2` e a coluna só pela data de aprovação do razão;
- `saidas/n1_linhas.csv`: as 19 linhas dos 6 documentos que mudariam;
- `saidas/m1_documentos.csv`: os 58 documentos, com rótulo da cadeia, `pega_A/B/C` e as datas do 17.1, do razão e do IPE;
- `saidas/m1_linhas.csv` e `saidas/m1_linhas_depois_do_ex.csv`;
- `scripts/e5x_consulta.py`, `scripts/rodar.sh`, `scripts/fila.sh`.

Não apaguei nada nem criei pasta pesada; só `C:/motor_execucoes/fase_e_20261214/e5x` (logs e CSV).
