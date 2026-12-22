# E5ak: prova do PR 139 (head c0c5c9ee), parcial

**A rodada parou no e02.** O arquivo `versionado/insumos/ff3/descartes_curados_2_25.csv` do PR 139 tem duas linhas novas com campos a mais. O cabeçalho tem 11 campos:

| Linha | Descarte | Campos |
|---|---|---|
| 33 | `E5ai_016101_146498_ON` | 13 |
| 34 | `E5ai_016101_147220_ON` | 14 |

- **Por quê:** o último campo (o trecho) não está entre aspas e tem vírgulas. Por exemplo: `..._InformacoesCapitalSocial_1, sha256 ...` e `ValorCapital=1.701.598.382,04`.
- **Onde parou:** `e02_documentos_acoes.descartes_documentais` (linha 1050) lê o arquivo com `read_csv` e para com `found more fields than defined in 'Schema'`. Isso aconteceu depois de 1.905 s, com código 1 (`logs/e5ak_cadeia.log`).
- **Correção:** pôr o último campo das duas linhas entre aspas, como na linha do 148981. É no PR, não aqui.
- **O que rodou** (`scripts/sob_trava_e5ak.py`, sob a trava, das 06:44 às 07:17 UTC de 22/12):
  - copiou a `_e5ai` para `C:/motor_execucoes/ff3_pacote_v2_25_e5ak`;
  - rodou `cadeia --so-registrar --desde v2_06_acoes`. Passaram v2_06, v2_07, eB2, eA2, eA4, eA5 e e01; o e02 parou; e03, e05 e e04 não rodaram;
  - `conferir` e `linhas` não rodaram.
- **Config:** a da E5ai, só com a saída trocada (`scripts/v2_25_pacote_pc_e5ak.json`).

## O que dá para dizer já (`scripts/e5ak_comparar.py` e `e5ak_base_mestre.py`, pelo `conferir`)

**Itens 1, 2 e 5:** não provados. `capitalizacao_documental` da _e5ak ainda é a cópia da E5ai, porque o e04 não rodou.

**Item 3, camada contra a da E5ai** (`saidas_parcial/`):
- **`acoes_diarias`:** só a 011592 PN muda, em 1.248 dias.
  - De 21/12/2018 a 20/05/2019, as emitidas passam de 66.288.000 para 60.764.000. A tesouraria de 21 a 28/12/2018 passa de 3.360.600 para 3.080.600.
  - De 25/04 a 29/09/2022, as emitidas passam de 74.324.000 para 67.567.000, o arredondamento da projeção. A tesouraria de 25/04 a 29/06/2022 passa de 36.421 para 33.110.
  - De 30/09/2022 a 18/04/2024, as emitidas passam de 67.567.391 (a âncora) para 67.567.000 (a projeção arredondada). Esta mudança fica fora da janela de 2022 esperada; a diferença é de 391 ações.
- **`base_diaria`** (só colunas de quantidade): só a 011592, em 2.056 linhas (emitidas, circulação e mktcap da classe). Tesouraria em 79 linhas.
- **`conferencia_ancoras`:** só a 011592 PN, em 26 linhas.
  - A âncora do FRE de 21/05/2019 tem `dif_log` de −0,174, que passa a −0,087 (continua `mudanca_de_capital_nao_datada`).
  - As de 2022 passam de `defasagem_de_base_ignorada` ou `mudanca_de_capital_nao_datada` para `confere`.
  - As demais têm diferenças de até 1e-6 em `dif_log`, porque a projeção é arredondada.
- **`conferencia_b3_atual`:** 011592, 1 linha (`pn_serie` de 74.324.000, `dif_log_pn` de 0,00284 para 0,002841).
- **`mktcap_mensal`:** 011592, 61 meses (acoes_PNA/PNB e mktcap).
- **`eventos_inferidos` e `classes_pn`:** iguais, byte a byte.

**Item 4, fora da camada** (só as etapas que rodaram):
- **`base_mestre_diaria` (eA4):**
  - Na 011592, as quantidades mudam como na `base_diaria`.
  - Em 7 companhias (010456, 011592, 011975, 012572, 016101, 017973 e 022470), `fator_ajuste` e `fechamento_ajustado` diferem no último dígito, com diferença relativa de até 1,1e-15, em 22.124 linhas.
  - Causa: a E5ai começou no e02 e herdou o eA4 da _r39. Aqui o eA4 foi refeito, então é ruído de ponto flutuante, não mudança de valor.
- **`inventario_empresa_mes`:** só os bytes mudam; o conteúdo é igual.
- **e01, eA2, eA5, eB2:** iguais, byte a byte (`saidas_parcial/e5ak_arquivos.csv`).

**Camada, item 5:** nenhuma tesouraria nem circulação negativa em `acoes_diarias`.
