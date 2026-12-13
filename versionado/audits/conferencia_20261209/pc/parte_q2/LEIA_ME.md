# Conferência Q2: a regra A no sentido inverso, lendo as atas

## O que é

A regra A é do pesquisador, de 11/12/2026: toda ação emitida conta desde a data do ato que a homologa. No sentido inverso, o erro é a linha que **não** conta ações já emitidas e homologadas.

A triagem da Q1 (passo 5d, `q1_5d_inverso.py`) achou 514 aumentos com linhas assim na v15.3. A decisão do pesquisador de 11/12/2026, às 23:31 UTC, foi ler a ata de cada um. Nada aqui grava em `data/live`.

## Como leio

1. **Documentos.** Para cada aumento, até 3 documentos do índice do IPE entre a deliberação e 2 anos depois: atas, avisos e comunicados que falam de homologação, aumento ou subscrição. A homologação vem primeiro (`inverso_docs_a_baixar.csv`). São 5 lotes de cerca de 100 aumentos, baixados um a um, em pasta própria, com `python -I`.
2. **Texto.** PDFs pelo pypdf. Para os .doc antigos, as sequências legíveis do arquivo (`q2_texto_outros.py`).
3. **O teste** (`q2_ler_inverso.py`) é automático e estrito. O documento só serve se passar em todos os pontos:
   - o texto traz o número exato de ações emitidas do quadro 17.2 do FRE;
   - não é bonificação nem capitalização de reserva sem subscrição, que muda no ex-direito, junto com o preço;
   - tem a data do ato: a primeira data do cabeçalho que não é anterior à deliberação, ou, num aviso que diz "nesta data", a data do fecho;
   - tem o par "antes" e "depois", cuja diferença é igual às ações emitidas.
4. **Linha provada.** O fim do mês é igual ou posterior à data do ato, e a quantidade da linha é o "antes" da ata, com 0,1% de tolerância.
5. **Proposta.** Só para linhas de uma classe, na camada `conferencia_q2_20261212`. Depois = (quantidade da linha + ações emitidas) × preço da linha.
   - Linhas provadas de mais de uma classe ficam listadas, sem valor.
   - O resto fica sem prova, com o motivo. Nada foi desmentido.
6. **Validação.** Os leitores do master público 2d18583 (com o PR 61: registro mensal 475, dezembro 18) leem as propostas sozinhas e somadas ao registro, e o script as aplica nas duas tabelas.

## Lote 1 (aumentos 1 a 100)

- **Documentos:** 270 baixados (251 PDF e 19 .doc).
- **Com o documento do ato:** 15 aumentos. **Sem prova:** 85, com o motivo em `lote1/sem_prova_lote1.csv`.
- **Linhas** (`lote1/linhas_lote1.csv`):
  - 14 provadas, de uma classe;
  - 2 provadas, de mais de uma classe, sem valor: 007595, em 2022-09 e 2022-10;
  - 58 com a quantidade da linha diferente do "antes" da ata;
  - 2 antes do ato.

**Propostas** (`lote1/erro_provado_lote1.csv`), 14 mensais:

| companhia | linhas | ato (documento) | efeito |
|---|---|---|---:|
| 000701 Bahema | 2019-10 a 2020-04 (7) | CA de 28/10/2019 homologa 1.047.389 ON (IPE 717766) | +89% |
| 006343 | 2013-10 a 2014-01 (4) | CA de 16/10/2013 verifica a subscrição e homologa 26.000.000 ON da oferta (IPE 397932) | +23% |
| 006505 Via Varejo | 2020-06 e 2020-07 (2) | CA de 15/06/2020 homologa 297.000.000 ON da oferta (IPE 769147) | +23% |
| 007870 Kepler Weber | 2021-06 (1) | CA de 23/06/2021 homologa 4.038.984 ON (IPE 878719) | +15% |

**Validação:**
- os leitores aceitam as 14 sozinhas e também somadas ao registro (mensal 489, contra 475);
- nas duas tabelas, as 14 se aplicam, com 0 divergentes e nenhuma já na base;
- o pico de memória foi de 0,37 GB.

**Conferi à mão** as atas dos 4 eventos. Na primeira leitura, a data do ato da 006343 saiu errada: o texto cita uma data de fevereiro de 2013. A regra foi corrigida para não aceitar data anterior à deliberação.

A Romi (007510), uma bonificação de 10% que o FRE registra como subscrição pública, saiu pela regra da bonificação.

