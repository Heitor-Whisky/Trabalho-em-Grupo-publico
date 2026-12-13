# Conferência E2 da fase E (13/12/2026): medições M1 a M5 na rodada5

Tópico "Fechar regras e provas da fase E". Só leitura e medição. Nada em `data/live` nem em `versionado/` mudou fora desta pasta.

- **Trilha:** `C:/motor_execucoes/vivo_rodada5`, a rodada inteira de 11/12/2026. As visões estão em `pit/reintegrado` e `restated/reintegrado` (`analytical_long.parquet` e `analytical_wide.parquet`); o release em `publicacao/release`.
- **Código:** master do repositório público (e8eac006), num worktree em `C:/motor_execucoes/wt_fase_e`.
- **Execução:** cada script rodou por `python -m marketdata conferir --esperar --teto 4`.
- **Saídas grandes:** os arquivos acima de 5 MB e as células extraídas ficam em `C:/motor_execucoes/fase_e_20261213`, fora do git.

## Memória (de `C:/motor_execucoes/conferencias.jsonl`)

| script | visão | pico | resultado |
|---|---|---|---|
| extrair_celulas.py, 1ª versão (iter_batches) | pit | 4,37 GB | encerrado pelo teto (código 4) |
| extrair_celulas.py, 1ª versão | restated | 4,20 GB | encerrado pelo teto |
| extrair_celulas.py, um grupo de linhas por vez | pit | 1,19 GB | ok, 237 s |
| extrair_celulas.py | restated | 1,36 GB | ok, 301 s |
| m4_ativo_anterior.py | pit / restated | 1,16 / 1,27 GB | ok |
| m5_regras_estresse.py | as duas | 1,33 GB | ok |
| m3_erro_provado_datas.py, rodada final | — | 1,10 GB | ok |
| m2_divulgado.py | — | 0,13 GB | ok |
| m1_conflito_rotas.py | as duas | 0,63 GB | ok |
| m1b_desempate_todas.py | pit / restated / junção | 1,03 / 1,55 / 0,05 GB | ok |
| m1c_receita_trimestral_negativa.py | pit / restated / junção | 1,14 / 1,25 / 0,09 GB | ok |

Na manhã do dia 13 a cadeia de prova do C1 encheu a memória do PC (falhas de fork e de CLR por volta das 09:50); parei e só retomei quando o coordenador liberou o PC (12:52Z, 16,6 GB livres). Nenhuma rodada desta pasta foi morta pelo teto depois da 1ª extração.

**Por que a 1ª extração estourou.** Só o rodapé do parquet longo já ocupa cerca de 1 GB por visão (12.499 e 13.668 grupos de linhas de cerca de 256 linhas). O `iter_batches` lê grupos à frente. A versão que ficou lê um grupo por vez, sem leitura antecipada, primeiro só `formula` e `calculation_json`.

## M1. Conflito de rotas, acumulado sem trava de sinal nem de tamanho (achado 5)

**Quais células.** As que têm `formula = accumulated_route_preferred_over_disagreeing_quarter_sum`:
- **PIT:** 2.416 células de 165 companhias.
- **Reapresentada:** 3.414 células de 207 companhias.

A é o valor da célula (a rota do acumulado). Q é o `quarter_sum_value` do `hypotheses_json`.

**Faixas da diferença relativa** `abs(A-Q)/max(abs(A),abs(Q))`, com sinais opostos à parte:

| visão | sinais opostos | até 5% | 5-20% | 20-50% | 50-100% | acima de 100% | sem valor |
|---|---|---|---|---|---|---|---|
| PIT | 106 | 1.001 | 556 | 445 | 305 | 0 | 3 |
| reapresentada | 151 | 1.491 | 831 | 557 | 384 | 0 | 0 |

