# Parte O2: as 20 linhas do grupo 1 da parte O no registro do erro provado

Feito no PC em 09/12/2026, depois da sua decisão "Registrar como erro provado". Só li o motor e os dados: não gravei nada em `vivo_rodada4`,
em `data/live` nem no repositório público.

Versões usadas:

- master público em `76629e4a`;
- branch `claude/trava-liquidez-provas-20261210` em `631ed003`, com as 140 linhas liberadas da trava;
- `liquidez_classe.py` e `capitalizacao.py` são iguais nos dois.

Os scripts rodaram por `python -m marketdata conferir --esperar --teto 3.5`, um de cada vez. A trava de trabalho pesado estava livre.

## Resultado

Das 20 linhas:

- **9 têm correção material e são a proposta:** 011070 2015-09, 014605 de 2016-11 a 2017-02 e 000094 de 2016-12 a 2017-03.
- **5 têm correção mínima** (014362, de 2020-10 a 2021-02: de 0,0002% a 0,0008%). Ficam num arquivo à parte, para você decidir.
- **5 têm a quantidade errada, mas o valor não muda:** 012696 2026-10 e 2026-11, 014869 2020-05, 017949 2020-08 e 2020-09.
- **1 não tem erro:** 008192 2015-04. O critério da parte O estava errado, e a linha deve continuar presa na trava.

## Como o depois foi calculado

A regra é a mesma para todas as linhas:

1. Uma classe só muda quando a parte O provou outra quantidade no documento. Os resultados "confirma", "só com a tesouraria da tabela" e "cabe
   na tesouraria" deixam a classe como está.
2. As quantidades de um documento valem juntas. Quando o documento corrige uma classe, as outras classes da linha que o mesmo estado do capital
   traz entram com a quantidade dele. Foi assim com a PNB da 012696 e da 014869, que a troca não comparava.
3. **Mudança nesta parte:** num grupamento, desdobramento ou bonificação, a base de cada classe é a do preço dela.
   - O ex é o primeiro pregão do emissor, a partir da aprovação, com marcador B ou G no `especi` da COTAHIST.
   - Se o último negócio da classe no mês é anterior ao ex, vale a quantidade de antes do evento.
   - Se é do ex em diante, vale a de depois.
   - A parte O julgava a linha inteira pelo preço da classe mais líquida.
4. O depois é o antes mais a soma, nas classes que mudam, de (quantidade do documento − quantidade da linha) × preço da classe na linha.
   - Esse preço é o `p_` da classe.
   - Sem ele, é `me_classe / q_classe`, o preço que a linha usou. A PNB da 012696 e da 014869 vale o preço da PNA.
5. O antes é o `me_documental` mensal da FF3 2.24 bruta. Em 18 das 20 linhas ele é igual ao da v15.3 dentro do `TOL` do motor (1e-6).
   - A exceção é a 012696: a v15.3 tem 2026-10 com 35.648.389,60 (o mês ainda incompleto) e não tem 2026-11.
   - A camada `curadoria_mes_novo_20261207` tratou os meses novos do mesmo jeito: o antes é o da rodada com o FF3 2.24.

## As 20 linhas

| Companhia | Meses | Situação | Antes → depois (primeiro mês) | Variação | Na parte O |
|---|---|---|---|---|---|
| 011070 (SGAS) | 2015-09 | correção material | 1.158.692.254 → 357.016.874 | −69,2% | −127% |
| 014605 | 2016-11 a 2017-02 | correção material | 1.626.760.059 → 2.033.450.071 | +25,0% | +31% a +35% |
| 000094 (PATI) | 2016-12 a 2017-03 | correção material | 184.592.889 → 186.053.123 | +0,79% | +1,1% a +1,2% |
| 014362 | 2020-10 a 2021-02 | correção mínima | 1.413.214.675 → 1.413.226.360 | de −0,0002% a +0,0008% | abaixo de 0,01% |
| 012696 | 2026-10 e 2026-11 | sem efeito no valor | 37.617.824 → 37.617.824 | 0 | +1,0% |
| 014869 | 2020-05 | sem efeito no valor | 3.316.888.926 → 3.316.888.926 | 0 | −0,8% |
| 017949 | 2020-08 e 2020-09 | sem efeito (abaixo do TOL) | 9.090.129.280 → 9.090.125.474 | −0,00004% | abaixo de 0,01% |
| 008192 (LUXM) | 2015-04 | sem erro na linha | — | 0 | −43% |

