# Parte E5j: o PR 114 corrigido contra a r3

Código `a3aab291`, cópia limpa da r3, cadeia `--desde e02` com `TESOURARIA_POSICAO_MAIS_RECENTE`, sob a `pesado.lock` (19/12/2026, 540 s, pico 2,87 GB, saída 0). Pacote: `C:/motor_execucoes/ff3_pacote_v2_25_e5j`. A r3 ficou intacta (188 de 188 sha256). Nada foi baixado nem apagado.
As regras da lista de leitura seguem a opção recomendada do cartão da tesouraria impossível, **ainda sem resposta do pesquisador**: outra escolha pede outra rodada.

## O que precisa de atenção antes de adotar

1. **A lista tira a posição, mas nem sempre algo trava a linha.** Das 508 linhas mensais afetadas, a trava da posição superada (`tesouraria_registro.posicao_superada`, com as posições do RAD) segura 152. As outras 356:
   - 148 ficam com tesouraria 0 sem documento e capitalização calculada sobre o total emitido (018465, 020435, 020974, 021180, 021393, 024384). A tabela marca `sem_tes`, mas o valor segue. O caso grande é o 021393: capitalização zero na r3 em 96 meses e 8 dezembros, agora o total emitido em 108 meses e 9 dezembros (de R$ 131 a 557 milhões nos dezembros);
   - 147 são PN sem ação emitida, em que o valor da companhia não depende da posição (005312, 009393, 020788, 021091, 022551);
   - 45 já ficam sem valor, como deve ser (009415, 019917, 020516);
   - 16 usam a posição anterior sem trava (006173, 012793, 017655).

   O motivo: a trava procura posição mais nova que a data da posição usada. Sem posição usada não há data de referência, e a linha não é conferida. O texto da função ("a trava ... segura a linha até a leitura") não vale nesses casos.
2. **A soma em cadeia continua nos dados abertos** (`tesouraria_fre`) e, como o RAD foi corrigido, agora gera contradição falsa. Com os blocos repetidos iguais, que também são somados, são 14 grupos de 8 companhias. Atinge 126 linhas mensais e 11 dezembros da lista (009415, 012793, 017655).
3. **Quatro companhias saem como contraditórias só por desdobramento ou grupamento entre as entregas** (018465, 019909, 020710, 020982; 14 grupos): as quantidades diferem pelo fator do evento. Linhas da lista: 10 meses do 018465 e 12/2015 do 020710.
4. **Informação futura.** A contradição é medida com todas as versões, sem olhar a data de entrega. Em 79 das 221 linhas mensais e 11 dos 22 dezembros com essa causa, só uma versão entregue depois da data da linha revela a divergência. As causas se sobrepõem: das 79, 37 são do item 2 e 7 do item 3; sobram 35 com divergência real.
5. **`tesouraria_alcanca_as_emitidas` compara a posição de um ano com o capital de outro.** Das 485 posições retiradas, 261 (12 companhias) eram menores que as emitidas da classe na própria data; o FRE posterior já traz a classe convertida (013986, 017892, 008672) ou o capital depois de um grupamento ou de outra mudança (006173, 016101). Nenhuma delas trava linha nesta rodada.

## Lista de leitura

1.183 posições, 79 companhias. Uma linha conta como afetada quando uma posição retirada, já entregue, é mais recente que a usada e difere dela mais de 0,5% com e sem os eventos.

| causa | posições | companhias | linhas mensais | dezembros |
|---|---|---|---|---|
| FRE contraditório entre versões | 575 | 46 | 221 (17 cias) | 22 |
| tesouraria alcança as emitidas | 485 | 37 | 287 (8 cias) | 25 |
| mesmo saldo na outra espécie | 101 | 5 | 0 | 0 |
| tesouraria negativa | 22 | 3 | 0 | 0 |
| total | 1.183 | 79 | 508 | 47 |

Dezembros, com a trava medida na própria linha de formação e só com posição de data até 31/12 (`e5j_dezembros.py`; a data de corte é meses depois e a trava acusaria também o ITR seguinte):

| situação | formações | quais |
|---|---|---|
| travada | 19 | 009415 (2011 a 2018), 020265 (2010, 2011), 006173 (2013), 014460 (2012), 016101 (2017), 019836, 019909 e 020575 (2010), 020710 e 020842 (2015), 020788 (2018) |
| com valor, tesouraria 0 sem documento | 9 | 021393 (2010 a 2018) |
| com valor, PN sem ação emitida | 13 | 005312 (2011 a 2018), 020788 (2011 a 2013), 021091 (2010), 022551 (2014) |
| com valor, posição anterior, sem trava | 3 | 012793 e 017655 (2010), 025780 (2021) |
| sem valor | 3 | 009415 (2010), 020516 (2010, 2011) |