- **Acima de 100%:** com o mesmo sinal, a diferença relativa não passa de 100%. Toda célula acima de 100% tem sinais opostos e já está na primeira coluna.
- **Por variável:** em `m1_contagem_variavel_faixa.csv`. Exemplos na PIT: `ebit_ttm` 21 / 195 / 110 / 75 / 43; `revenue_ttm` 2 / 82 / 12 / 6 / 0.

**A trava `acumulado_contraditado` olhou a célula?**

*Definição usada nesta conferência:* a trava "olhou" a célula quando alguma linha lida pela rota do acumulado ou pela soma dos trimestres (os `origins` de cada rota no `calculation_json`) está listada na `accumulated_contradiction_guard` do contrato de reintegração da visão. Isso inclui o acumulado contraditado, o trimestre isolado, as linhas que repetem e as três linhas de cada par do primeiro trimestre.

- **Tamanho da trava:** a da rodada5 (`acumulado_contraditado_20261209-a225662e5e7e`) tem 11 entradas e 71 pares de primeiro trimestre.
- **PIT:** 5 células de 2 companhias.
- **Reapresentada:** 1 célula.
- **Todas as outras não foram olhadas:** 2.411 na PIT e 3.413 na reapresentada. A trava só lista o acumulado com sinal trocado ou cerca de mil vezes diferente do acumulado anterior mais o trimestre isolado do próprio ITR.
- **Critérios da trava aplicados ao par (A, Q) da célula:** 1 célula da PIT seria "sinal_trocado" (`caso_ttm`) e não foi olhada.

**Receita com acumulado negativo:** 10 células no total, `m1_receita_acumulado_negativo.csv`. Cada caso aparece em `revenue_ttm` e em `round7__revenue_ttm`.

| companhia | data | visões | A | Q |
|---|---|---|---|---|
| 004448 | 2017-06 | as duas | −R$ 1 mil | R$ 6 mil |
| 004448 | 2026-03 | as duas | −R$ 10,9 mi | R$ 0,4 mi |
| 020168 | 2014-03 | só a reapresentada | −R$ 68,6 mi | R$ 336,9 mi |

Em todas, A e Q têm sinais opostos e a trava não olhou.

**Desempate pelas 30 maiores diferenças relativas** em receita, EBIT e lucro (`m1_top30_desempate.csv`, `m1_top30_vereditos.csv`).

*Método:*
- A = anual anterior + Yc − Yp, e Q = Sc + Sp. Yc é o acumulado corrente e Yp o do ano anterior; Sc e Sp são os trimestres do exercício corrente e do anterior.
- O script atribui a diferença à perna corrente (Yc − Sc) ou à anterior ((anual − Yp) − Sp).
- Para essa perna, o documento seguinte (o ITR do trimestre seguinte) dá o acumulado dele menos o trimestre isolado dele.
- Esse número a até 5% do lado de A confirma A; a até 5% do lado de Q confirma Q.
- Os números dos documentos vêm das colunas `*_ytd_same_doc` e `*_quarter_same_doc` do painel largo PIT. O painel reapresentado não traz essas colunas, todas vazias, então o desempate da visão reapresentada usa a primeira versão de cada documento.
- O exercício é tomado como fechando em dezembro. No 3º trimestre não há documento seguinte com trimestre isolado (a DFP não o traz).

| visão | confirma A | confirma Q | nenhum | sem documento seguinte |
|---|---|---|---|---|
| PIT (receita / EBIT / lucro) | 5 / 4 / 3 = 12 | 15 / 10 / 12 = 37 | 2 / 6 / 5 = 13 | 8 / 10 / 10 = 28 |
| reapresentada | 10 / 2 / 10 = 22 | 12 / 8 / 8 = 28 | 4 / 6 / 3 = 13 | 4 / 14 / 9 = 27 |

Nas 30 maiores, o documento seguinte confirma a soma dos trimestres mais vezes que o acumulado (37 contra 12 na PIT). Entre as maiores diferenças relativas há valores pequenos (004448 com R$ 1 mil), porque a ordem é pela diferença relativa.

