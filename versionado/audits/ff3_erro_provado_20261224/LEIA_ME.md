# Erro provado que a FF3 2.25 ainda não lia (24/12/2026)

A comparação do registro de erro provado com a rodada final da FF3 2.25 (commit d91bc286) deixou 76 linhas de 21 companhias em que o registro tem documento melhor. Foram corrigidas em duas partes. **Mudam 110 linhas, 102 mensais e 8 de formação**, já com a da Azul, que veio depois da lista (terceira parte). A primeira parte tem oito companhias e 99 linhas: 48 da lista e outras 51 com a mesma causa. A segunda tem outras cinco companhias e mais duas linhas da 022500, e está na seção própria. Nada foi baixado do RAD: as provas são dos arquivos abertos da CVM e dos PDFs já guardados.

`valores_esperados.csv` traz cada linha antes e depois. **A rodada definitiva (commit e8307ebf) deu as 110 linhas como esperado.** O `depois` é a conta feita antes dela, com duas linhas corrigidas depois da rodada, em que o erro era da conta (ver "O que a rodada mostrou"). O preço é o da própria linha ou, na linha vazia, o do registro ou o da outra série da rodada. A `data_da_prova` posterior ao fim do mês marca a linha, como nas outras curadorias.

| Companhia | Linhas | O que estava errado | O que passa a valer |
| --- | --- | --- | --- |
| 016616 (CEG) | 11/2020 a 11/2026 e as formações de 2020 a 2025 (79) | 26 ITR e DFP trazem as 12.206 ações em tesouraria no campo em milhares, e a FF3 lia 12.206 mil | Tesouraria de 30/06/2020, zero; fica 0,005% acima do exato |
| 019615 (Grendene) | 10/2019 a 01/2020 (4, vazias) | ITR de 30/09/2019 com 130 mil ações lidas como 130 milhões | Tesouraria de 30/06/2019, zero; 0,014% acima |
| 022349 (Arezzo) | 11/2020 a 02/2021 (4, vazias) | ITR de 30/09/2020 com a tesouraria negativa | Tesouraria de 30/06/2020, 65 mil; 0,06% abaixo |
| 022187 (PRIO) | formação de 2022, 03 e 04/2023 (3, vazias) | Formulário da DFP de 2022 com a tesouraria dez vezes maior que a da nota | Tesouraria de 30/09/2022, 38.652.365; 0,06% acima |
| 021148 (Tenda) | 08 a 10/2026 (3, vazias) | ITR de 30/06/2026 com 65.148 ações no campo em milhares | Tesouraria de 31/03/2026, zero; 0,05% acima |
| 008605 (Metalgráfica Iguaçu) | 11 e 12/2022 (2) | O FRE traz só as ações do último aumento e nenhuma PN | 122.190.540 ON e 160.896 PN, da ata de 06/09/2022 |
| 022500 (Brasil Pharma) | 06 e 09/2012, 01/2016 (3) | O quadro do FRE deixa ações de fora; a de 01/2016 estava vazia | O total escrito nas atas; ver abaixo |
| 011762 (Vulcabras) | 10/2017 (1, vazia) | O FRE do dia do aumento traz o quadro de antes | 245.756.346 ON; ver abaixo |

## Dois casos que pedem atenção

- **011762, 10/2017.** O fato relevante de 24/10/2017 (IPE 583471) não só fixa o preço: no mesmo ato aumenta o capital e **homologa** a emissão de 60.526.000 ON. O cronograma marca o início da negociação para 26/10 e a liquidação para 30/10, dentro do mês. O aumento conta em outubro.
- **022500, 01/2016: o registro de erro provado estava adiantado.** Ele dava R$ 442,1 milhões, com as 105.820.106 ações novas. A ata que as homologa é das 18h00 do último pregão de janeiro, e o fato relevante do mesmo dia marca o primeiro pregão delas para **02/02/2016**. Pela regra "Contar desde a entrega", vale a data escrita, e janeiro fica com 7.261.021 ações: R$ 28,4 milhões. Fevereiro não muda. A linha já saiu do registro, e as duas camadas dizem o mesmo.

## Segunda parte

| Companhia | Linhas | O que estava errado | O que passa a valer |
| --- | --- | --- | --- |
| 020702 (Viver) | 03/2017 (vazia) e a formação de 2016 | A DFP de 31/12/2016, entregue em 29/03/2017, já traz as 883.938 ações homologadas dois dias antes. Março ficava sem valor, e dezembro contava as ações antes da hora | 4.298 mil em março, com a ata; 3.414.062 em dezembro |
| 020931 (Minerva) | 09/2012 | O FRE de 28/09 ainda traz o quadro de julho, sem 1.386.206 ações convertidas antes | 108.807.556, o total da ata de 19/09/2012, menos a tesouraria de 1.457.800 do ITR de 30/06 |
| 008672 (Jereissati) | 03 e 04/2017 | As PN em tesouraria já tinham saído das emitidas e eram descontadas de novo | Tesouraria zero, com a ata de 10/03/2017 |
| 020788 (Marfrig, hoje MBRF) | 09 e 10/2025 | A tesouraria de 30/06 (23.082.763) saiu do capital na incorporação da BRF e continuava descontada | 6 ações, do fato relevante de 24/09/2025 |
| 017973 (Kroton) | 11/2012 (vazia) | O FRE seguinte data de 30/11 a conversão das PN e o grupamento, e a linha parecia desmentida | As quantidades de antes: a própria ata suspende os efeitos até 05/12/2012 |
| 022500 (Brasil Pharma) | 07 e 08/2012 | Mesma falha do quadro que já estava corrigida em junho e setembro (achado da revisão independente) | 237.973.719 e 239.649.970 |

