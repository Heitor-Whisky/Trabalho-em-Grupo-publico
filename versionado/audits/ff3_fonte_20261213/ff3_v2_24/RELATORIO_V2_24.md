# Relatório da v2.24 — base FF3 Brasil (fechamento e congelamento)

Plano: `../PLANO_V2_24.md`. Declarações fixadas antes das mudanças: `DECLARACOES_V2_23.md` (D65–D70), com os desvios datados no fim. Rodada só da base: o artigo não foi
redigido nem alterado.

**Mantidos:**
- universo, janela jul/2011–jun/2026 e observações recuperadas;
- principal retrospectiva e sensibilidades.

Nenhuma regra é escolhida por número de testes aprovados, correlação ou significância. Todos os números são lidos das tabelas da rodada.

## 1. Conclusão

**Testes independentes:** 193 atendidos, 26 informativos, 3 sem casos testáveis, 0 não atendidos.
**Testes aprovados não equivalem à validação integral da base, que não é declarada.** Nenhuma afirmação de significância é feita.

**Mudanças:**
- **D65 (mudança econômica):** capa defasada com a bonificação registrada como aumento no FRE (ALUP11 2T23). Ver a seção 2.
- **D66:** disponibilidade temporal, completude documental e certificação final separadas.
- **D67:** identidade documental estável e cobertura do H32–H34.
- **D68:** tipos de peso.
- **D69:** cobertura por carteira-mês.
- **D70:** congelamento (`BASE_CONGELADA_V2_23.md`).

## 2. Mudança econômica (D65)

**Documentos que passam à base pré-evento (capa defasada):**

| company_id | especie | tipo_doc | doc_id | data_ref | base_do_documento | data_ref_efetiva | emitidas |
|---|---|---|---|---|---|---|---|
| BR_CVM_019100 | ON | ITR | 162726 | 2026-09-30 | pre_evento_capa_defasada | 2026-07-30 | 26710356 |
| BR_CVM_025879 | ON | ITR | 147939 | 2025-03-31 | pre_evento_capa_defasada | 2024-10-10 | 773348000 |

**Posições da 2×3 com peso ou carteira alterados:**

| ticker | ano_mes | portfolio_principal_v223 | portfolio_principal | w_v223 | w | razao_w |
|---|---|---|---|---|---|---|
| SMTO3 | 2026-06 | B/M | B/M | 5.5255e+09 | 5.4807e+09 | 0.991882 |

**Prêmios nas carteiras (VW, desenhos A/B/C), recalculados:**

| desenho | modelo | premio | media | t_newey_west_lag4 | media_v223 | tNW_v223 | diferenca_media |
|---|---|---|---|---|---|---|---|
| A | CAPM | const | -0.0117 | -1.4094 | -0.0117 | -1.4094 | 3.45e-09 |
| A | CAPM | mkt | 0.0132 | 1.4193 | 0.0132 | 1.4193 | -2.74e-09 |
| A | FF3 | const | -0.0083 | -0.9363 | -0.0083 | -0.9363 | 9.84e-09 |
| A | FF3 | hml | 0.0059 | 1.2506 | 0.0059 | 1.2506 | 1.88e-09 |
| A | FF3 | mkt | 0.0097 | 0.9356 | 0.0097 | 0.9356 | -8.73e-09 |
| A | FF3 | smb | 0.0040 | 0.6253 | 0.0040 | 0.6253 | -5.09e-09 |
| B | CAPM | const | -0.0181 | -1.9372 | -0.0181 | -1.9372 | 5.37e-09 |
| B | CAPM | mkt | 0.0252 | 2.9872 | 0.0252 | 2.9872 | -4.30e-09 |
| B | FF3 | const | -0.0053 | -0.5136 | -0.0053 | -0.5136 | 1.79e-08 |
| B | FF3 | hml | 0.0164 | 3.0413 | 0.0164 | 3.0413 | 3.37e-09 |
| B | FF3 | mkt | 0.0102 | 0.9974 | 0.0102 | 0.9974 | -1.59e-08 |
| B | FF3 | smb | 0.0108 | 1.4142 | 0.0108 | 1.4142 | -9.33e-09 |
| C | CAPM | const | -0.0006 | -0.0997 | -0.0006 | -0.0997 | 1.84e-09 |
| C | CAPM | mkt | 0.0086 | 2.4415 | 0.0086 | 2.4415 | -9.60e-10 |
| C | FF3 | const | -0.0007 | -0.1308 | -0.0007 | -0.1308 | 4.25e-09 |
| C | FF3 | hml | 0.0192 | 2.2653 | 0.0192 | 2.2653 | 8.52e-09 |
| C | FF3 | mkt | 0.0035 | 1.0374 | 0.0035 | 1.0374 | -2.67e-09 |
| C | FF3 | smb | 0.0159 | 2.5411 | 0.0159 | 2.5411 | -3.93e-09 |

