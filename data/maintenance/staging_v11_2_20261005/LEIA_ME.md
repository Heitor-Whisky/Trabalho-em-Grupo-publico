# Remoção do staging da rodada contábil v11.2 (06/10/2026)

Regra do pesquisador para `C:\motor_execucoes`: a pasta é só de staging. Roda-se lá, copiam-se as saídas finais para o projeto, confere-se a cópia pelo sha256, reapontam-se os registros e só então a pasta é apagada, com registro aqui.

| Passo | Resultado |
|---|---|
| Rodada | PIT, reapresentada e ICPC 09 das 369 companhias (as 368 da v11 e a Smiles S.A.), com o vigia de memória (piso de 4 GB). Três interrupções do vigia, retomadas pelos pontos de controle; a tentativa seguinte, com 3 processos de regeneração, terminou de 22:31 a 00:27 ([rodar_ate_o_fim.log](../../audits/v11_2_20261005/rodar_ate_o_fim.log)) |
| Lacunas finais do PIT | contra a v11, gravadas no staging antes da cópia ([lacunas_pit_v11_2_final.json](../../audits/v11_2_20261005/lacunas_pit_v11_2_final.json)) |
| Trava das 368 | [conferir_368.py](../../audits/v11_2_20261005/conferir_368.py): as 368 da v11 idênticas partição a partição nos cinco conjuntos, antes da cópia ([conferencia_368.json](../../audits/v11_2_20261005/conferencia_368.json)) |
| Cópia | [conferir_copia.py](../../audits/v11_2_20261005/conferir_copia.py): 1.901 arquivos, 13,2 GB, todos com o mesmo sha256 nos dois lados ([copia_para_o_projeto.json](../../audits/v11_2_20261005/copia_para_o_projeto.json)) |
| Reapontamento | `data/audits/desempenho_20261003/locais.json`: entrada `v11_2` para `data/audits/v11_2_20261005`; a configuração das lacunas finais aponta para as partições copiadas |
| Remoção | [remover_staging.py](remover_staging.py): `C:/motor_execucoes/v11_2_20261005` (4.181 arquivos, 26,6 GB) e `C:/motor_execucoes/v11_2_piloto` (115 arquivos, 0,3 GB). Sem junções nem links, sem erros. Lista em [removidos.csv](removidos.csv) e totais em [resumo.json](resumo.json) (4.296 arquivos, 27,0 GB) |

Ficaram de fora da cópia, como na v10f, na v10g e na v11, só as saídas por etapa da regeneração (basic, legacy, current), o painel longo intermediário, a projeção das companhias novas e a conferência de 2011-2025: todas se refazem pelo código a partir dos insumos de `data/audits/v11_2_20261005`. O painel longo com a linhagem usado pela formação (`pit/reintegrado/analytical_long.parquet`) foi copiado.
