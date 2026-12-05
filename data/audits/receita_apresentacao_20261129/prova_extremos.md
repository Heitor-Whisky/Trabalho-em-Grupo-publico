# 5a: as três células extremas da simulação de 30/11/2026, pelos documentos

Simulação da trava das quebras na trilha da vivo_bloco7_1 (`simular_trava.py`, commit 17e5f6a): 231 TTMs somados cruzam uma quebra, 168 ganham a rota do acumulado e 63 ficam vazios. As três células de maior mudança foram conferidas nos ITR e DFP (consolidado, conta 3.01, R$ mil), no PC, em 30/11/2026.

| Célula | Soma de quatro trimestres | Rota do acumulado | O que os documentos sustentam | Exceção |
|---|---:|---:|---|---|
| BR_CVM_021180, 30/06/2024 | 21.310 | 114.227 | 114.227: anual 2023 de 115.384 + 1º semestre de 2024 de 57.154 − comparativo de 58.311 (ITR 2T24 v3). A soma usa dois trimestres errados nos ITRs: 3T23 (−2.473; o acumulado dá 27.593) e 2T24 (−31.426; o acumulado dá +31.425). É erro de preenchimento, não mudança de apresentação. | nenhuma: a regra já dá o valor certo |
| BR_CVM_004448, 31/03/2026 | 405 | −10.902 | 405: o ITR 1T25 traz 11.405, e o comparativo do ITR 1T26 repete esse número, mas o ITR 2T25 traz 196 no semestre e 98 no 2º trimestre, então o 1T25 foi 98; 398 + 105 − 98 = 405. | `keep_sum` |
| BR_CVM_003182, 31/03/2014 | 6.338 | −4.161 | nenhum dos dois: a receita mudou de base no 3T13 (1º semestre de 11.119 na base antiga e de 620 na nova). A soma mistura as bases. O acumulado combina o anual na base nova com o 1T13 na antiga (5.519, repetido no comparativo do ITR 1T14). O 1T13 na base nova não está em nenhum documento. | `empty` |

Documentos: ZIPs da CVM em `C:/motor_execucoes` e na pasta da auditoria no PC, com sha256 registrado (DFP 2013 e ITRs de 2013 e 2014 baixados em 30/11/2026 para a 003182).

# Células com diferença acima de 50% (30/11/2026)

As 37 células da simulação do commit 17e5f6a com a rota do acumulado e |rota ÷ soma − 1| > 50%, fora a 021180 em 30/06/2024, já decidida acima. Receita 3.01, R$ mil; escopo na tabela. Números das contas da CVM que a rodada lê, mais 25 formulários completos baixados do RAD e lidos nas demonstrações e notas (sha256 em `fontes.json`). Scripts, formulários e `conferencia.csv` estão no PC, em `data/audits/receita_apresentacao_20261129/conferencia_50pct_20261130/`, fora do git.

Resultado: **31 rotas certas, 4 aproximações (Hapvida) e 2 vazias**. Nenhum caso novo de `keep_sum`.

Nas 37, a conta fecha (anual + acumulado − comparativo), o comparativo é igual ao acumulado que o documento original daquele período traz, e os documentos foram entregues até a data do TTM. **As duas rotas erradas também passam nessa conferência**: ela não vê troca de base nem colunas trocadas. Por isso a leitura dos documentos decide.

## BR_CVM_003182, 30/09/2013: `empty`

- Documentos: DFP 2012 (25420), ITR 3T12 (22423), ITR 3T13 (32604), DFP 2013 (35717) e ITR 2T13 (30616), pelas contas da CVM. Os formulários não foram abertos.
- Rota: 23.052 (anual de 2012, base antiga) + 902 (nove meses de 2013, base nova) − 17.358 (nove meses de 2012, base antiga) = 6.596. Ela soma o 4T12 na base antiga (5.694) a nove meses na base nova.
- Soma: 5.694 + 5.519 + 5.600 + 282 = 17.095. Só o 3T13 está na base nova.
- O comparativo de 2012 na DFP 2013 continua na base antiga (23.052).
- Conclusão: o 4T12 na base nova não está em nenhum documento lido; nem a soma nem a rota.

## BR_CVM_022179 (individual), 30/09/2014: `empty`

