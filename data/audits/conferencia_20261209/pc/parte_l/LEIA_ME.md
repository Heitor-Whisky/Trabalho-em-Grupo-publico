# Parte L: trimestre relido com os DOIS lados reapresentados

Conferência só de leitura, feita em 09/12/2026 na trilha da rodada4. Conjunto: as 742 células e os 1.180 trimestres da F2/H. Nada foi baixado.
- Scripts em `../scripts/`:
  - `l_medir.py.txt`: controle e medição por lado;
  - `l_resumo.py.txt`: tabelas do item 3;
  - `l_regras.py.txt`: células por regra;
  - `l_trava.py.txt`: o que a trava do PR 21 já tem;
  - `l_caso_022187.py.txt`, `l_caso_020915.py.txt`, `l_caso_020915_zip.py.txt` e `l_caso_020915_rad.py.txt`: leitura dos documentos. Os que
    abrem zip rodam com `python -I -X utf8` e leem só em memória.
- Saídas nesta pasta:
  - `l1_lados.csv` (278 lados) e `l1_nos.csv` (139 nós);
  - `l3_grupos.csv` (25 grupos de companhia e trimestre);
  - `l4_regras.csv` (uma linha por regra) e `l4_celulas_por_regra.csv` (as 114 células com trimestre de dois lados, por regra);
  - `l5_caso_022187_documentos.json`;
  - `l6_caso_020915_dfc.csv`, `l6_caso_020915_dfc_dados_abertos.csv` e `l6_caso_020915_rad_v1.txt`;
  - `resumo_l1.json`, `resumo_l3.json`, `resumo_l4.json` e `resumo_l7_trava.json`.
- Pico de memória: **812 MB** no `l_medir` (803 MB na segunda rodada, a que está no `resumo_l1.json`). Os outros scripts ficam abaixo de
  110 MB. O teto era 1,4 GB. Só carreguei das seis tabelas as 17 companhias desses trimestres.

## 1. O mecanismo, em português simples

- O 4º trimestre não existe em documento nenhum. Ele é uma conta: **ano inteiro (DFP) menos nove meses (ITR do 3T)**. Do mesmo jeito, na
  DFC e na DVA o 2T e o 3T são **acumulado do ITR menos acumulado do ITR anterior**.
- Quando a companhia reapresenta, ela entrega uma versão nova de cada documento, **um por vez**. A DFP nova e o ITR 3T novo são dois
  arquivos, com duas datas de entrega.
- A regra H cuida do caso em que **só um** dos dois foi reapresentado até o corte. Aí a conta mistura um número novo com um antigo, e só
  vale com prova de que o antigo continua de pé.
- Aqui os **dois** foram reapresentados até o corte. Mesmo assim pode haver mistura: a DFP nova pode ter saído em julho e o ITR 3T novo em
  novembro, e entre uma entrega e outra a companhia pode ter mudado o critério de novo. O ITR de novembro estaria no critério de novembro,
  e a DFP de julho no de julho.
- **Por que às vezes estão coerentes:** quando a reapresentação é uma só (um erro corrigido, uma reclassificação) e a companhia reentrega
  os documentos em rodadas, em datas diferentes.

**Exemplo lido nos documentos: 020915 (MRV), caixa das operações do 4T22, DFC consolidada, R$ mil.** Três critérios em 16 meses.

| Documento | Entrega | Janela | 6.01 Operacional | 6.03 Financiamento | O que mudou |
|---|---|---|---|---|---|
| ITR 3T22 v1 (121557, RAD) | 09/11/2022 | 9M22 | −395.628 | 1.865.962 | Sem linhas de "passivo de cessão" no financiamento |
| DFP 2022 v1 (123990, RAD) | 08/03/2023 | 2022 | −1.008.422 | 2.318.546 | Já com cessão no financiamento (−162.181 e +454.267) |
| DFP 2022 v2 (128798) | 06/07/2023 | 2022 | −810.664 | 2.120.788 | Mais 197.758 de cessão paga vão para o financiamento |
| ITR 3T22 v2 (131788) | 06/11/2023 | 9M22 | −735.845 | 2.206.179 | A cessão (−106.670 e +446.887) sai do operacional |
| ITR 3T23 (131902), coluna de 2022 | 08/11/2023 | 9M22 | −735.845 | 2.206.179 | Igual ao ITR 3T22 v2 |
| DFP 2023 (134377), coluna de 2022 | 29/02/2024 | 2022 | −301.206 | 1.611.330 | Juros pagos (−509.458) saem do operacional (linha nova 6.03.16) |

