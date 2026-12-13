# M3b no PC (13/12/2026): data da prova do erro provado, extrator revisto

- **Código:** `versionado/audits/fase_e_20261213/m3b_erro_provado_datas.py` no commit 5622566 (branch `claude/project-thread-fsu1j0` do público), num worktree em `C:/motor_execucoes/wt_fase_e`.
- **Execução:** `python -m marketdata conferir --esperar --teto 4 m3b_erro_provado_datas.py <worktree> <saida_pequena> <saida_grande>`. Esperou a vez da cadeia do C1. Pico de 0,98 GB.
- **Resumo impresso:** `m3b_resumo_impresso.txt`.

| arquivo | prova até o fim do mês | prova depois |
|---|---|---|
| `erro_provado.csv` (830) | 553 | 277 |
| `erro_provado_dezembro.csv` (18) | 2 | 16 |

- **Linhas:** 848, nenhuma sem data. Em 19 linhas algum número citado ficou sem data no índice (`ids_sem_data`); a data é a dos outros documentos. O índice dos números citados tem 1.573 entradas (`m3b_indice_citados.csv`).
- **Datas escritas no texto:** 619 linhas têm entrega escrita no texto (piso da data). 65 citam ato sem número.
- **Quanto depois** (as 293 posteriores): 1 mês 27; 2 a 3 meses 47; 4 a 6 meses 47; 7 a 12 meses 40; mais de 12 meses 132.
- **Por camada** (prova posterior): `correcao_v15_3` 127; `conferencia_t2` 75; p4b 12; p13 10; o 9; t1 9; q1 8; p7 7; p14 5; p3, p3b e p16 4 cada; correcao_v17, unica_A, o3 e p18 3 cada; correcao_auditoria e p3c 2 cada; correcao_bloco8, q2 e p11 1 cada.
- **Contra a M3:** a M3 dava 568 / 262 em `erro_provado.csv`; agora são 553 / 277, com 15 linhas a mais com prova posterior. A T1 aparece porque o extrator agora lê o FRE da tesouraria. Um número com mais de uma data agora usa a mais tardia da mesma companhia.
- **Arquivos:** `erro_provado_datas.csv`, no formato do pacote, com `sha_linha`; `m3b_detalhe.csv`; `m3b_indice_citados.csv`.
