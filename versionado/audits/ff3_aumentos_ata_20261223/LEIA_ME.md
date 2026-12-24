# Aumentos com ata já entregue: as linhas que ficam sem ato

`linhas_sem_ato.csv` traz as 84 linhas mensais com a marca `movimento_sem_documento_razao` de 1% ou mais que não ganharam ato curado, e a causa de cada uma. As outras das 360 medidas foram curadas ou já estavam certas (ver `docs/pesquisa/pendencias/ff3_2_25_alertas.md`).

| Causa | Linhas | Efeito |
|---|---:|---|
| `so_aprovacao` | 36 | O aumento estava aprovado, com prazo de subscrição. As ações ainda não existiam: a linha está certa. |
| `ato_depois_do_mes` | 27 | O ato foi entregue, ou as ações foram creditadas, depois do fim do mês: a linha está certa. |
| `ja_contado` | 2 | A quantidade já está na linha. |
| `falta_ler` | 12 | Há ato no mês, e o RAD recusou a leitura pela nuvem. A linha fica com o valor e a marca. |
| `sem_quantidade_no_ato` | 4 | Nenhum ato do mês prova a quantidade. A linha fica com o valor e a marca. |
| `outra` | 3 | Caso escrito na nota. |

Acima de 20% de diferença, a linha com a marca fica sem valor, pela regra já em uso. Só a 021881 de 04/2023 (`falta_ler`) está nesse caso entre as que faltam ler.

Nas causas `ato_depois_do_mes`, a data vem do índice de documentos da CVM; o texto do ato nem sempre foi lido.
