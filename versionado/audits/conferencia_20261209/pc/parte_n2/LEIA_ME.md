# Parte N2: a regra de liquidez da classe corrigida (PR 23), conferida contra o código anterior e a parte N (só leitura)

Conferência de 09/12/2026, no PC. Código novo: `claude/liquidez-referencia-20261209` em e52bff2 (regra `liquidez_classe_20261209` e
`liquidez_conferida.json` com 81 linhas). Código anterior: master em a3e28fd (o mesmo da parte C e da parte N: entre b897677 e a3e28fd não muda
nada em `marketdata` nem em `data/live`). Os dois em worktrees destacados do clone do público, em `C:/motor_execucoes/conferencia_20261209_n2l2`.
Nada foi gravado no repositório público, em `data/live` nem em `vivo_rodada4`. Sem download. A COTAHIST inteira é a da parte C
(`conferencia_20261209/saida/cotahist_vista.parquet`, 3.159.673 pregões, igual à lida dos 17 zips). Os zips só foram abertos com `python -I`.
Pico de memória: 1,14 GB (passo 1); os outros passos ficam abaixo de 0,3 GB.

**Controle.** As classes medidas pelo código anterior são idênticas às da parte C nas duas tabelas (`controle_parte_c` em `resumo_n2.json`).

## 1. O que o PR muda, em português simples

- **Preço de referência.** Antes, a classe pouco líquida passava ao preço da coluna `preco_mais_liquida` da linha. Agora passa ao preço que a
  regra mede na B3 para a classe de maior volume nos doze meses: o do mês (se for igual, ao centavo, ao da linha) ou, sem negócio no mês, o
  último da janela.
- **Unit.** Se a unit do emissor negocia mais que a classe mais líquida, a classe abaixo do limite fica como está e a linha vai aos casos.
- **Tipo do ISIN.** A série só é aceita se for do tipo da classe (OR para ON, P* para PN).
- **Preço carregado.** A linha que traz preço próprio sem negócio na B3 no mês passa a ser lida como "sem negócio".
- **Classe sem preço e sem marca de estimada** (a ON da Azul) não é trocada.

## 2. Item 1: contagens antes e depois

`n2_1_contagens.csv`, `n2_1_origem_antigo_para_novo.csv` (classe a classe) e `n2_1_linhas_antes_depois.csv` (linha a linha).

| | v15.3 antes | v15.3 novo sem lista | v15.3 novo com lista | 2.24 antes | 2.24 novo sem lista | 2.24 novo com lista |
|---|---|---|---|---|---|---|
| Linhas mudadas | 3.127 | 3.786 | **3.867** | 3.139 | 3.810 | **3.891** |
| Companhias mudadas | 98 | 93 | 95 | 98 | 93 | 95 |
| Trava, alta | 72 | 116 | 85 | 71 | 116 | 85 |
| Trava, queda | 106 | 128 | 78 | 107 | 131 | 81 |
| Trava, companhias | 37 | 38 | 31 | 36 | 38 | 31 |
| Unit é o papel líquido | 0 | 74 | 74 | 0 | 74 | 74 |
| Soma não fecha | 1 | 1 | 1 | 1 | 1 | 1 |

Classes por origem (v15.3; a 2.24 tem o mesmo desenho):

| Origem | Antes | Depois |
|---|---|---|
| passa_a_preco_da_mais_liquida | 4.581 | 4.448 |
| passa_a_preco_proprio | 29 | **505** (476 por preço carregado; só 29 mudam de preço) |
| preco_proprio_antes_de_evento_de_quantidade | 1 | 11 |
| igual | 16.696 | 16.216 |
| abaixo_do_limite_com_unit_mais_liquida | — | 74 |
| abaixo_do_limite_sem_preco_de_referencia | — | 52 (2.24: 41) |
| sem_preco_na_linha_e_sem_marca_de_estimada | — | 1 (2.24: 0) |
| mais_liquida, nao_medida, janela_sem_cotacao | 19.500, 4.038, 243 | iguais |

- Séries aceitas: 703 → 699 (o tipo do ISIN tira 4).
- Classes com preço carregado sem marca: 3.128 (v15.3) e 3.137 (2.24).
- Nenhuma linha é ao mesmo tempo "unit" e "mudada".
- Linha a linha (v15.3, com a lista): 3.053 seguem mudadas (com valor novo ou igual), **726 passam de intocadas a mudadas**, 32 deixam de mudar,
  31 mudadas viram "unit", 88 saem da trava para mudadas (as 81 da lista e 7 pela correção), **85 entram na trava** (item 4).

