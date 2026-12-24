# Aumentos com ata já entregue: as linhas que ficam sem ato

`linhas_sem_ato.csv` traz as 77 linhas mensais com a marca `movimento_sem_documento_razao` de 1% ou mais que não ganharam ato curado, e a causa de cada uma. As outras das 360 medidas foram curadas ou já estavam certas (ver `docs/pesquisa/pendencias/ff3_2_25_alertas.md`).

| Causa | Linhas | Efeito |
|---|---:|---|
| `so_aprovacao` | 39 | O aumento estava aprovado, com prazo de subscrição. As ações ainda não existiam: a linha está certa. |
| `ato_depois_do_mes` | 27 | O ato foi entregue, ou as ações foram creditadas, depois do fim do mês: a linha está certa. |
| `ja_contado` | 3 | A quantidade já está na linha. |
| `sem_quantidade_no_ato` | 5 | Nenhum ato do mês prova a quantidade. A linha fica com o valor e a marca. |
| `outra` | 3 | Caso escrito na nota. |

Acima de 20% de diferença, a linha com a marca fica sem valor, pela regra já em uso. Só a 021881 de 04/2023 (`sem_quantidade_no_ato`) está nesse caso: o Fato Relevante que conclui a operação não escreve quantas ações o Fleury emitiu.

Em 24/12/2026 foram lidos os 13 atos que o RAD tinha recusado à nuvem (baixados no computador do pesquisador): sete linhas ganharam ato (009415, 013412 duas vezes, 018597, 019445, 020931 e 023310), e as outras cinco tiveram a causa escrita.

Nas causas `ato_depois_do_mes`, a data vem do índice de documentos da CVM; o texto do ato nem sempre foi lido.
