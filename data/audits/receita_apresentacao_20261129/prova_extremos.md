# 5a: as três células extremas da simulação de 30/11/2026, pelos documentos

Simulação da trava das quebras na trilha da vivo_bloco7_1 (`simular_trava.py`, commit 17e5f6a): 231 TTMs somados cruzam uma quebra, 168 ganham a rota do acumulado e 63 ficam vazios. As três células de maior mudança foram conferidas nos ITR e DFP (consolidado, conta 3.01, R$ mil), no PC, em 30/11/2026.

| Célula | Soma de quatro trimestres | Rota do acumulado | O que os documentos sustentam | Exceção |
|---|---:|---:|---|---|
| BR_CVM_021180, 30/06/2024 | 21.310 | 114.227 | 114.227: anual 2023 de 115.384 + 1º semestre de 2024 de 57.154 − comparativo de 58.311 (ITR 2T24 v3). A soma usa dois trimestres errados nos ITRs: 3T23 (−2.473; o acumulado dá 27.593) e 2T24 (−31.426; o acumulado dá +31.425). É erro de preenchimento, não mudança de apresentação. | nenhuma: a regra já dá o valor certo |
| BR_CVM_004448, 31/03/2026 | 405 | −10.902 | 405: o ITR 1T25 traz 11.405, e o comparativo do ITR 1T26 repete esse número, mas o ITR 2T25 traz 196 no semestre e 98 no 2º trimestre, então o 1T25 foi 98; 398 + 105 − 98 = 405. | `keep_sum` |
| BR_CVM_003182, 31/03/2014 | 6.338 | −4.161 | nenhum dos dois: a receita mudou de base no 3T13 (1º semestre de 11.119 na base antiga e de 620 na nova). A soma mistura as bases. O acumulado combina o anual na base nova com o 1T13 na antiga (5.519, repetido no comparativo do ITR 1T14). O 1T13 na base nova não está em nenhum documento. | `empty` |

Documentos: ZIPs da CVM em `C:/motor_execucoes` e na pasta da auditoria no PC, com sha256 registrado (DFP 2013 e ITRs de 2013 e 2014 baixados em 30/11/2026 para a 003182).
