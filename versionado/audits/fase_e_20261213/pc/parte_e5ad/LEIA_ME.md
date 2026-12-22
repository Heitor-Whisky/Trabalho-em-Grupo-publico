# E5ad: cancelamento de ações em tesouraria com recompra no meio

**O que é:** só leitura. Rodei pelo `conferir` e não baixei nem apaguei nada.

**O mecanismo:**
- A companhia cancela ações que estavam em tesouraria e volta a recomprar antes da posição seguinte.
- As emitidas da linha caem (Delta negativo), mas a tesouraria seguinte não cai na mesma quantidade, porque a recompra repõe parte dela.
- Por isso a regra do PR 134 não marca a linha: o motivo dela é `seguinte_nao_confirma`.

**Fontes, todas já no PC:**
- `diag_motivos.csv` da E5ac (rodada f0bd8150);
- FRE dos dados abertos (`fre_capital_20261207`): movimentação de tesouraria, reduções de capital e 15.1;
- trechos do RAD (`fre_versoes_rad_20261207`, 9.257 versões das companhias);
- fluxos do e02 do pacote `_e5ac2`;
- índice do IPE (`trava_provas_20261210/baixados/ipe`).

## Universo

**Regra:** motivo `seguinte_nao_confirma`, Delta < 0 e |Delta| ≤ 1,01 × tesouraria levada.

| grupo | linhas×espécie | linhas | companhias |
|---|---|---|---|
| universo | 148 | 142 | 44 |
| mesma condição, seguinte a mais de 400 dias | 6 | 6 | 1 (021130) |
| controle: marcadas pela E5ac com Delta < 0 | 136 | 132 | 40 |

O controle tem 136 e não 142: são as 142 em queda da E5ab menos as 6 da 021130, que a regra deixa de fora.

**Contagens, sem detalhe:**
- Delta < 0 que não cabe na tesouraria (|Delta| acima de 1,01 × tesouraria levada) e acima de 1%: 647 linhas×espécie.
  - 464 com motivo `seguinte_nao_confirma`, 172 com `seguinte_a_mais_de_400_dias`, 8 com `sem_posicao_seguinte` e 3 marcadas.
- |Delta| até 1%: 38.306, sendo 6.528 com Delta < 0 e 21.557 com Delta = 0.

## Provas

**Os testes, por linha×espécie** (`saidas/e5ad_universo.csv`, uma coluna por teste):
1. **Movimentação de tesouraria do FRE** (dados abertos e RAD, todas as versões):
   - Tomo os exercícios que cruzam o intervalo entre a referência da tesouraria e a da âncora.
   - **Confirma** se o cancelamento de um exercício bate com |Delta| a 0,5%, ou se bate a soma dos cancelamentos.
   - **Inclui** se o cancelamento é maior que |Delta|.
   - **Contradiz** se os exercícios cobrem o intervalo e o cancelamento é zero ou menor.
   - Guardo a conta saldo inicial + aquisição − alienação − cancelamento = saldo final.
2. **Redução de capital no FRE** (17.x, dados abertos e RAD), com data no intervalo e quantidade a 0,5%; e o fluxo negativo do e02.
3. **IPE:** ato com "cancel…" e "tesouraria" ou "ações" no assunto, com data no intervalo. Só serve de indício, porque o índice não traz a quantidade.
4. **O próprio FRE da âncora:** o 15.1 dos dados abertos, ou a movimentação dele, dá a tesouraria já reduzida, a 1%.

**Classes:**
- **provada:** algum dos testes 1, 2 ou 4 confirma;
- **contradita:** o teste 1 contradiz e nada prova;
- **sem prova:** o resto.

A data da prova é a primeira entrega de um documento que prova.

| grupo | provada | contradita | sem prova |
|---|---|---|---|
| universo | **37** (12 companhias) | 2 (2) | 109 (32) |
| mais de 400 dias | 6 (021130, redução do FRE de 09/06/2015) | 0 | 0 |
| controle E5ac | 18 (8) | 3 (2) | 115 (34) |

