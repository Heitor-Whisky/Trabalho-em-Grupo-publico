# Aumentos contados antes da homologação (25/12/2026)

Fecha a lista M1 da FF3 2.25. **Treze companhias tinham a quantidade errada, com prova: 40 linhas, 37 mensais e 3 de formação.** Todas estão corrigidas na curadoria: 24 linhas de 12 companhias em 25/12/2026 (seções "O que foi aplicado" e "Os 34 atos do RAD") e 16 da 007811 em 27/12/2026, com as duas atas que faltavam (seção própria). Os 14 casos que dependiam do RAD foram lidos no mesmo dia: 9 estavam certos e 5 pediram correção.

## O mecanismo

Num aumento de capital, a assembleia ou o conselho primeiro aprova, depois os acionistas subscrevem, e só no fim a companhia homologa. As ações novas existem a partir daí. O quadro 17.1 do Formulário de Referência (FRE) tem um bloco por tipo de capital, e algumas companhias já põem o aumento no bloco "emitido" no dia da aprovação. A linha então multiplica o preço por ações que ainda não existem.

A regra é a que já vale, igual para todas (decisões de 08/12 e 13/12/2026): a ação nova conta desde a homologação ou a entrega. Não há exceção nova. Quando a própria assembleia registra a subscrição integral, por exemplo com créditos do controlador, não há homologação à parte, e a ação conta desde a assembleia; esse precedente também já estava na curadoria.

## O que foi varrido

- Rodada lida: a final da FF3 (commit 5cef5375, 24/12/2026).
- 1.658 altas de 0,5% ou mais na quantidade; 316 têm no índice da CVM uma homologação, um aviso de sobras ou um encerramento até 130 dias depois. Os casos com sinal foram lidos contra os outros blocos do mesmo FRE, o quadro 17.2 dos FRE seguintes e o balanço seguinte.
- Segundo cruzamento: a quantidade em circulação de março, junho, setembro e dezembro contra o balanço da mesma data. Em 82 pares de linha e espécie a linha fica 3% ou mais acima. A maior parte é grupamento, cancelamento ou balanço entregue depois da data da linha. Dele saíram a 021008, a 019925 e a 025640.

## Os arquivos

| Arquivo | O que traz |
| --- | --- |
| `valores_esperados.csv` | 45 registros (linha e espécie): quantidade de hoje, quantidade certa, por que, e o ato que faz a ação contar |
| `esperam_o_rad.csv` | 14 casos e os 34 protocolos do IPE, o que ler em cada um, o resultado e o que o ato diz |

`me_depois` fica vazio nas companhias com ON e PN, porque o valor depende do preço das duas. `variacao_pct` é a da espécie, não a da companhia. Em `esperam_o_rad.csv`, `diferenca_hoje_pct` é quanto a linha está acima da quantidade de antes, e negativo quer dizer que falta contar.

## Os casos provados

| Companhia | Linhas | Efeito na espécie |
| --- | --- | --- |
| 007595 (Inepar) | 12/2010, 01/2011 e formação de 12/2010 | -16% na ON e -36% na PN |
| 006173 | 11/2018, 12/2018 e formação de 12/2018 | -35% na PN |
| 007811 (João Fortes) | 05 a 09/2012 | -25% |
| 007811 (João Fortes) | 10/2012 a 07/2013 e formação de 12/2012 | +1,3% a +2,1% |
| 021008 (General Shopping) | 09/2015 | -22% |
| 019305 (Biomm) | 05/2017 | -13% |
| 020982 | 01 e 02/2017 | -5,5% na ON |
| 021342 | 11/2012, 02, 03, 05 e 06/2013 | -2% a -4% |
| 000094 | 10 e 11/2014 | -4% na ON |
| 019925 (BR Properties) | 06/2017 | -27% |
| 009989 (Manguinhos) | 08 e 09/2015 | -16% |
| 003050 (Ampla) | 10 e 11/2023 | -5% |
| 009415 (SPTuris) | 04/2014 | +14% na ON |
| 021636 (Renova) | 04/2025 | +397% na ON |

## O que foi aplicado

