# Divisão do lucro pela mutação do patrimônio (25/12/2026)

## O mecanismo

Quando uma companhia tem subsidiárias com outros sócios, o lucro consolidado se divide em duas partes: a dos controladores (3.11.01) e a dos minoritários (3.11.02). A mesma divisão aparece na demonstração das mutações do patrimônio (DMPL, conta 5.05.01), que mostra quanto do lucro foi para o patrimônio de cada grupo.

Em centenas de documentos a DRE e a DMPL discordam. Há três erros comuns na DRE: as duas linhas trocadas (Hapvida, 09/2017), uma linha em branco, e o lucro dividido entre os acionistas da própria companhia, como se fossem minoritários (a CTEEP, na DFP 2010, dá R$ 305 milhões aos controladores, e o lucro deles é de R$ 812 milhões). O lucro total fica certo; o dos controladores, não.

## A decisão

O pesquisador escolheu em 25/12/2026, 00:08 UTC, **usar a mutação do patrimônio**: vale a divisão dela, só quando ela soma o lucro total e o lucro da demonstração individual confirma. A regra é igual para todas as companhias. O lucro individual serve de confirmação porque a controladora traz as subsidiárias por equivalência: o lucro dela é o dos controladores.

## O que a regra faz

`gerar_regras.py` lê `janelas.csv`, tirada das tabelas liberadas da v17, com uma linha para cada janela consolidada em que a DRE discorda da DMPL do mesmo documento, e para cada trimestre isolado com o mesmo fim. `resumo.csv` traz o motivo de cada uma.

| Situação | Janelas | Documentos | O que acontece |
| --- | ---: | ---: | --- |
| As duas partes da DMPL somam o total (folga de R$ 4 mil) e o lucro individual é o dos controladores (folga de R$ 2 mil) | 592 | 413 | Vale a DMPL |
| Trimestre isolado de um acumulado corrigido; a parte dos controladores é o lucro individual, e o resto é zero ou um valor que a companhia pôs numa das duas linhas | 177 | 116 | Vale o lucro individual |
| Trimestre isolado de um acumulado corrigido, em que a DMPL deste documento menos a do acumulado anterior dá o lucro individual | 42 | 32 | Vale o lucro individual |
| Trimestre isolado de um acumulado corrigido, com o lucro individual longe do publicado e sem prova da divisão | 24 | 22 | As duas linhas ficam vazias, com causa |
| Trimestre isolado cujo lucro total não é o acumulado menos o anterior | 6 | 6 | As duas linhas ficam vazias, com causa |
| Trimestre isolado sem acumulado anterior publicado até a entrega (021393, 2T23; 022608, 3T22) | 2 | 2 | As duas linhas ficam vazias, com causa: o total não se confere |
| A DMPL dá aos minoritários um lucro que a DRE não traz, e o patrimônio deles fica parado (JHSF, 09/2019) | 2 | 2 | As duas linhas ficam vazias, com causa |
| A soma falha exatamente pela parte dos minoritários, e a dos controladores só difere por arredondamento | 15 | 13 | Nada: na DRE falta somar os minoritários ao total |
| Há minoritários no patrimônio (DMPL ou balanço), e a DMPL não lhes dá lucro nenhum | 379 | 271 | Nada: o branco da DMPL não prova zero |
| O acumulado do documento não foi corrigido | 347 | 227 | Nada |
| A DMPL não soma o total | 140 | 138 | Nada |
| O lucro individual não confirma | 118 | 89 | Nada |
| Outros: as duas linhas já vazias (23), diferença de arredondamento (9), DRE certa (29), outra correção (8), regra do catálogo da v17 (6) | 75 | | Nada |

As janelas corrigidas que a regra `OWNERS_IN_NCI_LINE_` já grava ficam com ela, porque o valor é o mesmo. As demais dão 1.150 regras `OWNERS_FROM_EQUITY_STATEMENT_` e 68 `OWNERS_SPLIT_CONTRADICTED_`, em 354 documentos de 120 companhias. A DMPL não traz trimestre isolado, e por isso ele tem critério próprio. O acumulado anterior é o do último documento já entregue; onde as tabelas extraídas não o trazem, o total vem dos dados abertos da CVM, do último documento com data de referência até a deste. Os dados abertos só guardam a última versão de cada documento.

**Exceção escrita.** Há janelas em que a soma também falha pela parte dos minoritários, de R$ 1 a 3 mil, mas a dos controladores está errada em milhões: o Mercantil do Brasil (005770, 03/2021, 03/2024 e 03/2025, publica zero) e a 011070 (06 e 09/2014, partilha entre os acionistas). Nelas vale a DMPL para os controladores, e a linha dos minoritários recebe o que falta para o total, até R$ 4 mil.

A regra vale desde a entrega do documento, porque a prova está nele. O valor publicado continua guardado.