## 3. Item 2: as 19 linhas dos grupos 1 e 1b da parte N

`n2_2_19_linhas.csv` (as duas tabelas; origem de cada classe antes e depois, preço novo, referência, coluna, série, volume da unit).

| Companhia | Linhas | Esperado no extrato | Resultado (v15.3 e 2.24) |
|---|---|---|---|
| 014451 (CEB) | 6 | troca pela PNB e sai da trava | **Confere.** A ON (e a PNA em 2015-04/06) vai ao preço da PNB medida (18,00; 16,02; 17,08; 16,02; 16,45; 26,99). Variação da linha entre −6,6% e +3,1%. Mudada |
| 006505 (Via Varejo) | 5 | unit | **Confere.** A PN fica no preço próprio (1,07 a 1,80); VVAR11 negocia R$ 1,8 a 3,1 bi na janela contra R$ 1 a 2,5 mi da ON |
| 008672 (Iguatemi) | 1 | unit | **Confere.** PN fica a 9,74; IGTI11 negocia R$ 15,3 bi contra R$ 148 mi da ON |
| 017973 (Kroton) | 3 | unit | **Confere.** PN fica a 5,12. A KROT11 não negocia no mês (último negócio em 04/12/2012), mas o volume dela na janela passa o da ON |
| 014362 (CEPE) | 1 | segue na trava | **Confere.** Agora a referência é a PNA medida (CEPE5, 42,50, mais líquida), não a coluna (36,01): ON 21,50 → 42,50, +78%. Trava |
| 016861 (Casan) | 1 | segue na trava | **Confere.** O resultado da linha é o mesmo da parte N (ON 10,20 → 17,98, +27,6%, trava). O que mudou foi o mapa: antes a PN tinha as séries CASNACNOR e CASNACNPR; agora só a CASNACNPR, porque o teste do tipo tirou a série da ON de dentro da PN |
| 017949 (MRS) | 1 | a conferir | **Sai da trava e muda (−4,9%).** A mais líquida medida passa a ser a ON (6,00, sem negócio no mês, 1 de 11 meses). PNA 4,20 → 6,00 e PNB 9,62 → 6,00. As três classes estão abaixo do limite; a referência é um preço carregado (ver item 4, risco 2) |
| 024112 (Azul) | 1 | a conferir | **Fica como está (v15.3).** ON sem preço na linha e sem marca de estimada: `sem_preco_na_linha_e_sem_marca_de_estimada`, vale 0,5093 (1/75 da PN). Na 2.24 a linha não tem duas classes |

## 4. Item 3: as 81 linhas liberadas

`n2_3_81_liberadas.csv`.

- `liquidez_conferida.json` do PR tem as **mesmas 81 chaves e os mesmos sha256** da proposta da parte N.
- Com a lista, **as 81 mudam nas duas tabelas**. Soma antes 80,13 bi, depois **97,42 bi**, igual à validação da parte N, linha a linha
  (diferença zero em todas). As classes que mudam e os preços novos são os mesmos.
- Sem a lista, as 81 continuam na trava (31 altas e 50 quedas): **nenhuma saiu da trava nem mudou de referência por causa da correção**.

## 5. Item 4: o efeito largo da correção do preço de referência

`resumo_n2.json` (item4), `n2_4_entram_na_trava.csv`, `n2_4_top20_lidas_na_cotahist.csv`, `n2_4_referencia_carregada_mais_de_180_dias_*.csv`.

**Quantas trocas mudam de referência (v15.3).**

- Trocas do código novo: 4.448 (4.299 mudam de preço). Em **1.216 trocas (1.128 linhas)** a referência medida difere da coluna
  `preco_mais_liquida` (1.208 entre as que mudam de preço).
- Nas trocas do código anterior que mudavam de preço (3.502), a referência medida agora difere da coluna em 371 e é nula em 41.
- O texto do PR (docstring e decisão) diz "861 das 3.506 trocas da v15.3". **Não reproduzi esse número** com nenhuma das definições acima.