- A variação de caixa (6.05) é a mesma em todos: −214.180 no ano e −240.225 nos nove meses. Só muda a linha onde o dinheiro aparece.
- **Valor aceito** (DFP v1 − ITR v1): −612.794. É uma mistura: o ano com a cessão no financiamento, os nove meses sem.
- **Valor relido** (DFP v2 − ITR v2): **−74.819**. Os dois lados têm a cessão no financiamento e os juros no operacional. Pelas sublinhas, é
  coerente, mesmo com 123 dias entre as entregas.
- **Documentos do ano seguinte** (DFP 2023 − ITR 3T23, colunas de 2022): +434.639. É outra mistura: o ano sem os juros, os nove meses com.
- O caso mostra as duas coisas: a distância em dias não diz se há mistura, e comparar com os documentos do ano seguinte também pode
  misturar bases.

**O que dá para saber no corte.** O lado subtraído (nove meses, acumulado anterior) costuma ter prova, porque o ITR do ano seguinte traz a
mesma janela na coluna de comparação. O lado principal (ano, acumulado maior) **nunca** tem prova até o corte nestes trimestres: a janela
dele só reaparece num documento que chega depois.

## 2. Controle

- Refiz a classe "os dois lados mudam" só com a linhagem e a trava da F2.1, sem as seis tabelas, com as funções da H (`nodes`,
  `really_changed`). Resultado: **136 trimestres e 139 nós**, os mesmos da H1, trimestre a trimestre (`resumo_l1.json`).
  - Nenhum desses trimestres tem nó de outra classe.
  - Métodos: 66 nós `annual_minus_nine_months` (DFP − ITR 3T) e 73 `compatible_ytd_difference` (ITR k − ITR k−1).
  - São 17 companhias e 25 grupos (companhia, trimestre); ver `l3_grupos.csv`.
- A regra (a) reproduz a H2: **235 células liberadas, 164 na base, 1 troca de sinal** (022187 2020-09 `income_tax_ttm`).
- Dos 136 trimestres, **71 estão em células hoje liberadas e 65 em células já barradas por outro trimestre**.
- As células com trimestre de dois lados são 114. Hoje liberadas, **65 (61 na base)**. Só nessas 65 uma regra nova muda alguma coisa.

## 3. Prova por lado (definição da H, sem mudança)

Definição: mesma companhia, demonstração, consolidado, janela e conta (seção do código + nome normalizado, único no documento); entregue
estritamente depois da âncora e até o corte, inclusive; vale a mais recente. O valor comparado é o da **versão vigente no corte** de cada lado.
- **Âncora (escolha minha, declarada):** a extensão literal do código da H é "depois da mais tardia das duas versões vigentes". Com ela
  nenhum lado se prova com a própria versão. A outra leitura ("depois da versão vigente do outro lado") está no fim deste item.
- O nome da conta não muda na versão vigente em nenhum dos 278 lados.

**Por lado, nos 136 trimestres** (com mais de um nó vale o pior: difere > sem prova > igual). Entre parênteses, os 139 nós.

| Estado até o corte | Lado principal (ano / acumulado) | Lado subtraído (nove meses / anterior) |
|---|---|---|
| Linha posterior **repete** o lado (prova igual) | 0 (0) | **56 (58)** |
| Linha posterior **diferente** | 0 (0) | **24 (24)** |
| Sem linha: ela existe, mas só **depois do corte** | **136 (139)** | 38 (39) |
| Sem linha: só existe **no mesmo dia** da âncora | 0 | 18 (18) |
| Sem linha em data nenhuma | 0 | 0 |

- Lado principal, linha que chega depois do corte: em 91 trimestres ela repete o valor vigente e em **45 é diferente**.
- Lado subtraído, depois do corte: 22 repetem e 16 diferem. No mesmo dia: 12 repetem e 6 diferem. Os 6 são da 014826: o ITR 3T16 saiu no
  mesmo dia do ITR 3T15 v2, com outro número para os nove meses de 2015.
