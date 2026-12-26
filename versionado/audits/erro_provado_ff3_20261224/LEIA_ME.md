# O registro do erro provado contra a FF3 2.25 (24/12/2026)

A base inteira da capitalização para quando a FF3 nova dá um valor que não é o `antes` nem o `depois` do registro do erro provado. Com a 2.25 isso acontece em 468 linhas: 455 mensais e 13 `dezembro_formacao`. A lista vale para a rodada final4 (código 5cef5375, 24/12/2026). As leituras anteriores foram sobre a d91bc286 (428 linhas) e a e8307ebf (468); o que mudou está no fim.

Decisão do pesquisador (24/12/2026, cartão): **"O documento mais novo na data"**. Vale a quantidade do documento mais recente entregue até a data da linha, seja da FF3 ou da prova antiga, e cada linha fica listada com o motivo. Na `dezembro_formacao`, a data é 30 de junho do ano seguinte.

## Desfecho

| Vale | Causa | Linhas | Companhias |
|---|---|---|---|
| FF3 2.25 | a mesma quantidade, com arredondamento de milhares (até 0,01%) | 194 | 33 |
| FF3 2.25 | lê documento igual ou mais novo que o da prova | 64 | 20 |
| FF3 2.25 | a prova chegou depois da data, e a FF3 já lê certo o que havia | 40 | 12 |
| FF3 2.25 | a prova corrigiu só parte da linha, ou a conta dela erra | 108 | 6 |
| registro | a FF3 não tem o preço pela unit, um aumento, uma conversão ou uma tesouraria já entregues | 17 | 5 |
| registro | a prova é mais nova que a tesouraria da FF3 | 20 | 9 |
| estrutura | a quantidade já está certa e falta a regra de `estruturais.json` (GOL e Schulz) | 25 | 2 |

As datas são conferidas pela leitura da lista (`capitalizacao.ler_contra_base`), e não só escritas.

## Erros achados no registro

- **005983, 65 das 80 linhas, e 016861, 4 linhas.** O preço usado na conta é o valor da linha dividido pelas ações de uma classe só, então soma as duas classes. Na 005983, R$ 12,15 milhões são duas vezes 13,5 milhões de ações a R$ 0,45. Vale a FF3. Conferidas as outras correções do registro que a base aplica em companhia de duas classes, nenhuma tem o mesmo erro. Nas outras 15 linhas da 005983 o registro está vazio (11) ou não tira a tesouraria (4, de 2017), e também vale a FF3.
- **022500, 2016-01.** A homologação foi em 29/01/2016 e o primeiro pregão das ações novas em 02/02. Pela regra "Contar desde a entrega", janeiro fica com a quantidade antiga. A linha saiu do registro, como a CVC 2021-08.
- **GOL (019569), 07 e 08/2015: o erro é da FF3.** Os FRE 49208 e 50370 já contam 64.065.611 PN de um aumento aprovado em 14/07/2015 e homologado só em 04/09/2015. Na data valem 139.318.357 (achado da revisão independente). A rodada definitiva já lê certo, e as duas linhas esperam só a regra de estrutura.
- **000094, 2018-11, e 017973, 2012-09.** A ata chegou à CVM no mês seguinte. Na data vale a quantidade de antes.

## O que mudou da final4 para a pr248 (26/12/2026)

Nada nesta lista. A pr248 (código ca9f1418) roda a FF3 do e02 em diante com a curadoria das homologações ([lista](../ff3_homologacao_m1_20261225/valores_esperados.csv)) e muda 26 das 64.715 linhas. Nenhuma está entre as 468. Três têm correção no registro do erro provado (019305 de 05/2017 e 021342 de 05 e 06/2013), e o valor novo da FF3 é o `depois` do registro: as duas fontes passam a concordar, e nenhuma divergência nova aparece.

## O que mudou da rodada e8307ebf para a final4

Uma linha só, a GOL (019569) de 03/2015. A FF3 deixava a linha vazia, e agora lê a ata de 23/03/2015 (460478, entregue em 31/03), com 5.035.037.140 ON. A quantidade é a do documento, e falta a regra de estrutura, que vale desde 23/03/2015, como nos meses seguintes. O desfecho passa de registro para estrutura. As outras 467 linhas saem iguais, e nenhuma ficou sem leitura.

## O que mudou da rodada d91bc286 para a e8307ebf

- **47 linhas novas.** 46 só diferem por arredondamento (40 da 016616 e 6 da 019100), porque a FF3 passou a ler certo a tesouraria delas. A outra é a 023485 de 12/2017: o FRE 70535 traz 518.650 ações em tesouraria, e a FF3 usa a posição do fim de 2016, 869.900. Vale o registro.
- **7 linhas deixaram de divergir:** 008605 (11 e 12/2022), 008672 (03 e 04/2017), 020788 (09/2025) e 022500 (06 e 09/2012).
- **12 linhas que a FF3 deixava vazias agora têm valor.** Em 022187 (03/2023) e 021148 (09/2026) vale o registro: o quadro do documento mais novo traz a tesouraria dez ou mil vezes maior que a nota dele, e a FF3 recua ao documento anterior. Em 019615 (10/2019 a 01/2020) e 022349 (12/2020 a 02/2021) também vale o registro (achado da revisão independente): o ITR de setembro resolve sozinho a dúvida do quadro, pelo balanço (ITR 88803: R$ 956 mil, R$ 7,35 por ação com 130 mil ações) ou pela nota (ITR 98404: 3.679 ações), e a FF3 recua ao de junho. Em 017973 (11/2012) vale a FF3, com tesouraria mais recente que a do registro. As outras duas são arredondamento.
- **As 33 linhas da 016616 que esperavam o registro** passaram a arredondamento, e a 023485 de 06/2016 também.

## Ensaio da base inteira

Feito na nuvem com a saída inteira da etapa e04 (`capitalizacao_documental.parquet`, sha256 a18c5f0b…9c26d365), as cotações da B3 de 2009 a 2026 e sem a parte C:

- O passo do registro passa, sem divergência fora da lista.
- As regras de estrutura alcançam as 24 linhas da lista que as esperam.
- Das 40 linhas do B2, 39 já saem certas, e a 025747 (Infracommerce) de 2026-02 fica como está: o FRE 155469, que prova o capital maior, só foi entregue em 18/03/2026 ([lista](../capitalizacao_base_inteira_20261208/LEIA_ME.md)).
- O controle da tesouraria em escala trocada parou em 13 linhas novas, de dois documentos: a 020990 (FRE 1451, 3.341.023 ações no quadro das mantidas) e a 025500 (nota do ITR 109845, 2.050.000 ações, R$ 20,55 cada). As duas quantidades estão certas e entraram em `tesouraria_conferida`. Com elas, a base inteira passa com todos os controles ligados.
- As 194 linhas cuja tesouraria vem de documento entregue depois da data (160 na ON e 34 na PN) trazem todas a marca de prova posterior.

## Como refazer

1. `python versionado/audits/erro_provado_ff3_20261224/montar_documentos.py <pasta tabelas> <sufixo>`: escreve `documentos_da_base.csv`, os documentos que a rodada leu em cada linha. Sobre a rodada d91bc286 ele devolve o arquivo que tinha sido montado antes, igual. A linha sem leitura e a linha já lida que mudou saem na tela.
2. `python versionado/audits/erro_provado_ff3_20261224/gerar.py <linhas_e04_<sufixo>.csv.gz>`: escreve a lista. A divergência que não está em `documentos_da_base.csv` vai a `nao_lidas.csv` e tem de ser lida.
