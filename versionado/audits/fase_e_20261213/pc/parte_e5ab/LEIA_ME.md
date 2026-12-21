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

**Junção:** as emitidas e a tesouraria crua do documento da tesouraria entram pela publicação e referência que a linha usa.
- Na tabela de tesouraria, (companhia, espécie, documento) não é única: 59.101 linhas para 38.622 chaves, e 8.347 chaves têm valores diferentes entre versões.
- 96.596 de 96.781 linhas×espécie acharam a versão exata. As outras usam a última versão.

**Como levei pelos eventos:** usei o mesmo fator com que a linha levou a tesouraria desse documento (tesouraria da linha ÷ tesouraria crua).
- Quando a tesouraria do documento é zero, usei o fator com que a linha levou as emitidas do seu próprio documento.
- Quando não há evento no intervalo, o fator é 1.

**O que ficou de fora da medição:** 32.741 linhas×espécie.
- 32.364 porque a classe tem zero ações no documento da tesouraria. Em 156 delas a linha tem ações.
- 364 sem emitidas no documento.
- 13 sem fator.

**Controles:**
- **Mesmo documento para as emitidas e a tesouraria,** sem evento no intervalo: Delta acima de 1% em só 16 de 19.863 linhas×espécie.
  - Com evento no intervalo, são 398 acima de 1%. As razões são as de eventos (0,5, 10, 1/1,1, 50 e outras): o fator tirado de outro documento não cobre os eventos entre as duas datas.
  - Por isso, **as linhas com evento no intervalo ficam como não medidas** (3.453 linhas×espécie) e não entram na contagem abaixo.
- **011312 ON:**
  - As 9 linhas dão Delta de +644,02 mi (+11,11%). Na 2022-04 é +648,8 mi, porque o FRE já traz o aumento de 4,8 mi de 22/02/2022.
  - As linhas de 2023, depois do grupamento de 10 para 1, e as outras de 2021 e 2022 dão perto de zero.

**Contagem, sobre as 60.587 linhas×espécie sem evento no intervalo:**

| \|Delta\| acima de | linhas×espécie | linhas | companhias | mensais | dezembro |
|---|---|---|---|---|---|
| 1% | 4.137 | 3.649 | 300 | 3.925 | 212 |
| 5% | 2.880 | 2.494 | 268 | 2.716 | 164 |
| 10% | 2.242 | 1.982 | 246 | 2.115 | 127 |

**Só com tesouraria da linha maior que zero,** onde a mistura das séries muda a circulação:

| \|Delta\| acima de | linhas×espécie | linhas | companhias |
|---|---|---|---|
| 1% | 1.820 | 1.719 | 192 |
| 5% | 961 | 894 | 146 |
| 10% | 762 | 704 | 128 |

**Delta sozinho não é erro.** Um aumento de capital entre os dois documentos, com a tesouraria parada, dá Delta e não altera a tesouraria. O passo 2 separa os casos em que a tesouraria confirma o mecanismo.

## Passo 2: a assinatura e o espelho (`saidas/p2_assinatura.csv`)

**Assinatura da 011312:** Delta > 0 e a posição de tesouraria seguinte, de outro documento e não indeterminada, sobe entre 0,9 e 1,1 vez o Delta.

**Espelho:** Delta < 0 e a seguinte cai entre 0,9 e 1,1 vez o |Delta|. É o cancelamento de ações em tesouraria que um documento já mostra e o outro ainda não.

**Encontrei 154 linhas×espécie (150 linhas, 153 mensais e 1 de dezembro) em 42 companhias.**

**A posição seguinte,** usada para achar a assinatura, foi sempre entregue depois da data da linha. Isso vem da construção: se uma posição mais nova já estivesse entregue, ela seria a fonte da tesouraria da linha.