- Documentos: DFP 2013 (35486) e ITR 3T13 (32486), pelas contas da CVM; ITR 3T14 (42296) e ITR 3T15 (51673), também abertos.
- O formulário do ITR 3T14 traz 24.882 no trimestre e 8.419 nos nove meses. Nas demonstrações e na nota do mesmo ITR, o trimestre é 8.419 e os nove meses, 24.882. O comparativo do ITR 3T15 repete essa ordem.
- Rota: 35.127 + 8.419 − 26.597 = 16.949, com o acumulado trocado. Soma: 8.530 + 7.696 + 12.563 + 24.882 = 53.671, com o trimestre trocado.
- As demonstrações sustentam 35.127 + 24.882 − 26.597 = **33.412**. Não é a soma nem a rota, e a exceção só permite manter a soma ou deixar vazio.
- Conclusão: vazio até existir uma ação que aceite um valor provado.

## Hapvida (BR_CVM_024392): 4 aproximações, sem exceção

Nos ITRs do 1º e do 2º trimestre, a conta 3.01 desconta a despesa de seguros (3.01.02); no 3º trimestre e no ano, não. Só o anual está na base bruta, que é o caso previsto na regra de 29/11/2026: a rota vale como aproximação, marcada. As subcontas 3.01.01 + 3.01.03 do mesmo ITR dão os dois acumulados na base bruta e medem o erro (R$ milhões). No 1º semestre de 2024 e de 2025, essa conta é igual aos nove meses menos o 3º trimestre.

| Data | Soma | Rota | Tudo na base bruta | Rota sobre a base bruta |
|---|---:|---:|---:|---:|
| 31/03/2025 | 17.051 | 29.062 | 29.563 | −1,7% |
| 30/06/2025 | 17.477 | 29.488 | 30.910 | −4,6% |
| 31/03/2026 | 18.067 | 31.500 | 31.849 | −1,1% |
| 30/06/2026 | 18.423 | 31.856 | 32.023 | −0,5% |

As outras duas datas (30/09/2025 e 30/09/2026) são exatas: as três partes são brutas.

## As 31 rotas certas

| Célula | Soma | Rota | Anual + acumulado − comparativo |
|---|---:|---:|---|
| 001686 (individual), 30/06/2013 | 6.302 | 10.300 | 9.483 + 4.328 − 3.511 |
| 001686 (individual), 30/09/2013 | 6.262 | 10.260 | 9.483 + 7.871 − 7.094 |
| 004448, 30/06/2025 | 11.699 | 392 | 398 + 196 − 202 |
| 004448, 30/09/2025 | 11.697 | 390 | 398 + 292 − 300 |
| 006815, 30/09/2015 | 4.238 | 8.622 | 8.342 + 6.446 − 6.166 |
| 006815, 31/03/2016 | 4.096 | 8.480 | 8.563 + 1.979 − 2.062 |
| 006815, 30/06/2016 | 4.096 | 8.278 | 8.563 + 4.052 − 4.337 |
| 006815, 30/09/2016 | 4.096 | 8.472 | 8.563 + 6.355 − 6.446 |
| 006815, 31/03/2017 | 3.716 | 8.092 | 8.337 + 1.734 − 1.979 |
| 006815, 30/06/2017 | 3.716 | 7.249 | 8.337 + 2.964 − 4.052 |
| 006815, 30/09/2017 | 3.716 | 5.709 | 8.337 + 3.727 − 6.355 |
| 006815, 31/03/2018 | 2.216 | 4.209 | 4.522 + 1.421 − 1.734 |
| 006815, 30/06/2018 | 2.216 | 4.031 | 4.522 + 2.473 − 2.964 |
| 006815, 30/09/2018 | 2.216 | 4.273 | 4.522 + 3.478 − 3.727 |
| 006815, 31/03/2019 | 2.187 | 4.244 | 4.530 + 1.135 − 1.421 |
| 006815, 30/06/2019 | 2.187 | 4.433 | 4.530 + 2.376 − 2.473 |
| 006815, 30/09/2019 | 2.187 | 4.781 | 4.530 + 3.729 − 3.478 |
| 006815, 31/03/2020 | 3.296 | 5.890 | 5.278 + 1.747 − 1.135 |
| 009989, 31/03/2014 | 46.648 | 83.786 | 115.915 + 21.456 − 53.585 |
| 011207 (individual), 31/03/2012 | 40.108 | 88.561 | 102.512 + 10.231 − 24.182 |
| 011207 (individual), 30/06/2012 | 45.548 | 70.715 | 102.512 + 15.673 − 47.470 |
| 015458, 30/06/2024 | 280.751 | 73.165 | 457.471 + 22.564 − 406.870 |
| 021180, 30/09/2024 | 56.968 | 119.819 | 115.384 + 90.339 − 85.904 |
| 021180, 31/03/2025 | 25.813 | 88.664 | 114.309 + 84 − 25.729 |
| 021393, 30/09/2016 | 107.196 | 403.205 | 50.529 + 395.672 − 42.996 |
| 021393, 31/03/2017 | 198.124 | 494.133 | 441.605 + 63.864 − 11.336 |
| 021393, 30/06/2017 | 218.432 | 514.441 | 441.605 + 118.183 − 45.347 |
| 022179 (individual), 31/03/2015 | 71.395 | 34.673 | 34.643 + 7.726 − 7.696 |
| 022179 (individual), 30/06/2015 | 65.989 | 30.398 | 34.643 + 14.883 − 19.128 |
| 024392, 30/09/2025 | 17.661.411 | 31.094.482 | 28.914.698 + 23.683.194 − 21.503.410 |
| 024392, 30/09/2026 | 18.821.685 | 32.422.354 | 31.577.240 + 24.528.308 − 23.683.194 |