- Par a par: 56 trimestres com "principal sem prova + subtraído igual", 24 com "subtraído difere" e 56 com os dois sem prova.
- **De onde vem a prova** (82 nós): sempre da coluna PENÚLTIMO de um ITR do ano seguinte (37 do 3T, 19 do 2T e 26 do 1T). Nenhuma vem de DFP.
- **Tamanho dos 24 "difere"** (`resumo_l7_trava.json`): a diferença relativa do lado tem mediana de 0,28%; 15 ficam abaixo de 1% e 1 dentro
  da tolerância de 4.000 da linhagem.
  - Por companhia: 011312, 12 lados (mediana 0,23%); 015423, 4 (31%); 025135, 3 (2,8%); 020010, 2 (80%); 021300, 2 (67%); 024821, 1 (dentro
    da tolerância).
- Por método, em nós:

| Método, lado | Igual | Difere | Só no mesmo dia | Só depois do corte |
|---|---|---|---|---|
| DFP − ITR 3T, ano | 0 | 0 | 0 | 66 |
| DFP − ITR 3T, nove meses | 27 | 10 | 15 | 14 |
| ITR k − ITR k−1, acumulado | 0 | 0 | 0 | 73 |
| ITR k − ITR k−1, anterior | 31 | 14 | 3 | 25 |

- **Outra âncora** ("depois da versão vigente do outro lado"): o lado entregue por último passa a se provar com a própria versão. Nos nove
  meses ficam 52 igual, 10 difere e 4 sem prova; tirando a própria versão, 36, 16 e 14. O lado principal continua com zero. É a "safra" do
  item 5, não uma prova independente.

**Distância entre as entregas das duas versões vigentes** (136 trimestres; `resumo_l3.json`)

| Dias | Trimestres | Método | Companhias |
|---|---|---|---|
| 0 (mesmo dia) | 78 | 70 ITR − ITR e 8 DFP − ITR | 11 companhias |
| 15 | 20 | DFP − ITR | 011312 |
| 25 | 2 | DFP − ITR | 019909 |
| 33 | 8 | DFP − ITR | 016306 |
| 68 | 9 | DFP − ITR | 022187 |
| 90 | 9 | DFP − ITR | 014826 |
| 91 | 6 | DFP − ITR | 006505 |
| 123 | 4 | DFP − ITR | 020915 |

- Por faixa: 0 dias, 78; 1 a 7, nenhum; 8 a 30, 22; 31 a 90, 26; 91 a 180, 10; acima de 180, nenhum.
- **Todas as diferenças ITR − ITR têm os dois ITR reentregues no mesmo dia.**
- Distância só existe em DFP − ITR. Ali o ITR 3T novo sai sempre no mesmo dia ou **depois** da DFP nova (58 depois, 8 no mesmo dia), nunca
  antes.
- Só há **7 grupos** (companhia, trimestre) com distância maior que zero. É pouco para escolher um limiar de dias.

## 4. Comparação com a última apresentação conhecida

Para cada lado peguei a linha mais recente de **outro** documento, em qualquer data (inclusive depois do corte), e refiz a diferença.
- **Isto não é um gabarito de certo e errado.** Mede só se o relido é igual ao número que os documentos seguintes mostram. A diferença pode
  ser:
  - mistura no relido;
  - uma terceira apresentação que veio depois (o relido estava certo para o que se sabia no corte);
  - mistura na própria comparação. É o caso da 020915 (item 1): o relido é coerente, e quem mistura é o par DFP 2023 − ITR 3T23.
- Nos 136 trimestres: **87 iguais** (ou dentro da tolerância), **22 diferem até 1%** e **27 diferem mais de 1%**.
- Por distância, em nós:

| Dias | Iguais | Até 1% | Mais de 1% |
|---|---|---|---|
| 0 | 56 | 4 | 21 |
| 15 a 25 | 6 | 16 | 0 |
| 33 a 90 | 20 | 2 | 4 (014826) |
| 91 a 123 | 8 | 0 | 2 (020915) |

- Nas 65 células hoje liberadas com trimestre de dois lados: **29 iguais, 18 até 1% e 18 acima de 1%**. As 18 acima de 1%:
  - 015423, `ebit_ttm` e `round7__ebit_ttm` de 2019-03, 2019-09, 2020-03 e 2020-09 (8 células, 4 na base; valores de 2 a 10 mi);
  - 014826 2016-09: `ebit`, `round7__ebit`, `profit_before_tax` e `dda_dva` (4);
  - 020915 2023-09: `cfo` e `round7__cfo` (2). Lido no documento: o relido é coerente;
  - 020010 2013-03 e 021300 2013-03: `cfo` e `round7__cfo` (4).
