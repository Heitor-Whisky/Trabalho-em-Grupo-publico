# Colunas da DRE com os números de outro período

Bloqueio B13 da fase F. A DRE do ITR tem quatro colunas: o trimestre e o acumulado do ano, deste exercício e do anterior. Às vezes a companhia preenche uma delas com os números de outra. Cada demonstração fecha sozinha, então os controles contábeis não acusam.

`marketdata/live/coluna_de_outro_periodo.py` acusa a coluna cujos quatro totais (receita, resultado antes do financeiro, antes dos impostos e lucro) são iguais aos de outra janela da mesma companhia, quando nenhum outro documento confirma esses números. Ele não corrige nada.

`colunas_lidas.csv` traz as 81 colunas acusadas nos dados abertos da CVM de 12/2010 a 09/2026, com a leitura de cada uma:

| Leitura | Colunas | O que é |
| --- | ---: | --- |
| `errada` | 22 | A coluna traz os números de outro período |
| `certa` | 16 | A coluna certa, copiada pela errada |
| `escala` | 12 | Sergen: valores fora da escala |
| `sem_prova` | 12 | Companhia que começou no meio do ano, ou sem outro documento |
| `coincidencia` | 8 | Cemepe: valores de poucos milhares de reais |
| `data_da_coluna` | 8 | O período escrito na coluna está errado, o número não |
| `outra_correcao` | 3 | Ybyrá, corrigida pelo PR 219 |

O segundo trimestre de 2014 da Rede Energia (41346) também está errado; o controle acusa o semestre, que é o par dele. A receita certa fica a menos de 2% da errada, e o controle aceita essa diferença como reapresentação.

Para conferir uma rodada, com as linhas liberadas dela:

```
python versionado/audits/colunas_de_outro_periodo_20261224/conferir.py --linhas "PASTA/accounting_released/*.parquet"
```

O comando sai com erro quando uma coluna desmentida ainda não foi lida.

## A correção

`colunas.csv` traz as 62 colunas que a correção alcança e as parcelas que dão os números certos. Além das que o controle acusou, entram duas companhias achadas na leitura:

- **Bardella, terceiro trimestre de 2023 e de 2024:** o trimestre isolado não é a diferença entre os nove meses e o semestre. O lucro do terceiro trimestre de 2024, por exemplo, vai de 3.655 para −9.694 mil reais. O erro se repete nos comparativos do ano seguinte.
- **Ybyrá, segundo trimestre e semestre de 2024:** a perda tem um algarismo a mais (−216.042 reais, quando o semestre menos o primeiro trimestre dá −16.042). Os nove meses seguintes, −34.388, confirmam. O ITR 03/2024 é o que dá o primeiro trimestre.
- **Rede Energia, segundo trimestre de 2014:** a coluna repete o semestre, nas três versões do ITR 06/2014. O certo é o semestre menos o primeiro trimestre (ITR 03/2014 v2, 42819): receita de 1.391.487 e lucro de 1.130.602 mil. No comparativo do ITR 06/2015 (50074), a receita está certa, mas o lucro (1.077.412) não fecha com o semestre e o primeiro trimestre que a companhia publicou em 2015. Lá vale a mesma conta, com esses dois documentos.
- **Trimestre subtraído ao contrário:** na Nexpe, no segundo trimestre de 2024 (140638, 140647, 141269 e o comparativo no 151341), a coluna traz o primeiro trimestre menos o semestre, com receita de −31.426 e lucro de 11.064 mil. O certo é o semestre menos o primeiro trimestre: 31.425 e −11.064. A demonstração individual da Correa Ribeiro no terceiro trimestre de 2021 (109751 e 121636) e a da Sinqia no segundo de 2019 (86685) têm o mesmo defeito. Uma busca nos ITRs dos dados abertos, com lucro do trimestre acima de R$ 10 mil, não achou outros.
- **Veste, terceiro trimestre e nove meses de 2011, individual (22515):** as duas colunas trazem o consolidado. Os números certos são os do ITR 09/2011 (12837).
- **Vivara, segundo trimestre e semestre de 2025 (comparativo do 160188):** os números certos são os do ITR 06/2025 (150756), menos o lucro. Lá o resultado operacional tem cerca de R$ 1 milhão a mais (os nove meses menos o terceiro trimestre dão 279.038.282 reais no semestre, contra 280.040.282), e o lucro total sai com 152.089.119 reais no trimestre e 267.127.185 no semestre. A parte dos controladores, a demonstração individual e o resultado abrangente consolidado (4.01) dizem 151.089.119 e 266.127.185, e o fluxo de caixa e o valor adicionado confirmam o semestre, e a companhia não tem minoritários. Vale esse lucro (`lucro_provado`, com o quadro em `prova_do_lucro`), e o imposto e o lucro das continuadas ficam vazios, como em toda coluna em que o lucro provado não é o da fonte. O resultado operacional fica como a fonte traz: a diferença é de 0,4% no semestre e 0,5% no trimestre.
- **Auren, primeiro trimestre de 2020 (comparativo do 110699):** os números de 2020 foram para a coluna de 2021, e a de 2020 ficou zerada. Corrigir só a de 2021 deixava os doze meses de 03/2021 vazios na visão reapresentada, porque o zero de 2020 entrava na conta. As duas vêm do ITR 06/2021 (110702), semestre menos segundo trimestre: em 2020, receita de 552.151 e lucro de 39.564 mil.
- **Cobrasma, semestre de 2015, individual (50061 e o comparativo no 59161):** a coluna do semestre traz só o segundo trimestre, com EBIT de −28.473 mil. O certo é o primeiro trimestre (47398) mais ele, −52.043. O lucro da soma, −419.315, é o que `erros_de_conta_20261224` já prova; no 50061, as linhas 3.07 a 3.11 ficam com a regra de lá.