| Companhia | Por que a soma erra e a rota vale |
|---|---|
| BR_CVM_001686 | O ITR traz zero na coluna do trimestre, e o acumulado sobe. As demonstrações do ITR 2T13 (30582) trazem 4.328 e 3.511. |
| BR_CVM_004448 | A soma inclui o 1T25 de 11.405, que o ITR 2T25 corrige para 98. Os comparativos de 2024 estão certos, ao contrário do comparativo usado em 31/03/2026. |
| BR_CVM_006815 | O ITR traz zero na coluna do trimestre, e o acumulado sobe. As demonstrações dos ITRs 3T15 (52608) e 2T19 (86655) confirmam os acumulados; as outras datas foram conferidas pelas contas da CVM lidas na rodada. |
| BR_CVM_009989 | Os ITRs 2T13 e 3T13 põem a receita bruta na conta 3.01; o anual e os 1T13 e 1T14 trazem a líquida. Pelos trimestres líquidos: 35.458 + 13.834 + 13.038 + 21.456 = 83.786. |
| BR_CVM_011207 | Os ITRs 2T11 e 3T11 trazem zero na coluna do trimestre. A nota do 3T11 (12833) traz 25.164, como o comparativo do ITR 3T12. |
| BR_CVM_015458 | A Cotrasa (caminhões) foi entregue aos acionistas em setembro de 2023. O ITR 3T23 a tira dos nove meses (93.935), mas o anual e o comparativo de 06/2023 a incluem; o comparativo bate com o ITR 2T23 linha a linha na nota de receita. |
| BR_CVM_021180 | A soma inclui o 2T24 de −31.426; pelo acumulado, ele é +31.425, e a soma corrigida dá o valor da rota. |
| BR_CVM_021393 | O laudo RBSE (314.689 na receita bruta) foi reconhecido em 30/09/2016 (ITR 3T16, nota 8). Os nove meses o incluem, e a coluna do 3T16 (54.316) fica 296.009 abaixo do acumulado menos o 1º semestre. As três janelas contêm o 3T16. |
| BR_CVM_022179 | 31/03/2015: anual e 1os trimestres sem troca de colunas. 30/06/2015: o 1º semestre de 2014 (19.128) está nas demonstrações do ITR 2T14 e no ITR 2T15, e o ITR 3T15 o confirma em um quadro (24.882 − 5.754); outro quadro do mesmo ITR traz 8.419 para o 3T14. |
| BR_CVM_024392 | Os dois acumulados e os anuais são brutos. |

# Valores comprovados pelos documentos (`proven_value`): pendentes, não aplicados (30/11/2026)