A coluna `falhas_o3` de `grupo_1_decisao.csv` diz o que cada linha falhou na parte O. A 014362, a 014869 e a 017949 falham só na quantidade
fracionária. A 012696 falha também no direito (nenhum FRE traz as classes).

**011070.** O desdobramento de 5 para 1 foi aprovado em 17/09/2015 (FRE 55401 v5) e o ex foi em 29/09/2015 (SGAS3 EDB).

- A ON tem preço de 9,45, do próprio dia 29/09: está na base nova, como a quantidade da linha (16.571.220). Na véspera, a ON valia 45,00.
- A PN tem preço de 50,50, de 17/09, antes do ex. Ela tem de ter a quantidade de antes, 3.968.690, e não 19.843.450.
- Corrigida só a PN, a queda é de 69%. A parte O, que trocava as duas classes, dava 127%.

**014605.** O aumento foi homologado pelo conselho em 24/11/2016 (IPE 014605IPE241120160104269810-63). O FRE 74949 v13 dá 73.478.111 ON e
139.432.535 PN; a linha tem a quantidade de antes.

- O aumento é de exatamente 25% nas duas classes.
- Não há marcador B ou G da CMGR ou da ENMT entre outubro de 2016 e janeiro de 2017. Por isso o tratei como aumento por subscrição, como fez a
  parte O, e não como bonificação.
- O valor da linha com o preço de cada classe sobe 25%. A parte O media o efeito com o preço da classe mais líquida, outra base.

**000094.** O aumento foi homologado na AGE de 13/12/2016 (IPE 000094IPE131220160304270206-22). O FRE 64708 v5 dá 16.703.586 ON e
747.626 PN. Com o preço de cada classe, o valor sobe 0,79%; com o da mais líquida, como media a parte O, sobe de 1,1% a 1,2%.

**012696 e 014869.** O documento desmente a divisão entre PNA e PNB, mas não o total de PN.

- 012696: 5.058.480 na linha e no FRE 103173 v10 (5.052.280 PNA e 6.200 PNB).
- 014869: 29.787.362 nos dois (FRE 92790 v14: 28.252.700 PNA e 1.534.662 PNB).
- Como a linha avalia a PNB pelo preço da PNA, o valor não muda. A parte O corrigia só a PNA.

**008192.** A bonificação foi aprovada em 28/04/2015.

- O único negócio da LUXM3 de março a 29/04 é o de 30/04/2015, já com o marcador EDB, a 10,00. A ON tem preço de depois do ex, e a quantidade
  dobrada (1.532.000) está certa para esse preço.
- A PN tem preço de 14/04, antes do ex, e a linha tem a quantidade de antes.
- A linha não tem erro. O que está errado é a troca da liquidez, que daria à ON o preço da PN, de antes do ex. A trava protege essa linha e ela
  deve continuar presa.
- A parte O tomou o primeiro negócio da PN depois do evento (05/05) pelo ex do evento e por isso a pôs no grupo 1.

## Proposta

Todos os arquivos estão no esquema do `erro_provado.csv`, com a camada `conferencia_o_20261210`:

| Arquivo | Linhas | O que é |
|---|---|---|
| `erro_provado_proposto.csv` | 9 | A proposta: as correções materiais |
| `erro_provado_proposto_correcao_minima.csv` | 5 | A 014362, à parte |
| `erro_provado_proposto_com_minima.csv` | 14 | As duas juntas |
| `erro_provado_proposto_com_sem_efeito.csv` | 19 | Todas as linhas com quantidade errada; não recomendo |

Cada linha cita os documentos e o sha256 do zip de cada um, separados por `|`:

- o FRE com a quantidade: zips em `C:/motor_execucoes/fre_capital_20261207`, com o mesmo sha256 da parte O;
- na 000094 e na 014605, o IPE da homologação: zips em `C:/motor_execucoes/trava_provas_20261210/baixados/ipe`;
- na 011070, a COTAHIST de 2015, que dá a data de cada preço e o ex: em `C:/motor_execucoes/cotahist_20261208`.

Esses zips só existem no PC e têm de ser mantidos, como os da camada `curadoria_mes_novo_20261207`.

**Por que a 014362 fica à parte.** A correção vale de 0,0002% a 0,0008% do valor, mas ela decide a linha: a linha sai da trava e a liquidez da
classe nunca mais olha para ela. A troca de preço (acima de 20% para cima ou 50% para baixo, conforme o mês) deixa de ser avaliada, sem prova
da mesma base. A própria parte O disse que esse erro de quantidade não explica a trava.

- Sem a linha no registro, a 014362 continua presa até alguém provar o direito e a base.
- Com a linha, ela sai da trava com o preço próprio de cada classe, inclusive o `p_ON` de 128,00 a partir de 2020-12 (18,20 no mês anterior).

**Por que não recomendo as 5 sem efeito.** Uma linha com o depois igual ao antes não corrige nada. Ela entra nas linhas decididas, e a liquidez
da classe deixa de olhar a linha. Numa linha-base com outro valor (a v15.3 na 012696 2026-10, abaixo), ela vira divergência e para a execução.

A 008192 não tem linha em nenhum arquivo.

## Validação (`validacao.json`, script `o2_2_validar.py`)

Numa pasta de rascunho, juntei as 372 linhas do registro do master com cada versão da proposta e rodei o código do motor:

1. `capitalizacao.ler_erro_provado`: colunas, formato, sha256 de 64 caracteres e uma linha por companhia, mês e camada. Passou nas três
   versões.
2. `erro_provado_base_inteira`, o passo 1 da base inteira (cadeias, antes igual à linha-base, ainda não aplicável, divergência), nas duas
   tabelas. Nenhuma das 20 companhias e meses tem linha de outra camada, então não há cadeia.
3. `aplicar_base_inteira` com as linhas da camada nova: o `me_documental` depois de aplicado é o `depois` da proposta.

| Versão | Tabela | Aplicam | Divergem | Ainda não aplicáveis |
|---|---|---|---|---|
| 9 | v15.3 e 2.24 bruta | 9 | 0 | 0 |
| 14 | v15.3 e 2.24 bruta | 14 | 0 | 0 |
| 19 | v15.3 | 17 | 1 (012696 2026-10: a v15.3 tem 35.648.389,60) | 1 (012696 2026-11, depois do fim da v15.3) |
| 19 | 2.24 bruta | 19 | 0 | 0 |

**Os dois caminhos do registro.**

- **Base inteira** (`atualizar capitalizacao --base-inteira`, a próxima rodada a partir da FF3 2.25): é onde as linhas se aplicam. Na versão de
  9 ou de 14, nenhuma vai para a curadoria.
- **Mês novo** (`atualizar capitalizacao`, mês a mês): todas as linhas propostas são de meses congelados (2015-09 a 2021-02). Pela decisão de
  07/12/2026 ("Só quando a base for refeita"), o mês novo não muda o passado.
  - Cada linha cujo depois não está na tabela vigente vai, a cada execução, para `casos_para_curadoria.csv` como
    `erro_provado_congelado_nao_aplicado`.
  - Medido com `capitalizacao.erro_provado_no_passado`, a 2.24 bruta no papel da vigente e o mês congelado 2026-09 (`conferencias_o2_3.json`):
    9 de 9, 14 de 14 e 14 de 19. Na versão de 19, as 2 da 012696 são de mês novo e as 3 sem efeito já batem com a tabela.
  - É o mesmo tratamento das correções de mês congelado que já estão no registro.

## O que acontece na trava

Rodei a liquidez da classe (regra `liquidez_classe_20261209c`, com as 140 liberadas) sobre as classes medidas no o_1, como a base inteira roda:
a liquidez só olha as linhas que o erro provado não decidiu.

