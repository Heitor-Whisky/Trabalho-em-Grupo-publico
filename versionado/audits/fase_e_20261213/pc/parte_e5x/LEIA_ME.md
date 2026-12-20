# E5x: comparadores entregues depois da aprovação do evento e quadros já na base nova (consulta, sem mudar código)

Pedida pela revisão do PR 124, depois da E5w (caso 025399).

## Como medi

- **Base consultada:** o controle da E5w, `C:/motor_execucoes/ff3_pacote_v2_25_e5w_controle`. É o código do PR 124 em `7fe9dd5f` com a chave `TESOURARIA_BASE_DAS_EMITIDAS` desligada, mais as três chaves do master. A consulta só lê; não rodei cadeia.
- **Script:** `scripts/e5x_consulta.py`, rodado por `marketdata conferir --teto 4` (pico 0,4 GB). Log em `saidas/log_e5x_consulta_controle.txt`.
- **Eventos:** os mesmos que o e02 usa. Saem de `eventos_composicao`, e a razão da espécie é a média das classes PN, como em `eventos_especie`.
- **Data de "aprovação ou divulgação":** para cada evento, a menor entre a `data_aprovacao` do razão (`eventos_ledger`) e a data do IPE do evento (`eventos_comprovacao.ipe_evento_data`). Todos os casos tinham essa data.
- **Comparador:** refiz o comparador do `alinhar_base` como o código faz:
  - mesma espécie, data_ref anterior à do documento, entregue até a entrega dele, quantidade positiva, na ordem data_ref, data_pub, e uso o último (`ant[-1]`);
  - comparador corrigido pela D10 entra pela quantidade dividida pelo fator e pela referência efetiva;
  - a regra de 1% decide: pré, senão pós, senão indeterminada.
- **Conferência:** o comparador refeito reproduz o ln e a base da cadeia nas 183 posições (183/183).

## N1. Posições cuja base o `alinhar_base` decidiu e o comparador veio depois da aprovação

- **Universo:** **183** posições ITR/DFP de 84 companhias. As emitidas têm base `pre_evento`, `pos_evento` ou `indeterminada`, e há evento entre data_ref e data_pub.
- **Comparador entregue no dia da aprovação ou divulgação, ou depois:** **50 posições / 30 companhias**. Destas, 35 são pré, 13 pós e 2 indeterminadas (`saidas/n1_posicoes.csv`, coluna `comp_depois_da_aprov`).
  - Em 9 das 50, a cadeia já tratou o comparador como antecipado: FRE com base `pos_evento_quadro_17_1_antecipado*` ou `fre_quadro_17_1_base_anterior_reconciliada`. Nesses casos, a prova já é feita na base anterior.
  - As outras 41 usam um comparador que a cadeia vê como `sem_evento_no_intervalo` ou como ITR/DFP.

**Refazendo com o último documento entregue antes da aprovação ou divulgação: mudam de base 3 posições.**

| posição | base hoje | comparador hoje | comparador anterior à aprovação | base com ele | quem está certo |
|---|---|---|---|---|---|
| 025399 ON ITR 142510 (30/09/2024), grupamento 25:1, ex 08/10/2024, IPE 28/08 | pré | FRE 141742 (16/09), 9.140.944, já agrupado | ATA 1263840 (29/07), 228.523.689 | **pós** (ln pós 5e-8) | **a nova**: as emitidas do ITR, 9.140.948 = 228.523.689 × 0,04, estão na base agrupada |
| 012572 ON ITR 130490 (30/06/2023), grupamento 2:1, ex 10/07/2023, aprovação 15/05 | pós | FRE 128669 (29/06), 85.311.011 | ITR 126511 (12/05), 12.704.000 | indeterminada | **a de hoje**: 85,3 mi × 0,5 = 42,66 mi = as emitidas do ITR. Entre 12/05 e 29/06 houve aumento de capital (12,7 → 85,3 mi), e o comparador antigo não o vê |
| 027626 ON ITR 160887 (30/06/2026), grupamento 10:1, ex 09/07/2026, aprovação 15/05 | pós | FRE 159246 (26/06), 400.115.142 | FRE 156922 (08/05), 359.103.340 | indeterminada | **a de hoje**: 400,1 mi × 0,1 = 40,01 mi = as emitidas do ITR. Entre 08/05 e 26/06 o capital passou de 359,1 para 400,1 mi |

