# Divisão do lucro: o complemento (25/12/2026)

## O mecanismo

O lucro consolidado (3.11) se divide entre os controladores (3.11.01) e os minoritários (3.11.02), os outros sócios das subsidiárias. O lucro da demonstração individual é a parte dos controladores, porque a controladora traz as subsidiárias por equivalência patrimonial.

A [primeira entrega](../divisao_do_lucro_20261225/LEIA_ME.md) corrigiu a divisão pela mutação do patrimônio (DMPL). Ela partiu dos dados abertos da CVM, que só guardam a última versão de cada documento, e deixou janelas erradas ao lado das corrigidas. Os doze meses somam três janelas: com duas certas e uma errada, uma célula vazia pode ganhar um número errado. Este complemento lê todas as versões de todos os documentos, nas tabelas liberadas da v17 e na safra de 07/12/2026 (301 documentos, quase todos do 3T26).

## As decisões

- **"Usar, com a confirmação exata"** (pesquisador, cartão de 25/12/2026, 02:25 UTC): os controladores recebem o lucro individual quando o resto do lucro é igual a outro número do mesmo documento. Serve a outra linha da própria DRE, a parte dos minoritários na DMPL ou a variação do patrimônio dos minoritários no balanço.
- **"Usar a mutação do patrimônio"** (25/12, 00:08 UTC) e **"Passar para os controladores"** (24/12, 23:24 UTC): os mesmos critérios das entregas anteriores, agora em todas as versões.

As regras são iguais para todas as companhias. O lucro total nunca muda.

## O que a regra faz

`gerar_regras.py` aplica os critérios às janelas de `janelas.csv` e para se uma não atende a nenhum.

| Critério | Janelas | Documentos | Companhias |
| --- | ---: | ---: | ---: |
| A mutação do patrimônio do documento, em versão que faltava ou em documento novo | 72 | 57 | 28 |
| A mesma janela provada em outro documento, com os mesmos quatro números publicados | 70 | 54 | 33 |
| Lucro partido sem minoritários: o individual é igual ao total, e nenhum documento da companhia traz minoritários no patrimônio até 370 dias antes ou depois (008397) | 69 | 37 | 14 |
| Trimestre isolado: a DMPL do acumulado menos a do acumulado anterior dá o lucro individual (021180, 3T25; 020605, 2T24) | 50 | 49 | 29 |
| O resto do lucro é o valor que a DRE dá aos minoritários (Klabin, 2022) | 42 | 33 | 18 |
| Trimestre isolado de um acumulado corrigido | 32 | 23 | 12 |
| Linhas trocadas (021342, 1T23 e 1T24) | 31 | 19 | 10 |
| O resto do lucro é a variação dos minoritários no balanço | 14 | 14 | 9 |

Em todos os critérios, os controladores recebem o lucro individual, e os minoritários, o resto. São 588 regras `OWNERS_CONFIRMED_BY_DOCUMENT_`, em 261 documentos de 102 companhias. A confirmação exata admite R$ 1 mil, a última casa do milhar. As contas que juntam três números arredondados admitem R$ 4 mil.

**Quando a mutação repete a DRE.** Se a DMPL do documento, ou a de outro na mesma janela, traz a parte publicada, são duas demonstrações contra a individual, e a diferença é de arredondamento (015539, 1T24; 024171, 09/2017). Nenhum critério se aplica.

**A mesma janela em outro documento.** O comparativo de um ITR quase nunca traz a DMPL do ano anterior. Quando outro documento da companhia publica a mesma janela com os mesmos quatro números (total, as duas partes e o individual) e nele a divisão se prova, o erro é o mesmo e a correção também. A prova é dos dois documentos, e a regra vale desde a entrega do mais recente. Junta dois cartões: "Usar, com a confirmação exata" e "Corrigir, com a data da prova" (21/12/2026). Em 36 das 70 janelas essa data é posterior à entrega do documento corrigido: até lá, fica o número publicado. Na 016306 (2023) e na 021636 (1S12), dois documentos trazem mutações diferentes para a janela; vale a mais recente, que confirma o lucro individual.

## O trimestre em branco

Schlosser (003549), Cobrasma (004448), IGB (006815), CCX (020184), CEG (016616) e outras deixaram em branco a coluna do trimestre isolado, e a CVM guarda zero em todas as contas da DRE. O acumulado do mesmo documento mostra que houve resultado. Na v17, o zero entrava nos doze meses: na CCX, em 06/2016, o EBIT saía −16.607, e pelos acumulados é −300.673 (R$ mil).

