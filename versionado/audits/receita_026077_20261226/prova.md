# Receita de doze meses da 026077: prova por célula (26/12/2026)

Achada na revisão do PR 252. Consolidado, conta 3.01, R$ mil. Fonte: tabelas liberadas dos documentos da CVM.

## A companhia trocou de apresentação três vezes

| Janela | Apresentação A | Apresentação B | Apresentação C |
|---|---|---|---|
| 2023 | 53.988 (DFP 135444) | | |
| 1T24 | 11.386 (ITR 137629) | 6.775 (14.356 menos 7.581, ITR 151186) | |
| 2T24 | 13.070 (ITR 141184) | 7.581 (ITR 151186) | |
| 3T24 | 10.737 (ITR 143110) | 5.704 (ITR 153231) | |
| 2024 | 44.015 (DFP 145609) | 23.868 (DFP 155872) | |
| 1T25 | 8.929 (ITR 147678) | 3.758 (10.892 menos 7.134, ITR 151186) | 7.129 (19.468 menos 12.339, ITR 160719) |
| 2T25 | | 7.134 (ITR 151186) | 12.339 (ITR 160719) |
| 3T25 | | 6.527 (ITR 153231) | 10.888 (ITR 162477) |
| 2025 | | 22.335 (DFP 155872) | nenhum documento |
| 1T26 | | nenhum documento | 6.977 (ITR 157491; 15.047 menos 8.070, ITR 160719) |

- B começa no ITR 2T25: o acumulado de seis meses menos o trimestre não dá o 1T25 entregue antes.
- C começa em 2026: o comparativo de nove meses de 2025 (30.356, ITR 162477) é maior que o ano inteiro de 2025 na DFP (22.335).
- O comparativo do ITR 1T26 (157491) repete os 8.929 da apresentação A.
- A nota explicativa não foi lida: o RAD recusa a nuvem.

## Decisão por célula

Regra do pesquisador de 29/11/2026 (5a): os doze meses que cruzam uma troca de apresentação usam a rota provada ou ficam vazios.

| Data | Visão na data | Reapresentada |
|---|---|---|
| 06/2024 | 50.274 fica: tudo na A (`keep_sum`) | 44.785 sai: 2T24 na B, o resto na A |
| 09/2024 | 48.598 fica: tudo na A (`keep_sum`) | 38.076 sai: 2T24 e 3T24 na B, o resto na A |
| 12/2024 | 44.015, o ano publicado | 23.868, o ano publicado |
| 03/2025 | 41.558 fica: 13.070 + 10.737 + 8.822 + 8.929, tudo na A (`keep_sum`) | 21.411 sai: ano de 2024 na B, 1T24 e 1T25 na A |
| 06/2025 | 35.622 sai: só o 2T25 na B | 30.780 sai |
| 09/2025 | já vazia | já vazia |
| 12/2025 | 22.335, o ano publicado | 22.335, o ano publicado |
| 03/2026 | 25.554 (soma) e 20.383 (acumulado) saem: 2025 na B, 1T26 na C | 22.183 sai |
| 06/2026 | 26.490 sai | 17.914 sai |
| 09/2026 | 26.900 sai | 13.963 sai |

## O que mudou no código

A exceção `empty` só valia quando o motor deixava a célula sem valor. Em 06/2025 e 06/2026 ele já tinha uma soma própria, que mistura as apresentações, e ela ficava. Agora a célula que a pessoa leu e mandou esvaziar perde também esse valor, que fica guardado no cálculo (`withdrawn_by_person`). Na exceção de uma visão só, a outra visão só perde o valor do motor quando a entrada diz `outra_visao: vazia`. Sem isso, a 024392 perderia três valores reapresentados de 2024 que ninguém desmentiu.

Conferido no motor, só com a 026077, nas duas visões: mudam a receita de doze meses das datas da tabela, as margens e o giro do ativo que a leem, e nada mais. O EBIT, o lucro e a receita do trimestre ficam iguais. A data de 09/2026 não está nos dados da nuvem e se confere na rodada.

## O que fica em aberto

- O 4T25 da receita reapresentada (-8.021) subtrai os nove meses da C do ano da B, e a exceção só vale para doze meses. Não é caso único: no painel de 25/12, 61 trimestres de receita na data e 84 na reapresentada são negativos. Tratar só a 026077 seria uma regra para uma companhia. Está em `docs/pesquisa/pendencias/dre_acumulado_e_trimestres.md`.
- A coluna do ano anterior (`revenue_ttm_prior_year_at_current_cutoff`) da reapresentada continua com 44.785 em 06/2025 e 30.780 em 06/2026: sai de outra conta do motor, que a exceção não alcança. A receita do próprio ano fica vazia nas duas datas, e o crescimento não é calculado com ela.
- O EBIT e o lucro antes do imposto cruzam as mesmas trocas. A trava só lê a receita. Em 03/2026 a diferença entre as duas contas é de 0,3%.