**Linhas afetadas** (`saidas/n1_linhas.csv`, 10 linhas):

- **025399:** 4 linhas mensais, 2024-11 a 2025-02. Usam só a tesouraria do ITR, porque as emitidas vêm de FRE.
  - No controle (chave desligada) não mudam.
  - Com o PR 124 ligado, a base pós corrigiria o erro que a E5w achou: a tesouraria volta a 57.112 e as linhas, aos valores do controle (2024-11: R$ 248,9 mi em vez de R$ 250,4 mi, −0,6%).
- **012572:** 3 linhas mensais, 2023-08 a 2023-10. Usam as emitidas deste ITR (42.655.000 ON).
  - Com base indeterminada, a quantidade passaria à data do balanço e seria multiplicada por 0,5 depois da data ex.
  - Estimativa por linha (só a parte ON cai à metade): 2023-08 de R$ 137,3 mi para cerca de R$ 93,4 mi (−32%), 2023-09 de R$ 143,4 mi para cerca de R$ 102,4 mi, 2023-10 de R$ 103,9 mi para cerca de R$ 70,6 mi. Os vizinhos são R$ 164,6 mi (2023-07) e R$ 158,4 mi (2023-11).
  - Os valores de hoje são os coerentes.
- **027626:** 3 linhas mensais, 2026-08 a 2026-10. Usam só a tesouraria do ITR, que é 0. Nenhum valor muda.

**Conclusão N1.** "Comparador entregue antes da aprovação" acerta o 025399, mas erra 012572 e 027626. Nesses dois, o capital mudou entre a aprovação e o comparador, e o comparador mais antigo não vê essa mudança. Como regra igual para todas as companhias, ela troca 1 erro por 2.

O que distingue o 025399 é outra coisa: o comparador (FRE 141742) já estava na base nova, e a cadeia não o marcou. Isso é o M1.

## M1. Documentos entregues entre a aprovação ou divulgação e a data ex já na base nova

**Critério.** Documento ITR, DFP ou FRE entregue entre a aprovação ou divulgação e a data ex, com evento de |ln razão| > 1%. A quantidade dele tem de bater a 1% com a do documento de referência mais recente entregue antes da aprovação vezes a razão, e não bater sem a razão.

**Resultado:** **51 documentos / 32 companhias**, todos FRE (`saidas/m1_documentos.csv`). Nenhum ITR ou DFP passou no critério.
- **46** a cadeia já corrige: tem fator para a base anterior e trata o documento como antecipado. São 39 `pos_evento_quadro_17_1_antecipado_sem_17_3`, 5 `pos_evento_quadro_17_1_antecipado` e 2 `pos_evento_antecipado_confirmado`.
- **5** a cadeia não corrige: ficam com `sem_evento_no_intervalo`.

| documento | entregue | quantidade | evento | aprovação/IPE | anterior |
|---|---|---|---|---|---|
| 011975 ON FRE 84053 v12 | 27/05/2019 | 1.800.000 | razão 0,2 (5:1), ex 10/06/2019 | 17/04/2019 | FRE 66085: 9.000.000 |
| 011975 PN FRE 84053 v12 | 27/05/2019 | 3.600.000 | razão 0,2, ex 10/06/2019 | 17/04/2019 | FRE 66085: 18.000.000 |
| 012653 ON FRE 34021 v6 | 16/01/2014 | 345.102.174 | razão 1,0892, ex 26/03/2014 | 07/01/2014 | FRE 33482: 316.827.563 |
| 012653 ON FRE 34988 v7 | 05/03/2014 | 345.102.174 | razão 1,0892, ex 26/03/2014 | 07/01/2014 | FRE 33482: 316.827.563 |
| 025399 ON FRE 141742 v6 | 16/09/2024 | 9.140.944 | razão 0,04 (25:1), ex 08/10/2024 | 28/08/2024 | ATA 1263840: 228.523.689 |