| Tabela | Sem o registro (alta/queda) | Com as 9 | Com as 14 | Com as 19 |
|---|---|---|---|---|
| v15.3 | 41 / 34 | 32 / 34 | 30 / 31 | 27 / 31 |
| 2.24 bruta | 41 / 36 | 32 / 36 | 30 / 33 | 27 / 31 |

- As linhas do registro saem da trava com o caso `liquidez_classe_linha_ja_decidida`. O valor delas passa a ser o depois do registro: a
  quantidade do documento e o preço próprio de cada classe.
- A troca de preço da liquidez nunca é aplicada a elas. Na 014605 e na 000094, a classe pouco negociada fica com o próprio preço.
- A 008192 continua presa, como deve.

## 014362 e 017949

- **O registro aceita uma correção tão pequena?** Sim, `validar_erro_provado` não tem tamanho mínimo. Mas o motor compara valores com
  tolerância relativa de 1e-6 (`TOL`).
  - Na 014362 a variação vai de 1,8e-6 a 8,3e-6, acima da tolerância: a correção se aplica. A decisão de registrá-la está acima.
  - Na 017949 a variação é de 4,2e-7 a 4,6e-7, abaixo dela. Para o motor, antes e depois são o mesmo valor, e a linha seria uma correção
    sem efeito.
- **A regra de escala de classe já trata isso?** Não.
  - Nas duas, o ITR traz a composição em milhares e o FF3 já multiplica por 1.000 (`escala_x1000` verdadeiro). A escala está certa.
  - O que se perde são as unidades abaixo de mil (66.303.000 contra 66.302.693, por exemplo).
  - A `escala_classe` de `estruturais.json` multiplica uma classe por um fator enquanto a quantidade lida for a de sempre: corrige um fator,
    não o arredondamento.
  - A regra ITR × FRE do FF3 2.25 (decisão de 07/12/2026) só troca o ITR pelo FRE quando a quantidade do ITR é impossível. Uma quantidade
    arredondada para mil não é impossível, então a FF3 2.25 deve manter esses valores.
  - A divisão entre PNA e PNB da linha (7.566.621 e 742.379 na 014362) também é estimada. O FRE dá a divisão inteira, e é isso que a correção
    da 014362 leva.

## O ex de cada classe nas 59 linhas liberadas

Conferi as linhas do grupo 2 da parte O com evento de quantidade: 28 comparações em 4 companhias.

- 011991: grupamento de 2015-09.
- 000094: bonificação de 2016-08.
- 004146: grupamento de 2016-04.
- 005207: desdobramento de 2011-04.

Em todas, o evento é anterior ao mês da linha, e o último negócio da mais líquida é do ex em diante. A troca leva o preço da mais líquida, já na
base nova, para uma classe cuja quantidade o documento confirma na base nova. A regra nova desta parte não muda nenhuma das 59.

## Errata da parte O

Os efeitos da tabela do grupo 1 da parte O estavam errados em quatro companhias:

- 011070: −69%, não −127%;
- 008192: sem erro, não −43%;
- 012696 e 014869: zero, não +1% e −0,8%.

As causas estão acima: o critério de base pela classe mais líquida, e a correção de uma só classe de PN. Na 014605 e na 000094 a parte O
mediu o efeito com o preço da classe mais líquida; aqui ele é medido com o preço de cada classe. É outra base, não erro. A classificação da
parte O não foi refeita, e a cópia dela no PR 30 do repositório público tem a tabela antiga.

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `erro_provado_proposto*.csv` | As quatro versões da proposta (acima) |
| `grupo_1_decisao.csv` | As 20 linhas: situação, antes nas duas tabelas, depois, variação, classes corrigidas, explicação, documentos e `falhas_o3` |
| `validacao.json` | O leitor, o passo 1 da base inteira e a trava, nas três versões e nas duas tabelas |
| `conferencias_o2_3.json` | O caminho do mês novo, a LUXM3, o ex no grupo 2 e as falhas da parte O |
| `../scripts/o2_1_erro_provado.py.txt`, `o2_2_validar.py.txt`, `o2_3_mes_novo_e_conferencias.py.txt` | Os scripts |

Pico de memória: 212 MB no o2_1, 367 MB no o2_2 e 297 MB no o2_3.