**Atenção: o desempate do M1 estendido, abaixo, substitui este.** Ele mostrou que, na perna anterior, o "ITR seguinte" é quase sempre o próprio documento de onde a soma dos trimestres tirou o 3º e o 4º trimestre do ano anterior. O 4º trimestre derivado é o anual menos os nove meses desse ITR. A testemunha repete a soma por construção. Boa parte dos "confirma Q" desta tabela é esse eco.

### M1 estendido: desempate de todas as células (`m1b_desempate_todas.py`)

*Método:*
- **Fonte dos números:** as tabelas de contas da visão (`insumos/{current,basic,legacy}_candidate_accounts_v17[_reapresentado].parquet`), não o painel largo. Assim entram todas as variáveis, não só receita, EBIT e lucro.
- **Reconstrução de A:** as três linhas da rota do acumulado (`origins`) são classificadas pelas datas em anual anterior, Yc e Yp. A conta anual + Yc − Yp tem de dar A (`reconstrucao_ok`). No fim do exercício, A é o próprio anual e só há a perna corrente.
- **Perna:** a de maior diferença, como antes.
- **Testemunhas da perna corrente:**
  - `itr_seguinte`: o ITR do trimestre seguinte do mesmo exercício, acumulado menos trimestre isolado;
  - `comparativo_ano_seguinte`, no 3º trimestre e em dezembro: o documento da mesma data um ano depois, que traz o acumulado como comparativo.
- **Testemunhas da perna anterior:**
  - `itr_seguinte`: o ITR de doze meses antes + 3 meses;
  - `documento_original`, quando não há ITR seguinte: o documento de doze meses antes. Esse é anterior, não seguinte, e fica em linha separada.
- **"4T derivado":** o anual menos nove meses não serve de testemunha, porque é a própria conta da soma dos trimestres.
- **Versão:** a 1ª entregue na PIT, a última na reapresentada.

*Vereditos:*
- A até 5% só do lado de A: **acumulado**. Só do lado de Q: **soma_trimestres**. Dos dois: **ambos** (a diferença da perna cabe nos 5%). De nenhum: **nenhum**.
- **sem_documento:** o documento seguinte não traz as linhas.
- **sem_decomposicao:** A vazio.
- **reconstrucao_divergente:** anual + Yc − Yp lido nas contas difere de A. Em geral é escala: a célula corrigiu a unidade de uma linha que a tabela de contas guarda sem a correção (003549 é o caso típico).
- **mesmo_documento_de_A:** a testemunha é o documento de onde A tirou a linha. Isso acontece em toda a fonte `comparativo_ano_seguinte` da reapresentada, que já lê o acumulado no comparativo do ano seguinte.
- **mesmo_documento_de_Q:** a testemunha está entre os `component_documents` da soma dos trimestres.

*Por faixa* (`m1b_vereditos_faixa.csv`). Colunas: acumulado / soma / ambos / nenhum / sem documento / sem decomposição / reconstrução divergente / mesmo doc. de A / mesmo doc. de Q.

| visão | faixa | ac. | soma | ambos | nenhum | s/ doc | s/ dec | rec. div. | doc A | doc Q | total |
|---|---|---|---|---|---|---|---|---|---|---|---|
| PIT | sinais opostos | 32 | 0 | 0 | 6 | 6 | 0 | 6 | 0 | 56 | 106 |
| PIT | até 5% | 116 | 5 | 269 | 41 | 29 | 0 | 14 | 0 | 527 | 1.001 |
| PIT | 5-20% | 192 | 13 | 22 | 18 | 10 | 0 | 25 | 0 | 276 | 556 |
| PIT | 20-50% | 150 | 11 | 4 | 26 | 14 | 0 | 32 | 0 | 208 | 445 |
| PIT | 50-100% | 97 | 5 | 1 | 19 | 12 | 0 | 19 | 0 | 152 | 305 |
| PIT | sem valor | 0 | 0 | 0 | 0 | 0 | 3 | 0 | 0 | 0 | 3 |
| PIT | **total** | **587** | **34** | **296** | **110** | **71** | **3** | **96** | **0** | **1.219** | **2.416** |
| reapr. | sinais opostos | 21 | 34 | 0 | 12 | 23 | 0 | 4 | 29 | 28 | 151 |
| reapr. | até 5% | 212 | 156 | 288 | 71 | 179 | 0 | 14 | 362 | 209 | 1.491 |
| reapr. | 5-20% | 168 | 153 | 19 | 66 | 99 | 0 | 19 | 193 | 114 | 831 |
| reapr. | 20-50% | 112 | 78 | 6 | 52 | 58 | 0 | 39 | 147 | 65 | 557 |
| reapr. | 50-100% | 76 | 84 | 3 | 34 | 39 | 0 | 22 | 75 | 51 | 384 |
| reapr. | **total** | **589** | **505** | **316** | **235** | **398** | **0** | **98** | **806** | **467** | **3.414** |

