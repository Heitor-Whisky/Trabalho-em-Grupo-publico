# Remoção do staging da rodada contábil v11 (04/10/2026)

Regra do pesquisador para `C:\motor_execucoes`: a pasta é só de staging. Roda-se lá, copiam-se as saídas finais para o projeto, confere-se a cópia pelo sha256, reapontam-se os registros e só então a pasta é apagada, com registro aqui.

| Passo | Resultado |
|---|---|
| Rodada | `executar_amostra.sh v11 atual 4 4` (PIT, reapresentada e ICPC 09 das 368 companhias), de 15:09 a 19:13, sem erro ([execucao_v11.log](../../audits/v11_20261004/execucao_v11.log)) |
| Lacunas finais do PIT | contra a v10g, gravadas no staging antes da cópia ([lacunas_pit_v11_final.json](../../audits/v11_20261004/lacunas_pit_v11_final.json)) |
| Cópia | [conferir_copia.py](../../audits/v11_20261004/conferir_copia.py): 1.896 arquivos, 13,2 GB, todos com o mesmo sha256 nos dois lados ([copia_para_o_projeto.json](../../audits/v11_20261004/copia_para_o_projeto.json)) |
| Reapontamento | `data/audits/desempenho_20261003/locais.json`: `v11` passa a `data/audits/v11_20261004`; a entrada `v11_piloto` sai; a configuração das lacunas finais aponta para as partições copiadas |
| Remoção | [remover_staging.py](remover_staging.py): `C:/motor_execucoes/v11_20261004` (4.210 arquivos, 26,6 GB) e `C:/motor_execucoes/v11_piloto` (181 arquivos, 0,8 GB). Sem junções nem links, sem erros. Lista em [removidos.csv](removidos.csv) e totais em [resumo.json](resumo.json); a simulação está em `*_simulacao.*` |

Ficaram de fora da cópia, como na v10f e na v10g, só as saídas por etapa da regeneração (basic, legacy, current), o painel longo intermediário, a projeção das companhias novas e a conferência de 2011-2025: todas se refazem pelo código a partir dos insumos de `data/audits/v11_20261004`. O resultado do piloto ficou em [piloto_filtrado_pit_bruto.json](../../audits/v11_20261004/piloto_filtrado_pit_bruto.json).