## Lote 2 (aumentos 101 a 200)

- **Documentos:** 280 baixados. A rede caiu no meio do lote, e eu retomei sem baixar de novo o que já estava no disco.
- **Com o documento do ato:** 18 aumentos. **Sem prova:** 82. Estes são os números depois das correções da leitura, abaixo; na primeira leitura eram 20 e 80, com as mesmas 9 propostas.
- **Linhas:**
  - 9 provadas, de uma classe;
  - 16 provadas, de mais de uma classe, sem valor: A&T (011975), Bombril (012190), J.B. Duarte (012319) e 016861;
  - 46 com a quantidade da linha diferente do "antes" da ata;
  - 36 antes do ato.

**Propostas** (`lote2/erro_provado_lote2.csv`), 9 mensais:

| companhia | linhas | ato (documento) | efeito |
|---|---|---|---:|
| 011762 Vulcabras | 2017-10 a 2018-02 (5) | fato relevante de 24/10/2017: o CA, "nesta data", fixa o preço e homologa as 60.526.000 ON da oferta (IPE 583471) | +33% |
| 014176 Eletropaulo | 2018-09 (1) | CA de 19/09/2018 verifica a subscrição privada e homologa 33.171.164 ON (IPE 642503) | +20% |
| 017450 Rumo | 2020-08 a 2020-10 (3) | CA de 24/08/2020 verifica e homologa as 294.252.874 ON da oferta (IPE 787023) | +19% |

**Validação:**
- os leitores aceitam as 9 sozinhas e também somadas ao registro (mensal 484, contra 475);
- nas duas tabelas, as 9 se aplicam, com 0 divergentes;
- o pico de memória foi de 0,39 GB.

**Conferi à mão** as 3 atas: o ato, o mesmo aumento e o "antes".

## Correções da leitura, feitas ao ler os lotes 3 a 5 (valem para todos os lotes)

Os lotes 1 e 2 foram lidos de novo com a regra corrigida. As propostas deles não mudaram: 14 e 9.

1. **Data do ato num aviso, comunicado ou fato relevante.** A data do cabeçalho é a do aviso. Para um documento que não é ata, vale a data da reunião que homologou: "homologou, em reunião realizada em DATA" ou "em reunião realizada em DATA (...) deliberou homologar".
   - Quando o texto traz mais de uma data assim, vale a primeira posterior à deliberação.
   - A data igual à deliberação só vale se não houver outra.
   - Exemplos:
     - Vanguarda: a assembleia é de 28/11/2014 e o conselho homologou em 03/03/2015;
     - Viver: o aviso é de 2020-06 e o conselho homologou em 19/08/2020;
     - CVC: a deliberação é de 09/07/2020 e a homologação de 17/09/2020.
2. **A ata que só aprova o aumento e abre o prazo de preferência não é o ato.** O texto anuncia a homologação para depois ("será convocada nova reunião (...) para homologar"). Fica sem prova se não houver também uma homologação no presente.
   - Foi o caso da Cosan Logística, 21/09/2017 (IPE 580144).
   - Também caiu a AGE da Arezzo de 27/11/2020: "será homologada em reunião do Conselho".
3. **Exercício de opções de compra.** O conselho aprova o aumento já subscrito pelos beneficiários, sem prazo de preferência (art. 171, §3º). A ata é o ato. Foi o caso da Arezzo em 2017 e da Boa Vista em 2021.

## Lote 3 (aumentos 201 a 300)

- **Documentos:** 283. **Com o documento do ato:** 34 aumentos. **Sem prova:** 66.
- **Linhas:**
  - 30 provadas;
  - 6 de mais de uma classe, sem valor: 019305, 020257 e 020648;
  - 114 com a quantidade da linha diferente do "antes" da ata;
  - 5 antes do ato;
  - 2 já no registro.