*Por conta* (`m1b_vereditos_grupo.csv`): acumulado / soma / ambos / nenhum, entre as testemunhas independentes.

| conta | PIT | reapresentada |
|---|---|---|
| receita (`revenue_ttm`, `round7__`) | 20 / 0 / 66 / 4 | 74 / 62 / 70 / 26 |
| EBIT (`ebit_ttm`, `round7__`) | 216 / 16 / 112 / 38 | 182 / 186 / 124 / 80 |
| lucro antes do IR | 95 / 7 / 41 / 14 | 94 / 78 / 47 / 34 |
| IR e CSLL | 64 / 3 / 14 / 13 | 55 / 47 / 11 / 19 |
| lucro líquido | 101 / 5 / 45 / 23 | 97 / 68 / 43 / 31 |
| lucro dos controladores | 48 / 2 / 17 / 8 | 30 / 26 / 16 / 17 |
| operação descontinuada | 43 / 1 / 1 / 10 | 57 / 38 / 5 / 22 |
| FCO e D&A da DVA | — | 0 / 0 / 0 / 6 |

Os não informativos por conta (sem documento, reconstrução divergente e mesmo documento) estão no CSV. `m1b_vereditos_grupo_faixa.csv` cruza conta e faixa, e `m1b_vereditos_fonte.csv` separa por testemunha. A lista célula a célula, com Yc, Yp, anual, Sc, Sp, os dois lados, documento e valor da testemunha, está em `m1b_desempate_celulas.csv` (1,8 MB).

*O que os números dizem:*
- **PIT:** das 1.027 células com testemunha independente, o documento seguinte fica com o acumulado em 587 e com a soma em 34. As outras 296 ficam com os dois, e 110 com nenhum. Acima de 5% de diferença, incluindo sinais opostos, a conta é 471 a 29. Todas as testemunhas independentes da PIT são da perna corrente: o comparativo do ano seguinte (403 acumulado, 13 soma) e o ITR seguinte (184 acumulado, 21 soma). Na perna anterior, 1.219 células têm por testemunha o próprio documento da soma, que não decide nada, e 43 têm reconstrução divergente ou nenhum.
- **Reapresentada:** fica mais dividida, 589 acumulado contra 505 soma (377 contra 349 acima de 5%). O documento seguinte é a última versão. Aqui é o contrário: todas as testemunhas independentes são da perna anterior (ITR seguinte de doze meses antes, mais 16 do documento original). Na perna corrente, a reapresentada já lê o acumulado no comparativo do ano seguinte (806 com o mesmo documento de A). A soma também tira os trimestres do ITR seguinte (414 com o mesmo documento de Q).
- **Sinais opostos:** na PIT, 32 a 0 para o acumulado, com 56 ecos. Na reapresentada, 21 a 34 para a soma.
- **Não é uma regra:** o veredito mede qual número o documento seguinte repete. Ele não diz qual está contabilmente certo quando a companhia reapresentou.

### M1 estendido: receita trimestral negativa (`m1c_receita_trimestral_negativa.py`)