**Fatores (média de SMB e HML) por cenário:**

| cenario | SMB_v224 | HML_v224 | SMB_v223 | HML_v223 |
|---|---|---|---|---|
| principal_sem_evidencia_posterior | -0.000925 | 0.006351 | -0.000938 | 0.006331 |
| principal_so_peso_valido | -0.001300 | 0.007923 | -0.001214 | 0.007795 |

## 3. Disponibilidade temporal, completude documental e certificação final (D66)

| tipo_de_peso | disponibilidade_temporal | completude_documental | certificacao_final | posicoes |
|---|---|---|---|---|
| capitalizacao_documental | comprovacao_contemporanea | completa | certificada | 22060 |
| capitalizacao_documental | comprovacao_contemporanea | completa | nao_certificada | 8962 |
| capitalizacao_documental | comprovacao_contemporanea | incompleta | nao_certificada | 1038 |
| capitalizacao_documental | reconstrucao_retrospectiva | completa | nao_certificada | 1216 |
| capitalizacao_documental | reconstrucao_retrospectiva | incompleta | nao_certificada | 380 |
| capitalizado_pelo_retorno | nao_aplicavel_capitalizado_pelo_retorno | nao_aplicavel_capitalizado_pelo_retorno | nao_certificada | 241 |
| exposicao_aproximada | nao_aplicavel_exposicao_aproximada | nao_aplicavel_exposicao_aproximada | nao_certificada | 44 |
| sem_peso | sem_peso | sem_peso | nao_certificada | 19 |

**As posições "comprovação contemporânea" da v2.23 sem tesouraria publicada, na v2.24:**

| disponibilidade_temporal | completude_documental | certificacao_final | posicoes |
|---|---|---|---|
| comprovacao_contemporanea | incompleta | nao_certificada | 1038 |

**Completude por componente** (PN zerada e classe inexistente = não aplicável):

| componente | situacao | posicoes |
|---|---|---|
| emitidas ON | ausente | 4 |
| emitidas ON | desconhecido | 266 |
| emitidas ON | indeterminado | 8 |
| emitidas ON | presente | 33682 |
| emitidas PN | ausente | 1 |
| emitidas PN | desconhecido | 266 |
| emitidas PN | nao_aplicavel | 11 |
| emitidas PN | presente | 8828 |
| emitidas PN | zero_documentado | 24854 |
| tesouraria ON | ausente | 1401 |
| tesouraria ON | desconhecido | 278 |
| tesouraria ON | incluida_na_ancora_sintetica | 21 |
| tesouraria ON | presente | 18225 |
| tesouraria ON | zero_documentado | 14035 |
| tesouraria PN | ausente | 712 |
| tesouraria PN | desconhecido | 267 |
| tesouraria PN | nao_aplicavel | 24865 |
| tesouraria PN | presente | 3885 |
| tesouraria PN | zero_documentado | 4231 |

**Mapeamento da classe da v2.23 para as novas dimensões:**

| classe_v223 | disponibilidade_temporal | completude_documental | posicoes |
|---|---|---|---|
| comprovacao_contemporanea | comprovacao_contemporanea | completa | 31022 |
| comprovacao_contemporanea | comprovacao_contemporanea | incompleta | 1038 |
| comprovacao_contemporanea | reconstrucao_retrospectiva | completa | 3 |
| nao_aplicavel_capitalizado_pelo_retorno | nao_aplicavel_capitalizado_pelo_retorno | nao_aplicavel_capitalizado_pelo_retorno | 241 |
| nao_aplicavel_exposicao_aproximada | nao_aplicavel_exposicao_aproximada | nao_aplicavel_exposicao_aproximada | 44 |
| reconstrucao_retrospectiva | reconstrucao_retrospectiva | completa | 1213 |
| reconstrucao_retrospectiva | reconstrucao_retrospectiva | incompleta | 380 |
| sem_peso | sem_peso | sem_peso | 19 |

