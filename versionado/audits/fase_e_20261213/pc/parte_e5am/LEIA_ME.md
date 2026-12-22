# E5am: prova do PR 140 (head fc35b0d3) contra a _r44

## Resultado

Mudam só as linhas esperadas: 016101 em 03, 04 e 05/2025, 020362 em 11/2026 e 024848 em 11/2026. Mais nada muda:
- nenhuma NA nova, nenhuma tesouraria negativa;
- nenhuma linha PN nova na 016101;
- nenhuma outra companhia;
- a camada e a série de mktcap não mudam.

## Como rodou

- **Código:** worktree `C:/motor_execucoes/wt_e5am` do clone único (`repo_e5ak`), no head fc35b0d3 do PR 140. Contra o head da _r44 (acf944cf) mudam só:
  - os CSV de insumos `cancelamentos_curados`, `descartes_curados` e `quantidades_curadas`;
  - um teste, um doc e `config/fase_f/rodada6.json`.
- **CSV de insumos:** antes da rodada conferi que os 8 têm o número de campos do cabeçalho.
- **Config:** a da _r44, com só a saída trocada (`scripts/v2_25_pacote_pc_e5am.json`).
- **Python:** o mesmo da _r44 (anaconda base, polars 1.44.2), para a comparação não misturar versões do polars. O P314 tem polars 2.1.0.
- **Execução** (`scripts/sob_trava_e5am.py`):
  - peguei a trava às 09:02 UTC de 22/12/2026, depois da _r44 (cadeia 0, conferir 1, linhas 0);
  - copiei a _r44 e rodei `cadeia --so-registrar --desde e02_documentos_acoes`;
  - a cadeia levou 2.484 s, com saída 0;
  - `conferir` contra a 2.24 deu saída 1, com 51 tabelas iguais, 32 diferentes e 9 só no pacote, o mesmo resultado da _r44;
  - `linhas` deu 910.026, contra 910.017 na _r44. São 9 entradas a mais, das linhas desta tabela.
- **Espaço livre:** 13,40 GB antes e 12,40 GB depois.
- **Comparação:** `scripts/e5am_comparar.py`, pelo `conferir` (`logs/log_e5am_comparar_1.txt`, `saidas/`).

## capitalizacao_documental (64.715 linhas nas duas)

Mudam 5 linhas, todas mensais (`saidas/e5am_linhas_que_mudam.csv`; célula a célula em `saidas/e5am_celulas_que_mudam.csv`).

| Linha | Antes (_r44) | Depois (_e5am) |
|---|---|---|
| 016101 03/2025 | FRE 144144: 115.936.297 ON, circulação 115.903.384, me_ON 263.100.681,68 | ATA 1350804 (ref 24/03/2025): 134.575.629 ON, circulação 134.542.716, me_ON 305.411.965,32 |
| 016101 04/2025 | FRE 144144: 115.936.297 ON, me_ON 162.264.737,60 | ATA 1350804: 134.575.629 ON, circulação 134.542.716, me_ON 188.359.802,40 |
| 016101 05/2025 | ITR 147900: 134.576.000 ON | igual; mudam só as colunas `recon_*` |
| 020362 11/2026 | tesouraria 3.329.000, circulação 136.471.000 | tesouraria 1.329.000, circulação 138.471.000 (RCA 1587840) |
| 024848 11/2026 | tesouraria 12.181.945, circulação 289.756.536 | tesouraria 5.875.358, circulação 296.063.123 (RCA 1584151) |

- **Preços:** em 03 e 04/2025 os preços são os mesmos (2,27 e 1,40). O que muda em `me_ON` é a quantidade.
- **016101, outros meses:** 12/2024 (mensal e dezembro_formacao), 01, 02 e 06/2025 não mudam. 06/2025 continua com o FRE 149426, 6.728.781 ON.
- **Marcas da 016101 em 04/2025:**
  - `leitura_descartada_prova_posterior` passa de verdadeira a falsa;
  - `leitura_descartada_data_prova` passa de 15/05/2025 a nula;
  - `evidencia_exclusao_ON` passa de `documental_posterior` a `documental_contemporanea`.
