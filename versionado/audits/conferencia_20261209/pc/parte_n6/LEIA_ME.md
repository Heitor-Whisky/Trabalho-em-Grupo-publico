# Parte N6: como medir a "mais líquida" (PR 23 em 2377b81)

Data: 09/12/2026. Só leitura.

- Código: PR 23 em **2377b81** (regra `liquidez_classe_20261209b`), no worktree destacado `C:/motor_execucoes/conferencia_20261209_k3n4/n4`. Ele estava em 2f61e77 na N5; `git checkout --detach 2f61e77f` o devolve.
- Insumos: a COTAHIST com `especi` da N3 e a lista de 81 linhas. Tabelas: v15.3 (análise) e 2.24 bruta (só contagens).
- Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público. Não houve download de dados. Do público, só o código de 2377b81 veio, por `git fetch publico`.
- Pico de memória: 1,30 GB.

## O que mudou entre as variantes

Muda só a chave do `max` que escolhe a mais líquida em `medir()`. O resto do código é o do PR.

| | Como escolhe a mais líquida |
|---|---|
| V0 | maior volume na janela (11 meses anteriores e o mês). É a regra de hoje. |
| V1 | mais dias com negócio na janela; empate pelo volume |
| V2 | maior volume na janela sem o maior pregão de cada classe. O pregão é a soma das séries da classe no dia. |
| V3 | mais meses com negócio nos meses anteriores (a mesma medida do limite dos 9 meses); empate pelo volume |

**A regra da unit não mudou.** Ela continua a comparar o volume da unit com o volume da classe escolhida.

**Controles.**

- V0 é **idêntica à N5** em classes, mapa, fix e casos, nas duas tabelas, com e sem a lista. No fix, só o `@documento` muda, porque cita a versão b.
- V0 com as duas colunas novas calculadas e a chave antiga é **idêntica a V0**.
- O maior pregão calculado no código é igual ao da N5 nas 657 linhas (`resumo_n6_1.json`).

## 1. Contagens (com a lista)

Tabela v15.3:

| v15.3 | V0 | V1 | **V2** | V3 |
|---|---|---|---|---|
| Linhas em que a mais líquida muda | – | 745 | **273** | 457 |
| Companhias em que a mais líquida muda | – | 47 | **37** | 36 |
| Linhas com status ou valor diferente de V0 | – | 294 | **110** | 261 |
| Linhas mudadas | 3.793 | 3.861 | **3.822** | 3.888 |
| Companhias mudadas | 95 | 95 | 95 | 95 |
| Trava: alta / queda | 61 / 77 | 83 / 77 | **56 / 77** | 81 / 77 |
| Unit (linhas) | 74 | 74 | 74 | 75 |
| Sem referência: classes / linhas / companhias | 144 / 137 / 34 | 113 / 110 / 33 | 127 / 122 / 34 | 108 / 106 / 32 |

Tabela 2.24 bruta:

| 2.24 bruta | V0 | V1 | V2 | V3 |
|---|---|---|---|---|
| Linhas em que a mais líquida muda | – | 747 | 275 | 460 |
| Linhas mudadas | 3.816 | 3.885 | 3.844 | 3.911 |
| Trava: alta / queda | 61 / 80 | 83 / 80 | 56 / 80 | 81 / 80 |
| Unit (linhas) | 74 | 74 | 74 | 75 |
| Sem referência: linhas | 127 | 98 | 112 | 96 |

As versões sem a lista estão em `n6_1_contagens.csv`.

**Unit.** V1 e V2 não mexem com ela. Na V3 entra uma linha:

- a 021490 2017-06 passa a ter a PN, de volume menor, como mais líquida;
- a unit passa a negociar mais que ela, e a linha vai aos casos da unit;
- é uma formação da base, e o valor não muda.

## 2. As 153 linhas da N5

| | V1 | V2 | V3 |
|---|---|---|---|
| Resolvidas (a referência deixa de ser a classe do pregão único) | 74 | 63 | 61 |
| Ficam como na V0 | 79 | 90 | 92 |

