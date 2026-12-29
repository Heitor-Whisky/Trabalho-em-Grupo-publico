# Colunas da DRE com os números de outro período

Bloqueio B13 da fase F. A DRE do ITR tem quatro colunas: o trimestre e o acumulado do ano, deste exercício e do anterior. Às vezes a companhia preenche uma delas com os números de outra. Cada demonstração fecha sozinha, então os controles contábeis não acusam.

`marketdata/live/coluna_de_outro_periodo.py` acusa a coluna cujos quatro totais (receita, resultado antes do financeiro, antes dos impostos e lucro) são iguais aos de outra janela da mesma companhia, quando nenhum outro documento confirma esses números. Ele não corrige nada.

`colunas_lidas.csv` traz 242 colunas com a leitura de cada uma: as 81 acusadas nos dados abertos da CVM de 12/2010 a 09/2026, 41 das versões que a companhia depois substituiu e as 120 que o controle acusou na rodada definitiva de 25/12/2026, quase todas da demonstração individual (42 desmentidas por outro documento e 78 sem prova, estas lidas em 26/12/2026):

| Leitura | Colunas | O que é |
| --- | ---: | --- |
| `errada` | 48 | A coluna traz os números de outro período |
| `certa` | 32 | A coluna certa, copiada pela errada |
| `escala` | 13 | Sergen: valores fora da escala |
| `sem_prova` | 28 | Companhia que começou no meio do ano, ou sem outro documento |
| `coincidencia` | 8 | Cemepe: valores de poucos milhares de reais |
| `substituida` | 41 | A coluna, ou o par dela, está errada numa versão que nunca foi a mais nova numa data de formação |
| `data_da_coluna` | 69 | O período escrito na coluna está errado, o número não |
| `outra_correcao` | 3 | Ybyrá, corrigida pelo PR 219 |

O segundo trimestre de 2014 da Rede Energia (41346) também está errado; o controle acusa o semestre, que é o par dele. A receita certa fica a menos de 2% da errada, e o controle aceita essa diferença como reapresentação.

Para conferir uma rodada, com as linhas liberadas dela:

```
python versionado/audits/colunas_de_outro_periodo_20261224/conferir.py --linhas "PASTA/accounting_released/*.parquet"
```

O comando sai com erro quando uma coluna desmentida ainda não foi lida.

## A correção

`colunas.csv` traz as 129 colunas que a correção alcança e as parcelas que dão os números certos. Além das que o controle acusou, entram duas companhias achadas na leitura:

- **Bardella, terceiro trimestre de 2023 e de 2024:** o trimestre isolado não é a diferença entre os nove meses e o semestre. O lucro do terceiro trimestre de 2024, por exemplo, vai de 3.655 para −9.694 mil reais. O erro se repete nos comparativos do ano seguinte.
- **Ybyrá, segundo trimestre e semestre de 2024:** a perda tem um algarismo a mais (−216.042 reais, quando o semestre menos o primeiro trimestre dá −16.042). Os nove meses seguintes, −34.388, confirmam. O ITR 03/2024 é o que dá o primeiro trimestre.
- **Rede Energia, segundo trimestre de 2014:** a coluna repete o semestre, nas três versões do ITR 06/2014. O certo é o semestre menos o primeiro trimestre (ITR 03/2014 v2, 42819): receita de 1.391.487 e lucro de 1.130.602 mil. No comparativo do ITR 06/2015 (50074), a receita está certa, mas o lucro (1.077.412) não fecha com o semestre e o primeiro trimestre que a companhia publicou em 2015. Lá vale a mesma conta, com esses dois documentos.
- **Nove meses menos o segundo trimestre:** o terceiro trimestre é os nove meses menos o semestre. Seis companhias tiraram dos nove meses só o segundo trimestre, e a coluna ficou com o primeiro dentro dela. São a Oderich (3T23 e 3T24: receita de 408.520 e 359.229, quando o certo é 210.102 e 184.850 mil), a Embpar (3T22 e 3T23), a Sondotécnica (3T11) e a Pomifrutas (3T18), no consolidado, e a Bardella (comparativo do 3T19) e a MMX (3T18), na individual. O publicado bate com essa conta em todas as linhas de total. Vale a diferença certa. No 3T23 da Embpar os nove meses já separam uma operação vendida, e o semestre não: a diferença só serve para o lucro (−7 mil), e o resto da coluna fica vazio.
- **Nexpe (021180), segundo e terceiro trimestre de 2023:** o terceiro trimestre publicado é os nove meses menos o semestre e menos o primeiro trimestre outra vez, com receita de −2.473 mil. O segundo traz custo positivo (16.360 mil) e resultado bruto maior que a receita. Uma receita negativa e um custo positivo não existem: o publicado cai, e vale a subtração dos acumulados. A receita vai a 28.245 no segundo e 27.593 mil no terceiro, nas seis versões do ITR 06 e nos dois documentos com o ITR 09. No terceiro, os nove meses não trazem a parte dos minoritários. A dos controladores, −13.834, vem da individual (−56.068 menos −42.234), e o valor adicionado repete; a dos minoritários fica vazia. Os trimestres da própria individual (−8.577 e 5.853) têm o mesmo defeito, e desde 26/12/2026 vale neles a mesma subtração: −22.547 no segundo, nas seis versões, e −13.834 no terceiro. O semestre passou uma despesa de 483 mil do primeiro trimestre de "outras despesas" (3.04.05) para "outras receitas" (3.04.04). Por isso a subtração dá 483 positivos numa conta e −562 na outra: só a soma das duas quer dizer alguma coisa.
- **CELGPAR (021393), terceiro trimestre de 2016 (60970 e o comparativo no 70020):** o laudo da indenização da transmissão foi reconhecido em 30/09/2016 (nota 8 do ITR). Os nove meses o trazem, e a coluna do trimestre não. A receita fica 296.009 mil abaixo dos nove meses menos o semestre, e o lucro, 195.366 mil, que são os mesmos 296.009 menos 34% de imposto. A individual repete a falta, pela equivalência patrimonial. O certo é a diferença: receita de 350.325 e lucro de 187.615 mil.
- **Individuais da rodada definitiva:** Corrêa Ribeiro (1T12), Profarma (3T13 e 3T14), Tegma (3T23), Tenda (2T22 e 1S23), Smiles (2T19 e 1S20) e OceanPact (2024). O comparativo da individual traz outra janela, e o documento do próprio período dá os números certos. Onde `lucro_da_individual_20261225` já corrigia só o lucro, vale a coluna inteira daqui.
- **Afluente (022179), terceiro trimestre de 2014 (42296):** além de trocado com os nove meses, o trimestre não é a diferença deles com o semestre: a receita certa é 5.754, e não 8.419 mil. O resultado bruto não muda.
- **Trimestre subtraído ao contrário:** na Nexpe, no segundo trimestre de 2024 (140638, 140647, 141269 e o comparativo no 151341), a coluna traz o primeiro trimestre menos o semestre, com receita de −31.426 e lucro de 11.064 mil. O certo é o semestre menos o primeiro trimestre: 31.425 e −11.064. A demonstração individual da Correa Ribeiro no terceiro trimestre de 2021 (109751 e 121636) e a da Sinqia no segundo de 2019 (86685) têm o mesmo defeito. Uma busca nos ITRs dos dados abertos, com lucro do trimestre acima de R$ 10 mil, não achou outros.
- **Veste, terceiro trimestre e nove meses de 2011, individual (22515):** as duas colunas trazem o consolidado. Os números certos são os do ITR 09/2011 (12837).
- **Vivara, segundo trimestre e semestre de 2025 (comparativo do 160188):** os números certos são os do ITR 06/2025 (150756), menos o lucro. Lá o resultado operacional tem cerca de R$ 1 milhão a mais (os nove meses menos o terceiro trimestre dão 279.038.282 reais no semestre, contra 280.040.282), e o lucro total sai com 152.089.119 reais no trimestre e 267.127.185 no semestre. A parte dos controladores, a demonstração individual e o resultado abrangente consolidado (4.01) dizem 151.089.119 e 266.127.185, e o fluxo de caixa e o valor adicionado confirmam o semestre, e a companhia não tem minoritários. Vale esse lucro (`lucro_provado`, com o quadro em `prova_do_lucro`), e o imposto e o lucro das continuadas ficam vazios, como em toda coluna em que o lucro provado não é o da fonte. O resultado operacional fica como a fonte traz: a diferença é de 0,4% no semestre e 0,5% no trimestre.
- **Auren, primeiro trimestre de 2020 (comparativo do 110699):** os números de 2020 foram para a coluna de 2021, e a de 2020 ficou zerada. Corrigir só a de 2021 deixava os doze meses de 03/2021 vazios na visão reapresentada, porque o zero de 2020 entrava na conta. As duas vêm do ITR 06/2021 (110702), semestre menos segundo trimestre: em 2020, receita de 552.151 e lucro de 39.564 mil.
- **Cobrasma, semestre de 2015, individual (50061 e o comparativo no 59161):** a coluna do semestre traz só o segundo trimestre, com EBIT de −28.473 mil. O certo é o primeiro trimestre (47398) mais ele, −52.043. O lucro da soma, −419.315, é o que `erros_de_conta_20261224` já prova; no 50061, as linhas 3.07 a 3.11 ficam com a regra de lá.

