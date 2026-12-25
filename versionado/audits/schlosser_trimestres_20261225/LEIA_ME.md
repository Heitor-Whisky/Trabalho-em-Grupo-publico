# Trimestres da Schlosser que repetem o acumulado (25/12/2026)

## O mecanismo

A partir do segundo trimestre, a demonstração do resultado do ITR tem duas colunas para o mesmo ano: o acumulado desde janeiro e o trimestre isolado. A Schlosser (003549) preenche a coluna do trimestre com o acumulado. No ITR 06/2024, as duas trazem lucro de R$ 29.915 mil, mas o primeiro trimestre já tinha dado R$ 30.078 mil: o segundo foi um prejuízo de R$ 163 mil. Em três ITR de setembro (2023, 2024 e 2025) o acumulado ficou em branco, e o número dele está só na coluna do trimestre.

Quem soma quatro trimestres conta o mesmo lucro mais de uma vez. Quem parte do acumulado acha zero em setembro.

## A regra

É a que o pesquisador escolheu em 25/12/2026 (cartão "Corrigir as colunas que trazem os números de outro período?", opção "Usar o número certo da companhia"), igual para todas as companhias e já aplicada às outras em [colunas de outro período](../colunas_de_outro_periodo_20261224/LEIA_ME.md):

- o trimestre é o acumulado do documento menos o acumulado até o trimestre anterior, de um documento já entregue, conta por conta;
- onde o acumulado está zerado, ele recebe os números que estão na coluna do trimestre.

**A prova** é o balanço. Sem dividendo nem aumento de capital, o patrimônio só varia pelo lucro. Em 19 das 21 colunas a variação do patrimônio no trimestre é o lucro calculado, com diferença de até R$ 1 mil. No segundo trimestre de 2020 e no de 2021 sobra diferença (R$ 4 mil e R$ 30 mil). Ali valem os acumulados das duas pontas, que o fluxo de caixa ou o valor adicionado repete.

| Trimestre | Publicado (lucro, R$ mil) | Certo | Documentos |
| --- | ---: | ---: | --- |
| 3T19 | −4.002 | −1.857 | 98645 |
| 2T20 | 0 | −49 | 107954 |
| 3T20 | −733 | −619 | 98645, 109902 |
| 2T21 | −415 | −175 | 107954, 119872 |
| 2T22 | −34 | −13 | 119872, 130461 |
| 3T22 | −48 | −14 | 121187, 132005 |
| 2T23 | −40 | −23 | 130461, 141233 |
| 3T23 | −67 (acumulado zerado) | −27 (acumulado −67) | 132005, 143037 |
| 2T24 | 29.915 | −163 | 141233, 150900 |
| 3T24 | 21.635 (acumulado zerado) | −8.280 (acumulado 21.635) | 143037, 152848 |
| 2T25 | −170 | −117 | 150900, 160578 |
| 3T25 | −228 (acumulado zerado) | −58 (acumulado −228) | 152848 |

Entra também o comparativo de 03/2020 no ITR 03/2021 (104648). Ele traz o ano de 2020 inteiro (−933), e o próprio período publicou −65 (97720).

A parte dos sócios acompanha o lucro onde o documento a preenche: a companhia não tem minoritários no balanço. Onde as duas linhas estão zeradas, elas ficam assim, e a política `owners_total_without_nci` do motor usa o total.

## Por que não é uma regra curada

Estes documentos declaram a escala errada: os números são milhares, e o formulário diz unidades. O catálogo da v17 tem uma regra de escala em cada linha, e uma linha só aceita uma regra. Por isso o valor certo entra em [datas_de_prova.json](../../live/datas_de_prova.json), campo `valores`, que o põe no lugar do fator.

## O que fica de fora

- **ITR 09/2026 (162378).** Tem o mesmo defeito e a mesma escala, e não está na rodada: fica para a próxima atualização.
- **A demonstração individual dos mesmos documentos** repete o acumulado do mesmo jeito. A base usa a consolidada.
- **O terceiro trimestre de 2021** (−12 publicado, −14 pela conta) fica como publicado.

## Como refazer

`python versionado/audits/schlosser_trimestres_20261225/gerar_valores.py` confere que o arquivo tem as 229 linhas, em 13 documentos. Com `--gravar`, regrava.

## A divisão entre os sócios nos comparativos

No comparativo de julho a setembro e dos nove meses de 2023 (143037) e de 2024 (152848), 3.11.01 e 3.11.02 vêm zeradas, com lucro no total. A política `owners_total_without_nci` só passa o total aos controladores com a conta 2.03.09 zerada no balanço do mesmo documento e da mesma data. O ITR traz o balanço do próprio trimestre e o de dezembro, não o de setembro do ano anterior, e por isso as oito linhas ficam vazias, como em qualquer companhia. No documento do próprio período, com o balanço presente, a divisão sai com valor.