**Mudança no valor de mercado da linha** (regra sem trava, novo contra antigo, sobre `me_documental`), nas 1.128 linhas com referência diferente:
todas mudam; 686 acima de 1%, 442 acima de 5%, **157 acima de 20%**. Em todas as linhas: 1.205 mudam, 736 > 1%, 484 > 5%, 187 > 20%.
(2.24: 1.134 linhas; 689, 444, 157.)

**Linhas que entram na trava por causa da correção: 85** (24 companhias, 60 altas e 25 quedas; iguais nas duas tabelas).

| Causa provável | Linhas |
|---|---|
| Referência medida diferente da coluna | 73 |
| Troca de classe com preço carregado (antes "igual") | 11 |
| Preço próprio de classe com preço carregado | 1 (011223, ver abaixo) |

- 74 eram intocadas e 11 eram mudadas.
- Por companhia: 020648 (CEED) 16, 014451 9, 011991 (MWET) 7, 013854 (MAPT) 7, 005207 (DOHL) 6, 000094 (PATI) 5, 014605 5, 014362 4, 007544 4.
- Saem da trava 19 (v15.3): 9 vão à unit, 7 mudam e 3 ficam intocadas.

**As 20 maiores mudanças, lidas na COTAHIST** com FATCOT, ESPECI e todas as séries à vista dos emissores (não só as aceitas). Estão todas na
trava (alta ou queda). **Em todas, mecanicamente, a série medida é a de maior volume nos doze meses, o FATCOT é 1 e o preço é o último
negócio da série.** O que os casos mostram:

- **013854 (MAPT), 2023-09 a 2023-12:** a ON é a "mais líquida" com R$ 12 mil em 2 meses, contra R$ 4 a 12 mil da PN. A referência é
  o negócio de 19/06/2023 (30,05, 3 negócios), usado até dezembro. A coluna traz o preço do mês da PN (7,20 a 11,00).
- **020648 (CEED), 2012-12 a 2015-12:** a PN é a "mais líquida" com 1 negócio em março de 2014 (1,59), usado até janeiro de 2015.
  A ON negocia 8 de 12 meses, a 0,71 a 0,82.
- **005207 (DOHL) e 011991 (MWET), 2020-21:** a PN é mesmo a líquida (R$ 10 a 44 mi). A ON negocia a 28 a 66 contra 5 a 7 da PN.
  A DOHL tem marcador EDB nas duas classes em julho e agosto de 2020 (o mesmo evento). A troca derrubaria o valor em 73% a 77%.
- **014362 (CEPE), 2012-05:** a PNA (CEPE5) é a líquida (R$ 4,5 mi em 12 meses); a coluna trazia o preço da ON.
- **Nenhum caso de série casada errada nem de preço em outra base entre os 20.** Os dois casos assim estão abaixo, fora dos 20.

**Casos em que o preço medido está errado (fora dos 20).**

1. **018309 (Celpa), série de outra companhia.** O casamento pelo preço aceitou a série `MLFTACNPR` (MLFT4) dentro da PNB, com 2 meses
   casados (2015-05 e 2015-06; densidade 1,0). A mesma série é aceita na PN da 008672 com 69 meses casados (2012-05 a 2018-01), e o
   emissor MLFT não aparece em nenhuma outra série da 018309. O tipo do ISIN (PR) passa no teste novo. Efeitos:
   - de 2016-04 a 2018-10, a PNB "é" a mais líquida em 31 linhas pelo volume da MLFT4;
   - em 30 classes isso só bloqueia a troca (PNB sem preço na linha: `abaixo_do_limite_sem_preco_de_referencia`);
   - **em 9 linhas (2018-02 a 2018-10) a PNC vai de 2,45 ao preço da MLFT4, 22,85.** A linha sobe só 0,4% a 0,6% (a PNC é pequena),
     então passa pela trava e muda. **É novo neste PR**: antes a referência era a coluna da linha. As mesmas 9 linhas mudam na 2.24
     (PNC de 1,80 a 10,10 para 22,85 ou 30,00);
   - em 9 linhas de 2015-07 a 2016-03 a PNB passa ao "preço próprio" 0,98 a 0,45, que é o da MLFT4. Isto já acontecia no código anterior.
   - Nas outras companhias com série de outro emissor e até 3 meses casados (010880 LUXM, 015423 FASA, 026077 ECOM), o emissor parece troca de
     nome. Não conferi em documento.