A soma e a diferença só dizem o que as colunas publicadas dizem. No segundo trimestre de 2010 do Café Solúvel, o lucro é o semestre menos o primeiro trimestre das demonstrações do resultado. O valor adicionado e a mutação do patrimônio trazem outros números, mas não concordam entre si, e por isso não provam nenhum outro lucro. A divisão entre os sócios fica vazia sempre que uma das parcelas não a traz.

A correção vale desde que a última parcela estava entregue. Se o próprio documento já desmente o lucro e a prova das outras contas só vem depois (Tecblu, nove meses de 2016), as outras contas que mudam ficam vazias desde a entrega, também o EBIT e o resultado financeiro. Uma linha só aceita uma regra, e esperar a prova deixaria o número errado à vista até lá.

Entram ainda as colunas que a revisão do PR 221 nomeou: Correa Ribeiro 09/2015 é a soma do semestre com o terceiro trimestre; na Sergen 09/2012 nenhum documento prova o resto da coluna, e só o lucro fica. Em Docas de Imbituba 03/2010 e no semestre de 2012 da Sergen o lucro também fica vazio: os outros quadros trazem o de outro período.

## As versões que a companhia depois substituiu (25/12/2026)

Os dados abertos só guardam a última versão de cada documento, e `colunas_lidas.csv` vem deles. A busca nas versões substituídas ([conta](../erros_de_conta_20261224/LEIA_ME.md)) achou cinco documentos com a coluna inteira errada, que eram o mais novo da companhia em algum fim de trimestre:

- **Boa Safra, ITR 06/2020 v1, individual (97787):** o trimestre e o semestre estão trocados, em 2020 e em 2019. O lucro do semestre de 2020 passa de 2.822 para 4.634 mil.
- **Plano & Plano, ITR 09/2020 v1 (98415):** as quatro colunas estão fora do lugar, no consolidado e na individual. No consolidado, o lucro dos nove meses de 2020 passa de 67.027 para 82.745 mil, e o do trimestre, de 82.745 para 33.400.
- **Renova, ITR 09/2011 v1 (12588):** o terceiro trimestre de 2010 e os nove meses de 2011 estão trocados. O lucro dos nove meses é de −234 mil.
- **Celesc, ITR 09/2021 v1 (110029):** o trimestre não é os nove meses menos o semestre (107333). A receita passa de 6.127.115 para 3.603.425 mil, e o lucro, de 343.389 para 175.593.
- **Smart Fit, DFP 2022 v1 (124210):** as colunas do consolidado trazem os números da individual. O valor adicionado prova o lucro: −86.051 mil em 2022 e −633.017 em 2021. Nada no documento prova as outras contas, que ficam vazias.

A versão seguinte repete os números certos em todos eles. Ela só confirma: a correção vem do documento e vale desde a entrega dele.

O controle deste bloqueio também rodou sobre as 3.903 versões substituídas, junto com os dados abertos. Além das colunas acima, acusou 15 documentos (Neoenergia, Natura, Gol e outros). Quatorze foram substituídos antes do fim de trimestre seguinte, a maioria em até duas semanas, e nunca foram o documento mais novo numa data de formação. O outro é a DFP 2011 v1 da Pró Metalurgia (15441), em que os números do ano estão certos e o começo do período está escrito como 01/12. As 41 colunas deles estão em `colunas_lidas.csv`, para o controle da rodada, que lê todas as versões, não parar nelas.

