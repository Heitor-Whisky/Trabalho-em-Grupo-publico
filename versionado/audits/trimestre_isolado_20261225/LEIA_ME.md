# Trimestre isolado que não é a diferença entre os acumulados

O ITR do segundo e do terceiro trimestre traz duas colunas na demonstração do resultado: a do ano até ali (o acumulado) e a do trimestre sozinho. O lucro do trimestre é, por definição, o acumulado menos o acumulado até o trimestre anterior.

Em `erros_de_conta_20261224` o lucro acumulado foi corrigido quando os outros quadros do mesmo documento repetem outro número. O trimestre isolado não tem esses quadros: o fluxo de caixa, a mutação do patrimônio e o valor adicionado só trazem o acumulado. Por isso ele ficou como publicado, mesmo quando repete o erro. O motor compara dois caminhos para os doze meses, o dos acumulados e o da soma dos trimestres. Com um certo e o outro errado, eles não batem, e a célula fica vazia. A leitura do motor de 25/12/2026 mostrou isso na Valid (03 e 06/2023) e na IGB (09/2021 e 06/2022).

## A regra

Igual para todas as companhias. Entram os documentos em que o lucro acumulado, ou o do trimestre anterior, foi corrigido, e, desde a segunda busca (25/12/2026), qualquer documento em que o trimestre difere 1% ou mais da diferença entre os acumulados:

1. O lucro certo do trimestre é o acumulado certo do documento menos o acumulado até o trimestre anterior, do documento mais novo já entregue na data, com as correções dele. Se um documento posterior reapresentou o acumulado anterior, vale o reapresentado.
2. Só vale com uma segunda prova: a soma dos sócios do próprio trimestre, o mesmo trimestre em outra demonstração da companhia (outro documento, ou a individual do consolidado) ou o erro do trimestre igual ao do acumulado. Se nenhuma delas já existia na entrega, vale também o lucro da individual no trimestre, que é a parte dos controladores, mais o que a parte dos não controladores andou entre os dois acumulados corrigidos, desde que os quadros do próprio documento não desmintam a individual dele nem a do anterior ([lista](../erros_de_conta_20261224/individual_desmentido_com_consolidado.csv)) e que a mutação do patrimônio ou a variação dos minoritários no balanço confirme a parte dos não controladores nos dois documentos (`minoritarios.csv`). Sem isso a conta só repete a diferença. Sem nenhuma, o publicado não é a diferença, e nada confirma a diferença: o trimestre fica vazio, com causa (`sem_prova` em `casos.csv`). Isso vale onde um dos acumulados foi corrigido. Onde nenhum foi, a divergência pode ser reapresentação do acumulado anterior, e o trimestre sem segunda prova fica como publicado (`lidos_e_mantidos.csv`).
3. As contas 3.07 a 3.10 seguem a mesma diferença, se a conta fecha até o lucro. Se não fecha, ou se a do acumulado está vazia, ficam vazias, com causa.
4. O resultado operacional (3.05) segue a diferença onde o do acumulado já foi corrigido, onde o erro dele é o mesmo do lucro, que já está provado, ou onde a outra demonstração traz o mesmo número. Nos outros casos fica como publicado (decisão de 25/12/2026).
5. A divisão entre os sócios fica, se já soma o lucro certo. Se a parte dos controladores é o lucro da individual do trimestre, ela fica, e só a dos minoritários muda. Se a individual repete o erro e o trimestre é provado por outro documento, a divisão é a desse documento. Nos outros casos a divisão vem da diferença, e fica vazia se a diferença não fecha ou se a individual a desmente.

A correção vale desde a entrega do próprio documento, quando a segunda prova já existia. Se a única é de documento posterior, vale desde a entrega dele, como manda a regra da data da prova (21/12/2026). É assim na Aliperti 2T23 (130505, desde 13/08/2024), na Cemepe 3T22 (121935, desde 03/11/2023), na Renova 2T12 (20256, desde 12/08/2013), na Sondotécnica 2T17 (68105, desde 14/11/2017) e em cinco dos oito trimestres abaixo, que só um ITR do ano seguinte prova. Até lá fica o publicado, e o motor compara os dois caminhos dos doze meses. A conta tirada de um acumulado que outra regra corrige também não vale antes da prova dessa regra: o resultado operacional da BR Malls no 3T23 (132432) vale desde 14/11/2024, e o da Cobrasma no 3T22 (121881), desde 14/11/2023.

6. Se a parte dos não controladores de um dos acumulados não tem confirmação, a diferença não prova o lucro, e a individual do próprio documento desmente o publicado: os controladores recebem o lucro da individual, e o total, as contas 3.07 a 3.10 e a parte dos não controladores ficam vazios, com causa (`só os controladores` em `casos.csv`).