- **A formação de 2016 da 020702 não estava na lista** e cai 20,6%: é a mesma ata, que tira de dezembro as ações de março.
- **017973, 11/2012:** o valor usa o preço da linha de 10/2012, como o registro. Fica 0,36% acima dele porque a tesouraria do ITR de 30/09/2012 é menor.
- **022500, 08/2012:** a prova é a ata de 17/09/2012, e a linha leva essa data.

## Terceira parte: 024112 (Azul), 01/2026

A linha estava vazia. Em 12/01/2026 a companhia trocou cada PN por 75 ON, e o FRE 154460, entregue em 26/01, já traz 693.984.596.507.447 ON e nenhuma PN. Como nenhum documento da série mostrava a troca, a triagem via um número mais de 50 vezes acima do anterior e o descartava.

- **O que entra:** o total escrito na ata da assembleia (IPE 1466570), 55.082.793.840.936 ON em 12/01/2026. Ele não é o valor de janeiro: serve de degrau, e a triagem deixa de descartar o FRE, entregue depois dos bônus (14/01) e da conversão das debêntures (19/01).
- **O que passa a valer:** 693.984.596.507.447 ON a R$ 0,00001115, ou R$ 7,74 bilhões.
- **Prova de fora:** a ata de 18/02/2026 (sequência 1003825) parte de 9.253.144.094.911 ON depois do grupamento de 75 para 1; vezes 75, fica a 0,0002% do FRE.
- `causa_antes` diz `sem_causa_na_rodada` porque a rodada deixou a linha vazia sem escrever a causa.
- `test_triagem_nao_descarta_a_azul_depois_da_conversao` roda a triagem com e sem a ata. A rodada definitiva deu esse valor, e as linhas de 02 a 04/2026 não mudaram.

## O que ficou como está

- **Sem mudança pela regra "Contar desde a entrega":** 000094 11/2018 (ata entregue em 18/12/2018), 017973 09/2012 (ata entregue em 03/10/2012) e 008672 02/2018 (a conversão das PN já está curada com vigência em 01/03/2018).
- **A FF3 lê melhor que o registro:** 020931 06/2012 (toda a tesouraria foi cancelada em 03/04/2012) e 03/2018 (o ITR de 31/03 traz 3.550.000 ações em tesouraria, e o registro para na ata do dia 5).
- **Dependem da regra da tesouraria mais recente, ainda em decisão, ou são arredondamento:** 020478, 020346, 023485, 024392, 002437 e 020702 09/2017 e 03/2018.
- **022500, 03 a 05/2012:** diferença de até 0,8%. O ITR 16847 traz 185.173.719 ações em 31/03, e as duas versões seguintes, 183.711.518. As atas que decidem (IPE 335561 e 337545) não estão guardadas.
- **016616:** nada limita a idade da tesouraria de 30/06/2020, que vale até 2026 sem marca na linha. As DFP de 2021 a 2025 confirmam que ela não mudou.

## Por que a tesouraria descartada cai na posição anterior

O descarte tira só a tesouraria do documento errado, e a regra geral escolhe então a posição boa mais próxima. A diferença para o número exato, na tabela, é de no máximo 0,07% do capital. Escrever o número exato exigiria curar um a um documentos que já não mudam o resultado.

## O que a rodada mostrou

As 110 linhas foram comparadas com a rodada definitiva da FF3 2.25 (commit e8307ebf). A quantidade e o valor bateram em 108. Nas outras duas a rodada está certa, e a conta foi corrigida no arquivo:

- **020931, 09/2012:** a conta descontava 3.262.400 ações em tesouraria, posição que só foi entregue em 17/10/2012. No fim de setembro a última conhecida era a de 1.457.800, a mesma de agosto. A circulação é de 107.349.756 ações, e o valor, de R$ 1.206,6 milhões.
- **022349, 11/2020:** a quantidade estava certa, e o preço da conta, não. Com o preço da rodada, R$ 69,45, o valor é de R$ 6.312,3 milhões.

## Como conferir na rodada

- Por estas curadorias só devem mudar as 110 linhas do arquivo. Outra linha que mude pede leitura.
- 022187: o registro dá 843.494.020 ações em 03/2023, sem as 4.582.762 do aumento de janeiro. O FRE 123246, entregue em 26/01/2023, já as traz, e elas entram (+0,6%).
- Os testes `test_e04_atos_dos_16_aumentos` (011762 e 022500) e `test_erro_provado_da_2_25_tem_os_valores_esperados` amarram os casos às curadorias.

## O que ficou para a segunda parte

008672, 020788, 000094, 017973, 020931, 020346, 020478, 023485, 024392, 020702 e 002437. Em 017973 09/2012 a ata só foi entregue em 03/10/2012, e em 000094 11/2018, em 18/12/2018: pela regra, as linhas não mudam. 019569 e 021636 são da camada da base.