2. **011223 (Teka), preço em outra base.** A ON passa ao "preço próprio" 0,11 (negócio de 18/01/2016). A PN negociou a 0,06 até
   22/01 e a TEKA4 aparece com ESPECI `PN EG` (ex-grupamento) de 28/01/2016 em diante (5,00; 3,96 no fim de fevereiro). A TEKA3 não negociou
   depois do grupamento, então não tem o marcador. A quantidade da ON na tabela (167.914,95,
   fracionária) já é a ajustada, então o teste "a quantidade mudou mais de 1%" não pega.
   - 2016-02 entra na trava (−99% na classe).
   - **2016-03 (nova, pelo preço carregado) e 2016-04 (já no código anterior) mudam**, com a ON de 11,00 e 6,99 para 0,11.

**Risco 2: referência velha ou de classe também ilíquida.** Nas linhas que o código novo de fato muda (v15.3, com a lista: 3.850 linhas,
4.119 trocas):

- em **744 linhas a classe "mais líquida" está ela mesma abaixo do limite** (negociou em menos de 9 dos 11 meses);
- em **407 linhas a referência é carregada** (a mais líquida não negociou no mês): 94 com mais de 90 dias e 17 com mais de 180 (até 349 dias,
  003654 em 2015-04, ON 28,00 → 25,05 de 16/05/2014);
- 250 linhas têm as duas coisas.

O código anterior usava a coluna da linha. A regra nova não põe limite de idade nem de liquidez na referência.

## 6. Item 5: abaixo do limite sem preço de referência, e a unit

`resumo_n2.json` (item5), `n2_5_exemplos_lidos.csv` (10 de cada, com o último negócio do mês na B3 e a unit) e `resumo_n2_4_5.json`.

**`abaixo_do_limite_sem_preco_de_referencia`** (todas trocavam no código anterior):

- v15.3: 52 classes, 43 linhas, 17 companhias. 018309 tem 30 (é o caso da MLFT4 acima), 002461, 011215 e 009415 têm 3 cada, e há uma em
  cada uma de 13 companhias;
- 2.24: 41 classes, 32 linhas, 7 companhias.
- Motivo (v15.3):
  - em 44 a mais líquida negociou no mês, mas o preço dela na linha não é o último da B3 (30 sem preço na linha, 11 com mais de 1% de
    diferença, 3 com até 1%);
  - em 8 a mais líquida não negociou no mês e a quantidade mudou mais de 1% desde o último negócio.
- Nos exemplos lidos, muitas são de **2026-10**, o último mês: CTKA4 33,15 na linha contra 26,38 na B3 em 30/10; MWET4 30,98 contra 24,78;
  TXRX4 1,96 contra 1,75; DOHL4 3,69 contra 3,59. Hipótese, não conferida: o preço de 2026-10 da v15.3 não é o do fechamento do mês.
- Também há diferença de um centavo: CLSC4 34,10 contra 34,05 (002461 em 2012-01) e CRPG5 7,60 contra 7,61.
- O efeito é conservador: a classe fica como está.

**`abaixo_do_limite_com_unit_mais_liquida`:** 74 classes em 74 linhas de **8 companhias**, iguais nas duas tabelas. Por companhia: 017973
(Kroton) 12, e 9 em cada uma de 008672 (Iguatemi), 020257 (Taesa), 021636 (Renova), 006505 (Via Varejo), 018970 (Tietê), 019100 (Contax),
além de 8 na 021490 (Alupar). Todas trocavam no código anterior.

- Nos 10 exemplos a unit negocia no mês (TAEE11, ALUP11, TIET11, CTAX11, RNEW11, IGTI11, VVAR11, KROT11), com volume em 12 meses de 10 a
  200 vezes o da mais líquida.
- A unit é procurada pelos 4 primeiros caracteres das séries da companhia (todos os emissores, inclusive os antigos).

## 7. Item 6: formações da base viva (as 3.094 linhas de formação da L5)

| | v15.3 | 2.24 |
|---|---|---|
| Formações tocadas pelo código anterior | 334 | 333 |
| Mudam com o código novo, sem a lista | 114 | 113 |
| **Mudam com o código novo, com a lista** | **120** | **119** |
| Na trava: antes / novo sem lista / novo com lista | 12 / 11 / **5** | 11 / 11 / 5 |
| Vão à unit | 20 | 20 |
| Classes que passam à mais líquida: antes / depois | 392 / 370 | 391 / 370 |