O script varre o painel longo atrás de `revenue_quarter` e `round7__revenue_quarter` menores que zero. Cada célula recebe as células da rota em conflito (receita, mesma visão) cuja janela de doze meses a contém, ou seja, com data de 0 a 9 meses depois do trimestre.

| visão | trimestres negativos | companhias | com TTM em conflito que os contém |
|---|---|---|---|
| PIT | 63 | 39 | 4 |
| reapresentada | 86 | 56 | 9 |

- **Fórmula do trimestre**, PIT / reapresentada:
  - `annual_minus_nine_months`: 29 / 48;
  - `reported_checked_against_difference`: 19 / 16;
  - `reported`: 9 / 12;
  - `reported_with_incompatible_derivation_rejected`: 3 / 8;
  - `reported_accepted_research_allowance`: 2 / 2;
  - `first_quarter_implied_by_next_itr_after_contradiction`: 1 / 0.
- **Com TTM em conflito que os contém:**
  - PIT: 006700 4T18, 012823 3T23, 020630 1T26 e 022187 4T13;
  - reapresentada: as mesmas quatro, mais 004863 2T12, 007595 2T14, 011975 1T20, 011991 4T24 e 018490 4T11.
  - Nesses casos a escolha do acumulado leva o trimestre negativo para a receita de doze meses.
- **025704 1T20:** −R$ 1,213 mi só na PIT, com fórmula `first_quarter_implied_by_next_itr_after_contradiction`. É o trimestre que a própria trava do acumulado contraditado produz: o 1º trimestre implícito no ITR seguinte. Nenhuma célula da rota em conflito o contém. Na reapresentada, o 1T20 de 025704 não é negativo.
- **Lista:** `m1c_receita_trimestral_negativa.csv`, com fórmula, status, reasons, documentos e as células TTM em conflito ligadas.

## M2. Divulgado na visão reapresentada (achado 8)

A rodada5 **não rodou o juiz nem o último recurso**:
- **Células:** 0 com `disclosed_ebitda_judge` ou `ebitda_last_resort` no `calculation_json`, nas duas visões.
- **Configuração:** o `preparo.json` não tem `juiz_ebitda`. Nenhum config tem as chaves `disclosed_ebitda_judge` ou `disclosed_ebitda_last_resort`. Os insumos não têm `catalogo_ebitda_divulgado.json`.
- **Catálogo do 6a:** não achei nenhum `catalogo_ebitda_divulgado.json` no PC (`C:/motor_execucoes` e `data/`).

A rodada leu só o catálogo `disclosed_values` (`disclosed_values_v1.json`, versão `disclosed-pilot-1`):
- **Onde ele está:** saiu de `data/` no C1; li a cópia em `versionado/insumos/motor`. O sha256 dessa cópia (e556109d…) difere do gravado no `regeneration_manifest` da rodada (24b0f0c4…).
- **Registros:** 2, ambos de 013986, DFP 2023 (`ebitda_disclosed` e `ebitda_adjusted_disclosed`, entregues em 28/02/2024). São 2 períodos, nenhum com mais de um registro.
- **No painel:** `ebitda_disclosed_ttm` e `ebitda_adjusted_disclosed_ttm` têm 1 célula cada na PIT e nenhuma na reapresentada.

## M3. Erro provado: data da prova contra o mês da linha (achado 9)

Os números finais estão em `m3_resumo_por_camada.csv`, `m3_meses_depois.csv` e `m3_prova_posterior.csv`.

*Método:*
- O script lê `erro_provado.csv` (830 linhas) e `erro_provado_dezembro.csv` (18 linhas).
- Para cada linha, tira os números de documento citados na coluna `documento` e no `motivo`. Ele reconhece RAD, ID, FRE, ITR, DFP e IPE seguidos de número, "vN (número)", n.zip, n.pdf e o número que abre a coluna `documento`. Um ano após FRE, ITR ou DFP não entra.
- A data de entrega de cada número vem de:
  - FRE dos dados abertos, todas as versões (ID_DOC, DT_RECEB);
  - ITR e DFP de cada safra de dados abertos no PC;
  - `documents_v16` da rodada5;
  - registro das versões do RAD (`rad_versoes_20261024`);
  - IPE dos dados abertos (numProtocolo e numSequencia do link).