**Seis janelas que o PR anterior deixava vazias** (005770, 021342 e 021636) têm a prova da DMPL e passam a corrigidas: `pela_mutacao.csv`, na pasta de [lucro_dos_controladores](../lucro_dos_controladores_20261224/LEIA_ME.md).

**Schlosser (104648, 107954 e 115264).** A escala declarada nesses documentos está errada, e o catálogo da v17 já multiplica as linhas por mil. Uma segunda regra na mesma linha seria conflito. A correção entra em `versionado/live/datas_de_prova.json`, no campo `valores`: a regra do catálogo passa a gravar o valor certo no lugar do fator. São quatro janelas, oito linhas.

## O que fica de fora

- **Inepar, Lix da Cunha, Cambuci e Aliança da Bahia.** Têm minoritários de verdade, e a DMPL só deixa a coluna deles em branco no lucro. A divisão da DRE está certa.
- **Springer, 03/2017.** A divisão certa é −4.411 e +54 (R$ mil), mas a DMPL do documento não traz os minoritários e não soma o total. Fica como publicada.
- **021180, 2T24 (141269 e 151341).** O lucro total do trimestre está com o sinal trocado (+11.064; os acumulados dão −11.064). A divisão fica vazia aqui, e o total é da correção do sinal.
- **Tereos, DFP 03/2013 (29333).** Não é erro: a DMPL, a DVA e o lucro individual do documento dão zero aos controladores. A DFP 03/2014 reapresentou o número.
- **Lucro dos minoritários lançado como operação descontinuada** (25858 e 60900, e a Equatorial). O total também muda, e a correção é outra.

## O que muda no painel

O motor rodou nas 122 companhias com e sem as regras. Só mudam contas dos controladores. Conferidas pelo lucro individual (folga de 0,1%):

| Antes | Fica certa | Fica vazia | Fica com outro número |
| --- | ---: | ---: | ---: |
| Certa | 193 | 25 | 29 |
| Errada | 602 | 65 | 47 |
| Vazia | 886 | | 54 |

São células do trimestre, dos doze meses e dos doze meses do ano anterior, nas duas visões. As 32 sem demonstração individual para comparar ficam fora da tabela.

- **As que se perdem** estão em `motor_perdidas.csv`, com a causa de cada uma. Das 90, 65 estavam erradas. As 25 certas dependiam de duas janelas erradas que se compensavam, ou o documento desmente a própria divisão, ou o ano anterior foi reapresentado.
- **As que pioram ou ganham um número que o lucro individual não confirma** estão em `motor_a_conferir.csv`: 29 e 54. Uma janela da soma foi corrigida, e a vizinha segue errada. O [bloqueio B15](../../../config/fase_f/rodada6.json) não deixa a rodada definitiva sair sem conferi-las.
- **Destas, não são erro:** Braskem (004820, 09/2024; o individual de 2023 é que está digitado errado), 004537 e 020257 (a soma dos trimestres difere dos acumulados também no lucro total), 024112 (4T24: vale o lucro total dos nove meses), 026077 e 026441 (o ano anterior foi reapresentado).
- **022519** piora por R$ 15 mil: a DFP 2015 deixa em branco os minoritários que os ITR trazem. **021393** piora por R$ 37 mil a 49 mil: a DFP 2024 só é corrigida no complemento.

## Conferir

```
python versionado/audits/divisao_do_lucro_20261225/gerar_regras.py
```

Sem `--gravar`, só confere que as regras do arquivo são as que saem das janelas. `tests/test_divisao_do_lucro.py` faz o mesmo e testa o critério.

- **Contra outros documentos.** Onde outro documento da companhia publica a mesma janela com o mesmo total e uma divisão, 159 batem com o valor da regra e 19 diferem. Nas 19, ou o outro documento repete o erro, ou o próprio documento tem três fontes de acordo contra ele (124689 e 121195). O 121195 (024716, comparativo de 09/2021 no ITR 09/2022) é reapresentação: o ITR original traz 283.697 e 940, com todas as fontes dele de acordo. A regra vale desde a entrega do 121195, 27/10/2022.
- **Controles do motor** (`AccountingControls`), com e sem as regras `OWNERS_`, nas linhas da DRE, da DMPL e do balanço desses documentos: mudam as linhas das regras e 346 que o controle da soma deixava vazias e que voltam com o valor publicado, porque a soma agora fecha. Nenhuma outra célula muda.
- **017671, 09/2013.** Sem esta entrega, os doze meses dos controladores na reapresentada saem 6.939.594, e o certo é 3.958.879 (R$ mil): o ITR 32396 traz as linhas de 2012 trocadas. As regras daqui as corrigem.
- **As 285 janelas corrigidas no PR anterior**, conferidas pela DMPL das tabelas da v17: 114 batem; 162 não têm a linha (101 são trimestres isolados, e em 70 deles o acumulado do documento tem DMPL); 9 divergem porque a DMPL está em branco ou traz outro período, com o total e o lucro individual confirmando a correção. Nenhum desses documentos traz minoritários no período corrigido.