**Teste para trás** (colunas `ja_havia_documento_no_corte`, `doc_que_ja_mostrava`, `entregue_em`): procurei um documento entregue até a data da linha, com referência no máximo 1 ano antes da usada, cuja tesouraria já difere da usada em 0,9 a 1,1 vez o Delta.
- **Já havia documento no corte em 62 linhas×espécie, de 18 companhias.** Nas outras 92, de 28 companhias, não havia.
- **Na 011312, as 6 linhas de 2021-11 a 2022-04 já tinham a ITR 107583** (06/2021, 644,02 mi, entregue em 11/08/2021).
  - A linha usou a ITR 109727 (09/2021), mais nova na referência, que voltou a dizer 30 mil.
  - As 3 linhas de 2021-05 a 2021-07 não tinham nenhum documento disponível.
- Sem o limite de 1 ano, o teste acha 134. Os casos a mais vêm de documentos de 2010 a 2012 com o mesmo número por coincidência, e por isso não os conto.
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

**Sem a assinatura:** 5.951 linhas×espécie com |Delta| > 1% têm uma posição seguinte que não se move junto.

**Sem posição seguinte para testar:** outras 154 linhas×espécie. É outro conjunto, que só coincide no número com as 154 da assinatura.

**Limite:** a comparação entre a tesouraria usada e a seguinte ainda leva os eventos pelo razão de eventos entre as duas referências. Pode perder casos em que há um evento entre elas.

**Atenção:** o passo 2 roda sobre todas as linhas com |Delta| > 1%, inclusive as com evento no intervalo.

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
- Todos trazem os tipos 2 e 3 de capital (subscrito e integralizado) com data de aprovação em 03/05/2021: 6.440.496.850 ON e 157.727.241 PN.
- Antes era 5.796.477.760 ON, com data de 21/01/2019. A diferença é de **644.019.090 ON**.
- O valor do capital (R$ 32.538.937.370) não muda entre as duas datas.
- O tipo 4, de outro valor (R$ 38.038.701.741,49), é o capital autorizado. Só passa a 6.445.310.218 ON no 113689, em 22/02/2022.

**Aumentos de capital, item 17.2:**
- Nenhum dos nove FRE registra aumento deliberado em 2021. Nenhuma entrada do 17.2 tem data vazia, então o filtro por data não deixou nada de fora.
- O único aumento depois de 2020 é o de 22/02/2022, no FRE 113689: 4.813.368 ON a R$ 0,95, R$ 4,57 mi, pela capitalização de créditos.
- Por isso o capital de 113689 passa a 6.445.310.218 ON.
- **O item 17.3** (desdobramentos, grupamentos e bonificações) está vazio nos nove FRE.
- **Os FRE não trazem data de emissão, quantidade nem motivo das 644 mi em 2021 nos itens 17.1, 17.2 e 17.3.** Só mostram o capital novo de 03/05/2021.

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

**Como li:** usei o 15.1 dos dados abertos para as 42 companhias do passo 2 (`saidas/p_15_1_dados_abertos_42.csv`, com o script da E5aa).

**O documento das emitidas é sempre um FRE,** nas 154 linhas×espécie. Nenhum tem zip no PC.

**Nos dados abertos, o FRE das emitidas aparece em só 3 linhas,** porque só a última versão de cada ano está lá. Nas três, o 15.1 resolve:

| linha | FRE | 15.1 | seguinte |
|---|---|---|---|
| 004537 PN 2022-04 | 114083 | 0 | 0 |
| 027910 PN 2026-10 | 161694 | 10.701.500 | 10.701.500 |
| 025089 ON 2026-02 | 154894 | 0 | 0 |

**Nas outras 151, o 15.1 do FRE que dá as emitidas não é legível no PC.** Isso inclui as 9 da 011312, que são versões intermediárias do FRE 2021. A versão final, 114704, mostra a tesouraria da série nova: 645,45 mi.

## Arquivos

- **`scripts/`:**
  - `e5ab_explorar.py`, para olhar as colunas e os eventos;
  - `e5ab_medir.py`, para os passos 1, 2 e 4;
  - `e5ab_fre_011312.py`, para o passo 3. É só biblioteca padrão e lê os trechos XML já extraídos no PC;
  - `rodar.sh`.
- **`saidas/`:** os CSVs.
- **`logs/`:** a saída de cada consulta.