## O que entra

São 100 trimestres, em 97 documentos de 60 companhias, e 486 regras `ISOLATED_QUARTER_`. O 3T13 da Lix (33098 e 42685) saiu daqui em 25/12/2026: a leitura dos [minoritários no resultado operacional](../minoritarios_no_operacional_20261225/LEIA_ME.md) corrigiu os acumulados dele e também o trimestre. Em 93 o lucro é corrigido. Em sete ele fica vazio. Em cinco só a parte dos controladores tem prova: Springer 2T15 (50045 e 59335), Aliperti 2T16 (58645 e 67937) e Sultepa 3T10 (12671). Na Boa Safra, 3T22 (132165), o publicado é 101.421, a diferença dá 81.265 e o ITR do próprio período traz 87.721: nenhum quadro repete o publicado, e nada mais confirma os outros dois. Com ele, os doze meses reapresentados de 03/2023 dariam 188.872, contra 168.716 pela diferença. Na Nordon, 3T25 (162698), o publicado é −86, o acumulado certo (−10.201) menos o semestre reapresentado em 08/2026 (−8.050) dá −2.151, e nada mais confirma. Exemplos, em R$ mil:

| Companhia, trimestre e documento | Publicado | Certo | O que confirma |
| --- | ---: | ---: | --- |
| Valid, 3T22 (121442) | 38.717 | 21.403 | soma dos sócios e o comparativo do 131855 |
| Valid, 3T21, no comparativo do mesmo documento | 55.614 | 52.820 | soma dos sócios |
| BR Malls, 3T23 (132432) | 76.130 | 36.963 | soma dos sócios e o comparativo do 143280 |
| BRF, 3T24 (152872) | 1.502.128 | 1.136.541 | soma dos sócios e o ITR 09/2024 |
| IGB, 3T21 (113393 e 123568) | −16.162 | −17.488 | a individual |
| Cobrasma, 3T22 (121881) | −525.773 | −534.637 | a individual (−520.000) mais os não controladores (−58.149 em nove meses, −43.512 no semestre), e depois o comparativo do 132613 |
| Aliperti, 3T23 (132669) | −4.465 | −2.586 | a individual do próprio documento |
| Monteiro Aranha, 2T23 (130433 e 141196) | 1.032.177 | 541.839 | soma dos sócios e a individual |
| JHSF, 3T21 (109423 e 121836) | 186.088 | 213.756 | soma dos sócios |
| Alupar, 2T22 (129910) | 331.475 | 367.931 | soma dos sócios e o ITR 06/2022 |
| Melhoramentos, 3T24 (153375) | 6.685 | −8.090 | soma dos sócios e o ITR 09/2024 |

`casos.csv` diz o trimestre e o documento do acumulado anterior; `linhas.csv` traz as linhas das tabelas que o motor lê; `anteriores.csv`, o acumulado anterior nos dados abertos, já com a regra curada dele, quando há; `confirmacoes.csv`, o mesmo trimestre em outra demonstração, com a divisão e o resultado operacional dela onde a regra os usa; `minoritarios.csv`, a mutação do patrimônio e o balanço dos documentos em que a prova usa a parte dos não controladores.

## A segunda busca (25/12/2026)

A primeira só olhava documentos com o acumulado corrigido. O motor mostrou um caso fora dela, a Embpar (015458), e a busca passou a todos os ITR: os dos dados abertos (12/2010 a 09/2026) e as versões substituídas das tabelas da v17, se foram o documento mais novo em algum fim de trimestre. Ela compara o segundo e o terceiro trimestre consolidados com o acumulado do documento menos o acumulado anterior mais novo já entregue. O que difere 1% ou mais:

| Leitura | Trimestres |
| --- | ---: |
| A coluna inteira é os nove meses menos o segundo trimestre, e não menos o semestre: vai para [colunas de outro período](../colunas_de_outro_periodo_20261224/LEIA_ME.md) | 13 |
| O lucro tem a segunda prova: entra aqui | 54 |
| Só a parte dos controladores tem prova: entra aqui | 5 |
| A individual repete o erro, mas outro documento prova o trimestre: entra aqui | 10 |
| A individual repete o publicado: o acumulado anterior é que mudou, ou a individual não ajuda | 212 |
| Trimestre todo em branco: é da correção da divisão do lucro | 61 |
| Nada mais confirma nenhum dos dois | 57 |

Os três últimos grupos ficam como publicados e estão em `lidos_e_mantidos.csv`. Os trimestres que já tinham regra não entram na conta.

