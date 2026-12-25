# Aumentos contados antes da homologação (25/12/2026)

Fecha a lista M1 da FF3 2.25. **Oito companhias têm a quantidade errada, com prova que a nuvem já tem: 19 linhas, 17 mensais e 2 de formação.** Outros 14 casos dependem de documento que só o RAD entrega. Nada foi corrigido aqui: é a lista para a versão seguinte à Base 4.0.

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
| `valores_esperados.csv` | 22 registros (linha e espécie): quantidade de hoje, quantidade certa, por que, e o ato que faz a ação contar |
| `esperam_o_rad.csv` | 14 casos e os 34 protocolos do IPE a baixar, com o que ler em cada um |

`me_depois` fica vazio nas companhias com ON e PN, porque o valor depende do preço das duas. `variacao_pct` é a da espécie, não a da companhia. Em `esperam_o_rad.csv`, `diferenca_hoje_pct` é quanto a linha está acima da quantidade de antes, e negativo quer dizer que falta contar.

## Os casos provados

| Companhia | Linhas | Efeito na espécie |
| --- | --- | --- |
| 007595 (Inepar) | 12/2010, 01/2011 e formação de 12/2010 | -16% na ON e -36% na PN |
| 006173 | 11/2018, 12/2018 e formação de 12/2018 | -35% na PN |
| 007811 | 05 a 08/2012 | -26% |
| 021008 (General Shopping) | 09/2015 | -22% |
| 019305 (Biomm) | 05/2017 | -13% |
| 020982 | 01 e 02/2017 | -5,5% na ON |
| 021342 | 11/2012, 02, 05 e 06/2013 | -2% a -4% |
| 000094 | 10/2014 | -4% na ON |

## Curadoria de hoje a rever

- **021008, `fluxos_curados`:** a linha do IPE 486017 está classificada como homologação, mas a ata de 30/09/2015 só aprova a emissão; a que homologa é a de 05/10/2015 (IPE 486468).
- **007811, `leituras_curadas`:** L_007811_20840_ON e L_007811_22691_ON trocam 101.800.000 e 136.800.000 por 135.000.000, com o motivo de que nenhum ato explica o número. O ITR de 30/06/2012 está de acordo com a homologação só em 28/09/2012. Falta explicar as 1.800.000 ações a mais dos dois balanços, talvez da incorporação aprovada em 30/05/2012. Por isso a quantidade certa de 06 a 08/2012 pode ser 101.800.000, 1,8% acima da que está na lista.

## Lidas e certas

- **013854 (Cemepe), a diferença de 10 vezes.** É o grupamento de 10 para 1 aprovado em 16/11/2015: 4.544.544 ON e 4.644.403 PN viram 454.455 e 464.440 (quadro 17.3 dos FRE 57126 e 75899). A linha muda em 12/2015, e o valor de mercado não salta (R$ 4,2 milhões e R$ 4,0 milhões). O que divergia era o quadro de distribuição do capital, que ali traz só as ações em circulação no mercado, e não o total.
- **007595, 08/2019 a 01/2020:** já corrigida na rodada final: 4.414.119 ON nas linhas mensais até 12/2019, e 4.849.476 em 01/2020 (IPE 733123).
- **020184, 06 a 11/2016:** a rodada final traz 17.012.293 ON (17.012.000 pelos balanços).
- **021040, 11/2020:** 152.644.445 e tesouraria zero, como esperado. **009415, 04/2014:** 4.460.348 ON e 114.095 PN, como esperado.
- **Brookfield (020265), Movida (023825) e Suzano (013986):** as leituras que sobravam da triagem de 08/12 não chegam à série. A quantidade é estável nos três: 445.183.757 até a homologação de 05/12/2012; 298.921 mil; 1.264.118 mil.
- **022136, formação de 2010:** 682.655.658 em todos os documentos até a redução de 23/05/2011.

## Limites pequenos, que ficam

- **003204, PN, 2020-09 a 2021-09:** 164.014 PN no FRE, contra 153.287 a 158.621 nos balanços e 151.572 desde 08/04/2021. A diferença é de 0,1% a 0,2% do capital.
- **010880, 09/2013:** 1.601.000 PN no balanço em milhares contra 1.601.900 no FRE. **019917, 02/2011:** 0,1%. **017973, 11 e 12/2011:** 0,5%, sem valor de mercado na linha.
- **021490, PN, 04/2013:** sem valor de mercado na linha.
- A contagem das 393 versões em que o quadro e a distribuição do capital divergiam não foi refeita na rodada final: ela precisa de todas as versões do FRE, que estão no computador do pesquisador. O cruzamento com o balanço, acima, cobre o mesmo risco por outro caminho, mas só nos fins de trimestre.

## Ao aplicar

1. Depois da Base 4.0, num PR de curadoria com revisão independente.
2. Simular a triagem em cada data: uma leitura com a quantidade antiga entre dois documentos com a nova pode ser tirada por isolada e derrubar a vizinha.
3. Contra a rodada final, só estas linhas devem mudar.
