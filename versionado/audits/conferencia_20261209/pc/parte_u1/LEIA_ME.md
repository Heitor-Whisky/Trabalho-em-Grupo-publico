# Parte U1: as units no PR 28, conferidas no PC

Data: 09/12/2026. Só leitura.

- **Código:** PR 28 do repositório público, `claude/project-thread-e1dnli` em **cd1d0f4**. Rodou sem remendo no worktree destacado `C:/motor_execucoes/conferencia_20261209_k3n4/n4`, que na N7 estava em 1ec41ac.
- **Insumos:** os mesmos da N7. A COTAHIST inteira com `especi` da N3, as tabelas v15.3 e 2.24 bruta, com e sem a lista `liquidez_conferida.json`.
- **Três rodadas por tabela:**
  - **a:** sem o registro de units (`units=None`).
  - **b:** com o registro do PR, `ler_units` da pasta `data/live/capitalizacao` do worktree: Klabin, Sanepar e AES Tietê.
  - **c:** com um registro de teste, montado só em memória. É o do PR mais VVAR11, IGTI11, TAEE11 e ALUP11 (1 ON + 2 PN), ENGI11 (1 ON + 4 PN) e CPLE11 (1 ON + 4 PNB), todas com entrega 2000-01-01 e sha256 de zeros. KROT11, STBP11 e ABRE11 ficaram fora.
- **O que não foi feito:** nada foi gravado em `data/live`, em `vivo_rodada4` nem no repositório público. Não houve download, e o RAD não foi tocado.
- **Pico de memória:** 1,42 GB no passo 1 e 0,25 GB no passo 2. Das cotações, `ler_cotacoes` só carrega as colunas usadas.
- **Scripts:** `u1_1_rodar.py.txt` e `u1_2_analisar.py.txt`. As saídas brutas, em parquet, ficaram em `C:/motor_execucoes/conferencia_20261209_k3n4/saida/parte_u1`.

**Em uma frase:** sem registro, o PR reproduz a N7 exatamente. Com o registro do PR, só a AES Tietê muda: 5 linhas, no máximo −4,4%, nenhuma na trava. O registro de teste mostra o que o mecanismo faz quando o registro cresce, e expõe dois pontos que pedem decisão (seção 6).

## 1. Sem o registro (a), o PR reproduz a N7?

Sim. Nas duas tabelas, com e sem a lista (8 de 8), saem iguais à rodada PR da N7:

- fix, **inclusive o `@documento`**;
- casos;
- mapa;
- classes.

`dias_janela` não muda em nenhuma classe, apesar da contagem nova, que conta o dia uma vez por classe. As classes ganham cinco colunas novas, todas vazias, exceto `causa_unit = sem_composicao_documentada` nas 74 classes do caso unit.

Na v15.3 com a lista:

| Contagem | a | N7 |
|---|---|---|
| Linhas mudadas / companhias | 3.822 / 95 | 3.822 / 95 |
| Trava: alta / queda | 56 / 77 | 56 / 77 |
| Linhas no caso unit | 74 | 74 |

## 2. Conferência pelos preços (`conferir_units`)

O controle olha os pregões em que a unit e todas as classes do pacote negociam no mesmo dia. Em cada um, compara a soma "ações × preço" com o preço da unit. Ele cobre **todo o período da unit**, não só o que vem depois da entrega do documento.

Rodei com a tolerância relaxada, para listar o desvio sem parar. Com a tolerância do registro (2%), **nenhuma das 9 entradas parou**, nem nas rodadas b e c. As duas tabelas dão o mesmo resultado.

| Unit | Composição | Pregões em comum | Desvio mediano |
|---|---|---|---|
| KLBN11 | 1 ON + 4 PN | 2.884 | 0,33% |
| SAPR11 | 1 ON + 4 PN | 2.245 | 0,47% |
| TIET11 | 1 ON + 4 PN | 1.177 | 0,44% |
| VVAR11 | 1 ON + 2 PN | 684 | 0,83% |
| IGTI11 | 1 ON + 2 PN | 614 | 0,72% |
| TAEE11 | 1 ON + 2 PN | 2.260 | 0,35% |
| ALUP11 | 1 ON + 2 PN | 2.227 | 0,51% |
| ENGI11 | 1 ON + 4 PN | 2.659 | 0,57% |
| CPLE11 | 1 ON + 4 PNB | 667 | 0,37% |