| companhia | linhas | ato (IPE) | efeito |
|---|---|---|---:|
| 018821 CCR | 2017-02 a 2017-03 (2) | CA 09/02/2017, oferta restrita (547611) | +14% |
| 019100 Atma | 2020-12 a 2021-02 (3) | CA 21/12/2020, homologação (818412) | +5% |
| 019879 Light | 2021-01 a 2021-04 (4) | CA 19/01/2021, oferta primária (823792) | +23% |
| 020354 Vanguarda | 2015-03 a 2015-04 (2) | CA 03/03/2015, por comunicado (457804) | +39% |
| 020370 LPS Brasil | 2016-12 a 2017-01 (2) | CA 21/12/2016, rerratificação da homologação (542664) | +9% |
| 020435 Tecnisa | 2019-07 a 2019-10 (4) | CA 17/07/2019, oferta (700826): de 331.192.307 para 736.192.307 ações | +122% |
| 020478 PDG | 2021-07 (1) | CA 08/06/2021, por aviso (874784): de 8.066.955 para 56.133.457 ações | +596% |
| 020540 CPFL Renováveis | 2019-06 a 2020-03 (10) | CA 04/06/2019, homologação parcial (694738) | +3% |
| 020702 Viver | 2020-08 a 2020-10 (2) | CA 19/08/2020, por aviso (786117) | +57% |

**Validação:**
- os leitores aceitam as 30 sozinhas e também somadas ao registro (mensal 505, contra 475);
- nas duas tabelas, 30 aplicadas e 0 divergentes.

## Lote 4 (aumentos 301 a 400)

- **Documentos:** 273. **Com o documento do ato:** 39 aumentos. **Sem prova:** 61.
- **Linhas:**
  - 41 provadas;
  - 8 de mais de uma classe, sem valor (021636);
  - 98 com a quantidade da linha diferente do "antes" da ata;
  - 10 antes do ato;
  - 9 já no registro.

| companhia | linhas | ato (IPE) | efeito |
|---|---|---|---:|
| 020702 Viver | 2021-07 a 2021-10 (3) | CA 08/07/2021, por aviso (882556) | +32% |
| 020702 Viver | 2022-10 (1) | CA 16/09/2022, homologação (1016456) | +15% |
| 020770 EZTec | 2019-09 a 2019-10 (2) | fato relevante de 24/09/2019, oferta (712352) | +13% |
| 020788 Marfrig | 2017-01 a 2017-04 (4) | CA 26/01/2017, homologação (545821) | +19% |
| 020966 Springs | 2012-07 a 2013-02 (8) | CA 12/07/2012, homologação (344713) | +39% |
| 021130 Trisul | 2019-09 a 2019-10 (2) | CA 12/09/2019, oferta (710876) | +28% |
| 021237 Eneva | 2016-10 a 2017-02 (5) | CA 03/10/2016, homologação do aumento privado (532642) | +48% |
| 021237 Eneva | 2017-10 a 2018-02 (5) | CA 05/10/2017, oferta (581518) | +32% |
| 021300 Aliansce | 2012-12 (1) | CA 13/12/2012, verificação da subscrição (360979) | +12% |
| 021342 OSX | 2012-12 (1) | CA 18/12/2012, homologação (364178) | +5% |
| 021440 Restoque | 2022-10 (1) | CA 27/10/2022, homologação parcial (1025387): de 68.850.829 para 848.591.865 ações | +1133% |
| 021482 Prumo | 2016-10 a 2017-02 (5) | homologação parcial de 10/10/2016, por aviso (533546) | +35% |
| 022349 Arezzo | 2017-05 a 2017-07 (3) | CA 29/05/2017, exercício de opções (566255) | +1% |

**Validação:**
- os leitores aceitam as 41 sozinhas e também somadas ao registro (mensal 516, contra 475);
- nas duas tabelas, 41 aplicadas e 0 divergentes.

## Lote 5 (aumentos 401 a 493 com documento)

- **Documentos:** 251. **Com o documento do ato:** 26 aumentos. **Sem prova:** 67. A ata da Cosan Logística caiu por anunciar a homologação para depois.
- **Linhas:**
  - 34 provadas;
  - 47 com a quantidade da linha diferente do "antes" da ata;
  - 1 já no registro.

