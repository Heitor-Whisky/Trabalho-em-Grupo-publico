# Leitura da rodada definitiva (25/12/2026)

O portão `pit_no_rewrite` aceitou 44.144 células reescritas da visão na data e recusou 288, em 42 companhias. Cada uma foi lida na linhagem das duas rodadas (rodada5 e rodada6), nos candidatos de conta do motor e nos documentos da CVM. O resultado está em `versionado/live/reescritas_lidas.json`: 146 células lidas, em 51 leituras; as outras 142 leem uma delas pela fórmula.

| O que mudou | Células lidas |
| --- | ---: |
| Troca entre o acumulado e a soma dos trimestres (com as taxas de imposto que leem a conta) | 75 |
| Sem conta que sirva a todas as linhas da DRE (com uma razão da dívida) | 30 |
| Base contábil sem prova na coluna do ano anterior | 13 |
| Linha restringida pelo valor adicionado | 10 |
| D&A e a dívida sobre o EBITDA que a lê | 12 |
| Contas que discordam | 4 |
| Receita do 1T20 da 025704, com o sinal corrigido | 2 |

`comparativo_sem_regra.csv`: as 48 linhas em que uma regra corrige um documento e outro documento do mesmo período repete o número publicado, sem regra (`docs/pesquisa/pendencias/contas_e_versoes.md`). Valores em reais.
