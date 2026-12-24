# As atas dos 16 aumentos já homologados (24/12/2026)

As 16 linhas mensais da FF3 2.25 que ainda usavam a quantidade antiga ([medição](../quantidade_linha_do_tempo_20261224/LEIA_ME.md)) tiveram o ato lido. Os documentos foram baixados do RAD no computador do pesquisador. **Onze linhas se corrigem e cinco ficam como estão.** Nenhuma é de formação.

`valores_esperados.csv` traz, para cada uma das 16, a quantidade e o valor antes (rodada final no commit d91bc286) e depois, e o motivo. **A rodada definitiva (commit e8307ebf) deu as 16 linhas como esperado;** o `depois` é a conta feita antes dela. O valor documental é o de antes vezes a razão das quantidades; na 012653 ele fica vazio, porque depende do preço das duas espécies (a rodada deu R$ 20,26 bilhões), e na 020257 a linha não o tem nem antes.

## A regra, igual para todas

As ações novas contam a partir da primeira destas datas que o ato permitir (decisão de 13/12/2026, "Contar desde a entrega"):

1. o primeiro pregão escrito;
2. a liquidação ou o crédito das ações, se o documento o escreve; com prazo ("em até três dias úteis"), o último dia do prazo;
3. sem nenhuma das duas, a entrega do ato que homologa ou verifica o aumento. O ato que diz que as ações ainda serão pagas não serve como entrega: vale a data da emissão ou da liquidação em outro documento.

A linha só muda se essa data cai até o último pregão do mês e se a quantidade está escrita em documento já entregue até lá.

## As cinco que ficam como estão

| Linha | Por quê |
| --- | --- |
| 017434 (Longdis), 2016-04 | A ata homologa o aumento, mas não escreve quantidade. O número (575.184 ON, total de 4.624.892) só aparece no FRE 56262, entregue em 12/05/2016, depois do fim do mês. A proposta da administração de 26/04/2016 (IPE 512195) deve trazê-lo a tempo, e falta lê-la |
| 019739 (Localiza), 2019-01 | A ata fixa o preço da oferta e homologa no mesmo ato, mas diz que as ações ainda "deverão ser subscritas e integralizadas à vista"; o FRE data a emissão em 04/02/2019 |
| 022608 (Pague Menos), 2024-03 | Crédito em até três dias úteis de 27/03/2024: até 02/04, depois do último pregão (28/03) |
| 025682 (CM Hospitalar), 2026-10 | Ata do último pregão do mês, com crédito em até três dias úteis: até novembro |
| 025747 (Infracommerce), 2026-04 | Crédito em até três dias úteis de 29/04/2026: até 05/05. O FRE 157115 traz 30/04/2026 como data do capital novo, mas esse campo é o da aprovação, e não o do crédito |

## O que merece atenção na revisão

- **021431 (Hypera), 2026-03.** A ata é das 17:00 do último pregão. Ela diz que o escriturador e a Central Depositária da B3 já tinham feito a parte deles e que as ações estavam integralizadas, e não dá data de crédito nem de negociação. Como estão pagas, vale a regra 3: conta em 31/03. O ITR de 31/03/2026 traz o mesmo total.
- **Estreias na bolsa.** Segundo a revisão independente, 022780, 023140 e 022187 estrearam na B3 com as ações da oferta em 27/04/2012, 29/04/2013 e 25/10/2010, dentro do mês de cada linha: a regra 1 daria o mesmo resultado.
- **022780 (Unicasa), 2012-04.** O ato é a verificação de que todas as ações foram subscritas; a homologação formal é de 30/05/2012. O FRE usado na linha é de 26/04, entre a aprovação (25/04) e a entrega da ata (27/04), e a companhia não tem documento anterior. Por isso a linha entra como `substitui`, com a mesma quantidade do FRE e a data da ata.
- **021300 (Aliansce), 2016-10.** Também `substitui` com a mesma quantidade: o FRE data o aumento em 01/11/2016, um dia depois da ata que o homologa.
- **020257 (Taesa), 2012-07, PN.** O FRE informa 48.000.000, mas a conta por valor e preço o reduzia a 16.000.000. Vale a ata.
- **019305 (Biomm), 2025-08.** O FRE de 29/08/2025 (151684) ainda traz o quadro de antes da homologação. Ele foi para `descartes_curados_2_25.csv`, com a ata como prova, só para as emitidas.
- **022187 (HRT), 2010-10.** A ata não escreve o total. O campo `total_depois_especie` é a soma do FRE 3377 com a ata, e está dito no trecho. Sem ele, a linha de 2010-11 contaria o aumento duas vezes.

## Como conferir na rodada

- Contra a `rodada_final_d91bc286`, por causa destas curadorias só devem mudar as 11 linhas com `muda` = sim, e nenhuma de formação. Outra linha que mude pede leitura.
- A outra série de valor de mercado da mesma saída (`mktcap_serie_v2`) já dava o valor de depois em três: igual em 022780 e 023140 e a 0,01% em 021431. Nas demais ela segue a quantidade antiga ou outra conta, e não confirma nem desmente.
- O teste `test_e04_atos_dos_16_aumentos` passa os 11 casos pelas funções do motor, com a âncora de cada linha. Em 012653, 022187, 022780 e 023140 ele confere também que o mês seguinte não conta o aumento duas vezes.