`gerar_trimestres_em_branco.py` marca essas contas como não informadas (`mark_not_reported_window`, regras `BLANK_QUARTER_`), no consolidado e no individual. O motor passa a tirar o trimestre da diferença dos acumulados, como faz com qualquer trimestre que a companhia não publica. A regra exige a DRE inteira em zero, o acumulado do lucro diferente de zero e uma mudança dele acima de R$ 4 mil contra o acumulado anterior. São 2.941 regras, uma por conta, em 108 trimestres (40 documentos, 13 companhias). Quando falta o acumulado anterior consolidado, serve de prova o branco da demonstração individual do mesmo documento (36120 e 51805), e a regra vale desde a entrega: o trimestre fica vazio até haver com o que derivar.

**Quando o acumulado também está errado.** Em dois ITR, a companhia digitou o trimestre na coluna do acumulado: 011215 (60601, 3T16) e Cobrasma individual (50061, 2T15). A diferença sairia errada, e a linha fica vazia (`restrict`, 62 regras). Vale também para os trimestres que usariam esses acumulados (51805) e para o documento que repete o número errado no comparativo (59161 e 60908). A exceção é a linha cujo acumulado já é corrigido desde a entrega em todos os documentos que o publicam: o motor a deriva do número certo. É o caso do lucro do 60601 e, na Cobrasma, da receita, do EBIT, do lucro e das contas que os formam; as linhas 3.07 a 3.10 e as que não têm correção ficam vazias. As correções do acumulado são as das contas que o próprio documento desmente (PR 221 e as entregas que vêm depois dele). **Esta entrega e aquelas têm de entrar na mesma rodada**: sem elas, o lucro do 3T16 da 011215 sairia +2.049, e o certo é −2.281 (R$ mil), e o do 2T15 da Cobrasma individual sairia −18.411, e o certo é −218.864. `acumulado_corrigido_em` diz de que correção depende cada uma dessas 53 linhas, e um teste reprova se ela faltar no catálogo.

**O que segue em zero.** O comparativo consolidado do 2T20 da Schlosser no 107954: as linhas já têm a regra de escala do catálogo da v17, e uma segunda seria conflito. O zero pode voltar na visão reapresentada a partir de 08/2021.

## A divisão certa em outro documento

Às vezes o documento não prova a divisão, mas outro da mesma companhia publica a mesma janela, com o mesmo lucro total e o mesmo lucro individual, e dá aos controladores o lucro individual. O total é um só, e a divisão certa também: a do documento que concorda com a demonstração individual. Marfrig (020788) no 1S12: o ITR 20429 dá −217.987 aos controladores, e o 20480, do mesmo dia, 49.927 (R$ mil). Quando falta a mesma janela, serve o acumulado menos o trimestre seguinte de um só documento, ou o acumulado do próprio documento menos o anterior, se os dois acumulados têm a divisão certa (22 janelas). É o caso da 022349: no 2T21 a DRE dá os 132.496 aos controladores, e os acumulados dão 133.281, que é o lucro individual (R$ mil).

`gerar_outro_documento.py` confere as 263 janelas de `outro_documento.csv` (212 documentos, 101 companhias) e gera as regras `OWNERS_PROVEN_BY_OTHER_DOCUMENT_`: 420, em 211 documentos. O 212º é o da 023426 (130096), que já tem a regra de escala do catálogo: o valor entra em `datas_de_prova.json`, no campo `valores`. Junta dois cartões: "Usar, com a confirmação exata" (25/12/2026) e "Corrigir, com a data da prova" (21/12/2026).

- **As duas partes em branco.** Em 178 das 263 janelas, a companhia deixou 3.11.01 e 3.11.02 em zero, com lucro no total. Acontece sobretudo no comparativo do ITR do ano seguinte (141 janelas): o trimestre publicado trazia a divisão, e o comparativo a perdeu, o que esvaziava os doze meses dos controladores. A prova é a mesma: o outro documento, com o mesmo total e o mesmo individual, dá a divisão. Quando o balanço do próprio documento mostra que não há minoritários, o motor já passa o total aos controladores (`owners_total_without_nci`), e a janela não entra na lista.
- **Data.** Vale a da primeira prova, ou a da entrega do documento corrigido, se for depois.
- **Minoritários.** Recebem o resto do lucro. Se o próprio documento o desmente (resto zero com minoritários no patrimônio, ou outro valor na mutação), a linha fica vazia, com causa: 95 janelas. Os controladores ficam.
- **Quando a mutação do próprio documento confirma o publicado,** são duas demonstrações contra a individual, e a janela fica como está: 003174 (49073, 1T15), 023485 (41266, 1S13) e 009040 (11127, 1S10).
- **BHG (020907), 1T12,** fica fora: o lucro total está em dúvida.

