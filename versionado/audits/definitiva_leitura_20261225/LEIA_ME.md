# Leitura da rodada definitiva (25/12/2026)

O portão `pit_no_rewrite` aceitou 44.144 células reescritas da visão na data e recusou 288, em 42 companhias. Cada uma foi lida na linhagem das duas rodadas (rodada5 e rodada6), nos candidatos de conta do motor e nos documentos da CVM. O resultado está em `versionado/live/reescritas_lidas.json`: 146 células lidas, em 52 leituras; as outras 142 leem uma delas pela fórmula.

| O que mudou | Células lidas |
| --- | ---: |
| Troca entre o acumulado e a soma dos trimestres (com as taxas de imposto que leem a conta) | 75 |
| Sem conta que sirva a todas as linhas da DRE (com uma razão da dívida) | 30 |
| Base contábil sem prova na coluna do ano anterior | 13 |
| Linha restringida pelo valor adicionado | 10 |
| D&A e a dívida sobre o EBITDA que a lê | 12 |
| Contas que discordam | 4 |
| Receita do 1T20 da 025704, com o sinal corrigido | 2 |

`comparativo_sem_regra.csv`: as 45 linhas em que uma regra corrige um documento e outro documento do mesmo período repete o número publicado, sem regra (`docs/pesquisa/pendencias/contas_e_versoes.md`). Valores em reais.

Duas células passam como erro conhecido: a receita de doze meses da 010960 em 03/2016 (27.873 mil; o certo é 43.779). O EBIT da 019909 em 09/2024 não é troca de conta: junta o ano de 2023 publicado com os nove meses corrigidos, pela decisão "Manter o publicado". As leituras citam as regras novas da janela de 24 meses, sem rastrear qual delas age em cada célula.
