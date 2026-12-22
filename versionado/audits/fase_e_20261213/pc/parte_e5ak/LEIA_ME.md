# E5ak: prova do PR 139 contra a E5ai

## Como rodou

- **Duas rodadas na mesma saída** `C:/motor_execucoes/ff3_pacote_v2_25_e5ak`, com a config da E5ai e só a saída trocada (`scripts/v2_25_pacote_pc_e5ak.json`). As duas foram sob a trava, sem nenhuma chave nova.
- **Primeira rodada, no head c0c5c9ee** (`scripts/sob_trava_e5ak.py`, das 06:44 às 07:17 UTC de 22/12):
  - copiou a _e5ai e rodou `cadeia --so-registrar --desde v2_06_acoes`;
  - a camada (v2_06 e v2_07), eB2, eA2, eA4, eA5 e e01 rodaram neste head;
  - o e02 parou com código 1, depois de 1.905 s (`logs/e5ak_cadeia.log`). As linhas 33 e 34 de `versionado/insumos/ff3/descartes_curados_2_25.csv` tinham 13 e 14 campos contra 11, porque o trecho estava sem aspas e tinha vírgulas;
  - o e02 parou antes de gravar: as tabelas dele na _e5ak continuavam iguais às da _e5ai (`saidas_parcial/e5ak_arquivos.csv`).
- **Segunda rodada, no head bfd849ab** (`scripts/sob_trava_e5ak2.py`, das 07:25 às 07:42 UTC):
  - `git diff --stat c0c5c9ee bfd849ab` mostra só `descartes_curados_2_25.csv` e `tests/test_ff3_pacote.py`;
  - antes de pegar a trava, li os 5 CSV de `versionado/insumos/ff3` com o csv do python: todos têm o mesmo número de campos do cabeçalho;
  - rodou `cadeia --desde e02_documentos_acoes`: e02 em 897 s, e03, e05 e e04 em 78 s, todos com código 0 (`logs/e5ak2_cadeia.log`).
  - Depois rodou `conferir` e `linhas`:
    - `conferir` contra a 2.24: 52 tabelas iguais, 31 diferentes, 9 só no pacote, `tudo_ok` falso. É o mesmo resultado da E5ai.
    - `linhas`: 909.467 linhas diferentes da 2.24, contra 987.055 na E5ai. A conta está no fim deste arquivo.
- **Resumo:** a camada rodou no c0c5c9ee e as etapas do e02 em diante no bfd849ab. O código da camada e das etapas é o mesmo nos dois heads.
- **Comparações:** `scripts/e5ak_comparar.py`, `e5ak_011592.py` e `e5ak_base_mestre.py`, pelo `conferir`. As saídas finais estão em `saidas/`; as da rodada parada, em `saidas_parcial/`.

## 1. capitalizacao_documental (64.715 linhas nas duas)

- **Colunas novas:** `n_eventos_repetidos_tes_ON` e `n_eventos_repetidos_tes_PN`.
- **Linhas que mudam:** 69 (company, mês, finalidade). Estão em `saidas/e5ak_linhas_que_mudam.csv`, com documento antes, depois e seguinte; célula a célula, em `saidas/e5ak_celulas_que_mudam.csv`.
- **016101 ON (`saidas/e5ak_016101.csv`):**
  - **05/2025:** o FRE 147220 (115.936.297 ON) dá lugar ao ITR 147900, com referência de 31/03/2025: 134.576.000 ON. A tesouraria é 33.000, e `me_ON` passa de 141.402.022 para 164.142.460. A marca é `evidencia_exclusao_ON = documental_contemporanea`.
  - **04/2025:** o FRE 146498 dá lugar ao FRE 144144, com a mesma quantidade (115.936.297). A marca é `documental_posterior`, com `anchor_afetada_por_exclusao_ON` verdadeiro. `me_ON` não muda.
  - **Colunas por mês** (`saidas/e5ak_celulas_que_mudam.csv`; `logs/log_e5ak_fecho_1.txt`):
    - 04/2025: documento e marcas: `doc_ON`, `evidencia_exclusao_ON`, `anchor_afetada_por_exclusao_ON` (de falso para verdadeiro), e a marca da prova, `leitura_descartada_prova_posterior` (de falso para verdadeiro) e `leitura_descartada_data_prova` (de nulo para 15/05/2025).
    - 05/2025: documento, quantidade e valor, de `doc_ON` e `emitidas_ON` a `me_ON`.
    - 06/2025: só `recon_anterior_ON`, `recon_categoria_ON` e `recon_status_ON`. É o efeito de o 146498 e o 147220 saírem da cadeia.
- **011592:** só `mktcap_serie_v2`, em 66 linhas (61 mensais e 5 de dezembro_formacao, de 2018-12 a 2026-11). Saída: `logs/log_e5ak_011592_3.txt`.