- A prova é a data do último documento citado. Um número com mais de uma data (78 casos) usa a mais antiga.
- Nenhuma linha ficou sem data. Em 5 linhas só parte dos documentos citados tem data (`depois_parcial`).

*Resultado:*

| arquivo | prova até o fim do mês da linha | prova depois |
|---|---|---|
| `erro_provado.csv` (830) | 568 | 262 |
| `erro_provado_dezembro.csv` (18) | 2 | 16 |

**Quanto depois** (as 278 posteriores): 1 mês 21; 2 a 3 meses 45; 4 a 6 meses 47; 7 a 12 meses 33; mais de 12 meses 132.

**Por camada.** Prova posterior: linhas, mediana de meses e máximo:

| camada | linhas | mediana | máximo |
|---|---|---|---|
| correcao_v15_3 | 127 | 8 | 57 |
| conferencia_t2 | 75 | 27 | 64 |
| p4b | 12 | 20,5 | 26 |
| p13 (dezembro) | 10 | | |
| o | 9 | | |
| p7 | 7 | | |
| q1 (as duas listas) | 8 | | |
| p14 (as duas) | 5 | | |
| p3, p3b, p16 (as duas) | 4 cada | | |
| o3, p18, correcao_v17 | 3 cada | | |
| p11, q2, correcao_auditoria, correcao_bloco8 | 1 cada | | |

As camadas grandes de prova posterior são `correcao_v15_3` e `conferencia_t2`: erros que só um documento entregue meses ou anos depois prova. Tirá-los da linha do mês muda o que a PIT sabia naquela data. Tudo isso está em `m3_prova_posterior.csv`.

## M4. Companhia-veículo sem ativo de doze meses antes (achado 7)

*Linhas medidas:* as que têm algum fluxo de doze meses preenchido (receita, EBIT, lucro e FCO, nas duas famílias de colunas) e `assets_prior_year_at_current_cutoff` vazio ou zero.

*Classificação:* o ativo de 31/12 do ano anterior conhecido no corte da linha. O corte é o `knowledge_date` da célula `assets_prior_year_at_current_cutoff`; sem ela, o da célula `assets`.

| classe | PIT | reapresentada |
|---|---|---|
| anterior zero | 8 | 8 |
| vazio, fim do exercício abaixo de 1/20 do atual | 1 (023264 2013-09) | 5 (024252 2017-09, 026077 2021-09, 026441 2021-06 e 2021-09, 027626 2024-09) |
| vazio, fim do exercício conhecido e não tão menor | 249 | 1.211 (908 de 2011) |
| vazio, sem fim do exercício conhecido no corte | 976 (931 de 2011) | 142 |

- **As 8 com zero, as mesmas nas duas visões:** 020540 2011-12, 025640 2020-12, 026441 2021-12, 027570 2023-12 e 2025-12, 027626 2023-12, 027650 2023-12 e 2025-12.
- **Comparação com a v17:** 020540 2011-12 e 027650 2025-12, que a v17 contava pelo fim do exercício, aqui são "anterior zero". O zero vem primeiro, como na decisão de 13/12: o zero conta; o vazio usa o fim do exercício.
- **Linhas:** em `m4_linhas_pit.csv` e `m4_linhas_restated.csv`.

## M5 (tarefa E3). Regras do estresse A1 a A3 de 08/12 na rodada5

**(a) A1 companhia-veículo: ligada.** Os quatro contratos da rodada (integração e reintegração, nas duas visões) têm `vehicle_prior_year_stock` na versão `veiculo_20261208`, com ratio 20 e 6 sucessões.