- **`leituras_curadas`, 18 linhas novas:** o FRE ou a DFP que já contava o aumento passa a valer a quantidade de antes. São 14 documentos de seis companhias (000094, 006173, 007595, 019305, 020982 e 021342). A prova é o bloco integralizado do 17.1 ou a ata que escreve os dois totais; o trecho foi copiado do documento e o sha256, calculado dele.
- **`fluxos_curados`, 1 linha trocada (021008):** a ata de 30/09/2015 (IPE 486017) só aprova a emissão. No lugar dela entra a que homologa, de 05/10/2015 (IPE 486468).
- **000094, 11/2014, linha nova na lista.** A primeira leitura tomava a RCA de 21/11/2014 como homologação. O texto (IPE 447261) mostra que ela só propõe a homologação à assembleia de 09/12/2014, com crédito das ações em 15/12/2014. Novembro também fica com 13.306.838 ON.
- **006173:** as 10.174.414 PN vêm de bônus de subscrição exercidos até 31/12/2018, e a RCA que as emite é de 22/01/2019 (IPE 661962). Elas contam desde a entrega do ato, como já se faz com os bônus de 01/2021 e 01/2022 da mesma companhia. A DFP de 31/12/2018 já traz o total novo, mas nenhuma linha a usa.
- **021342, 03/2013, linha nova na lista.** Achada na revisão independente. O FRE 25753 é de 28/03/2013, o dia da homologação, mas ainda traz 293.712.408 no integralizado, e a ata só foi entregue em 06/05/2013. A primeira varredura usava a data da reunião, e a regra pede a entrega. Refeita pela data de entrega, ela dá 24 aumentos em que a ata chegou à CVM depois do mês:
  - em 21, o FRE usado, entregue no mês, já traz o total novo como integralizado: certos;
  - um é esta linha;
  - dois são da 019925 (07 e 08/2011): o bloco usado é o subscrito, com a data de 29/06 e de 29/07/2011, a mesma da reunião que verifica a oferta pública (29/06) e da que aprova o lote suplementar (29/07). A oferta de junho já estava lida como certa. O lote suplementar (5.250.000 ON, 3%) foi homologado em 01/08/2011, com a ata entregue em 13/09. As duas linhas ficam. A liquidação das ofertas não foi lida.
- **Sem prova posterior:** em 000094 e em 021342 11/2012 a prova é o bloco integralizado do FRE anterior (38381, de 28/05/2014, e 21819, de 22/10/2012), já entregue no fim do mês.

Simulação das 17 primeiras linhas com as funções do e04 (escolha do documento, fluxos, conferência do aumento e desmentido) nas sete companhias, em todas as datas: mudam só as 17 linhas, e em 021342 10/2012 some um aviso de quantidade desmentida que vinha do FRE errado. Em 021342 01/2013 muda o campo `quantidade_desmentida_confirmada`, de sim para não, sem efeito no valor. O FRE desmentido e a triagem do e02 dão o mesmo resultado antes e depois. A prova final é a rodada do e02 em diante no computador.

## Os 34 atos do RAD (14 casos)

O critério é o mesmo para todas as companhias, na ordem:

1. Se o documento escreve o primeiro pregão das ações novas, a ação conta desde esse dia; se só escreve a liquidação, desde ela. Na 025640 o pregão é 30/09/2021 e a liquidação, 01/10/2021: vale o pregão.
2. Se existe uma ata que homologa, conta desde a entrega dela. Um aviso anterior de que o aumento terminou não antecipa a data, porque a própria companhia ainda trata o capital como o de antes.
3. Se a assembleia ou o conselho registra a subscrição integral no próprio ato, e não há homologação à parte, conta desde a entrega dessa ata.
4. Quando a ata chega à CVM depois, mas o FRE entregue no mês já traz o total como integralizado e nenhum ato o contradiz, vale o FRE.

O resultado de cada caso está em `esperam_o_rad.csv`. Os cinco corrigidos:

- **021636, 04/2025.** Faltava contar as 494.883.865 ON homologadas em 28/04/2025, com a ata entregue no dia. Duas linhas em `quantidades_curadas` (a PN não muda). O grupamento só vale em 06/2025.
- **019925, 06/2017.** A oferta foi homologada em 29/06/2017, mas o primeiro pregão das ações novas é 03/07/2017 e a liquidação, 05/07/2017. Uma linha em `fluxos_curados`, com a data das ações.
- **009989, 08 e 09/2015.** A DFP de 31/12/2014, entregue em 17/08/2015, já conta o aumento aprovado em 16/12/2014, mas a subscrição só terminou em 21/09/2015. Não há ata de homologação no índice da CVM; o primeiro documento entregue depois do fim da subscrição é o ITR de 30/09/2015, de 28/10/2015. Em 09/2015 a linha fica com a quantidade de antes e com o aviso de que o ITR seguinte traz outra. Três leituras: a DFP e os ITR de 03 e 06/2015, que traziam o mesmo erro sem mudar o valor de nenhuma linha.
- **003050, 10 e 11/2023.** A ata de 28/11/2023, entregue em 06/12/2023, homologa e diz que o capital até ali era de 240.209.921 ON. A reunião de 30/08/2023 e o aviso de 01/11/2023 já davam o aumento como pago. Vale a homologação, como já se fez na mesma companhia em 2024. Em 12/2023 e 01/2024 a linha passa do número em milhares (254.035.000) para o exato (254.034.806).
- **009415, 04/2014.** O conselho aprovou e homologou na mesma reunião, em 30/04/2014, com os adiantamentos da Prefeitura já pagos, e a ata foi entregue no dia. A ação já era negociada sem o direito de subscrição desde 30/04/2014. A linha de 05/2014, que parecia adiantada, está certa.