| Período | Razão E5ak/E5ai |
|---|---|
| 2018-12 a 2019-04 | 0,940 a 0,944 |
| 2022-04 a 2022-08 | 0,937 a 0,938 |
| 2022-09 a 2026-11 | 1,0000009 a 1,0000010 |

  O último período vem das 94 ações e, depois, das 103 a mais da série diária (item 3).
- **Fora disso:** nenhuma outra companhia e nenhuma outra coluna mudam. As colunas de quantidade, de documento e `me_*` mudam só na 016101.

## 2. n_eventos_repetidos_tes_PN > 0 (`saidas/e5ak_tes_repetidos.csv`)

São 51 linhas. Em ON, a marca não passa de zero.
- **As 18 linhas de tesouraria da E5ai estão todas, e mais a 014320 2010-09:**
  - 012653: 05 e 06/2024, PN 89.240.914, ON 22.310.229;
  - 013986: 08/2010 a 04/2011, PN 1.909.699;
  - 014320: 2010-09 a 2011-04, PN 24.060.356.
- **As outras 32 têm tesouraria de PN zero.** Com tesouraria zero, a marca não muda nenhum valor. Nas linhas que conferi (021490 2023-04 e 2024-04, 012696 2020-08), `tesouraria_data_prova_PN` é nula e `n_eventos_PN` é 0. Não verifiquei por que a projeção da tesouraria conta o ato nesses meses. São das companhias que já tinham ato repetido nas emitidas na E5ai:
  - 012696: 07 a 10/2020, 4 linhas;
  - 021636: 11/2018 a 05/2020, 19 linhas mensais e a de 12/2018 dezembro_formacao;
  - 021490: 04 a 07/2023 e 04 a 07/2024, 8 linhas. Aqui `n_eventos_repetidos_PN` é 0: as bonificações de 1,04 de 2023 e 2024 só se repetem na projeção da tesouraria (zero).

## 3. Camada contra a da E5ai

A camada é a da primeira rodada; os números se repetem na comparação final (`saidas/`).

- **`acoes_diarias`:** só a 011592 PN muda, em 1.248 dias. Valores exatos em `saidas_parcial/e5ak_011592_PN_exato.csv`, de `scripts/e5ak_011592.py`:

| Período | Emitidas na E5ai | Emitidas na E5ak | Diferença |
|---|---|---|---|
| 21/12/2018 a 20/05/2019 | 66.287.772,54 | 60.763.791,49 | −5.523.981 |
| 25/04 a 29/09/2022 | 74.324.232,77 | 67.567.485,06 | −6.756.748 |
| 30/09/2022 a 18/04/2024 | 67.567.391 | 67.567.485,06 | +94 |
| 19/04/2024 a 30/11/2026 | 74.324.130,10 | 74.324.233,56 | +103 |

  - **Tesouraria:** muda só de 21 a 28/12/2018 (3.360.627 para 3.080.575) e de 25/04 a 29/06/2022 (36.421 para 33.110). São as projeções da tesouraria pelo mesmo evento, contado uma vez.
  - **As janelas esperadas, com os valores exatos:**
    - 2018/2019: 60.763.791,49, e não 60.764.000 (208 a menos). É a projeção do FRE de 22/05/2018 (55.700.138,2) × 1,0909.
    - 2022: 67.567.485,06, e não a âncora 67.567.391. A base da projeção é o ITR em milhares (61.425.000), e não o FRE (61.424.902). 61.424.902 × 1,1 ≈ 67.567.392, a âncora. Os 94 a mais vêm daí.
  - **Fora das janelas, a série muda até 11/2026:**
    - Na E5ai, a projeção de 2022 (74,3 milhões) não conferia com o ITR de 30/09/2022 (`mudanca_de_capital_nao_datada`). A série voltava à âncora exata, 67.567.391.
    - Na E5ak, a projeção confere com a âncora (`dif_log` −1,4e-6, `confere`), e a série não volta à âncora. Os 94 a mais seguem até a bonificação de 19/04/2024 e viram 103 depois dela.
    - Todas as âncoras de 2022 a 2026 continuam `confere`.
- **`base_diaria`** (só colunas de quantidade): só a 011592, em 2.056 linhas (emitidas, circulação e mktcap da classe). Tesouraria em 79 linhas.
- **`conferencia_ancoras`:** só a 011592 PN, em 26 linhas.
  - A âncora do FRE de 21/05/2019 tem `dif_log` de −0,174, que passa a −0,087 (continua `mudanca_de_capital_nao_datada`).
  - As de 2022 passam de `defasagem_de_base_ignorada` ou `mudanca_de_capital_nao_datada` para `confere`.
  - As demais têm `dif_log` próximo de −1,4e-6, porque a projeção fica 94 ou 103 ações acima da âncora.