### Oito trimestres que só outro documento prova

A individual repete o erro do consolidado, ou só prova a parte dos controladores. Mas outro documento da companhia publica o mesmo trimestre com o valor da diferença, e nenhum dos acumulados mudou entre os dois. Então o trimestre é que estava errado, e não houve reapresentação. Em R$ mil:

| Companhia e documento | Trimestre | Publicado | Certo | Prova |
| --- | --- | ---: | ---: | --- |
| Iguatemi (008672), 20715 | 2T11 | 97.441 | 72.437 | 18426, 29/05/2012 |
| JPSP (012262), 20712 | 2T11 | 56.682 | 31.678 | 18423, 29/05/2012 |
| Yduqs (021016), 59024 | 2T16 | −19.956 | −20.383 | 58976, 12/08/2016 |
| Locamerica (022691), 17599 | 3T11 | 5.747 | 6.099 | 22371, 12/11/2012 |
| Refinaria de Manguinhos (009989), 81044 | 2T18 | −16.676 | 10.187 | 86886, 19/08/2019 |
| Whirlpool (014346), 86877 | 2T19 | 173.308 | 187.704 | 96211, 14/08/2020 |
| Alphaville (025275), 96111 | 2T20 | −88.703 | −116.312 | 107735, 12/08/2021 |
| Boa Safra (025704), 150778 | 2T25 | 21.633 | 24.808 | 160912, 14/08/2026 |

Na Iguatemi e na JPSP a diferença não serve para as outras contas: o semestre separa 1.225 mil de operação descontinuada, 622 do primeiro trimestre e 603 do segundo, e o primeiro trimestre reapresentado não os separa. O documento publica os 603 do trimestre. O erro é o mesmo do resultado operacional ao lucro, 25.004 mil, que é o que o lucro do primeiro trimestre mudou na reapresentação (de 925.983 para 950.987, na Iguatemi). Tirando esse valor da coluna, ela fecha (`mesmo_erro` em `confirmacoes.csv`).

### O erro oposto no trimestre vizinho

Na Sondotécnica (010880) o 3T17 publicado (−3.099) e o 2T17 (2.769) erram os mesmos 459 mil, em sentidos opostos, e a soma dos trimestres fechava com os nove meses. Corrigir só o terceiro faria a soma divergir. O 2T17 (68105 e 77347) vai a 2.310: os nove meses (−2.716) menos o primeiro (−2.386) e o terceiro trimestre (−2.640) da individual do 69996. Nenhum outro trimestre corrigido tem o erro oposto num vizinho do mesmo ano.

## O que fica de fora

- **Nexpe (021180), 3T24 (142761):** publica −7.550, e o documento do ano seguinte (153212), com a mesma janela, vai a −7.741. No 142761 a parte dos não controladores dos nove meses está em branco (a mutação dá 43), e a prova pela individual não fecha por aqui. A leitura de [janelas fora do catálogo](../janelas_fora_do_catalogo_20261225/LEIA_ME.md) usou a mutação e o semestre já corrigido: −7.741, com −7 dos minoritários. As outras cinco linhas da Nexpe, de 2023, e as duas da CELGPAR (021393), 3T16, estão em [colunas de outro período](../colunas_de_outro_periodo_20261224/LEIA_ME.md).

- **BHG (020907), 3T12 (22454):** o acumulado e o trimestre estão corrigidos pela regra dos minoritários (−9.286 e −1.052 mil). O semestre (20521) e o primeiro trimestre (17264) publicam como total o lucro da individual (−7.524 e −2.549). O semestre fica vazio, pela regra do [lucro total que é o da individual](../total_da_individual_20261225/LEIA_ME.md).
- **Trimestre todo em branco (Cobrasma 2T15 e 3T15, Tecblu 3T16):** é da correção da divisão do lucro, que trata o trimestre zerado.
- **Inepar 2T10 e 2T11 (11098) e Sergen 3T12 (50959):** o acumulado do documento não foi corrigido, só o anterior, e nada confirma a diferença.
- **Diferença menor que 1%**, como na Wetzel (nove meses de 2021) e na Riosulense (ano de 2021 no comparativo da DFP 2022): fica como publicada, pelo mesmo corte de `erros_de_conta_20261224`.

## Como refazer

```
python versionado/audits/trimestre_isolado_20261225/gerar_regras.py
```

Sem argumento, confere que `regras_curadas.json` tem as regras que o script gera. Com `--gravar`, escreve. As outras regras curadas têm de estar no arquivo antes: a conta usa o acumulado já corrigido.