| companhia | linhas | ato (IPE) | efeito |
|---|---|---|---:|
| 022357 Aliansce Sonae | 2019-12 a 2020-02 (3) | CA 05/12/2019, oferta restrita (724508) | +12% |
| 022500 Brasil Pharma | 2016-01 a 2016-04 (3) | CA 29/01/2016, verificação e homologação (499288): de 7.261.021 para 113.081.127 ações | +1457% |
| 023310 CVC | 2020-10 (1) | CA 17/09/2020, por fato relevante (794024) | +16% |
| 023310 CVC | 2021-02 a 2021-04 (3) | CA 03/02/2021, bônus de subscrição (827693) | +16% |
| 023310 CVC | 2021-08 a 2021-10 (3) | CA 31/08/2021, homologação parcial (897452) | +12% |
| 024236 Priner | 2020-08 a 2020-10 (3) | CA 26/08/2020, subscrição efetivada nesta data (787788) | +2% |
| 025135 Boa Vista | 2021-04 (1) | CA 05/04/2021, exercício de opções (853620) | +1% |
| 025445 MPM Corpóreos | 2022-10 a 2023-02 (5) | CA 26/10/2022, homologação (1024510) | +48% |
| 025550 Orizon | 2023-02 (1) | CA 13/02/2023, homologação (1059949) | +12% |
| 025640 AES Brasil | 2021-09 a 2022-02 (6) | CA 28/09/2021, oferta restrita (904118) | +23% |
| 025747 Infracommerce | 2022-10 a 2023-02 (5) | CA 04/10/2022, homologação total (1019563) | +28% |

**Validação:**
- os leitores aceitam as 34 sozinhas e também somadas ao registro (mensal 509, contra 475);
- nas duas tabelas, 34 aplicadas e 0 divergentes.

## Os cinco lotes juntos (`todos/`)

A triagem do caso inverso tem 514 aumentos. Em 21 deles não há documento no IPE entre a deliberação e 18 meses depois, e esses ficam sem prova.

`q2_ler_inverso.py todos` lê os outros 493 aumentos numa só passada:
- 132 têm o documento do ato e 361 ficam sem prova;
- 128 propostas mensais, iguais às dos cinco lotes somados, sem company/mês repetido.

**Linhas:**
- 128 provadas;
- 32 de mais de uma classe, sem valor;
- 363 com a quantidade da linha diferente do "antes" da ata;
- 53 antes do ato;
- 12 já no registro.

**Validação no master 2d18583:**
- os leitores aceitam as 128 sozinhas e também somadas ao registro (mensal 603, contra 475; dezembro 18);
- nas duas tabelas (v15_3 e v2_24_bruta), 128 aplicadas, 0 já na base e 0 divergentes;
- o pico de memória foi de 0,35 GB.

**Nenhuma proposta de dezembro, e não falta nenhuma.** Para cada aumento provado, conferi nas duas tabelas as linhas de dezembro do ano do ato e do ano seguinte: são 79 linhas. Todas já contam as ações homologadas, porque a quantidade é a do "depois" da ata ou uma posterior. Por exemplo, a Bahema em 2019-12 tem 2.219.359 ações. O erro está só nas linhas mensais, que ficaram com a quantidade anterior ao ato.

**Conferência à mão.** Li cada ato provado: a data, o mesmo aumento e o "antes". Isso inclui os que entraram ou mudaram de data com as correções: EZTec 712352, CVC 794024, Prumo 533546 e PDG 874784. Também li o "depois" nos quatro aumentos grandes: Tecnisa, PDG, Restoque e Brasil Pharma.

**O que fica sem prova:** 361 aumentos, cada um com o motivo em `sem_prova_lote*.csv`:
- o texto não traz a quantidade do 17.2 do FRE;
- não há o par antes/depois;
- não há a data do ato;
- é bonificação;
- a homologação é futura.

A causa mais comum é o documento baixado não ser a ata do ato: as três primeiras escolhas por evento eram avisos e atas de deliberação.

## Para o pesquisador decidir: exercício de opções de compra

**O mecanismo.** No plano de opções, o beneficiário paga o preço de exercício e o conselho aumenta o capital dentro do autorizado. Os acionistas não têm preferência (art. 171, §3º), então não há prazo de subscrição. As ações já estão subscritas na própria reunião, e não há outra ata de homologação.

**A regra que usei.** Nesse caso, a ata do conselho que aprova o aumento é o ato, e as ações contam desde a data dela. Pela decisão "data do ato", só vale a ata que ratifica as ações. Por isso trato a aprovação de um aumento já subscrito como essa ratificação.

**Linhas afetadas:** 7, todas com efeito de 1% a 2%.
- Arezzo, 2017-05 a 2017-07 (IPE 566255);
- Boa Vista, 2021-04 (IPE 853620);
- Priner, 2020-08 a 2020-10 (IPE 787788). Aqui a ata diz que a subscrição foi efetivada "nesta data", por boletins assinados na reunião.

**A alternativa,** igual para todas as companhias: exigir uma ata que diga "homologa" ou "verifica a subscrição". Nesse caso, essas 7 linhas saem das propostas.