Resolvidas por todas as três: 33. **Não resolvidas por nenhuma: 58.**

**O critério da N5 era assimétrico.** Ele tirava o maior pregão só da referência e comparava com o volume inteiro da outra classe.

**As 58 linhas que nenhuma variante resolve.** Nelas, a referência ganha ou empata nas quatro medidas: volume, volume sem o maior pregão de cada classe, dias e meses. Às vezes só o desempate pelo volume a mantém.

- As companhias são 012262 (12 linhas), 003336, 003654, 004723, 004782 e outras.
- Em parte delas, as duas classes vivem de blocos. Por exemplo:
  - 004723 2018-10: a PNA tem 507 mil de 523 mil em um bloco, e a ON tem um único negócio;
  - 000094 2013-05: a PN tem 902 mil de 999 mil em um bloco;
  - 003174 2015-08: a PNA tem 289 mil de 362 mil em um bloco.
- Tirar o maior bloco de cada classe, ou contar dias ou meses, não muda a ordem.

**A régua simétrica.** Medidas pela mesma régua para as duas classes, as 153 viram **63 linhas (V2)**. Fora delas, a mesma régua troca a mais líquida em mais 210 linhas, num total de 273. Só 110 dessas 273 mudam de valor ou de status (ver o item 3).

**CIQU 002909** (em 2013-12 e em 2014-03 as três variantes dão o mesmo).

- As duas classes têm um bloco grande na janela:
  - a ON, R$ 13,36 milhões de R$ 13,41 milhões;
  - a PNA, R$ 9,60 milhões de R$ 9,85 milhões.
- A PNA negocia 31 a 37 dias em 7 a 8 meses; a ON, 9 a 10 dias em 4 meses. Todas as variantes escolhem a PNA.
- A ON iria de 7,08 para 15,09 e de 6,64 para 14,00, ou seja, +75%. A linha vai à **trava da alta** e o valor fica o do documento.
- Na V0, a linha mudava −43%.

**CEED 020648 2015-10 (liberada).**

- As três variantes escolhem a ON: 11 dias em 6 meses, com o maior pregão de R$ 3,6 mil. A PN tem 4 dias, e um pregão de R$ 17,4 mil faz 72% do seu volume.
- A PN vai de 1,13 para 0,50. O valor fica em R$ 193,6 milhões, contra R$ 197,7 milhões no documento.
- Na V0, eram R$ 437,6 milhões (+121%).
- A V2 também acerta a 020648 em 2014-03: R$ 387 milhões, contra R$ 616 milhões na V0.

Nas resolvidas, a V2 reduz de 10 para 1 as linhas com mudança acima de 20% contra o documento.

## 3. O efeito colateral (a mais líquida muda fora das 153)

| | V1 | **V2** | V3 |
|---|---|---|---|
| Linhas em que a mais líquida muda fora das 153 | 671 | **210** | 396 |
| ... e em que o valor ou o status muda | 220 (21 companhias) | **47 (13)** | 202 (23) |
| Mudança de valor acima de 5% / acima de 20% | 101 / 12 | **13 / 0** | 91 / 14 |
| Volume da antiga mais de 10 vezes o da nova | 15 | **4** | 15 |
| ... e o valor muda | 11 (10 da 014605) | **0** | 10 (6 da 014605) |
| Maior razão de volume antiga/nova | 646 | 646 | 5.546 |
| A nova tem menos meses com negócio que a antiga | 50 | 22 | 0 |
| A nova tem menos dias com negócio que a antiga | 0 | 30 | 80 |
| Status de intocada para mudada | 81 | 29 | 92 |

**Parte do colateral não troca referência: cria uma onde a V0 não tinha.** A classe que não tinha preço de referência passa a ter. Por isso as linhas sem referência caem de 137 para 110 (V1), 122 (V2) e 106 (V3).

