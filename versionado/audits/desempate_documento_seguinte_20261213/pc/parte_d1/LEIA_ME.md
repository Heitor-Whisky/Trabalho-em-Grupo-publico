# D1 no PC (13/12/2026): prova do desempate pelo documento seguinte contra o m1b

- **Código:** `prova_m1b.py` do branch `claude/project-thread-ey62gg` do público, commit 8da9623b, num worktree em `C:/motor_execucoes/wt_desempate`.
- **Entradas:**
  - trilha `C:/motor_execucoes/vivo_rodada5`;
  - extração `C:/motor_execucoes/fase_e_20261213/extracao`;
  - o m1b grande (`C:/motor_execucoes/fase_e_20261213/m1b/m1b_desempate_celulas.csv`);
  - documentos da própria rodada (`vivo_rodada5/insumos/documents_v16.parquet` e `documents_v16_reapresentado.parquet`).
- **Catálogo da v17:** `curated_rules_first` pede o catálogo `data/audits/v17_20261030/documentary_control_rules_v8.json`. Ele só existe no `data/` do checkout principal, então copiei para o `data/` do worktree (sha256 a822325d…, fora do git).
- **Execução:** `python -m marketdata conferir --esperar --teto 4`, pico de 2,13 GB, 15 s (registro em `conferencias.jsonl`). A saída impressa está em `prova_m1b_saida_impressa.txt`.

**Trava:** 135.808 janelas com testemunha (302.499 linhas). Delas, 14.650 linhas têm testemunha que discorda, em 6.625 listas, com 20.902 documentos. Versão `conflito_rotas_desempate_20261213`.

**Regra contra o m1b** (visão reapresentada, 3.414 células nas duas medições): `soma_regra` 480, contra `soma_m1b` 505.

| veredito da regra | células |
|---|---|
| no_disagreeing_witness | 2.512 |
| quarter_sum | 480 |
| neither | 239 |
| same_document_as_quarter_sum | 135 |
| other_leg_unconfirmed | 44 |
| accumulated | 4 |

- **A2** (`other_leg_unconfirmed` onde o m1b deu soma): 32, o número da revisão.
- **A3** (`same_document_*` onde o m1b deu soma): 0. A revisão estimava até 90. O m1b já separava essas testemunhas como `mesmo_documento_de_Q` (120 delas viram `same_document_as_quarter_sum`).
- **M1** (`soma_com_outra_causa_dura`): 0.
- **505 − 32 = 473** células em que os dois dão soma. A regra soma mais 7 células que o m1b não deu como soma.

**As 7 divergências fora das três causas** (`prova_m1b_divergencias.csv`, que traz também as 32 da A2):

| célula | m1b | regra | causa |
|---|---|---|---|
| 010960 2020-03 `profit_before_tax_ttm` e `net_income_total_ttm` | reconstrucao_divergente | quarter_sum | o m1b não conseguiu refazer A com as linhas das tabelas de contas, e o valor que ele leu na testemunha tem o sinal trocado (+2,16 mi contra −2,19 mi); a regra lê as rotas gravadas no cálculo da célula, e a testemunha (ITR 2019-06) bate com a soma |
| 003549 2021-03 e 2022-03 `revenue_ttm` e `round7__revenue_ttm` | reconstrucao_divergente | quarter_sum | escala (a célula corrigiu a unidade, a tabela de contas não); a testemunha e o lado da soma são 0, de uma companhia com receita de R$ 11 a 34 mil |
| 009539 2022-09 `net_income_total_ttm` | nenhum | quarter_sum | exercício que não fecha em dezembro (a testemunha é um ITR de 31/12/2021): o m1b separa os trimestres pelo ano civil e erra o lado da soma; a regra usa o exercício da companhia |

**Q1, questão de método** (`prova_q1_metodo.csv`), nas 480 células `quarter_sum`:
- **Anual anterior:** vem da DFP da própria data em 49 células e do comparativo de uma DFP posterior em 431.
- **Yp:** nunca vem do ITR da própria data (0 de 480); vem sempre do comparativo do ITR do ano seguinte.
- **Linha original do período contra a testemunha** (a 5%): bate em 110 células e não bate em 364; 6 ficam sem a linha. Dá o mesmo na primeira e na última versão do ITR original.

**Arquivos:** `prova_m1b_resumo.json`, `prova_m1b_cruzamento.csv`, `prova_m1b_divergencias.csv`, `prova_q1_metodo.csv` e `prova_m1b_celulas.csv` (1,4 MB).
