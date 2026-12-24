# O registro do erro provado contra a FF3 2.25 (24/12/2026)

A base inteira da capitalização para quando a FF3 nova dá um valor que não é o `antes` nem o `depois` do registro do erro provado. Com a rodada d91bc286 da 2.25 isso acontece em 428 linhas: 415 mensais e 13 `dezembro_formacao`.

Decisão do pesquisador (24/12/2026, cartão): **"O documento mais novo na data"**. Vale a quantidade do documento mais recente entregue até a data da linha, seja da FF3 ou da prova antiga, e cada linha fica listada com o motivo. Na `dezembro_formacao`, a data é 30 de junho do ano seguinte.

## Desfecho

| Vale | Causa | Linhas | Companhias |
|---|---|---|---|
| FF3 2.25 | a mesma quantidade, com arredondamento de milhares (até 0,01%) | 112 | 30 |
| FF3 2.25 | lê documento igual ou mais novo que o da prova | 64 | 20 |
| FF3 2.25 | a prova chegou depois da data, e a FF3 já lê certo o que havia | 39 | 12 |
| FF3 2.25 | a prova corrigiu só parte da linha, ou a conta dela erra | 108 | 6 |
| registro | a FF3 lê errado o documento que usa (escala, classe, preço pela unit, aumento ainda não homologado) | 49 | 6 |
| registro | a prova é mais nova que a tesouraria da FF3 | 21 | 9 |
| registro | a FF3 deixa a linha vazia | 13 | 8 |
| estrutura | a quantidade já está certa e falta a regra de `estruturais.json` (GOL e Schulz) | 22 | 2 |

As datas são conferidas pela leitura da lista (`capitalizacao.ler_contra_base`), e não só escritas.

## Erros achados no registro

- **005983, 65 das 80 linhas, e 016861, 4 linhas.** O preço usado na conta é o valor da linha dividido pelas ações de uma classe só, então soma as duas classes. Na 005983, R$ 12,15 milhões são duas vezes 13,5 milhões de ações a R$ 0,45. Vale a FF3. Conferidas as outras correções do registro que a base aplica em companhia de duas classes, nenhuma tem o mesmo erro. Nas outras 15 linhas da 005983 o registro está vazio (11) ou não tira a tesouraria (4, de 2017), e também vale a FF3.
- **022500, 2016-01.** A homologação foi em 29/01/2016 e o primeiro pregão das ações novas em 02/02. Pela regra "Contar desde a entrega", janeiro fica com a quantidade antiga. A linha saiu do registro, como a CVC 2021-08.
- **GOL (019569), 07 e 08/2015: o erro é da FF3.** Os FRE 49208 e 50370 já contam 64.065.611 PN de um aumento aprovado em 14/07/2015 e homologado só em 04/09/2015. Na data valem 139.318.357, e fica o registro (achado da revisão independente). A leitura dos dois FRE tem de ser corrigida na FF3.
- **000094, 2018-11, e 017973, 2012-09.** A ata chegou à CVM no mês seguinte. Na data vale a quantidade de antes.

## Ensaio da base inteira

Feito na nuvem com a saída inteira da etapa e04 (`capitalizacao_documental.parquet`, sha256 af0c42e8…cf2eb23), as cotações da B3 de 2009 a 2026 e sem a parte C:

- O passo do registro passa, sem divergência fora da lista.
- As regras de estrutura alcançam as companhias esperadas e as 22 linhas da lista que as esperam.
- Das 40 linhas do B2, 39 já saem com o valor documentado (diferença de até 0,7%). A outra é a 025747 (Infracommerce) de 2026-02, 7,3% abaixo, e fica como está: o FRE 155469, que prova o capital maior, só foi entregue em 18/03/2026. Na data vale o FRE 153965, de 22/12/2025. Nenhuma das 40 precisa entrar no registro sobre esta rodada.
- O controle da tesouraria em escala trocada parou primeiro em 199 linhas mensais (66 documentos, dez companhias). Lidas nos documentos, estão certas ([auditoria](../tesouraria_conferida_20261224/LEIA_ME.md)). Com elas em `tesouraria_conferida`, a base inteira passa com todos os controles ligados, e a saída é igual à do ensaio sem o controle.

## Como refazer

`python versionado/audits/erro_provado_ff3_20261224/gerar.py <linhas_e04_final.csv.gz>`. `documentos_da_base.csv` traz os documentos que a rodada leu em cada linha. A divergência que não está nele vai a `nao_lidas.csv` e tem de ser lida. A lista tem de ser refeita sobre a rodada definitiva da FF3, porque o PR 196 muda parte dessas linhas.
