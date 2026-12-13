# E8: andamento (interrompido em 13/12/2026 por limite de uso)

Não é a entrega final: faltam casos_e8.csv, o erro provado calculado e o LEIA_ME. Estão aqui as linhas (`linhas_e8.csv`, scripts/e8_1), os pregões mensais da COTAHIST (`mensal_e8.csv`, scripts/e8_2; o sha dos zips em `zips_e8.json`) e o que já está achado em cada caso.

| caso | causa achada | prova |
|---|---|---|
| 004693 2021-01 (Oderich) | Mercado raso real. O preço 11,51 veio carregado de 08/12/2017; o primeiro negócio de ODER4 depois disso é de 22/01/2021, e o fracionário negociou a 150–190 em fev/2021 (R$ 1,75 mi). Sem evento no FRE nem no ESPECI. | sem erro de quantidade |
| 003549 2017-02 (Schlosser) | Preço carregado de 06/03/2012 (3,62); a negociação volta em 02/2017 a 0,40, com a companhia em RJ. A quantidade (480.000 ON + 480.000 PNA) bate com o estatuto de 25/11/2016 (IPE 539336, sha bec0d701…). | sem erro |
| 005983 2017-01 (Fiação São José) | **Erro de quantidade.** A linha usa 9.012 ON e 18.026 PN (FRE 2010/2011), que é o capital em R$ mil (27.038). O estatuto da AGO/E de 09/09/2011 (IPE 539439, entregue em 28/11/2016, sha 000aabff…; PDF escaneado, lido por imagem) dá 4.500.000 ON e 9.000.000 PN. Em 01/02/2017 foram negociadas 66.000 PN num só dia. Afeta 73 linhas mensais (2011-04 a 2017-04) e 7 de dezembro, em nenhuma das duas camadas do registro. Proposta a fazer: de 2011-09 em diante, depois = q × preço da linha; antes de 2011-09, NA com causa. | a calcular |
| 008605 2015 (MTIG) | Grupamento de 50:1 (AGE de 29/04/2015, FRE 2015 v3 52289; EG em 29/05/2015) aplicado no mês certo, na quantidade e no preço. A queda em 2015-12 é a regra de liquidez pondo a ON (sem pregão desde 15/09/2015) ao preço da PN. | sem erro |
| 019569 2025-06 a 10 (GOL) | **Erro de quantidade.** A RCA de 06/06/2025 (IPE 1387960, sha 6fde5204…) dá o aumento "integralmente realizado nesta data": 8.196.784.982.987 ON e 969.160.400.803 PN. O ITR 2T25 dos dados abertos (ID 151438, entregue em 15/08/2025; zip sha 6df2922b…) confirma, com 2.109 ON em tesouraria. A linha manteve 3,2 bi de ações até 2025-10. O FRE dos dados abertos é só o v11, de 02/03/2026, mas o ITR é anterior. Atenção: com o preço da linha, 2025-06 dá cerca de R$ 1,3 trilhão (0,142 × 9,17 tri); de 2025-07 a 10 dá R$ 47–60 bi, em linha com 2025-11. | a calcular |
| 021440 2023-03 (Veste) | **Falta no registro.** A P8 cobriu 2022-11 a 2023-02 e 2023-04, mas não 2023-03. Depois = 113.426.924 × 16,0, com o FRE ref 2022 v12 (RAD 123756, entregue em 2023-02-28), como na linha de 2023-04 da P8. | a calcular |
| 024961 2025-10 (Ambipar) | Queda real: a companhia está em RJ, com 297 mil negócios e R$ 934 mi no mês. A bonificação de 10:1 (FRE, 04/08/2025; EB em 08/2025) está aplicada. | sem erro |

Downloads desta parte em `C:/motor_execucoes/provas_e678_20261213` (registro_downloads.txt): GOL (RCA, aviso e FR de 2025), estatuto da Schlosser e estatuto da São José.