**A linha "mais de 10 vezes" não conta só falhas das variantes de contagem.**

- Na 014605, a PN tem dois blocos: R$ 88,6 milhões em 02/02/2018 e R$ 31,1 milhões em 04/04/2018. A ON negocia 47 a 92 dias.
- A V2 tira o primeiro bloco e acerta em 2018-02 e 2018-03.
- De 2018-04 em diante, o segundo bloco mantém a PN à frente na V2. Ali, V1 e V3 escolhem a ON, e é provável que acertem.
- É o caso de "dois ou três blocos" que a V2 deixa sem resolver.

**Leitura das 10 maiores mudanças de valor por variante** (`n6_3_top10_colateral.csv`):

- **V2: as 10 são o defeito que se queria pegar.** A classe antiga tinha 83% a 100% do volume em um bloco. A nova negocia todo mês.
  - 017604 2011: a ON tem 14 dias, e 83% do volume está em um bloco. A PN tem 34 dias e 10 meses.
  - 016497 2011: a ON tem 12 dias, com 91% em um bloco. A PN tem 47 dias e 11 meses.
  - CIQU 2013-08, 2013-09 e 2014-04: os mesmos blocos de 2013.
  - 003336 2013-03: a ON tem 86% em um bloco.
  - A maior mudança é de 13,6%.
  - Na CIQU, a classe nova também tem de 89% a 97% do volume em um bloco. Ela ganha pelo resto: 34 a 43 dias contra 7 a 11.
  - Na 003336 2013-03, a V0 não tinha referência, e a V2 cria uma: a PNA, com cerca de R$ 1 mil por dia (−8,6%).
  - Os 4 casos com mais de 10 vezes são da 014605 (2015 e 2018). Ali a PN tem um bloco de R$ 88 milhões em poucos dias, e a ON tem 30 a 47 dias. O valor não muda em nenhuma.
- **V1 e V3: a maioria é cara ou coroa entre classes que quase não negociam.**
  - 003654 2014: a PNA tem 6 dias, a ON tem 7.
  - 009415 2018: a ON tem 6 dias, a PNB tem 7.
  - 003336 2012: a ON tem 7 dias, a PNA tem 8.
  - Nesses casos, um dia a mais troca a referência para uma classe com 1/4 a 1/5 do volume, e o valor muda de 25% a 33%.
  - Há trocas para uma classe de poucos reais. A 011215 2014-10 vai da PNA (R$ 7,4 mil) à PNC, que tem 18 dias e R$ 101 por dia: o valor muda +75%.
  - Na V3, a 011070 2016-04/05 troca a PN, de R$ 7,7 milhões e 69 a 90 dias, pela ON, de R$ 219 mil e 25 dias, porque a ON tem 9 a 10 meses: a linha vai à trava da alta.
  - Também na V3, a 017973 2012-12 troca a ON (R$ 527 milhões) pela PN (R$ 95 mil), mas o valor não muda: a linha é caso da unit antes e depois.
  - **Nem toda troca é ruim.** Na 013285 2012-05, a V1 escolhe a PNA, com 24 dias e 5 negócios no mês, no lugar da ON, com 12 dias e nenhum no mês: a V1 escolhe a classe negociada.
  - Também trocam referências boas entre duas classes líquidas. Na 014451 2012-07, a PNB (R$ 5,0 milhões, 79 dias) vai para a PNA (R$ 4,2 milhões, 91 dias), e a ON passa a outro preço (+29%). Na 018708 2023-12, a PN tem R$ 1,95 milhão em 46 dias, e a mudança é de −21%.

## 4. Formações da base viva (3.094) e as 81 liberadas

| | V1 | V2 | V3 |
|---|---|---|---|
| Formações em que a mais líquida muda | 39 | 6 | 6 |
| Formações em que o valor ou o status muda | 0 | 1 | 1 |
| Liberadas que mudam de valor | 1 | 2 | 2 |

Nas formações, as mudadas ficam em 347 e a trava em 5, em todas.

