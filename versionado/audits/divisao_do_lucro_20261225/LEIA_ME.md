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
| As duas partes da DMPL somam o total (folga de R$ 4 mil) e o lucro individual é o dos controladores (folga de R$ 2 mil) | 609 | 428 | Vale a DMPL |
| Trimestre isolado de um acumulado corrigido; a parte dos controladores é o lucro individual, e o resto é zero ou um valor que a companhia pôs numa das duas linhas | 186 | 124 | Vale o lucro individual |
| Trimestre isolado de um acumulado corrigido, em que a DMPL deste documento menos a do acumulado anterior dá o lucro individual | 44 | 33 | Vale o lucro individual |
| Trimestre isolado de um acumulado corrigido, com o lucro individual longe do publicado e sem prova da divisão | 27 | 25 | As duas linhas ficam vazias, com causa |
| Há minoritários no patrimônio (DMPL ou balanço), e a DMPL não lhes dá lucro nenhum | 379 | 271 | Nada: o branco da DMPL não prova zero |
| O acumulado do documento não foi corrigido | 339 | 227 | Nada |
| A DMPL não soma o total | 140 | 138 | Nada |
| O lucro individual não confirma | 118 | 89 | Nada |
| Outros: as duas linhas já vazias (23), diferença de arredondamento (9), DRE certa (31), outra correção (8), regra do catálogo da v17 (6) | 77 | | Nada |

As janelas corrigidas que a regra `OWNERS_IN_NCI_LINE_` já grava ficam com ela, porque o valor é o mesmo. As demais dão 1.205 regras `OWNERS_FROM_EQUITY_STATEMENT_` e 54 `OWNERS_QUARTER_CONTRADICTED_`, em 367 documentos de 122 companhias. A DMPL não traz trimestre isolado, e por isso ele tem critério próprio.

A regra vale desde a entrega do documento, porque a prova está nele. O valor publicado continua guardado.

**Seis janelas que o PR anterior deixava vazias** (005770, 021342 e 021636) têm a prova da DMPL e passam a corrigidas: `pela_mutacao.csv`, na pasta de [lucro_dos_controladores](../lucro_dos_controladores_20261224/LEIA_ME.md).

**Schlosser (104648, 107954 e 115264).** A escala declarada nesses documentos está errada, e o catálogo da v17 já multiplica as linhas por mil. Uma segunda regra na mesma linha seria conflito. A correção entra em `versionado/live/datas_de_prova.json`, no campo `valores`: a regra do catálogo passa a gravar o valor certo no lugar do fator. São quatro janelas, oito linhas.

## O que fica de fora

- **Inepar, Lix da Cunha, Cambuci e Aliança da Bahia.** Têm minoritários de verdade, e a DMPL só deixa a coluna deles em branco no lucro. A divisão da DRE está certa.
- **Springer, 03/2017.** A divisão certa é −4.411 e +54 (R$ mil), mas a DMPL do documento não traz os minoritários e não soma o total. Fica como publicada.
- **Tereos, DFP 03/2013 (29333).** Não é erro: a DMPL, a DVA e o lucro individual do documento dão zero aos controladores. A DFP 03/2014 reapresentou o número.
- **Lucro dos minoritários lançado como operação descontinuada** (25858 e 60900, e a Equatorial). O total também muda, e a correção é outra.

## Conferir

```
python versionado/audits/divisao_do_lucro_20261225/gerar_regras.py
```

Sem `--gravar`, só confere que as regras do arquivo são as que saem das janelas. `tests/test_divisao_do_lucro.py` faz o mesmo e testa o critério.

- **Contra outros documentos.** Onde outro documento da companhia publica a mesma janela com o mesmo total e uma divisão, 160 batem com o valor da regra e 16 diferem. Nas 16, ou o outro documento repete o erro, ou o próprio documento tem três fontes de acordo contra ele (121195 e 124689).
- **Controles do motor** (`AccountingControls`), com e sem as regras `OWNERS_`, nas linhas da DRE, da DMPL e do balanço desses documentos: mudam as linhas das regras e 356 que o controle da soma deixava vazias e que voltam com o valor publicado, porque a soma agora fecha. Nenhuma outra célula muda.
- **As 285 janelas corrigidas no PR anterior**, conferidas pela DMPL das tabelas da v17: 114 batem; 162 não têm a linha (101 são trimestres isolados, e em 70 deles o acumulado do documento tem DMPL); 9 divergem porque a DMPL está em branco ou traz outro período, com o total e o lucro individual confirmando a correção. Nenhum desses documentos traz minoritários no período corrigido.