As 8 entradas estão em `conferencia_50pct_20261130/proven_value_pendente.json`. **Nada foi aplicado:** `data/live/quebras_excecoes.json` não mudou e depende da decisão do pesquisador. Parcelas em R$ mil; no arquivo, o valor vai em R$. Todos os `document_id` estão na tabela de documentos da vivo_bloco7_1, com a companhia certa. Em todas as células, `known_at` é a entrega do último documento usado e é igual ao `cutoff` e ao `knowledge_date` do `revenue_ttm` na trilha: nenhuma passa do corte. O leitor do commit 1bc1715 aceitou as 8 entradas numa pasta de teste; o motor não foi rodado.

Ao aplicar:
- **022179:** o `proven_value` substitui o `empty` de 30/09/2014. Com os dois, o leitor recusa o arquivo (exceção repetida).
- **Hapvida em 31/03 e 30/06/2024: a entrada não tem efeito.** O motor só lê a exceção quando há uma quebra detectada na janela, e a primeira da Hapvida é 30/09/2024. Essas duas células continuam com a soma errada.
- `proven_value` só entra quando a quebra é o único bloqueio da célula.

| Célula | Valor | Na trilha (soma) | `known_at` = `cutoff` = `knowledge_date` | Quebra na janela |
|---|---:|---:|---|---|
| 022179 (individual), 30/09/2014 | 33.412 | 53.671 | 12/11/2014 | 30/06 e 30/09/2014 |
| 024392, 31/03/2024 | 28.190.677 | 21.978.661 | 21/05/2024 | **nenhuma: sem efeito** |
| 024392, 30/06/2024 | 28.003.916 | 15.575.935 | 19/08/2024 | **nenhuma: sem efeito** |
| 024392, 30/09/2024 | 28.702.187 | 16.427.501 | 12/11/2024 | 30/09/2024 |
| 024392, 31/03/2025 | 29.563.066 | 17.051.051 | 12/05/2025 | 30/09/2024 |
| 024392, 30/06/2025 | 30.909.787 | 17.476.716 | 13/08/2025 | 30/09/2024 |
| 024392, 31/03/2026 | 31.848.921 | 18.066.696 | 11/05/2026 | 30/09/2025 |
| 024392, 30/06/2026 | 32.023.457 | 18.422.788 | 12/08/2026 | 30/09/2025 |

## As contas