- **Lidos no documento:** 022187 (item 6, relido certo) e 020915 (item 1, relido coerente). Os outros não li: **em nenhum dos 136
  trimestres há mistura provada no relido.**
- **Trocas de sinal no trimestre** (aceito contra relido): 11 nós.
  - Em 9 o relido é igual à última apresentação: 015423 `cfo` 2T18, 016306 lucro 4T11, 022187 IR 4T19, 022365 `cfo` 2T20 e 024821 `cfo` 2T23.
  - Em 2 (020931 `cfo` 2T12) a última apresentação tem o mesmo sinal do relido e difere 3%.
  - Nenhuma troca de sinal de trimestre é desmentida pelos documentos posteriores.

## 5. Células por regra

Critério da H2: a célula é liberada quando nenhum trimestre dela é barrado. O trimestre de dois lados passa se todos os seus nós passam.
A tabela inteira está em `l4_regras.csv`. "Voltam" são as células hoje liberadas que a regra barra. As colunas "Liberadas" e "Barradas" da
direita comparam com a última apresentação (item 4) nas 65 células: iguais / até 1% / mais de 1%.

| Regra | Liberadas (base) | Barradas (base) | Voltam (base) | Troca de sinal (base) | Liberadas | Barradas | 022187 |
|---|---|---|---|---|---|---|---|
| **(a)** como hoje | 235 (164) | 507 (325) | 0 | 1 (1) | 29 / 18 / 18 | 0 / 0 / 0 | liberada |
| **(b)** 0 dias | 182 (111) | 560 (378) | 53 (53) | 0 | 0 / 0 / 12 | 29 / 18 / 6 | barrada |
| **(b)** 7 dias | 182 (111) | 560 (378) | 53 (53) | 0 | 0 / 0 / 12 | 29 / 18 / 6 | barrada |
| **(b)** 30 dias | 202 (131) | 540 (358) | 33 (33) | 0 | 4 / 16 / 12 | 25 / 2 / 6 | barrada |
| **(b)** 90 dias | 225 (154) | 517 (335) | 10 (10) | 1 (1) | 21 / 18 / 16 | 8 / 0 / 2 | liberada |
| **(b)** 180 dias | 235 (164) | 507 (325) | 0 | 1 (1) | 29 / 18 / 18 | 0 / 0 / 0 | liberada |
| **(c1)** safra: ITR novo no mesmo dia ou depois da DFP nova | 235 (164) | 507 (325) | 0 | 1 (1) | 29 / 18 / 18 | 0 / 0 / 0 | liberada |
| **(c2)** barra se algum lado tem linha posterior diferente | 217 (146) | 525 (343) | 18 (18) | 1 (1) | 29 / 6 / 12 | 0 / 12 / 6 | liberada |
| (c2) contando o mesmo dia | 211 (140) | 531 (349) | 24 (24) | 1 (1) | 29 / 4 / 8 | 0 / 14 / 10 | liberada |
| **(c3)** só com prova igual do lado subtraído | 192 (123) | 550 (366) | 43 (41) | 1 (1) | 18 / 0 / 4 | 11 / 18 / 14 | liberada |
| (c3) contando o mesmo dia | 201 (132) | 541 (357) | 34 (32) | 1 (1) | 27 / 0 / 4 | 2 / 18 / 14 | liberada |
| (c2) **e** até 0 ou 7 dias | 176 (105) | 566 (384) | 59 (59) | 0 | 0 / 0 / 6 | 29 / 18 / 12 | barrada |
| (c2) **e** até 30 dias | 184 (113) | 558 (376) | 51 (51) | 0 | 4 / 4 / 6 | 25 / 14 / 12 | barrada |
| (c2) **e** até 90 dias | 207 (136) | 535 (353) | 28 (28) | 1 (1) | 21 / 6 / 10 | 8 / 12 / 8 | liberada |
| (c2) **e** até 180 dias | 217 (146) | 525 (343) | 18 (18) | 1 (1) | 29 / 6 / 12 | 0 / 12 / 6 | liberada |

O que os números dizem:
- **(b) vira só proximidade.** "Cada lado tem prova" nunca acontece: o lado principal não tem prova até o corte em nenhum dos 139 nós. Com a
  outra âncora também não.