No 005312, 009393, 020788, 021091 e 022551 a classe afetada é PN sem ação emitida: o valor da companhia não depende dela.
Por companhia e causa: `saidas/leitura/posicoes_por_causa_e_companhia.csv`; linha a linha: `linhas_travadas_com_caso.csv`; grupos contraditórios: `contradicoes_por_grupo.csv`.

## Linhas com mais de um bloco no RAD (336)

| tipo | linhas | o que a E5j fez |
|---|---|---|
| em cadeia, na ordem | 68 | 66 corrigidas para o último saldo; 2 (009415, FRE 4318 e 13280) seguem com a soma, 30.625, porque a linha gravada é a dos dados abertos. 67 foram para a lista por contradição, 1 ficou (012793) |
| em cadeia, ordem inversa | 2 | 020974: **não coberta**; segue 3.225.000 em vez de 2.442.000, mas saiu para a lista, sem efeito na tabela |
| classes preferenciais diferentes | 219 | soma correta |
| bloco repetido igual | 28 | saldo final zero nos dois blocos, sem efeito (019100, 020125, 020346) |
| mesma classe, sem cadeia | 19 | 011312: o segundo bloco é zero, sem efeito; 021040: 901.797 + 5.995, ambíguo, pede leitura |

As 266 sem cadeia, portanto, são soma legítima ou soma com zero, fora o 021040. Detalhe em `saidas/blocos/rad_336_linhas.csv`.

## Dados abertos

O conteúdo do arquivo medido é igual ao que a cadeia usou (`camada_dados/dados` da r3 e da E5j).

`tesouraria_fre` soma linhas repetidas da mesma espécie, exercício e ano do FRE em 98 grupos: 69 de classes diferentes (correto), 11 em cadeia (009415, 012793, 017655, 019100, 020575, 022799), 15 de bloco repetido igual, que saem dobrados quando o saldo não é zero (011592, 017639, 023574, 024910 e outras), e 3 sem cadeia (019836, 021040). Na r3 isso chega à tabela em uma companhia: 009415, PN de 30.625 em vez de 19.548, em 101 meses e 8 dezembros. O 020346 também usa um bloco repetido, com saldo zero.
À parte: 66 linhas vêm sem espécie e entram como PN; 46 têm saldo, de 18 companhias.

## Contra a r3 e contra a E5i

| | linhas | zero | <0,1% | 0,1 a 1% | 1 a 5% | >=5% | sem base | efeito |
|---|---|---|---|---|---|---|---|---|
| mensal, r3 para E5j | 6.239 | 2.673 | 1.874 | 891 | 583 | 84 | 134 | −R$ 70,8 bi |
| dezembro, r3 para E5j | 546 | 241 | 158 | 85 | 40 | 10 | 12 | −R$ 0,10 bi |
| mensal, E5i para E5j | 560 | 210 | 57 | 129 | 46 | 11 | 107 | +R$ 59,5 bi |
| dezembro, E5i para E5j | 52 | 14 | 6 | 13 | 5 | 2 | 12 | +R$ 5,3 bi |

"Sem base" é linha com capitalização nula ou zero antes. O efeito é a soma das linhas, e a maior parte da diferença entre as rodadas é um caso só: o 021393 soma R$ 48,3 bi de E5i para E5j, pelo item 1. 52 das 57 tabelas são idênticas às da r3; a lista de leitura é tabela nova. Em `comparacao/` são 6.240 mensais: uma linha muda só em campo fora das colunas comparadas aqui.

Causas da mudança contra a r3:

| linhas | causa | quantas | companhias | efeito, R$ bi |
|---|---|---|---|---|
| mensal | mesma data, outra quantidade | 973 | 92 | 46,56 |
| mensal | posição mais antiga | 109 | 6 | 0,22 |
| mensal | posição mais recente | 247 | 29 | −2,32 |
| mensal | sem tesouraria na r3 | 982 | 116 | −109,09 |
| mensal | só documento ou data | 2426 | 156 | 0,00 |
| mensal | travada na r3 (E5g) | 1503 | 94 | −6,14 |
| dezembro | mesma data, outra quantidade | 46 | 33 | 2,72 |
| dezembro | posição mais antiga | 25 | 18 | 0,15 |
| dezembro | posição mais recente | 218 | 97 | −2,71 |
| dezembro | sem tesouraria na r3 | 22 | 22 | −0,26 |
| dezembro | só documento ou data | 235 | 122 | 0,00 |