**Marcas:**

| marca | v223 | v224 |
|---|---|---|
| peso totalmente válido | 22913 | 22911 |
| válido com a informação da data |  | 20379 |
| certificação final (v2.23: disponibilidade histórica comprovada) | 22062 | 22060 |

## 4. Identidade documental e cobertura dos testes (D67)

| resultado | n_total | n_excecoes |
|---|---|---|
| atendido | 131555 | 0 |

| grupo | componentes |
|---|---|
| emitidas_documento | 67255 |
| tesouraria_referencia_original_igual_efetiva | 64205 |
| tesouraria_referencia_original_diferente_da_efetiva | 69 |
| sintetica_documentos_base | 21 |
| sintetica_zero_por_sucessao_sem_documento | 28 |
| tesouraria_curada_lote | 5 |
| sem_linha_bruta | 0 |

## 5. Tipos de peso (D68)

| tipo_de_peso | posicoes | w_nulo | soma_w | fracao_da_soma_w_2x3 |
|---|---|---|---|---|
| capitalizacao_documental | 33656 | 0 | 4.1888e+14 | 0.9941 |
| capitalizado_pelo_retorno | 241 | 0 | 1.9923e+12 | 0.0047 |
| exposicao_aproximada | 44 | 0 | 5.1419e+11 | 0.0012 |
| sem_peso | 19 | 19 | 0.0000e+00 | 0.0000 |

## 6. Cobertura por carteira-mês (D69)

`qualidade_por_carteira_mes` (cada carteira-mês e o total do mês). Distribuição da fração certificada, por posições e por peso:

| carteira | carteiras_mes | fracao_cert_min | fracao_cert_mediana | fracao_w_cert_min | fracao_w_cert_mediana |
|---|---|---|---|---|---|
| B/H | 180 | 0.0556 | 0.7143 | 0.0548 | 0.8348 |
| B/L | 180 | 0.1000 | 0.6111 | 0.1435 | 0.7647 |
| B/M | 180 | 0.0667 | 0.6937 | 0.0529 | 0.7565 |
| S/H | 180 | 0.0256 | 0.6154 | 0.0196 | 0.7215 |
| S/L | 180 | 0.0000 | 0.6519 | 0.0000 | 0.6801 |
| S/M | 180 | 0.0588 | 0.7183 | 0.0568 | 0.7894 |

**Motivos de não certificação na 2×3:** os sobrepostos não somam; os principais somam as não certificadas.

| motivo | posicoes_sobreposto | posicoes_principal | soma_w_principal |
|---|---|---|---|
| sem_peso | 19 | 19 | 0.0000e+00 |
| peso_nao_documental | 285 | 285 | 2.5065e+12 |
| estado_desconhecido | 286 | 8 | 6.2925e+10 |
| completude_incompleta | 1418 | 1418 | 2.9358e+12 |
| sem_tesouraria_publicada | 1421 | 0 | 0.0000e+00 |
| tesouraria_com_incerteza | 95 | 95 | 9.0197e+11 |
| idade_desconhecida | 270 | 0 | 0.0000e+00 |
| quantidade_defasada | 5017 | 4157 | 2.1969e+13 |
| ancora_nao_reconciliada | 2690 | 2000 | 3.2582e+13 |
| evento_pendente | 4 | 0 | 0.0000e+00 |
| classe_sem_preco | 1761 | 1237 | 1.4290e+13 |
| quantidade_nao_comprovada_na_data | 3387 | 1839 | 3.1716e+13 |
| evidencia_temporal_insuficiente | 0 | 0 | 0.0000e+00 |
| reconstrucao_retrospectiva | 1596 | 842 | 1.5252e+13 |
| outro |  | 0 | 0.0000e+00 |

## 7. Preservação frente à v2.23

Hash de conteúdo das colunas comuns:

| tabela | colunas_comparadas | linhas_v223 | linhas_v224 | conteudo_identico_bit_a_bit | igual_a_12_algarismos |
|---|---|---|---|---|---|
| ff3_painel_acoes | 11 | 41956 | 42191 | False | False |
| capitalizacao_documental | 16 | 64391 | 64715 | False | False |
| ff3_classificacao | 125 | 4788 | 4788 | False | False |
| ff3_carteiras_mensais | 57 | 4416 | 4440 | False | False |
| amostra_principal | 19 | 52579 | 52623 | False | False |
| painel_estimacao | 51 | 1440 | 1440 | False | False |
| artigo_t2_ajuste_apreamento | 18 | 4 | 4 | False | False |
| artigo_t3_premios | 27 | 36 | 36 | False | False |
| fm_carteiras_premios | 28 | 42 | 42 | False | False |

**Requisições com quantidade ou valor de mercado alterado:** 718.

| company_id | ano_mes | finalidade | circ_ON | circ_PN | me_documental | circ_ON_v223 | circ_PN_v223 | me_documental_v223 |
|---|---|---|---|---|---|---|---|---|
| BR_CVM_000094 | 2026-10 | mensal | 2.2907e+07 | 1.0250e+06 | 7.0064e+08 | 2.2907e+07 | 1.0250e+06 | 6.5977e+08 |
| BR_CVM_000094 | 2026-11 | mensal | 2.2907e+07 | 1.0250e+06 | 7.0087e+08 |  |  |  |
| BR_CVM_000701 | 2026-10 | mensal | 2.6633e+07 | 0.0000e+00 | 1.4648e+08 | 2.6633e+07 | 0.0000e+00 | 1.4888e+08 |
| BR_CVM_000701 | 2026-11 | mensal | 2.6633e+07 | 0.0000e+00 | 1.1079e+08 |  |  |  |
| BR_CVM_001520 | 2026-10 | mensal | 6.0719e+05 | 9.9281e+05 | 6.0121e+06 | 6.0719e+05 | 9.9281e+05 | 6.3040e+06 |
| BR_CVM_001520 | 2026-11 | mensal | 6.0719e+05 | 9.9281e+05 | 5.6561e+06 |  |  |  |
| BR_CVM_001562 | 2026-10 | mensal | 4.8881e+06 | 4.8964e+06 | 1.8123e+08 | 4.8881e+06 | 4.8964e+06 | 1.7854e+08 |
| BR_CVM_001562 | 2026-11 | mensal | 4.8881e+06 | 4.8964e+06 | 1.9034e+08 |  |  |  |
| BR_CVM_001570 | 2026-10 | mensal | 2.8469e+06 | 2.3753e+06 | 4.9663e+08 | 2.8469e+06 | 2.3753e+06 | 4.8770e+08 |
| BR_CVM_001570 | 2026-11 | mensal | 2.8469e+06 | 2.3753e+06 | 4.9663e+08 |  |  |  |
| BR_CVM_001694 | 2026-10 | mensal | 4.5475e+05 | 0.0000e+00 | 1.5916e+08 | 4.5475e+05 | 0.0000e+00 | 1.7190e+08 |
| BR_CVM_001694 | 2026-11 | mensal | 4.5475e+05 | 0.0000e+00 | 1.6371e+08 |  |  |  |
| BR_CVM_002100 | 2026-10 | mensal | 4.1840e+07 | 0.0000e+00 | 2.9371e+08 | 4.1840e+07 | 0.0000e+00 | 3.2760e+08 |
| BR_CVM_002100 | 2026-11 | mensal | 4.1814e+07 | 0.0000e+00 | 2.9730e+08 |  |  |  |
| BR_CVM_002429 | 2026-10 | mensal | 2.2904e+08 | 0.0000e+00 | 1.7384e+09 | 2.2990e+08 | 0.0000e+00 | 1.7794e+09 |
| BR_CVM_002429 | 2026-11 | mensal | 2.2904e+08 | 0.0000e+00 | 1.8575e+09 |  |  |  |
| BR_CVM_002437 | 2026-10 | mensal | 2.2769e+09 | 5.9043e+08 | 1.3619e+11 | 2.3571e+09 | 4.4172e+08 | 1.5484e+11 |
| BR_CVM_002437 | 2026-11 | mensal | 2.4412e+09 | 2.5211e+08 | 1.3740e+11 |  |  |  |
| BR_CVM_002453 | 2026-09 | mensal | 9.5660e+08 | 1.9041e+09 | 3.7139e+10 | 9.5660e+08 | 1.9041e+09 | 3.7139e+10 |
| BR_CVM_002453 | 2026-10 | mensal | 9.5660e+08 | 1.9041e+09 | 3.4910e+10 | 9.5660e+08 | 1.9041e+09 | 3.7540e+10 |