| Célula | Parcela | Valor | Documento | Conta |
|---|---|---:|---|---|
| 022179, 30/09/2014 | Anual de 2013 | + 35.127 | DFP 2013 v2 (35486) | 3.01 |
| 022179, 30/09/2014 | 9 meses de 2014 | + 24.882 | ITR 3T14 (42296) | receita líquida das demonstrações e da nota; no formulário, a 3.01 traz esse número na coluna do trimestre |
| 022179, 30/09/2014 | 9 meses de 2013 | − 26.597 | ITR 3T14 (42296), comparativo | 3.01 |
| 022179, 30/09/2014 | **TTM** | **33.412** | | |
| 024392, 31/03/2024 | Anual de 2023 | + 27.769.790 | DFP 2023 v2 (137197) | 3.01 |
| 024392, 31/03/2024 | 1T24 | + 7.156.086 | ITR 1T24 v2 (137769) | 3.01.01 (6.979.905) + 3.01.03 (176.181) |
| 024392, 31/03/2024 | 1T23 | − 6.735.199 | ITR 1T24 v2 (137769), comparativo | 3.01.01 (6.495.598) + 3.01.03 (239.601) |
| 024392, 31/03/2024 | **TTM** | **28.190.677** | | |
| 024392, 30/06/2024 | Anual de 2023 | + 27.769.790 | DFP 2023 v2 (137197) | 3.01 |
| 024392, 30/06/2024 | 1º semestre de 2024 | + 13.769.980 | ITR 2T24 v2 (141282) | 3.01.01 (13.385.339) + 3.01.03 (384.641) |
| 024392, 30/06/2024 | 1º semestre de 2023 | − 13.535.854 | ITR 2T24 v2 (141282), comparativo | 3.01.01 (13.045.176) + 3.01.03 (490.678) |
| 024392, 30/06/2024 | **TTM** | **28.003.916** | | |
| 024392, 30/09/2024 | Anual de 2023 | + 27.769.790 | DFP 2023 v2 (137197) | 3.01 |
| 024392, 30/09/2024 | 9 meses de 2024 | + 21.503.410 | ITR 3T24 (142969) | 3.01 |
| 024392, 30/09/2024 | 9 meses de 2023 | − 20.571.013 | ITR 3T24 (142969), comparativo | 3.01 |
| 024392, 30/09/2024 | **TTM** | **28.702.187** | | |
| 024392, 31/03/2025 | Anual de 2024 | + 28.914.698 | DFP 2024 (145552) | 3.01 |
| 024392, 31/03/2025 | 1T25 | + 7.804.454 | ITR 1T25 (147408) | 3.01.01 (7.626.925) + 3.01.03 (177.529) |
| 024392, 31/03/2025 | 1T24 | − 7.156.086 | ITR 1T25 (147408), comparativo | 3.01.01 (6.979.905) + 3.01.03 (176.181) |
| 024392, 31/03/2025 | **TTM** | **29.563.066** | | |
| 024392, 30/06/2025 | Anual de 2024 | + 28.914.698 | DFP 2024 (145552) | 3.01 |
| 024392, 30/06/2025 | 1º semestre de 2025 | + 15.765.069 | ITR 2T25 (151160) | 3.01.01 (15.402.805) + 3.01.03 (362.264) |
| 024392, 30/06/2025 | 1º semestre de 2024 | − 13.769.980 | ITR 2T25 (151160), comparativo | 3.01.01 (13.385.339) + 3.01.03 (384.641) |
| 024392, 30/06/2025 | **TTM** | **30.909.787** | | |
| 024392, 31/03/2026 | Anual de 2025 | + 31.577.240 | DFP 2025 (155457) | 3.01 |
| 024392, 31/03/2026 | 1T26 | + 8.076.135 | ITR 1T26 (157076) | 3.01.01 (7.914.493) + 3.01.03 (161.642) |
| 024392, 31/03/2026 | 1T25 | − 7.804.454 | ITR 1T26 (157076), comparativo | 3.01.01 (7.626.925) + 3.01.03 (177.529) |
| 024392, 31/03/2026 | **TTM** | **31.848.921** | | |
| 024392, 30/06/2026 | Anual de 2025 | + 31.577.240 | DFP 2025 (155457) | 3.01 |
| 024392, 30/06/2026 | 1º semestre de 2026 | + 16.211.286 | ITR 2T26 (160544) | 3.01.01 (15.831.055) + 3.01.03 (380.231) |
| 024392, 30/06/2026 | 1º semestre de 2025 | − 15.765.069 | ITR 2T26 (160544), comparativo | 3.01.01 (15.402.805) + 3.01.03 (362.264) |
| 024392, 30/06/2026 | **TTM** | **32.023.457** | | |

## Hapvida em 2024: por que o anual é o da DFP 2023 v2

- A receita anual de 2023 tem três valores: 27.383.408 na DFP v1 (28/03/2024, CPC 11), **27.769.790 na DFP v2 (13/05/2024, CPC 50)** e 27.949.573 no comparativo da DFP 2024 (19/03/2025). Os cortes das três células são de 21/05, 19/08 e 12/11/2024: só a v2 está na base do CPC 50 e já era conhecida.
- Base: a nota 2.4 da DFP v2 adota o CPC 50 desde 01/01/2023. Os ITRs 2T24 e 3T24 (nota 2.3 no 3T24) dizem que 2023 foi reapresentado "em bases consistentes" com a DFP emitida em 13/05/2024. O ITR 1T24 v2 (nota 2.4) também diz que adotou o CPC 50, mas não usa essa frase: em 31/03/2024, a prova da base é menos direta.
- Os 179.783 de diferença para a DFP 2024 (27.949.573 − 27.769.790) são retificação de erro (nota 2.6, item f), divulgada depois dos três cortes. O valor comprovado é o conhecido na data. A nota não divide a correção por trimestre, e ela não entra aqui: numa visão reapresentada, o valor pode ser outro.
- Os componentes de 2024, 2025 e 2026 tirados dos ITRs e as parcelas da DFP 2023 v2 aparecem também no texto dos formulários completos. O anual de 2025 (DFP 155457) vem só dos dados abertos. Na 022179, o anual de 2013 vem das contas da CVM lidas na rodada.
