# Erro provado que a FF3 2.25 ainda não lia, primeira parte (24/12/2026)

A comparação do registro de erro provado com a rodada final da FF3 2.25 (commit d91bc286) deixou 76 linhas de 21 companhias em que o registro tem documento melhor. Aqui estão oito companhias, as do pedido com prioridade. **Mudam 99 linhas, 92 mensais e 7 de formação:** as 48 da lista e outras 51 com a mesma causa. Nada foi baixado do RAD: as provas são dos arquivos abertos da CVM e dos PDFs já guardados.

`valores_esperados.csv` traz cada linha antes e depois. **A rodada ainda não foi feita:** o `depois` é a conta, e a prova é a rodada no computador. O preço é o da própria linha ou, na linha vazia, o do registro ou o da outra série da rodada. A `data_da_prova` posterior ao fim do mês marca a linha, como nas outras curadorias.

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
- **022500, 01/2016: o registro de erro provado está adiantado.** Ele dá R$ 442,1 milhões, com as 105.820.106 ações novas. A ata que as homologa é das 18h00 do último pregão de janeiro, e o fato relevante do mesmo dia marca o primeiro pregão delas para **02/02/2016**. Pela regra "Contar desde a entrega", vale a data escrita, e janeiro fica com 7.261.021 ações: R$ 28,4 milhões. Fevereiro não muda. O registro precisa da mesma correção, para as duas camadas dizerem o mesmo.

## Por que a tesouraria descartada cai na posição anterior

O descarte tira só a tesouraria do documento errado, e a regra geral escolhe então a posição boa mais próxima. A diferença para o número exato, na tabela, é de no máximo 0,07% do capital. Escrever o número exato exigiria curar um a um documentos que já não mudam o resultado.

## Como conferir na rodada

- Por estas curadorias só devem mudar as 99 linhas do arquivo. Outra linha que mude pede leitura.
- 022187: o registro dá 843.494.020 ações em 03/2023, sem as 4.582.762 do aumento de janeiro. O FRE 123246, entregue em 26/01/2023, já as traz, e elas entram (+0,6%).
- Os testes `test_e04_atos_dos_16_aumentos` (011762 e 022500) e `test_erro_provado_da_2_25_tem_os_valores_esperados` amarram os casos às curadorias.

## O que ficou para a segunda parte

008672, 020788, 000094, 017973, 020931, 020346, 020478, 023485, 024392, 020702 e 002437. Em 017973 09/2012 a ata só foi entregue em 03/10/2012, e em 000094 11/2018, em 18/12/2018: pela regra, as linhas não mudam. 019569 e 021636 são da camada da base.