**Linhas em que essas quantidades entram com preço de antes da data ex** (`saidas/m1_linhas.csv`). A estimativa divide pela razão a parte da espécie (me_E / razão):

| cia | linha | hoje | estimado | mês anterior | mês seguinte |
|---|---|---|---|---|---|
| 025399 | mensal 2024-09 | R$ 10,4 mi | R$ 260,5 mi | R$ 299,4 mi | R$ 218,6 mi |
| 011975 | dezembro_formacao 2018-12 | R$ 19,7 mi | R$ 84,5 mi | R$ 106,7 mi | R$ 79,9 mi |
| 011975 | mensal 2019-05 | R$ 5,3 mi | R$ 18,7 mi | R$ 39,3 mi | R$ 3,2 mi |
| 012653 | mensal 2014-01 | R$ 11,36 bi | R$ 11,00 bi | R$ 10,48 bi | R$ 10,91 bi |
| 012653 | mensal 2014-02 | R$ 10,91 bi | R$ 10,59 bi | R$ 11,36 bi | R$ 10,94 bi |

Observações sobre essas linhas:
- **011975:** só a parte ON entra no cálculo, porque a linha traz q_PN = 0 nesses meses. A estimativa cobre só a ON. O mês seguinte ao de 2019-05 (R$ 3,2 mi) também é estranho e merece leitura à parte.
- **011975, dezembro_formacao 2018-12:** usa um FRE entregue em maio de 2019 com o preço de 28/12/2018. É a convenção da formação; mesmo assim, a quantidade está na base de depois de um evento que ainda não tinha data ex.
- **012653:** é uma bonificação de 8,9%. O erro é de cerca de +3%.

**Por que a cadeia não pegou o FRE 141742 do 025399.** A regra D35 (`pos_evento_antecipado_confirmado`, e02 linha 1314) exige três coisas: os dois documentos seguintes iguais ao FRE, um só evento entre o FRE e o primeiro deles, e o segundo depois da data ex. O primeiro documento seguinte é o ITR 142510, de referência 30/09, antes da data ex de 08/10. Entre 16/09 e 30/09 não há evento, então a condição "um só evento" falha. Os casos 011975 e 012653 não passei pela mesma leitura.

## Leitura conjunta

- O defeito do 025399 vem de um quadro antecipado (FRE já na base nova antes da data ex) que a cadeia não reconhece. Ele aparece em dois lugares:
  - a linha 2024-09, com preço de antes da data ex e quantidade agrupada (cerca de 25× abaixo);
  - o comparador "pré" do ITR seguinte, que a E5w mostrou ser herdado pela tesouraria no PR 124.
- Um teste do tipo M1 corrigiria as duas coisas sem perder 012572 e 027626: documento entregue depois da aprovação ou divulgação cuja quantidade é a anterior × razão a 1%, e não a anterior.
- Uma regra no estilo das que existem: tratar esse documento como antecipado (dividir pela razão até a véspera da data ex) e não aceitá-lo como prova pré.
- Medida pela M1, ela atinge 5 documentos de 3 companhias e 5 linhas com valor.
- Não mexi no código; é decisão.

## Arquivos

- `saidas/n1_posicoes.csv`: as 183 posições, com o comparador da cadeia, o anterior à aprovação e as duas bases;
- `saidas/n1_linhas.csv`: linhas que usam os 3 documentos que mudariam;
- `saidas/m1_documentos.csv`: os 51 documentos, com o rótulo da cadeia e se ela divide pela razão;
- `saidas/m1_linhas.csv`: as 7 linhas (5 com valor), com estimativa e vizinhos;
- `scripts/e5x_consulta.py`, `scripts/rodar.sh`, `scripts/fila.sh`.

Não apaguei nada nem criei pasta pesada; só `C:/motor_execucoes/fase_e_20261214/e5x` (logs e CSV).