- **Formações.**
  - V2: 002437 2016-12, de ON para PNB, com efeito de +0,001%.
  - V3: 021490 2017-06 vai ao caso da unit, sem mudança de valor.
- **Liberadas.** Nenhuma volta à trava.
  - V2: 020648 2014-03 (−37% contra V0) e 2015-10 (−56% contra V0), e as duas ficam perto do documento.
  - V1: só a 2015-10.
  - V3: a 2015-10, e também a 003204 2021-06, de PN 699 para ON 560 (−20% contra V0).
- A 2.24 dá as mesmas contagens.

## 5. Recomendação: V2

**A V2 é a mais robusta.**

- Ela continua a medir por volume. É a mesma medida da regra da unit, que fica coerente sem mudança. A V3 cria um caso novo de unit.
- Ela só tira o efeito de um bloco.
- Ela resolve as 63 linhas em que, com a mesma régua para as duas classes, a referência é de um pregão só. Por isso resolve a CEED 2015-10 e 2014-03, e põe a CIQU na trava.
- Ela muda o menor número de outras linhas: 47 em valor, nenhuma acima de 20%. Entre essas 47, em nenhuma a nova classe tem um décimo do volume da antiga. Na V1 isso acontece em 11 linhas e na V3 em 10, mas a maioria é a 014605, em que V1 e V3 provavelmente acertam.
- As 10 maiores mudanças colaterais são todas o defeito procurado.

**V1 e V3 trocam uma medida de tamanho por uma contagem.**

- Entre classes que negociam 5 a 8 dias por ano, um dia ou um mês a mais decide a referência, e o valor muda de 25% a 75%.
- Elas escolhem classes de R$ 100 por dia, e na V3 uma classe com 1/5.500 do volume.
- Elas mudam de 4 a 5 vezes mais linhas que a V2.

**O que fica sem resolver:**

- **V2:**
  - uma classe com dois ou três blocos grandes ainda ganha, porque só o maior sai. É o caso da 014605, em 10 linhas de 2018-04 a 2019-01. Ali, V1 e V3 escolhem a ON e mudam o valor de −6% a +20% contra a V0;
  - quando as duas classes têm um bloco (CIQU), a decisão fica com o resto, que é pequeno;
  - entre classes que quase não negociam, a escolha continua frágil: a V2 não cria referência boa onde não há.
- **V1 e V3:** os mesmos problemas, e ainda as trocas para classes de poucos reais.
- **Nenhuma variante** muda as 58 linhas em que a referência ganha ou empata em todas as medidas. Nelas, a referência é pouco negociada (às vezes também por blocos), mas nenhuma outra classe da linha é mais líquida. Se o pesquisador quiser tratá-las, a questão é exigir liquidez mínima da referência, que a decisão "Aceitar como está" já afastou, e não como medir a mais líquida.

## Arquivos

- `n6_1_contagens.csv`: as contagens por tabela, variante e lista.
- `n6_2_153_linhas.csv`: as 153 linhas, com a referência e o valor em V0 e em cada variante.
- `n6_2_tres_casos.csv`: CIQU 2013-12, CIQU 2014-03 e CEED 2015-10.
- `n6_3_colateral_fora_das_153.csv`: todas as linhas em que a mais líquida muda fora das 153, com volume, dias, meses, maior pregão e volume por dia da antiga e da nova.
- `n6_3_top10_colateral.csv`: as 10 maiores por variante, com as classes da linha.
- `n6_4_formacoes_e_81.csv`: as formações e as liberadas que mudam.
- `resumo_n6.json` e `resumo_n6_1.json`: os resumos e os controles.
- Scripts em `../scripts/`: `n6_1_medir.py.txt` (as variantes e os controles) e `n6_2_analisar.py.txt`.
- No PC, em `C:/motor_execucoes/conferencia_20261209_k3n4/saida/parte_n6`: as classes, o fix e os casos de cada variante.