## O que fica de fora

- **Diferença verdadeira entre o individual e o consolidado.** Cerca de 700 janelas em que o individual está longe da parte publicada e nada no documento confirma a divisão. Ficam como publicadas: lucro não realizado entre companhias do grupo, ativo diferido e reapresentação fazem os dois diferirem de fato.
- **Inepar (007595) e outras com minoritários de verdade.** O branco no balanço ou na DMPL não prova zero.
- **Valid (020028), 3T22, ITR 121442.** A divisão publicada está certa, e errado é o total. O total (38.717) e a individual (39.392) desse ITR omitem a operação descontinuada. As partes publicadas somam 21.403 (22.078 e −675), e o ITR de 09/2023 traz esses números e a individual de 22.078 (R$ mil). A regra do trimestre isolado, das contas que o próprio documento desmente, corrige o total.
- **As duas partes zeradas com o total preenchido, sem prova.** Ficam vazias, com causa: nenhum outro documento traz a mesma janela com o mesmo total e o mesmo individual, ou a individual também está em branco (002577, ITR 119665; 025780, 1T21). Na 023426 (ITR 153388) as linhas já têm a regra de escala do catálogo da v17.
- **O comparativo com outro total.** 020990, 003204 e 023574 reapresentaram o trimestre: a divisão publicada antes não serve para o total novo.
- **024392, 03 e 09/2023.** Não é erro da divisão. O 1T23 saiu com −342.578 no ITR de 15/05/2023 e com −238.541 na reapresentação de 21/05/2024 (R$ mil), e o ano de 2022 também foi reapresentado.

## O motor, lido

- **União das correções sem as 271 regras mais recentes do outro documento** (166 companhias): nos controladores, 888 células erradas e 1.616 vazias passam a certas, pelo lucro individual.
- **As 271 regras restantes** (81 companhias): nenhuma célula se perde, e só mudam o trimestre e os doze meses dos controladores. São 376 células preenchidas e 51 que trocam de valor. Das 427, 396 batem com o lucro individual. As outras 31 foram refeitas à mão com as janelas dos documentos: em 28 não havia como somar o individual, ou ele difere do consolidado em outra janela (020516, 024228, 025496, 025780, 026000, 026441, 027650), e o número sai certo. A 020605 (03/2023) muda R$ 1 mil.
- **021342, 09/2025 e 03/2026, reapresentada:** −1.469.888 passa a −1.465.387, e −1.149.889 a −1.145.388 (R$ mil). O 1S25 foi reapresentado em 08/2026, e o 3T25 desta entrada ainda é o do ITR 153031 (−25.206; a reapresentação dá −70.037). Com o 3T25 dividido, os doze meses passam a somar os quatro trimestres, em vez de usar o acumulado. Em 03/2026 o número de antes estava certo (−1.103.864 − 284.251 + 238.226 = −1.149.889), e o novo erra em 0,4% até a safra nova trazer o ITR 162513, entregue em 13/11/2026. Com ele, os certos são −1.510.217 em 09/2025 e −1.149.890 em 03/2026.

**Células que pioravam com a primeira entrega sozinha (B15).** `leitura_b15.csv` traz as 130, de 25 companhias, com as 83 da [lista da primeira entrega](../divisao_do_lucro_20261225/motor_a_conferir.csv): 77 estão certas, 52 diferem da referência pelo individual, com o motivo de cada uma, e uma segue vazia, como antes (003174).

## Conferir

```
python versionado/audits/divisao_do_lucro_complemento_20261225/gerar_regras.py
python versionado/audits/divisao_do_lucro_complemento_20261225/gerar_trimestres_em_branco.py
python versionado/audits/divisao_do_lucro_complemento_20261225/gerar_outro_documento.py
```

Sem `--gravar`, só conferem que as regras do arquivo são as que saem das listas. `tests/test_divisao_do_lucro_complemento.py` faz o mesmo e testa cada critério.

- **Controles do motor** (`AccountingControls`), com e sem as 3.949 regras, nas linhas do lucro, da DMPL e dos minoritários desses documentos, e na DRE inteira dos trimestres em branco: todas as regras são aceitas, nenhuma linha tem duas, e 674 linhas que o controle da soma deixava vazias voltam com o valor publicado, porque a soma fecha. Nenhuma outra célula muda.
- **Contra outros documentos.** Onde outro documento da companhia publica a mesma janela com o mesmo total e outra divisão, ao menos um traz o valor da regra em todos os casos (70 janelas).