As 120 (v15.3), em `n2_6_formacoes_que_mudam.csv`:

- 62 seguem mudadas com outro valor, todas a menos de 1% do anterior; em 24 entra também um preço carregado;
- **29 passam de intocadas a mudadas**, pela referência corrigida, de −29% a +9,7%. Exemplos lidos: 009539 em 2018-12 (ON 7,01 → 3,15, a PNA
  é a líquida; a coluna trazia o preço da ON) e 014176 em 2014-03 (ELPL3 15,30 → ELPL4 8,55; PN com R$ 4,1 bi);
- 19 vão à unit: 10 eram intocadas e 9 mudadas;
- **6 saem da trava e mudam**: as 6 formações do grupo 2 da parte N, liberadas pela lista;
- 1 entra na trava (016993 em 2024-03), 1 passa de trava a unit, 1 de trava a intocada e 1 de mudada a intocada.
- As 22 classes que deixam de passar à mais líquida (v15.3): 20 vão à unit, 1 fica sem referência e 1 é a ON da Azul (sem preço e sem
  marca). Na 2.24 são 21: 20 e 1.

## 8. O que recomendo corrigir antes do merge

1. **Série de outro emissor (018309 / MLFT4).** O teste do tipo do ISIN não pega série de outra companhia. Com a referência medida, isso
   agora muda 9 linhas com o preço de outra empresa, e o código anterior já mudava outras 9 (preço próprio). Regra igual para todas, por
   exemplo: só aceitar a série cujo emissor (4 letras do ISIN) é o de outra série aceita da companhia, ou exigir mais meses casados quando o
   emissor é outro. Pelo menos, tirar a `MLFTACNPR` da 018309.
2. **Preço próprio antes de grupamento (011223).** O teste de quantidade não vê grupamento quando a tabela já traz a quantidade ajustada. Duas
   linhas mudam com a ON a 0,11 (uma delas é nova neste PR). Regra possível: não aceitar preço próprio da janela se houver marcador EG/EB na
   série da companhia depois dele (o ESPECI já identifica) ou se a outra classe teve salto de preço da mesma ordem.
3. **Idade e liquidez da referência (decisão do pesquisador).** 407 linhas mudadas usam preço carregado da mais líquida (17 com mais de 180
   dias), e em 744 a "mais líquida" está ela mesma abaixo do limite. Opções iguais para todas: (a) aceitar como está; (b) só trocar se a
   mais líquida atinge o limite de 9 meses; (c) só trocar se a referência tem no máximo N dias; (d) as duas.
4. **O número "861 das 3.506" no docstring e na decisão** de `liquidez_classe.json` não se reproduz. Medido: 1.216 das 4.448 trocas (1.208
   das 4.299 que mudam de preço), ou 371 das 3.502 trocas do código anterior que mudavam de preço.
5. **O PR troca 726 linhas antes intocadas e põe 85 linhas novas na trava**, um efeito maior que as 14 linhas de defeito da parte N. Os
   casos lidos (009539, 014176, CEPE, CEB) mostram que a coluna antiga estava errada e a correção está certa no mecanismo. As 85 novas
   linhas da trava pedem a mesma conferência da parte N antes de qualquer liberação.

## 9. Arquivos

Em `parte_n2/`:

- `LEIA_ME.md`, `resumo_n2.json` (itens 1 a 6) e `resumo_n2_4_5.json` (motivos do item 5 e idade da referência);
- `n2_1_contagens.csv`, `n2_1_origem_antigo_para_novo.csv` e `n2_1_linhas_antes_depois.csv`;
- `n2_2_19_linhas.csv`;
- `n2_3_81_liberadas.csv`;
- `n2_4_entram_na_trava.csv`, `n2_4_top20_lidas_na_cotahist.csv` e `n2_4_referencia_carregada_mais_de_180_dias_{v15_3,v2_24_bruta}.csv`;
- `n2_5_exemplos_lidos.csv`;
- `n2_6_formacoes_que_mudam.csv`;
- `resumo_n2_7.json`, `n2_7_preco_anterior_com_marcador.csv` e `n2_7_top20_mudadas_lidas_na_cotahist.csv` (item 10).