A mediana do período inteiro esconde anos ruins. O detalhe por ano está em `conferir_units_por_ano_*.csv`:

- **VVAR11 em 2015:** 24,6% em 36 pregões. A VVAR4 só passa a negociar em 10/2015, e a VVAR3 negociava pouco.
- **ENGI11 de 2010 a 2016:** de 1,1% a 3,4% ao ano. A ON e a PN negociavam pouco.
- **ALUP11 em 2016:** 2,3% em 24 pregões.
- **Units sem nenhum pregão em comum:** TAEE11 de 2012 a 2016, ALUP11 de 2013 a 2015, VVAR11 de 2013 a 2014 e IGTI11 em 2021. Nesses anos, a composição não é conferida pelos preços.

**KROT11, STBP11 e ABRE11 não foram conferidas.** Para elas não há composição a testar:

- **KROT11:** o registro diz que nenhuma composição pequena fecha.
- **STBP11 e ABRE11:** não há série da PN.

Não inventei composição para nenhuma delas.

## 3. As 74 linhas do caso unit da N7

São 74 linhas de 8 companhias. As duas tabelas dão os mesmos números.

| Companhia | Unit | Linhas | b | c |
|---|---|---|---|---|
| 006505 Via Varejo | VVAR11 | 9 | caso | 9 mudam: mediana −4,5%, máx 8,5% |
| 008672 Iguatemi | IGTI11 | 9 | caso | 9 mudam: mediana +0,6%, máx 3,9% |
| 017973 Kroton | KROT11 | 12 | caso | caso (fora do teste) |
| 018970 AES Tietê | TIET11 | 9 | **5 mudam:** mediana −3,2%, máx 4,4%; 4 seguem caso | igual a b |
| 019100 Contax | CTAX11 | 9 | caso | caso |
| 020257 Taesa | TAEE11 | 9 | caso | 9 mudam: mediana −1,2%, máx 21,1% (1 acima de 20%) |
| 021490 Alupar | ALUP11 | 8 | caso | 8 mudam: mediana −5,5%, máx 20,2% (1 acima de 20%) |
| 021636 Renova | RNEW11 | 9 | caso | caso |

Lendo a tabela:

- **Rodada b:** 5 das 74 mudam, nenhuma na trava, e as outras 69 seguem no caso. As 4 da AES Tietê que ficam são de 2016-01 a 2016-04. Nelas, a data de conhecimento é anterior à entrega do FRE (2016-05-23), e por isso ficam como estão, como manda a regra.
- **Rodada c:** 40 das 74 mudam (mediana −1,8%, máximo 21,1%, 2 acima de 20%), nenhuma na trava (a trava só segura alta acima de 20% e queda acima de 50%).
- **Comparação:** a variação contra o valor da rodada a é igual à variação contra o `me_documental`, porque nenhuma das 74 tinha sido mudada em a.
- **Sem a trava:** as variações foram medidas também com `decisoes` rodando sem a trava, só em memória, para a cauda não ser cortada. Nenhuma das 74 passaria do limite.

**Klabin, Sanepar, Energisa e Copel não mudam nada, nem em b, nem em c.** Para Klabin e Sanepar, conferi o motivo nas classes: em todas as linhas em que a unit é o papel líquido (Klabin de 2014-09 em diante, Sanepar de 2018-06 em diante), todas as classes atingem os 9 meses, e a regra não as alcança. Energisa (ENGI11) e Copel (CPLE11) também não mudam nenhuma linha na rodada c.

**Contax (CTAX11) e Renova (RNEW11) estão nas 74, mas não estão no registro do PR, nem como pendentes.** São 18 das 74 linhas:

- CTAX11 negociou de 05/2013 a 04/2016;
- RNEW11 negociou de 07/2010 a 09/2025.

## 4. Linhas fora das 74 que passam a mudar

- **Rodada b:** nenhuma, nas duas tabelas.
- **Rodada c, v15.3:** 18 linhas (17 mudadas, 1 na trava).
- **Rodada c, 2.24 bruta:** 26 linhas (17 mudadas, 9 na trava).

