# E5ab: emitidas da linha × emitidas do documento que dá a tesouraria (caso 011312), sobre a _e5aa2

Esta parte foi só de leitura. Rodei as consultas sobre `C:/motor_execucoes/ff3_pacote_v2_25_e5aa2` com `python -m marketdata conferir --esperar --teto 4`, esperando a trava enquanto a FF3 (r33, r34) estava com ela; o pico foi de 1,2 GB. Não baixei nem apaguei nada.

## O mecanismo

**A linha mensal tira as duas quantidades de documentos diferentes:**
- as ações emitidas, do documento mais recente (muitas vezes um FRE);
- as ações em tesouraria, da última ITR/DFP.

**Quando um documento traz um evento que o outro ainda não mostra, as duas ficam de séries diferentes.** É o caso de ações novas que nascem em tesouraria, ou de ações em tesouraria canceladas. A circulação, que é emitidas menos tesouraria, sai errada.

**Na 011312:**
- o FRE já tem as 644 mi de ações ON novas (6,4405 bi);
- a ITR usada ainda tem a tesouraria antiga, de 30 mil;
- as 644 mi estavam em tesouraria, então a circulação sai 11,1% alta.

## Passo 1: Delta (`saidas/p1_delta_acima_1pct.csv`)

**Delta** = emitidas da linha − emitidas do documento que dá a tesouraria, levadas pelos eventos.

**Como levei pelos eventos:** usei o mesmo fator com que a linha levou a tesouraria desse documento (tesouraria da linha ÷ tesouraria crua do documento).
- Quando a tesouraria do documento é zero, usei o fator com que a linha levou as emitidas do seu próprio documento.
- Quando não há evento no intervalo, o fator é 1.
- 13 linhas×espécie ficaram sem fator e saíram da conta.

**Teste na 011312 ON:**
- As 9 linhas dão Delta de +644,02 mi (+11,11%). Na 2022-04 é +648,8 mi, porque o FRE já traz o aumento de 4,8 mi de 22/02/2022.
- As linhas de 2023, depois do grupamento de 10 para 1, dão Delta perto de zero (+21,8 ações).
- As outras linhas de 2021 e 2022 também dão perto de zero.

**Contagem:** 64.040 linhas×espécie medidas.

| \|Delta\| acima de | linhas×espécie | linhas | companhias | mensais | dezembro |
|---|---|---|---|---|---|
| 1% | 6.266 | 5.335 | 319 | 5.959 | 307 |
| 5% | 4.895 | 4.116 | 296 | 4.639 | 256 |
| 10% | 4.103 | 3.497 | 278 | 3.890 | 213 |

**Só com tesouraria maior que zero,** onde a mistura das séries muda a circulação, e com o fator tirado da própria tesouraria:

| \|Delta\| acima de | linhas×espécie | linhas | companhias |
|---|---|---|---|
| 1% | 2.489 | 2.283 | 198 |
| 5% | 1.598 | 1.427 | 158 |
| 10% | 1.342 | 1.181 | 142 |

**Delta sozinho não é erro.** Um aumento de capital entre os dois documentos, com a tesouraria parada, dá Delta e não altera a tesouraria.

**Uma parte dos Delta grandes vem da medição:**
- Em 2.118 linhas×espécie há evento no intervalo, e o fator tirado das emitidas não cobre os eventos entre as duas datas de referência.
- Também aparecem ×1000 e ÷1000 isolados.
- O passo 2 separa os casos em que a tesouraria confirma o mecanismo.

## Passo 2: a assinatura e o espelho (`saidas/p2_assinatura.csv`)

**Assinatura da 011312:** Delta > 0 e a posição de tesouraria seguinte, de outro documento e não indeterminada, sobe entre 0,9 e 1,1 vez o Delta.

**Espelho:** Delta < 0 e a seguinte cai entre 0,9 e 1,1 vez o |Delta|. É o cancelamento de ações em tesouraria que um documento já mostra e o outro ainda não.

**Encontrei 154 linhas×espécie (150 linhas, 153 mensais e 1 de dezembro) em 42 companhias.**
- Em todas, a posição que confirma foi entregue depois da linha. Nenhuma confirmação estava disponível no corte.
- O erro da linha é sobre a circulação certa, que é emitidas do documento da tesouraria menos tesouraria da linha. Erro no valor é sobre o valor de mercado da linha.

**Sobe junto (o caso da 011312):**

| companhia | espécie | meses | documentos | números | erro na quantidade | erro no valor |
|---|---|---|---|---|---|---|
| 011312 | ON | 2021-05 a 2021-07, 2021-11 a 2022-04 (9) | emitidas dos FRE 105574 a 113689; tesouraria das ITR 103972/106352 (30 mil) e 109727 (30 mil); seguinte: ITR 107583 (644,02 mi, entregue em 11/08/2021) e DFP 114301 (644,05 mi, entregue em 05/05/2022) | Delta +644,02 mi; valor da linha de 5,1 bi a 10,1 bi | +11,11% (+11,19% em 2022-04) | +10,6% a +10,7% |
| 006211 | ON | 2026-08 a 2026-10 (3) | emitidas dos FRE 159634, 161400 e 161828; tesouraria da ITR 160411 (0); seguinte: ITR 162293 (3,0 mi, entregue em 11/11/2026) | Delta +3,0 mi; valor de 5,7 bi a 6,5 bi | +1,08% | +1,08% |

**Cai junto (espelho), 40 companhias e 142 linhas×espécie.**
- O erro médio na quantidade vai de −1% a −11%; o caso maior é a 006173 PN, de 2014-08 a 2015-04, com −11,3% na quantidade e −4,1% no valor.
- Os maiores, em módulo:

| companhia | espécie | meses | erro médio na quantidade | erro médio no valor |
|---|---|---|---|---|
| 006173 | PN | 2014-08 a 2015-04 (9) | −11,25% | −4,10% |
| 006343 | ON | 2025-08 a 2025-10 (3) | −8,96% | −8,96% |
| 022357 | ON | 2025-09 a 2025-10 (2) | −7,76% | −7,76% |
| 008753 | PN | 2022-05 a 2022-07 (3) | −7,59% | −2,84% |
| 024910 | ON | 2024-11 a 2025-02 (4) | −6,09% | −6,09% |
| 014460 | PN | 2026-07 (1) | −4,83% | −0,74% |
| 024295 | ON | 2024-05 a 2024-07 (3) | −4,13% | −4,13% |
| 021130 | ON | 2015-06 a 2026-07 (7) | −3,87% | −3,87% |
| 004030 | ON | 2011-08 a 2022-07 (5) | −3,47% | −3,47% |

- As outras 31 ficam entre −1,0% e −3,3%. A lista completa, linha a linha, com documentos, números, valor e erros, está no CSV.

**Sem a assinatura:** 5.952 linhas×espécie com |Delta| > 1% não têm a tesouraria seguinte se movendo junto, e 154 não têm posição seguinte.

## Passo 3: os FRE 2021 da 011312 (`saidas/p3_*.csv`)

**Os pacotes:**
- Os zips de 105574, 106186, 106730, 107404, 108541, 109512, 110722, 111674 e 113689 foram apagados depois da extração e não estão no PC. Têm de 9,1 MB a 9,8 MB, cerca de 85 MB juntos.
- O 114704 não está na coleta do RAD; o tamanho estimado é de 9,5 MB.
- Não baixei nada.
- Então o item 15.1 desses dez não é legível pelos pacotes.
- **Exceção:** o 114704 é a última versão do FRE 2021, e o 15.1 dele está nos dados abertos.

**Item 15.1 pelos dados abertos (última versão de cada ano):**

| FRE | entregue | ON em tesouraria | PN em tesouraria |
|---|---|---|---|
| 2020 v11 (103854) | 12/05/2021 | 30.595 (sobre 5,796 bi) | 1.811.755 (1,15%) |
| **2021 v12 (114704)** | **10/05/2022** | **645.449.575 (10,01% de 6.445.310.218)** | 1.826.056 (1,16%) |
| 2022 v9 (124658) | 27/03/2023 | 64.404.968 (depois do grupamento de 10 para 1) | 181.175 |

**Capital, item 17.1, pelos trechos dos nove FRE de 2021:**
- Todos trazem o capital autorizado em 03/05/2021: 6.440.496.850 ON e 157.727.241 PN.
- Antes era 5.796.477.760 ON, autorizado em 21/01/2019. A diferença é de **644.019.090 ON**.
- O valor do capital (R$ 32.538.937.370) não muda entre as duas datas.

**Aumentos de capital, item 17.2:**
- Nenhum dos nove FRE registra aumento deliberado em 2021.
- O único aumento depois de 2020 é o de 22/02/2022, no FRE 113689: 4.813.368 ON a R$ 0,95, R$ 4,57 mi, pela capitalização de créditos.
- Por isso o capital de 113689 passa a 6.445.310.218 ON.
- **Os FRE não trazem data, quantidade nem motivo de emissão das 644 mi em 2021 nos itens 17.1 e 17.2.** Só mostram o capital novo de 03/05/2021.

**Movimentação de tesouraria:** os FRE de 2021 trazem só os exercícios de 2018 a 2020.

| exercício | ON | PN |
|---|---|---|
| 2018 | 148.282.000 menos 116.251.405 alienadas = 32.030.595 | 1.811.755, sem movimento |
| 2019 | 32.000.000 alienadas; fica 30.595 | 1.800.000 adquiridas e 1.800.000 alienadas; fica 1.811.755 |
| 2020 | 30.595, sem movimento | 1.811.755, sem movimento |

O exercício de 2021, com a entrada das 644 mi, não está em nenhum desses dez FRE: só sairia no FRE 2022.

**A leitura dos documentos fecha com o mecanismo:**
- as 644,02 mi de ON novas de 03/05/2021 entraram em tesouraria;
- a ITR 107583 (06/2021) mostra 644,02 mi em tesouraria;
- o 15.1 do FRE 2021 v12 mostra 645,45 mi (10,01%).

## Passo 4: o FRE que dá as emitidas resolveria? (`saidas/p4_fre_das_emitidas.csv`)

Nas 154 linhas×espécie do passo 2, o documento das emitidas é sempre um FRE.

- **Zip no PC:** nenhum.
- **15.1 nos dados abertos:** só 2 linhas têm o FRE das emitidas nos dados abertos, porque só a última versão de cada ano está lá. Nas duas, o 15.1 resolve:
  - 027910 PN 2026-10: o FRE 161694 traz 10.701.500, igual à tesouraria seguinte;
  - 004537 PN 2022-04: o FRE 114083 traz 0, igual à seguinte.
- **Nas outras 152,** entre elas as 9 da 011312, o 15.1 do FRE que dá as emitidas não é legível no PC.
  - Nas da 011312 esse 15.1 não existe nos dados abertos, porque são versões intermediárias do FRE 2021.
  - A versão final, 114704, mostra a tesouraria da série nova: 645,45 mi.

## Arquivos

- **`scripts/`:**
  - `e5ab_explorar.py`, para olhar as colunas e os eventos;
  - `e5ab_medir.py`, para os passos 1, 2 e 4;
  - `e5ab_fre_011312.py`, para o passo 3. É só biblioteca padrão e lê os trechos XML já extraídos no PC;
  - `rodar.sh`.
- **`saidas/`:** os CSVs.
- **`logs/`:** a saída de cada consulta.