| causa | PIT (células / linhas / companhias) | reapresentada |
|---|---|---|
| prior_year_stock_of_vehicle_company | 532 / 38 / 17 | 616 / 44 / 21 |
| twelve_month_flow_of_vehicle_company | 2.356 / 38 / 17 | 2.728 / 44 / 21 |
| growth_base_of_vehicle_company | 306 / 34 / 14 | 360 / 40 / 18 |
| predecessor_stock_unavailable | 2 / 1 / 1 | 2 / 1 / 1 |
| vehicle_predecessor_dependent_not_recomputed | 1 / 1 / 1 | 1 / 1 / 1 |

Na v17, a regra daria 39 linhas de 17 companhias. Na PIT da rodada5 são 38 linhas de 17 companhias.

**(b) A2 versão 1 ausente: a decisão de 08/12 não está na rodada5.**
- **Linhas atrasadas no painel PIT publicado:** 2.398 linhas têm `first_version_missing_alert`. Delas, 312 de 185 companhias têm data de conhecimento mais de 15 dias depois do prazo legal (ITR: fim do trimestre + 45 dias; DFP: fim do ano + 90 dias). Na v17 eram 309 de 184.
- **Versão 1 já baixada:** 309 dessas 312 têm a versão 1 no registro do RAD, e 308 delas estão entre os 396 pacotes baixados em `C:/motor_execucoes/itr_dfp_versao1_rad_20261208`.
- **A PIT não lê esses pacotes:** nenhum deles é documento de entrada da PIT (`documents_v16.parquet`). O código do master não lê essa pasta; só scripts de auditoria a citam. Os documentos continuam conhecidos na data da reapresentação. Exemplos:
  - 014311, ITR 1T19: conhecido em 17/12/2020; a versão 1 foi entregue em 14/05/2019.
  - 006815, ITR 3T11: conhecido em 02/08/2013; a versão 1 foi entregue em 30/11/2011.
- **Na visão reapresentada é diferente:** 336 dos números baixados são documentos de entrada (265 como versão 1).
- **Lista:** `m5b_versao1_ausente_atrasada.csv`.

**(c) A3 identidade do lucro.**
- **No `qualidade.json` da rodada5:** `identidade_lucro_ttm` tem 14 linhas materiais de 11 companhias e 117 de arredondamento. `identidade_lucro_trimestre` tem 2 linhas materiais de 1 companhia e 1 de arredondamento.
- **Reprodução da v17:** a mesma função (`profit_identity_rows`) sobre o painel v17 (`versionado/exports/v17_20261030`) dá as 20 linhas materiais de 9 companhias do achado.
- **Na rodada5, das 20:**

| situação | linhas | companhias |
|---|---|---|
| ainda material | 1 | 015253 2015-06 |
| só arredondamento | 1 | 010880 2013-09 |
| fecham | 7 | 008427, 015253 e 026069 |
| algum termo ficou NA | 11 | 011312, 014826, 015539, 020036 e 022055 |

- **Trimestre:** as 2 da v17 (011207 2011-06 e 2011-09) continuam materiais.
- **Arquivos:** `m5c_v17_material_na_rodada5.csv`; as materiais da rodada5 em `m5c_material_rodada5_ttm.csv`.

## Arquivos

- **Scripts:** `extrair_celulas.py`, `m1_conflito_rotas.py`, `m1b_desempate_todas.py`, `m1c_receita_trimestral_negativa.py`, `m2_divulgado.py`, `m3_erro_provado_datas.py`, `m4_ativo_anterior.py` e `m5_regras_estresse.py`.
- **CSVs e JSONs:** os pequenos estão nesta pasta.
- **Fora do git:** as células extraídas (`extracao/m1_conflito_*.parquet`), `m1_celulas.parquet`, `m1b/m1b_desempate_{pit,restated}.parquet`, `m1c/` e o índice de entregas do M3 ficam em `C:/motor_execucoes/fase_e_20261213`.