- **`conferencia_b3_atual`:** 011592, 1 linha. `pn_serie` passa de 74.324.130,10 para 74.324.233,56, e `dif_log_pn` de 0,0028396 para 0,0028409.
- **`mktcap_mensal`:** 011592, 61 meses (acoes_PNA/PNB e mktcap).
- **`eventos_inferidos` e `classes_pn`:** iguais, byte a byte.


## 4. Tabelas fora do e04 que mudam

- **`acoes_docs_emitidas` e `acoes_docs_emitidas_temporal` (e02):** só a 016101 ON.
  - O FRE 146498 e o 147220 passam a `descartado_por_inconsistencia`, com `evidencia_exclusao = documental_posterior`.
  - Os vizinhos (DFP 145879 e ITR 147900) mudam só `ln_razao_anterior` e `ln_razao_proximo`.
- **`cadeia_entradas_descartes` (e02):** mais 2 linhas, os descartes `E5ai_016101_146498_ON` e `_147220_ON`.
- **`reconciliacao_quantidades` (e02):** só a 016101 ON. Saem 3 pares que tinham o 146498 ou o 147220 (2 divergências e 1 concordância) e entra 1: ITR 147900 contra FRE 149426, `concordancia_positiva`.
- **`base_mestre_diaria` (eA4):**
  - Na 011592, as quantidades mudam como na `base_diaria`.
  - Em 7 companhias (010456, 011592, 011975, 012572, 016101, 017973 e 022470), `fator_ajuste` e `fechamento_ajustado` diferem no último dígito, com diferença relativa de até 1,1e-15, em 22.124 linhas.
  - **Onde nasce:** o ruído já está na `base_diaria` da camada (v2_07). São as mesmas 18.545 linhas das 6 companhias, com `fator_ajuste` e `fechamento_ajustado` diferentes no último dígito. O eA4 só copia esses valores.
  - **Por quê:** a camada da E5ai era a da _r39, byte a byte; aqui a camada foi refeita. Comparando com a 2.24 (`logs/log_e5ak_fecho_1.txt`), nas 6 companhias:
    - o `fator_ajuste` da camada difere em 22.637 linhas na E5ai e em 4.094 na E5ak;
    - em `conferencia/linhas`, as entradas caem de 45.478 para 8.392.
  - A camada refeita volta, nessas linhas, ao valor da 2.24: quem diferia no último dígito era a camada da _r39. Não provei por que a _r39 diferia.
  - **Efeito:** nenhum valor de quantidade dessas 6 companhias muda.
- **Só os bytes mudam, o conteúdo é igual:** `acoes_docs_arquivados`, `_classes`, `_fluxos`, `_tesouraria_fre_classe` e `_tesouraria_fre_para_leitura`, `cadeia_entradas_curados`, `_empresas_com_pn` e `_tesouraria_fre`, `fre_indice_versoes`, `inventario_empresa_mes` e `ipe_divulgacoes_capital`.
- **Iguais byte a byte:** e01, e03, e05, eA5 e eB2. O eA2 também, exceto `inventario_empresa_mes`, em que só os bytes mudam (`saidas/e5ak_arquivos.csv`).

## 5. NA e tesouraria negativa

- Em `capitalizacao_documental`, nenhuma linha vira NA nem sai de NA (emitidas, circulação, `me_*` e `me_documental`), em ON ou PN.
- Tesouraria negativa: zero, no e04 e na camada. Circulação negativa na camada: zero.

## Por que `linhas` cai de 987.055 para 909.467

`conferencia/linhas` compara contra a 2.24.
- `base_diaria` e `base_mestre_diaria` caem de 98.392 para 58.260 entradas cada, 80.264 a menos no total. `conferencia/linhas` conta duas entradas por linha que difere (uma de cada lado).
- Das 40.132 entradas a menos em cada tabela, 37.086 são das 6 companhias com ruído no `fator_ajuste` (de 45.478 para 8.392): a camada refeita voltou ao valor da 2.24 nessas linhas (item 4).
- Somam-se 2.676 linhas novas:
  - `acoes_diarias` +2.496;
  - `mktcap_mensal` +122;
  - `conferencia_ancoras` +40;
  - `capitalizacao_documental` +14;
  - `conferencia_b3_atual` +2;
  - `emitidas_temporal` +2;
  - `cadeia_entradas_descartes` +2;
  - `reconciliacao_quantidades` −2.
- Conta: 987.055 − 80.264 + 2.676 = 909.467.
Ficaram fora do commit por tamanho (estão em C:/motor_execucoes/fase_e_20261214/e5ak/saidas): e5ak_dif_camada__base_diaria.csv e e5ak_dif_dados__base_mestre_diaria.csv (linhas de conferencia/linhas contra a 2.24) e e5ak_dif_base_mestre_diaria.csv.