- **A proximidade não separa nada de útil.**
  - Com 0 ou 7 dias ela barra as 29 células iguais à última apresentação. Com 30 dias, 25 das 29. Nos três limiares a 022187 é barrada.
  - Nos mesmos limiares ela deixa passar 12 das 18 que diferem mais de 1%: são as de entrega no mesmo dia (015423, 020010, 021300).
  - Com 90 dias ela barra 10 células: as 6 da 006505 (91 dias) e as 4 da 020915 (123 dias). Pelos documentos, a 020915 é coerente.
  - Com 180 dias é igual a hoje.
  - Os dois casos com distância que li no documento (022187, 68 dias; 020915, 123 dias) estão coerentes.
- **(c1) safra não separa nada:** nos 139 nós o lado subtraído foi reentregue no mesmo dia ou depois do principal. É igual a (a).
- **(c2) é a única que não barra nenhuma célula igual à última apresentação.** Barra 18 células (todas na base): 12 que diferem até 1% e 6
  acima de 1%.
  - São 011312 2013-06 (4) e 2013-09 (8), 015423 2020-09 (2), 020010 2013-03 (2) e 021300 2013-03 (2).
  - As 12 da 011312 são diferenças pequenas (mediana de 0,23% no lado).
  - Continuam liberadas 12 acima de 1%: 014826 (4), 015423 (6) e 020915 (2).
  - Contando a linha do mesmo dia, entram mais 6 da 014826 2016-09 (4 delas acima de 1%), e ficam 8 acima de 1%.
- **(c3) barra mais:** sobram 4 células acima de 1% (020915 e 015423 2019-09), mas ela barra 11 células iguais à última apresentação
  (006505, 011312 e 014826). Contando o mesmo dia, são 2.
- **Troca de sinal:** a única é a 022187, e ela está certa (item 6). Só a proximidade curta (até 30 dias) a barra.

## 6. O caso da 022187 (PRIO S.A.), IR e CS do 4T19, DRE consolidada, R$ mil

Lido de `dfp_cia_aberta_2019.zip`, `itr_cia_aberta_2019.zip`, `itr_cia_aberta_2020.zip`, `dfp_cia_aberta_2020.zip` e dos pacotes RAD de
24/10 (88950, 91102, 91182 e 98011), só em memória. As seis tabelas trazem os mesmos números. Arquivo: `l5_caso_022187_documentos.json`.

| Documento | Entrega | Janela | 3.08 IR e CS | 3.08.01 Corrente | 3.08.02 Diferido | 3.07 Antes dos tributos |
|---|---|---|---|---|---|---|
| ITR 3T19 v1 (88950, RAD) | 31/10/2019 | 9M19 | −41.168 | −42.680 | 1.512 | 78.609 |
| DFP 2019 v1 (91102, RAD) | 19/02/2020 | 2019 | −55.436 | −55.429 | −7 | 691.342 |
| DFP 2019 v2 (91182, RAD) | 22/02/2020 | 2019 | −55.436 | −55.429 | −7 | 691.342 |
| DFP 2019 v3 (96590, dados abertos) | 28/08/2020 | 2019 | **301.344** | −55.658 | 357.002 | 541.002 |
| ITR 3T19 v2 (98011, RAD e dados abertos) | 04/11/2020 | 9M19 | **136.680** | −42.680 | 179.360 | −88.884 |
| ITR 3T20 v1 (98772), coluna de 2019 | 18/11/2020 | 9M19 | 136.680 | −42.680 | 179.360 | −88.884 |
| DFP 2020 v1 (100581), coluna de 2019 | 02/03/2021 | 2019 | 301.344 | −55.658 | 357.002 | 541.002 |

- **Base antiga:** −55.436 − (−41.168) = **−14.268** (o valor aceito). DFP v1 e v2 são iguais nessas linhas.
- **Base nova:** 301.344 − 136.680 = **+164.664** (o relido). Corrente −12.978 e diferido +177.642.
- **Documentos do ano seguinte:** DFP 2020 − ITR 3T20, nas colunas de 2019, dá os mesmos **+164.664**, linha a linha.
- **Mistura** (DFP v3 − ITR 3T19 v1): +342.512. Esse número valeria entre 28/08 e 04/11/2020, com um lado só mudado. A regra H já o barra.
- O que mudou foi o imposto **diferido**: a reapresentação reconheceu um crédito de 357,0 mi em 2019 (179,4 mi nos nove meses). O imposto
  corrente quase não muda.