O efeito positivo de "mesma data, outra quantidade" é quase todo o 021393 (R$ 42,0 bi nos meses e 2,95 nos dezembros). 133 linhas mensais e 12 dezembros mudam também fora das colunas de tesouraria, sempre como consequência: 021393 e 025275 passam a ter documento, 025399 e 025275 passam a ter a quantidade emitida, 004170 e 014664 mudam a PN fora do conjunto, 025003 muda o registro da sucessão.

Dezembros com efeito de 5% ou mais sobre a r3 (10): 006173/2014 (+6,4%), 011312/2012 (−8,3%), 2015 (−17,3%) e 2018 (+5,0%), 016101/2018 (−7,2%), 020028/2010 (+37,8%), 020141/2010 (+6,7%), 020451/2016 (+52,0%), 020656/2010 (+5,5%), 022365/2012 (−34,5%). Passam de zero ou nulo a valor: 021393 (2011 a 2018) e 025275/2020.

**E5g.** Linhas travadas: 1.518 na r3, 4 na E5i, 156 na E5j. Das 156, 152 são linhas da lista; as 4 de fora são as mesmas da E5i (023574, três meses de 2026; 020982, 04/2021).
**36 da E5d:** 36 de 36. **Controles:** A 18, C 8, D 7 e uma só base 85, nenhum muda. Não é acerto completo: na E5i as 3 linhas do 018465 mudavam porque estavam corrigidas, e essa correção se perdeu na contradição falsa do item 3.
**Casos B, G, I e J:** como na E5i. **H (020575, 07/2011):** volta ao valor da r3 (43.990.100) e à trava, porque o FRE 2011 é contraditório (88.730.600 e 74.753.200).

## Casos pedidos

| companhia | E5j |
|---|---|
| 017655 | 2 posições de 2010 corrigidas no RAD e retiradas por contradição com a soma dos dados abertos (ON 6.057.029); usa a posição anterior, ON 3.036.149; 12/2010 igual à r3 |
| 020974 | 08 a 10/2010: posição retirada, tesouraria 0 sem documento, sem trava |
| 012793 | 12/2010 e 05 e 06/2011: retirada pela soma dos dados abertos (376.193); usa 33.371 |
| 021393 | tesouraria igual às emitidas retirada; capitalização deixa de ser zero e vira o total emitido, sem trava |
| 005312, 022551, 020788 | PN sem emissão: 12/2011, 12/2014 e 12/2018 voltam a ter valor |
| 021350 | negativa retirada (−334.029); as 17 linhas mensais iguais à r3 |
| 012653, 024112 | posição com o mesmo saldo na outra espécie retirada; nenhuma linha na lista |
| 014460 | 12/2012 usa 5.453.000 em vez de 115.579.128 (+35,8% sobre a E5i); esse dezembro e os 3 meses (05 a 07/2013) ficam travados |
| 020575 | 12/2010 e 05 a 07/2011 voltam a 43.990.100, todos travados |
| 006173 | 12/2013 usa ON 2.827.206 e PN 9.608.901 em vez de zero (−8,6% sobre a E5i), travado |
| 025275 | tesouraria de 2,62 bi retirada; 12/2020 usa 22.402 ações; a formação, nula na r3, já tinha valor na E5i |

## O que sobra

Nenhuma linha com tesouraria igual ou maior que as emitidas e nenhuma capitalização zero. Ficam 18 linhas mensais e 1 dezembro com tesouraria negativa (022349, 023507), iguais às da r3: vêm do ITR, que o filtro não lê.

## Sugestões para o PR

- Quando a posição retirada é a única da classe e há ação emitida, gravar a tesouraria como indeterminada em vez de 0, ou fazer a trava ler a lista.
- Aplicar em `tesouraria_fre` a mesma regra da cadeia e tirar o bloco repetido igual; depois refazer a contradição.
- Ajustar a contradição pelos eventos entre as entregas e medir só as versões entregues até a data da linha.
- Comparar com as emitidas na data da posição.
- Reconhecer a cadeia também na ordem inversa (020974) e estender a regra de negativa ao ITR.

## Arquivos

`scripts/`: `e5j_leitura.py`, `e5j_contradicoes.py`, `e5j_blocos.py`, `e5j_contra_e5i.py`, `e5j_alcanca.py`, `e5j_dezembros.py`, `e5g_medir_dezembro.py` (a E5g nas linhas de formação) e os da E5i, com a mudança de `e5i_comparar.py` para aceitar tabela nova; nas colunas deles, "e5i" quer dizer a rodada nova (E5j) e "definitiva" a r3. `saidas/medir.sh` tem os argumentos.