**Pacote ff3_v3_11 × anterior (hash de conteúdo por tabela):** 10 de 51 tabelas idênticas; diferentes: amostra_principal, artigo_d1_tercis_ordinais, artigo_h1_comparacao_versoes, artigo_t1_amostra, artigo_t1_cobertura, artigo_t1_duracao_intervalos, artigo_t1_fluxo_amostra, artigo_t2_ajuste_apreamento, artigo_t2_passo1, artigo_t3_premios, artigo_t4_lado_a_lado, artigo_t5a_carteiras, artigo_t5b_individuais, artigo_t5c_fama_macbeth, artigo_t5d_efeito_coleta, artigo_t5e2_fm_dimson_pareado, artigo_t5e_dimson_pareado, artigo_t5f_contemporanea, artigo_t5h_so_documentadas, artigo_t6_fatores_proprios, artigo_t7_desenhos_abc, artigo_t8_cobertura_carteiras, capa_liquida_de_tesouraria, correcoes_capitalizacao_vXX, dependencia_evidencia_posterior, especies_trocadas_no_documento, ff3_carteiras_mensais, ff3_fatores_replicados, fm_carteiras_desenhos, fm_carteiras_mensal, fm_carteiras_premios, inventario_correcoes_vXX, isolamento_correcoes_vXX, isolamento_correcoes_vXX_fatores, painel_amplo_por_empresa, painel_estimacao, qualidade_por_ano_carteira, qualidade_por_carteira_mes, qualidade_posicoes_2x3, variantes_chaves, variantes_posicoes; novas: nenhuma.

## 8. Verificações

| id | resultado | n_total | n_excecoes | detalhe |
|---|---|---|---|---|
| H26 | atendido | 1448 | 0 |  / comparações 1448 |
| H26b | atendido | 2895 | 0 |  / comparações por espécie 2895 |
| H27 | atendido | 10 | 0 |  / candidatas independentes: 10 |
| H29 | atendido | 23 | 0 |  |
| H30 | atendido | 13 | 0 |  |
| H31 | atendido | 160 | 0 |  |
| H32 | atendido | 131555 | 0 |  / grupos: emitidas_documento=67255; tesouraria_referencia_original_igual_efetiva=64205; tesouraria_referencia_original_diferente_da_efetiva=69; sintetica_documentos_base=21; sintetica_zero_por_sucess |
| H33 | atendido | 4270 | 0 |  |
| H34 | sem_casos_testaveis | 0 | 0 |  |
| H35 | atendido | 33656 | 0 |  / componentes PN não aplicáveis (PN zerada/inexistente): 24844 |
| H36 | atendido | 1083 | 0 |  |

**Testes sem casos testáveis:**

| id | requisito |
|---|---|
| Y2 | preço do fracionário/leilão usado no retorno só em ticker-mês SEM negócio no mercado à vista |
| H34 | ausência de prova (D64): componente presente de versão posterior sem corroborante independente entregue até a data fica 'sem_prova' e a posição não é certificada |
| H9 | Disponibilidade (D14/D16 na contemporânea): o documento de referência da correção estava publicado até a entrega do documento corrigido |

**Pendências (v2.23 × v2.24):**