**Universo:**
- **Provadas:**
  - 34 pela movimentação, todas com a identidade do saldo fechando;
  - 2 pela redução (020575);
  - 1 pelo 15.1 da âncora (020125, que fica com tesouraria zero).
  - Em 35 das 37, a prova é posterior à data de informação (mediana de 271 dias depois).
- **Mecanismo confirmado** em todas as provadas: no mesmo exercício há cancelamento igual ao Delta e aquisição. Exemplos:
  - 016101 2015: 29,9 mi + 11,9 mi − 1,2 mi − 30,0 mi = 10,6 mi;
  - 016292 2016: 62,5 + 11,1 − 0,1 − 60,0 = 13,5 mi;
  - 004170 2021: cancelamento de 152,0 mi, com aquisição de 291,2 mi.
- **Contraditas:** as duas são de dezembro_formacao.
  - 020710 2018-12: exercício de 2018 com cancelamento 0.
  - 022799 2014-12: exercício de 2015 com cancelamento 0.
- **Sem prova: por que são 109.**
  - O FRE deixou de trazer a movimentação de tesouraria a partir do exercício de 2022 (o último exercício nos dados abertos é 2022, e no RAD 06/2022).
  - Por isso, das 95 linhas×espécie sem movimentação, 80 têm o intervalo de 2022 em diante.
  - Na maioria das 109, o IPE tem ato de cancelamento de ações em tesouraria no intervalo (139 das 148 do universo têm o indício), mas sem quantidade.
  - Exemplos: 021016 (2024-11-06, "Cancelamento de Ações"), 025062, 021350.

**Teste 4 (âncora):**
- Só 13 linhas têm o 15.1 da âncora nos dados abertos, que guardam só a última versão de cada ano.
- Em 2 delas, o 15.1 da âncora é igual à posição seguinte (021350 e 023264): já mostra a recompra.

**Controle (as 136 que a E5ac já corrige):**
- O teste 1 só tem dados em 55.
- Confirma o cancelamento exato em 15 (27%).
- Inclui um cancelamento maior em 37.
- Contradiz em 3.
- **O teste exato é estrito:** quando a regra da E5ac acerta, ele confirma pouco, porque a mesma companhia costuma cancelar mais de uma vez no exercício.
- **No universo, ao contrário:** onde há dados (53), o teste confirma o cancelamento exato em 34 (64%).

## Valores (item 5)

**Os dois caminhos:**
- **(a)** tesouraria antiga − |Delta|. É o mesmo que "emitidas do documento da tesouraria − tesouraria dele", na base de d.
- **(b)** a posição seguinte.

**Universo:**
- A circulação de (a) e a de (b) diferem mais de 1% em **93 das 148**: é a recompra entre o cancelamento e a posição seguinte.
- Em 12 linhas×espécie, (a) fica negativa, porque |Delta| passa a tesouraria em até 1%. Na 016101 2015-04, por exemplo, dá −118.838.
- **Contra o documento seguinte** (emitidas − tesouraria dele): (a) difere mais de 1% em 68 de 130, e (b) só em 12.
- **Contra o 15.1 da âncora:** (a) difere mais de 1% em 8 de 13.

**Controle:** (a) e (b) não diferem em nenhuma linha.

**Leitura:** nas provadas, (a) dá a circulação logo depois do cancelamento, e (b) a de depois da recompra. Nenhum dos dois é a circulação na data da linha sem a data de cada recompra.

## Arquivos

- `saidas/e5ad_universo.csv`, `e5ad_mais_de_400_dias.csv`, `e5ad_controle_e5ac.csv`: uma linha por linha×espécie, com os 4 testes, a classe, a data da prova e os valores (a) e (b).
- `scripts/e5ad_fontes.py`: reúne as fontes do PC.
- `scripts/e5ad_medir.py`: testes e contagens.
- `scripts/rodar.sh`: roda pelo `conferir`.
- `logs/`: as saídas das consultas.