Todas eram "intocadas" em a.

**Por quê.** A rodada a só põe no caso unit a classe abaixo do limite que não é estimada e tem preço na linha. O PR passa a dar o preço pela unit a toda classe do pacote abaixo do limite (`alvos` em `precos_pela_unit`), inclusive:

- a classe **estimada na linha**, que em a tinha origem `igual`;
- a **própria mais líquida**, quando ela está abaixo do limite.

O detalhe por classe está em `u1_3_transicoes_por_classe.csv`. Na v15.3, rodada c, saindo da origem que a classe tinha em a:

| Origem em a | Classes | Preço implícito | Preço por ação | Nas 74? |
|---|---|---|---|---|
| `igual` (classe estimada) | 26 | 21 | 5 (3 por implícito fora da faixa, 1 sem pregão comum, 1 com o pacote inteiro abaixo do limite) | não: Via Varejo (16 linhas) e Alupar (2 linhas) |
| `mais_liquida` (abaixo do limite) | 2 | 1 | 1 | não |
| `mais_liquida` (abaixo do limite) | 22 | – | 22 | sim |
| `abaixo_do_limite_com_unit_mais_liquida` | 40 | 16 | 24 (2 por implícito fora da faixa) | sim |

Os efeitos:

- **Via Varejo, 2014-05 a 2015-09 (16 linhas):** a PN, estimada na linha, recebe o implícito ou o preço por ação. Vai de +14,9% (2014-09) a −34,7% (2015-08). Nenhuma vai à trava, porque as quedas ficam abaixo de 50%.
- **Alupar:** 2017-06 muda +2,2%; 2016-09 vai à trava, com +60,9%.
- **Iguatemi, 2022-01 a 2022-08:** a PN, estimada na linha, recebe o implícito nas duas tabelas. O efeito, porém, é diferente:
  - **v15.3:** a linha já estimava a PN no preço implícito (8,32 a 9,17). O preço novo é igual ao da linha, e nada muda.
  - **2.24 bruta:** a linha estima a PN pelo preço da ON (2,31 a 3,37, sem `p_PN`). O implícito leva o valor de +47% a +79%, para perto do da v15.3, e as 8 linhas vão à trava.
  - Na 2.24 bruta, a 2022-01 tem as quantidades 10 vezes maiores (7,6 bilhões de ON, contra 765 milhões na v15.3). Por isso o valor dela já parte de R$ 37,9 bilhões.

  Aqui a trava segura uma correção, não um erro.

As classes que recebem o preço pela unit sem mudar a linha são 9 na v15.3: Via Varejo 2014-11, cujo implícito dá o próprio preço da linha, e Iguatemi de 2022-01 a 2022-08. Na 2.24 bruta é 1, a Via Varejo 2014-11. Por isso a tabela acima mostra 26 classes estimadas e só 17 delas aparecem nas linhas que mudam.

O detalhe linha a linha está em `u1_3_fora_das_74.csv`.

**Nenhuma linha fora das 74 mudou de valor sem documento de composição na rodada b.**

## 5. Contagens por `causa_unit`

Iguais nas duas tabelas. A lista completa está em `u1_3_causa_unit.csv`.

| Rodada | `sem_composicao_documentada` | `implicito_fora_da_faixa` | `sem_pregao_comum_com_a_outra_classe` |
|---|---|---|---|
| b | 69 classes / 69 linhas / 8 companhias | – | – |
| c | 34 / 34 / 4 (Kroton, Contax, Renova e AES Tietê antes da entrega) | 5 classes (Via Varejo, todas passam ao preço por ação) | 1 classe (Via Varejo, preço por ação) |

**Causas que nunca aparecem:**

- `unit_sem_negocio_no_mes`;
- `classe_da_composicao_sem_preco_na_linha`;
- `composicao_nao_casa_com_as_classes_da_linha`.

O caso novo `liquidez_classe_unit_sem_preco_pela_composicao` nunca dispara. No modo `implicito_senao_por_acao`, a falta do implícito sempre cai no preço por ação.

**Classes que ganham o preço pela unit:**

| Rodada | Por ação | Implícito |
|---|---|---|
| b | 10 (as 5 linhas da AES Tietê, ON e PN) | 0 |
| c | 52 | 38 |