Pontos de julgamento nos que ficaram certos:

- **021237, 07/2012:** o aviso de 23/07/2012 diz que tudo foi subscrito e pago, mas anuncia uma reunião para homologar. Pelo item 2, conta desde 13/08/2012, quando a ata foi entregue.
- **003190, 12/2025 e formação de 2025:** a preferência dos demais acionistas ia até 21/01/2026, e a ata de 19/12/2025 só aprova o aumento, com a controladora comprometida a pagar em bens e créditos. A linha se apoia no item 4: o FRE de 27/12/2025 traz o total como integralizado. O balanço de 31/12/2025 registra o aumento de R$ 2.344.350 mil no capital.
- **020010, 01/2013:** mesmo desenho, com créditos do BNDESPAR. A ata (IPE 363921), lida em 27/12/2026, aprova as 13.203.450 ON, pagas com o crédito do BNDESPAR, e não prevê homologação; ela diz que o aumento "será integralizado", com a preferência dos demais até 19/02/2013. Os avisos de 17/01 e de 21/02/2013 dizem que o BNDESPAR subscreve tudo, e quem exerce a preferência recebe ações dele: a preferência muda o dono, não a quantidade. A linha se apoia no item 4, no FRE de 25/01/2013, e fica como está.
- **016101, 05/2021:** o aviso só chegou em 12/07/2021, mas a homologação é de 24/05/2021 e o FRE de 31/05/2021 já a traz.

Simulação nas 12 companhias, em todas as datas (5.158 combinações de linha e classe): a quantidade muda só nas linhas de `valores_esperados.csv` fora da 007811. Somem os avisos de quantidade desmentida em 003050 08 e 09/2023, 009415 04/2014 e 009989 01 a 07/2015, e aparece um em 009989 09/2015. No e02, os FRE 131696 e 132822 da 003050 deixam de ser tratados como desmentidos; a triagem não muda.

## 007811 (João Fortes), 05/2012 a 07/2013

As duas atas que faltavam foram lidas em 27/12/2026 e confirmam a conta:

- **AGE de 30/05/2012 (IPE 339337, entregue no dia):** incorpora as ações da Incorporadora Pinheiro Pereira "com a emissão de 1.800.000" ON. Não há homologação à parte (item 3): 100.000.000 + 1.800.000 = 101.800.000 desde 05/2012, o número do ITR de 30/06/2012.
- **Conselho de 28/09/2012 (IPE 353027, entregue em 05/10/2012):** homologa as 35.000.000 ON aprovadas em 23/05/2012 e escreve o capital de 136.800.000 ON, o número do ITR de 30/09/2012.

Mudam 16 linhas (15 mensais e a formação de 12/2012), por três causas:

- **05 a 09/2012, -25%.** Os FRE 18944 e 19621 já somavam o aumento não subscrito e deixavam fora a incorporação. Passam de 135.000.000 a 101.800.000 ON.
- **10/2012 a 02/2013 e 05 a 07/2013, +1,3% a +2,1%.** Faltavam as 1.800.000 ON da incorporação. A ata de 28/09/2012 entra em `quantidades_curadas`, e os FRE 27175 e 29000, que repetem o quadro de 23/05/2012, passam a 136.800.000.
- **Formação de 12/2012, 03 e 04/2013, +1,3%.** A DFP de 2012 (quatro versões) e o ITR de 03/2013 (duas) escrevem 135.060.000 como emitidas, que são as 136.800.000 menos as 1.740.000 em tesouraria do próprio quadro. A tesouraria saía duas vezes: a circulação passa de 133.320.000 a 135.060.000. A regra automática para esse caso não pegou, porque compara com o FRE, e o FRE estava errado.

As leituras `L_007811_20840_ON` e `L_007811_22691_ON`, que trocavam 101.800.000 e 136.800.000 por 135.000.000, saem: os dois ITR estavam certos.

Dois pontos de julgamento, fechados na revisão independente:

- **09/2012 fica em 101.800.000.** A ata do conselho conta que a Diretoria já havia ratificado o aumento (IPE 352000, entregue em 24/09/2012, não lido) e que a Bolsa pediu a homologação pelo conselho. Pelo item 2, vale a ata que homologa, entregue em 05/10/2012.
- **06 e 07/2013, com mais 970.363 ON.** A ata de 13/06/2013 (IPE 384826) não foi lida. O índice da CVM prova a homologação e a data ("Homologação do Aumento de Capital", entregue em 13/06/2013), e a quantidade está no quadro 17.2 do FRE 37343 e no ITR de 30/06/2013 (137.770.363). O capital em reais do FRE 37343 também fecha. Uma linha em `fluxos_curados`, que cita o índice e diz que a ata não foi lida.

O estatuto anexo à ata de 30/05/2012 já escreve 136.800.000 ações, com o aumento de 23/05 ainda por subscrever (a preferência só começou em 02/07/2012). Não serve de prova da data.

## Lidas e certas

- **013854 (Cemepe), a diferença de 10 vezes.** É o grupamento de 10 para 1 aprovado em 16/11/2015: 4.544.544 ON e 4.644.403 PN viram 454.455 e 464.440 (quadro 17.3 dos FRE 57126 e 75899). A linha muda em 12/2015, e o valor de mercado não salta (R$ 4,2 milhões e R$ 4,0 milhões). O que divergia era o quadro de distribuição do capital, que ali traz só as ações em circulação no mercado, e não o total.
- **007595, 08/2019 a 01/2020:** já corrigida na rodada final: 4.414.119 ON nas linhas mensais até 12/2019, e 4.849.476 em 01/2020 (IPE 733123).
- **020184, 06 a 11/2016:** a rodada final traz 17.012.293 ON (17.012.000 pelos balanços).
- **021040, 11/2020:** 152.644.445 e tesouraria zero, como esperado. **009415, 04/2014:** a rodada final traz 4.460.348 ON, como se esperava antes da leitura da ata; ver a correção acima.
- **Brookfield (020265), Movida (023825) e Suzano (013986):** as leituras que sobravam da triagem de 08/12 não chegam à série. A quantidade é estável nos três: 445.183.757 até a homologação de 05/12/2012; 298.921 mil; 1.264.118 mil.
- **022136, formação de 2010:** 682.655.658 em todos os documentos até a redução de 23/05/2011.

## Limites pequenos, que ficam

- **003204, PN, 2020-09 a 2021-09:** 164.014 PN no FRE, contra 153.287 a 158.621 nos balanços e 151.572 desde 08/04/2021. A diferença é de 0,1% a 0,2% do capital.
- **010880, 09/2013:** 1.601.000 PN no balanço em milhares contra 1.601.900 no FRE. **019917, 02/2011:** 0,1%. **017973, 11 e 12/2011:** 0,5%, sem valor de mercado na linha.
- **021490, PN, 04/2013:** sem valor de mercado na linha.
- A contagem das 393 versões em que o quadro e a distribuição do capital divergiam não foi refeita na rodada final: ela precisa de todas as versões do FRE, que estão no computador do pesquisador. O cruzamento com o balanço, acima, cobre o mesmo risco por outro caminho, mas só nos fins de trimestre.

## Ao conferir a rodada

Contra a rodada final (5cef5375), só as linhas de `valores_esperados.csv` fora da 007811 podem mudar por este lote: 24 corrigidas e 2 da 003050 (12/2023 e 01/2024) em que só some o arredondamento.

**Prova feita (26/12/2026, UTC).** Rodada no computador do e02 em diante, no commit ca9f1418, comparada coluna a coluna com a rodada final: das 64.715 linhas, mudam de quantidade ou de valor exatamente as 26 da lista (29 registros), todas com o valor esperado. Outras 24 linhas mudam só colunas de conferência (conciliação com o documento vizinho e aviso de quantidade desmentida), nas mesmas companhias e em meses vizinhos. As linhas da 007811 não mudam nessa rodada; as 16 dela têm prova própria, abaixo.

**Prova da 007811 (27/12/2026).** Rodada do e02 em diante no commit 46640b4f, comparada coluna a coluna com a saída anterior: das 64.715 linhas, mudam exatamente as 16 da lista, todas com o valor esperado, e nas outras tabelas toda linha diferente é da 007811. Em 05 e 06/2012 a conferência com o documento anterior passa de conciliada a divergente, porque nenhum FRE registra no quadro 17.2 as 1.800.000 ON da incorporação; a prova delas é a ata, e o valor sai normalmente. Com a ata em `quantidades_curadas`, o documento das linhas mensais de 10/2012 a 02/2013 passa a ser ela; `doc_usado`, na lista, é o documento de antes da correção.