| id | posicoes_mes | empresas | peso_relativo_na_carteira_medio | posicoes_mes_v223 |
|---|---|---|---|---|
| N10_quantidade_defasada_mais_135_dias | 5003 | 324 | 0.0147 | 5004 |
| N10b_idade_do_documento_desconhecida | 0 | 0 |  | 0 |
| N11_sem_tesouraria_publicada | 1421 | 121 | 0.0067 | 1421 |
| N13_valor_de_versao_posterior_corroborado | 398 | 139 | 0.0301 | 396 |
| N13b_tesouraria_de_versao_posterior | 3389 | 237 | 0.0246 | 3387 |
| N15_ancora_afetada_por_exclusao_com_evidencia_posterior | 41 | 15 | 0.0167 | 41 |
| N16_ancora_nao_reconciliada_com_documento_anterior | 2279 | 213 | 0.0320 | 2276 |
| N25_quantidade_nao_comprovada_na_data | 3109 | 202 | 0.0294 | 3109 |
| N27_tesouraria_com_incerteza_conhecida | 95 | 15 | 0.0248 | 95 |
| N28_ancora_sem_reconciliacao_disponivel | 145 | 41 | 0.0555 | 145 |
| N29_ancora_com_evidencia_posterior | 4465 | 283 | 0.0297 | 4460 |
| N30_evidencia_temporal_insuficiente | 0 | 0 |  | 0 |
| N31_completude_documental_incompleta | 1418 | 121 | 0.0067 |  |

## 9. Limitações documentadas

| Caso | Situação | Consequência |
|---|---|---|
| ITR/DFP fora dos 80% da exposição (D51) | coleta não feita (depende de autorização) | documento defasado (N10) |
| D14 inferida nos ITR coletados | sem leitura | tesouraria incerta (N27) |
| tesourarias LLIS e EALT | sem quantidade na data | N27, fora do peso totalmente válido |
| IGTI11 (DFP 2023) | documentos divergem | D14 inferida |
| N28 residual | sem documento vizinho que reconcilie | fora do peso totalmente válido |
| aumentos depois do FRE 2022 | limitação do formato do FRE | N25 |
| certificação histórica | cobre o mês do peso, não os documentos da formação, preços ou eventos | não é validação histórica integral |

**Pendências por exposição:**

| id | posicoes_mes | empresas | peso_relativo_na_carteira_medio |
|---|---|---|---|
| N10_quantidade_defasada_mais_135_dias | 5003 | 324 | 0.0147 |
| N29_ancora_com_evidencia_posterior | 4465 | 283 | 0.0297 |
| N13b_tesouraria_de_versao_posterior | 3389 | 237 | 0.0246 |
| N25_quantidade_nao_comprovada_na_data | 3109 | 202 | 0.0294 |
| N25a_movimento_nao_publicado_nao_aplicado | 3069 | 200 | 0.0294 |
| N16_ancora_nao_reconciliada_com_documento_anterior | 2279 | 213 | 0.0320 |
| N12_classe_sem_preco_valido | 1761 | 51 | 0.0281 |
| N11_sem_tesouraria_publicada | 1421 | 121 | 0.0067 |
| N31_completude_documental_incompleta | 1418 | 121 | 0.0067 |
| N13_valor_de_versao_posterior_corroborado | 398 | 139 | 0.0301 |
| N19_opa_politica | 289 | 48 | 0.0292 |
| N28_ancora_sem_reconciliacao_disponivel | 145 | 41 | 0.0555 |
| N18_tesouraria_superada_desconsiderada | 96 | 8 | 0.0058 |
| N27_tesouraria_com_incerteza_conhecida | 95 | 15 | 0.0248 |

## 10. Desvios e decisões

1. **Aceite da abertura:** **aprovado**.

| categoria | saidas |
|---|---|
| igual_exato | 554 |
| igual_12_algarismos | 0 |
| igual_com_colunas_renomeadas | 60 |
| dependentes_da_versao_anterior | 9 |
| diferente | 0 |
| dependentes_do_nome | 25 |
| so_na_anterior | 107 |
| so_na_atual | 108 |

2. Os demais desvios estão em `DECLARACOES_V2_23.md`.

## 11. Reprodução, integridade e congelamento

- `e00` congelou o SHA-256 de 32.236 arquivos das versões protegidas; `e98` repete e falha em qualquer diferença.
- Duas rodadas limpas: `REPRODUCAO_V2_23.md`.
- Congelamento da base (D70): `BASE_CONGELADA_V2_23.md` e `congelamento_v2_23.json`, gravados depois da segunda rodada limpa.