- **Colunas `recon_*` da 016101, de 12/2024 a 06/2025:**
  - 03 e 04/2025: `recon_anterior_ON` passa de verdadeira a falsa, `recon_seguinte_ON` de falsa a verdadeira, `recon_categoria_ON` de `concordancia_positiva` a `divergencia` e `recon_status_ON` de `reconciliada` a `nao_reconciliada`. Isso acontece porque a ata (134.575.629) não concilia com o FRE anterior (115.936.297) sem um evento entre os dois.
  - 05/2025: `recon_anterior_ON` passa de falsa a verdadeira, `recon_categoria_ON` de `divergencia` a `concordancia_positiva` e `recon_status_ON` de `nao_reconciliada` a `reconciliada`.
  - Nos outros meses, nada muda.
- **Marcas de 020362 e 024848 em 11/2026:**
  - `tesouraria_sem_o_cancelado_ON` passa de falsa a verdadeira;
  - `tesouraria_queda_sem_ato_ON` passa de verdadeira a falsa;
  - `tesouraria_data_prova_ON` passa a 11/11/2026 e a 04/11/2026;
  - `tesouraria_cancelamento_doc_ON` passa a 1587840 e a 1584151.
- **mktcap_serie_v2:** não muda em nenhuma linha. A série vem da camada, que já tinha 134.576 mil ON desde 31/03/2025 pelo ITR.
- **Formação:** as linhas `dezembro_formacao` não mudam. O pacote não tem outra tabela de formação.

## Outras tabelas

- **Só a 016101 muda, toda no e02** (`saidas/e5am_tabelas_por_companhia.csv`):
  - `acoes_docs_arquivados`: entra a ATA 1350804, com origem `lote_curado_v211`;
  - `acoes_docs_emitidas` e `acoes_docs_emitidas_temporal`: entra a ATA 1350804. Os FRE 146498 e 147220 continuam descartados, agora com `evidencia_exclusao` `documental_contemporanea`;
  - `cadeia_entradas_curados`: mais 1 linha;
  - `cadeia_entradas_descartes`: os 2 descartes com o texto novo;
  - `reconciliacao_quantidades`: 1 par sai e entram 2.
- **Mesmo conteúdo, bytes diferentes:** `acoes_docs_classes`, `acoes_docs_fluxos`, `acoes_docs_tesouraria_fre_*`, `cadeia_entradas_empresas_com_pn`, `cadeia_entradas_tesouraria_fre`, `fre_indice_versoes`, `ipe_divulgacoes_capital` e `precos_classe`.
- **Iguais byte a byte:** a camada inteira (inclusive `mktcap_mensal`) e mais 111 arquivos.

## NA e tesouraria negativa

- Nenhuma linha vira NA nem sai de NA (emitidas, circulação e `me_*`, em ON e PN; `me_documental`).
- Tesouraria negativa: zero no e04, e zero tesouraria ou circulação negativa na camada.

## Data ex do grupamento da 016101

- **Registro da B3:** `Trabalho Fama 3 Fatores/ff3_v2_25/insumos_corte_20261130/eventos_b3_20261207_cortado/eventos_acoes.parquet`, linha 339 contando do 0.
  - Campos: code GFSA, label GRUPAMENTO, factor 0,05, approvedOn 29/04/2025, lastDatePrior 13/06/2025. A data ex é o pregão seguinte, 16/06/2025.
  - A mesma entrada está em `respostas/supplement_GFSA.json`, na mesma pasta (sha256 4903083476fa11aa940ab041c0d46c40bb110f70418ad9d2d5e5ba04dad4c3e0).
- **Na camada:** a `base_diaria` da _e5ak tem `evento_dia` GRUPAMENTO em 16/06/2025.
- **Documento da companhia no disco:** só o edital da AGO/E de 29/04/2025 (1354156, E5al), com o grupamento na pauta. A ata (1367914) não está no disco.