A soma e a diferença só dizem o que as colunas publicadas dizem. No segundo trimestre de 2010 do Café Solúvel, o lucro é o semestre menos o primeiro trimestre das demonstrações do resultado. O valor adicionado e a mutação do patrimônio trazem outros números, mas não concordam entre si, e por isso não provam nenhum outro lucro. A divisão entre os sócios fica vazia sempre que uma das parcelas não a traz.

A correção vale desde que a última parcela estava entregue. Se o próprio documento já desmente o lucro e a prova das outras contas só vem depois (Tecblu, nove meses de 2016), as outras contas que mudam ficam vazias desde a entrega, também o EBIT e o resultado financeiro. Uma linha só aceita uma regra, e esperar a prova deixaria o número errado à vista até lá.

Entram ainda as colunas que a revisão do PR 221 nomeou: Correa Ribeiro 09/2015 é a soma do semestre com o terceiro trimestre; na Sergen 09/2012 nenhum documento prova o resto da coluna, e só o lucro fica. Em Docas de Imbituba 03/2010 e no semestre de 2012 da Sergen o lucro também fica vazio: os outros quadros trazem o de outro período.

## O que fica de fora

- **Schlosser, ITR 09/2020 (98645):** o trimestre de 2019 traz os nove meses (receita de 547 e lucro de −4.002 mil; o certo, no 89570, é 83 e −1.857). O documento inteiro está fora da escala, e o catálogo da v17 já tem uma regra de escala em cada uma das 216 linhas dele. Duas regras na mesma linha viram conflito, e a célula fica vazia. A coluna fica para a próxima versão do catálogo.
- **Rede Energia, de 08 a 11/2014:** a versão 1 do ITR 03/2014 (37940) só traz a demonstração individual. O primeiro trimestre consolidado aparece na versão 2 (42819), de 21/11/2014, e é dela a data da prova.
- **Vivara, ITR 06/2025 (150756):** o milhão a mais no lucro do próprio documento é 0,7% do trimestre e 0,4% do semestre, abaixo do corte de 1% de `erros_de_conta_20261224`. O lucro total fica como publicado, e a parte dos controladores está certa.

`python versionado/audits/colunas_de_outro_periodo_20261224/gerar_regras.py --gravar` escreve as regras `WRONG_PERIOD_`: 1.176 em 44 documentos. As linhas que `erros_de_conta_20261224` já trata em Docas, na Sergen e na Cobrasma ficam com a regra de lá.