Em `scripts/`:

- `n2_1_medir.py.txt`: medir e decisoes, antigo e novo, sem e com a lista;
- `n2_2_analisar.py.txt`: itens 1 a 6;
- `n2_3_top20_cotahist.py.txt`: leitura dos zips com `python -I`;
- `n2_4_item5_e_referencias.py.txt`;
- `n2_5_011223.py.txt`: leitura do caso Teka nos zips, `python -I`.

No PC, em `C:/motor_execucoes/conferencia_20261209_n2l2/saida/parte_n2/`: classes, mapas, fix e casos de cada variante (parquet) e os pregões dos
emissores das 20 linhas.

## 10. Complementos depois da revisão (mesmo dia)

Scripts: `n2_6_marcadores.py.txt` (zips com `python -I`), `n2_7_varreduras.py.txt` e `n2_3_top20_cotahist.py.txt` com argumentos.

**As 20 maiores mudanças entre as linhas que de fato mudam** (com a lista), entre as que têm referência diferente da coluna:
`n2_7_top20_mudadas_lidas_na_cotahist.csv`. As 20 do item 4 estavam todas na trava; estas entram nas tabelas.

- Em todas, a série medida é a de maior volume na B3, o FATCOT é 1 e o preço é o último negócio. A coluna trazia o preço da classe ilíquida
  (a ON, na maioria).
- Companhias: SNSY, TCNO, AZEV, CIQU, ELPL, PTNT, FRAS, TXRX, TENE, DOCA e CTKA. A mudança vai de 34% a 48% do valor da linha.
- **SNSY (012696), 2021-01 a 03:** marcador EB na SNSY5 em julho de 2020. A tabela de eventos da B3 mostra desdobramento de 3.900% na mesma
  data (27/07/2020) para ON, PNA e PNB. A base é a mesma: a diferença é de mercado.
- Nenhum preço medido errado entre as 20.
- Duas têm referência fraca:
  - TENE (011215, 2014-10): R$ 7 mil em 5 meses;
  - CIQU (002909, 2013-12): a ON é a "mais líquida", com 1 negócio no mês e 4 meses na janela, e a PN negocia em 8.

**Série aceita para mais de uma companhia** (mapa novo e anterior, iguais):

- **MLFTACNPR**: 008672 (69 meses) e 018309 (2 meses). Errada na 018309.
- **AMBPACNOR**: 024961 (75 meses, 2020-07 a 2026-09) e 027219 (2 meses, 2026-05 e 06).
- **LUXMACNOR**: 008192 (7 meses) e 010880 (2 meses, 2012).

Nas duas últimas, a de 2 meses é suspeita pelo mesmo padrão. Não conferi em documento. A regra "série aceita para outra companhia com
mais meses casados não vale para esta" tiraria as três.

**As 4 séries que o teste do tipo do ISIN tirou** (703 → 699): todas eram de fato da outra espécie. Nenhuma série com tipo errado continua
aceita.

| Companhia | Classe | Série tirada | Meses casados | Linhas afetadas |
|---|---|---|---|---|
| 016861 | PN | CASNACNOR | 2 | 84 |
| 012220 | PN | MERCACNOR | 2 | 15 (a PN segue mais líquida) |
| 014915 | ON | GTDPACNPR | 26 | 51 (25 deixam de ser mais líquida) |
| 014915 | PNA | GTDPACNOR | 12 | 20 |

As séries da 014915 estavam trocadas entre ON e PNA.

**Preço de data anterior com evento de base depois.** Olhei as 466 classes (433 linhas) que o código novo muda com um preço de data
anterior ao mês: preço próprio da janela, ou referência carregada da mais líquida. Procurei marcador EG, EB, EX, EC, EDB, EBG ou EBS, em
qualquer série dos emissores da companhia, entre a data do preço e o fim do mês. Achei **só 2 classes, as da 011223 (Teka) em 2016-03 e
2016-04**, iguais nas duas tabelas (`n2_7_preco_anterior_com_marcador.csv`). O furo do teste de quantidade existe, mas aqui só a Teka cai nele.

**018309 na 2.24:** confirmado. As mesmas 9 linhas mudam pela referência da MLFT4.