**Contagens totais, com a lista** (`u1_2_contagens.csv`):

| Tabela | Rodada | Mudadas / companhias | Trava: alta / queda | Caso unit |
|---|---|---|---|---|
| v15.3 | a | 3.822 / 95 | 56 / 77 | 74 |
| v15.3 | b | 3.827 / 96 | 56 / 77 | 69 |
| v15.3 | c | 3.879 / 99 | 57 / 77 | 34 |
| 2.24 bruta | a | 3.844 / 95 | 56 / 80 | 74 |
| 2.24 bruta | b | 3.849 / 96 | 56 / 80 | 69 |
| 2.24 bruta | c | 3.901 / 99 | 65 / 80 | 34 |

## 6. As 10 maiores variações, relidas na COTAHIST

Em cada linha, reli na COTAHIST o pregão da unit (só as séries daquele dia) e refiz o preço à mão:

- **por ação:** unit ÷ ações do pacote;
- **implícito:** (unit − ações × preço das outras classes) ÷ ações das classes abaixo do limite.

Nos 30 casos, o preço refeito à mão bate com o do código: os 5 da rodada b e os 10 da c, nas duas tabelas. O arquivo é `u1_5_maiores_variacoes.csv`.

**Rodada b, v15.3:** as 5 linhas da AES Tietê, todas pelo preço por ação.

| Mês | TIET11 | ON | PN | Por ação | Variação |
|---|---|---|---|---|---|
| 2016-09 | 16,01 | 3,35 | 3,35 | 3,202 | −4,4% |
| 2016-07 | 17,20 | 3,98 | 3,34 | 3,44 | −4,2% |
| 2016-05 | 14,21 | 3,10 | 2,83 | 2,842 | −3,2% |
| 2016-06 | 14,79 | 3,30 | 2,84 | 2,958 | −2,1% |
| 2016-08 | 16,70 | (ON sem pregão no dia) | 3,35 | 3,34 | −0,3% |

A AES Tietê 2016-09 é uma formação da base viva.

**Rodada c, v15.3:**

| Linha | Unit | Preços da COTAHIST | Preço novo | Variação | Status |
|---|---|---|---|---|---|
| 021490 2016-09 | ALUP11 16,17 | nenhuma classe com pregão no dia | por ação 5,39 (a linha tinha 3,35 nas duas) | +60,9% | trava |
| 006505 2015-08 | VVAR11 6,81 | VVAR3 7,70 | PN por ação 2,27 (implícito −0,45, fora da faixa) | −34,7% | muda |
| 006505 2015-06 | VVAR11 11,46 | VVAR3 6,88 | PN implícito 2,29 (por ação 3,82) | −32,8% | muda |
| 006505 2015-07 | VVAR11 8,65 | ON sem pregão no dia | PN por ação 2,88 | −30,8% | muda |
| 006505 2015-09 | VVAR11 3,96 | VVAR3 2,72 | PN por ação 1,32 (implícito 0,62, fora da faixa) | −25,3% | muda |
| 020257 2017-05 | TAEE11 22,70 | TAEE4 8,90 | ON e PN por ação 7,57 | −21,1% | muda |
| 021490 2016-12 | ALUP11 17,10 | ALUP3 8,12 e ALUP4 4,40 | ON e PN por ação 5,70 | −20,2% | muda |
| 006505 2015-02 | VVAR11 17,70 | VVAR3 7,70 | PN implícito 5,00 | −17,2% | muda |
| 021490 2017-01 | ALUP11 18,47 | nenhuma classe com pregão no dia | por ação 6,16 | −15,0% | muda |
| 006505 2014-09 | VVAR11 25,26 | VVAR3 7,00 | PN implícito 9,13 | +14,9% | muda |

**Rodada c, 2.24 bruta.** O top 10 é outro. Oito das dez linhas são da Iguatemi de 2022-01 a 2022-08 (+47% a +79%, na trava; ver a seção 4). As outras duas são a Alupar 2016-09 (+60,9%, trava) e a Via Varejo 2015-08 (−34,7%).

**Dois pontos para decisão.** Os dois aparecem só com o registro de teste:

1. **A outra classe fica com o próprio preço quando o implícito falha.** Na Via Varejo de 2015-06 a 2015-09:
   - A VVAR4 não negociava (só a partir de 10/2015), e a linha estimava a PN pelo preço da ON.
   - A ON, a mais líquida, negociava pouco: 6,88 em junho, 7,70 em julho e agosto e 2,72 em setembro. Enquanto isso, a unit caía de 11,46 para 3,96.

   Mês a mês, o pacote (1 ON + 2 PN) antes e depois, contra o preço da unit:

   | Mês | Preço da PN | Pacote antes | Pacote depois | Unit |
   |---|---|---|---|---|
   | 2015-06 | implícito 2,29 | 20,64 | 11,46 | 11,46 (bate exato) |
   | 2015-07 | por ação 2,88 (a ON sem pregão no dia da unit) | 23,10 | 13,47 | 8,65 |
   | 2015-08 | por ação 2,27 (o implícito sai −0,45) | 23,10 | 12,24 | 6,81 |
   | 2015-09 | por ação 1,32 (o implícito sai 0,62, fora da faixa) | 8,16 | 5,36 | 3,96 |

   A queda vai na direção da unit. O que sobra acima dela é o preço da ON, que a regra mantém por ser a mais líquida que atinge o limite.

   - O valor cai 25% a 35%.
   - Nenhuma dessas linhas vai à trava, porque a queda máxima é 50%.
   - Duas são formações da base viva: 2015-06 (−32,8%) e 2015-09 (−25,3%).

   A decisão é se, com a unit líquida, a classe da composição que atinge o limite também deve valer pela unit, ou se a linha vai aos casos quando o implícito falha.
2. **A classe estimada e a mais líquida também recebem o preço pela unit.** Na rodada a, só a classe abaixo do limite, não estimada e com preço na linha ia ao caso unit. Por isso o registro de teste muda 18 a 26 linhas fora das 74. Algumas vão à trava: a Iguatemi da 2.24 bruta, com +47% a +79%, e a Alupar 2016-09. Outras não vão: a Via Varejo de 2014 e 2015.

   É coerente com a decisão ("as classes da composição abaixo do limite valem pela unit"), mas não é o que as 74 da N7 mediam.

## 7. Formações da base viva e as 81 liberadas

- **As 81 liberadas:** nenhuma muda de status nem de valor, nem em b, nem em c, nas duas tabelas.
- **Formações (3.094), rodada b:** muda 1, a AES Tietê 2016-09 (−4,4%). Saiu do caso unit e passou a mudada.
- **Formações, rodada c:**
  - v15.3: mudam 20, das quais 1 vai à trava (Alupar 2016-09);
  - 2.24 bruta: mudam 22, das quais 3 vão à trava (Alupar 2016-09 e Iguatemi 2022-03 e 2022-06).

  Fora as da trava, as maiores são:

  | Formação | Variação |
  |---|---|
  | Via Varejo 2015-06 | −32,8% |
  | Via Varejo 2015-09 | −25,3% |
  | Alupar 2016-12 | −20,2% |
  | Via Varejo 2014-09 | +14,9% |
  | Via Varejo 2015-03 | −14,3% |

  O arquivo é `u1_4_formacoes_e_81.csv`.

## Arquivos

| Arquivo | O que tem |
|---|---|
| `resumo_u1_1.json` | Controles de a contra a N7, `conferir_units` e contagens de `lc.contagens` por rodada |
| `resumo_u1_2.json` | As 74 por companhia, as linhas fora das 74, formações, as 81 e o top 10 conferido à mão |
| `conferir_units_v15_3.csv` e `conferir_units_por_ano_*.csv` | A conferência pelos preços |
| `u1_2_contagens.csv` | Contagens por tabela, rodada e lista |
| `u1_3_as_74.csv` | As 74 em b e c: status, valor, valor sem a trava e data de conhecimento |
| `u1_3_fora_das_74.csv` | As linhas fora das 74 cujo status ou valor muda |
| `u1_3_transicoes_por_classe.csv` | Origem em a → origem em b/c, por classe |
| `u1_3_causa_unit.csv` | Contagens por `causa_unit` |
| `u1_4_formacoes_e_81.csv` | Formações e as 81 que mudam |
| `u1_5_maiores_variacoes.csv` | O top 10 relido na COTAHIST |