## As 78 colunas sem prova da rodada definitiva (26/12/2026)

O controle acusa o par inteiro quando duas janelas trazem os mesmos números e nenhum outro documento diz qual está certa. Lidas nos documentos, 75 das 78 têm o número certo:

- **O período está escrito errado, o número não (61 colunas).** Na maioria, a DFP traz o exercício inteiro com a data de início em 1º de dezembro. A versão entregue em seguida e a DFP do ano seguinte repetem os números com a data certa. O controle também acusa a coluna certa, que é o par.
- **A companhia começou no meio do ano (13).** O acumulado é o próprio trimestre. Entre elas estão a 023485 (41264 e 41265), cujo exercício é o trimestre de janeiro a março de 2013, e a 022128 (6167), que começou em 29/04/2010.
- **A coluna é a certa, copiada por outra (1).** OceanPact, ano de 2025: os nove meses (1.185.930 mil) cabem no ano (1.604.142). O comparativo de 2024 é que está errado, e já tinha regra.

Uma fica como publicada, sem prova: a individual da Ybyrá no segundo trimestre de 2025 (151384). O fluxo de caixa e o valor adicionado do semestre dizem cerca de −48 mil, e só o primeiro trimestre já traz −291.

Duas estão erradas:

- **Natura (019550), individual do ITR 06/2011 (10220):** o segundo trimestre de 2010 e o semestre de 2011 estão trocados um com o outro. O trimestre tem receita de 1.369.167 e lucro de 191.496 mil, e o semestre, 2.680.224 e 338.611. O resultado abrangente do mesmo documento confirma o trimestre; o valor adicionado, a mutação e o fluxo de caixa, o semestre. `lucro_da_individual_20261225` corrigia só o lucro do semestre e deixava a receita errada: vale a coluna inteira daqui.
- **Ybyrá (016705), individual dos nove meses de 2025 (153389):** a coluna repete o segundo trimestre, −32.428 reais, e só o primeiro já traz perda de 290.538. Nenhum quadro diz o número certo, e a coluna fica vazia. No semestre (151384) a coluna está toda zerada, também contra o primeiro trimestre: o gerador não mexe no zero publicado, e ele fica registrado aqui. A base usa o consolidado.

**Efeito da data errada.** Quando a versão com a data errada era a mais nova no fim do trimestre, o quarto trimestre isolado fica vazio na visão da época, e os doze meses saem certos: 003549 em 12/2014 e 12/2015 e 015458 em 12/2017. Corrigir a data pede uma regra de outro tipo ([pendências](../../../docs/pesquisa/pendencias/contas_e_versoes.md)).

## O que fica de fora

- **Schlosser, ITR 09/2020 (98645):** o trimestre de 2019 traz os nove meses (receita de 547 e lucro de −4.002 mil; o certo, no 89570, é 83 e −1.857). O documento inteiro está fora da escala, e o catálogo da v17 já tem uma regra de escala em cada uma das 216 linhas dele. Duas regras na mesma linha viram conflito, e a célula fica vazia. A correção vai pelo registro das datas de prova (`versionado/live/datas_de_prova.json`), que troca o valor sem criar outra regra: entrega `schlosser_trimestres_20261225`.
- **Rede Energia, de 08 a 11/2014:** a versão 1 do ITR 03/2014 (37940) só traz a demonstração individual. O primeiro trimestre consolidado aparece na versão 2 (42819), de 21/11/2014, e é dela a data da prova.
- **Vivara, ITR 06/2025 (150756):** o milhão a mais no lucro do próprio documento é 0,7% do trimestre e 0,4% do semestre, abaixo do corte de 1% de `erros_de_conta_20261224`. O lucro total fica como publicado, e a parte dos controladores está certa.

`python versionado/audits/colunas_de_outro_periodo_20261224/gerar_regras.py --gravar` escreve as regras `WRONG_PERIOD_`: 2.595 em 75 documentos. As linhas que `erros_de_conta_20261224` já trata em Docas, na Sergen e na Cobrasma ficam com a regra de lá.