- **Qual número está certo:** os dois, cada um na sua base. Para um corte em 18/11/2020 a apresentação vigente é a nova, e **+164,7 mi é o
  número certo**. A célula 2020-09 `income_tax_ttm`, com 142.285 mil, está certa, e a troca de sinal é real.
- **A regra pega?** Não deveria, e depende da regra:
  - (b) com 0, 7 ou 30 dias **barra** (as entregas estão a 68 dias). É um erro da regra: o número está certo.
  - (b) com 90 ou 180 dias, (c1), (c2) e (c3) **liberam**. Em (c3) a prova dos nove meses é o ITR 3T20, entregue no dia do corte.
  - A prova do ano (DFP 2020) só chega em 02/03/2021, depois do corte.
- As duas entregas são duas rodadas da mesma correção: 28/08/2020 (DFP 2019 v3, ITR 2T19 v2 e ITR 2T20 v2) e 04/11/2020 (ITR 3T19 v2 e
  ITR 1T20 v2).

## 7. Opções, iguais para todas as companhias

"Iguais" e "diferem" comparam com a última apresentação (item 4), nas 65 células em que a regra pode mudar algo.

| Opção | Regra para o trimestre com os dois lados reapresentados | Liberadas (base) | Voltam a barrar (base) | O que barra | O que continua liberado |
|---|---|---|---|---|---|
| **1** | Como hoje: vale sem condição | 235 (164) | 0 | Nada | 29 iguais, 18 até 1% e 18 acima de 1%. Em 18 dessas 36 a linha diferente já existia no corte |
| **2** | Barra quando, até o corte, **algum lado tem linha posterior diferente** (a H-difere aplicada aos dois lados; âncora = a mais tardia das duas versões) | 217 (146) | 18 (18) | 12 até 1% (011312) e 6 acima de 1%; nenhuma igual | 29 iguais, 6 até 1% e 12 acima de 1% (014826, 015423, 020915) |
| **2m** | A opção 2, valendo também a linha entregue no mesmo dia | 211 (140) | 24 (24) | As 18 e mais 6 da 014826; nenhuma igual | 29 iguais, 4 até 1% e 8 acima de 1% (015423, 020915) |
| **3** | Só vale com **prova igual do lado subtraído** até o corte (o comparativo do ITR do ano seguinte) | 192 (123); com o mesmo dia, 201 (132) | 43 (41); com o mesmo dia, 34 (32) | 11 iguais (2 com o mesmo dia), 18 até 1% e 14 acima de 1% | 18 iguais (27 com o mesmo dia) e 4 acima de 1% |

- Nas quatro opções a 022187 continua liberada, com o número certo.
- **Limite de dias não entra em nenhuma opção.** Os dados não o sustentam:
  - só 7 grupos têm distância;
  - os dois casos com distância lidos no documento (68 e 123 dias) estão coerentes;
  - os limiares pedidos barram a 022187 (até 30 dias) ou a 006505 e a 020915 (90 dias). Escolher outro número seria ajustar a regra a um
    caso entre 7;
  - as contagens por limiar estão na tabela do item 5, se o pesquisador quiser.
- **A opção 2 é a que os números favorecem.** É a mesma lógica da regra H (prova contrária barra) e não barra nenhuma célula igual à última
  apresentação. Ressalva: 12 das 18 células que ela barra são da 011312, com diferença de até 1%.
- **O que a opção 2 pede da trava** (`resumo_l7_trava.json`): as linhas dos 278 lados, tanto as aceitas quanto as da versão vigente, já
  estão em `reread_in_force.proofs.of` da trava da parte J (PR 21). O dado existe; o motor teria de consultá-lo também nos nós de dois
  lados. Não implementei nem testei essa mudança.
- **O que nenhuma opção resolve:** o lado principal não tem prova até o corte. Uma mistura em que só o ano está noutra base passa em todas.
  Não achei caso assim nos 136 trimestres, mas só li dois no documento.

**Escolhas que tomei e que mudam os números**
1. Âncora do "depois": a mais tardia das duas versões vigentes, estrito. As linhas "contando o mesmo dia" mostram a outra escolha.
2. O valor de cada lado é o da versão vigente no corte.
3. A comparação do item 4 usa a linha mais recente de outro documento, em qualquer data. Ela mede "igual ao número final", não "sem
   mistura", e no caso da 020915 é ela que mistura.
