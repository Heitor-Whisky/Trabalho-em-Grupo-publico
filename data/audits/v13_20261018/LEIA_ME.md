# Painel contábil v13 (18 e 19/10/2026)

A rodada contábil da revisão das ausências da v12.3: PIT, reapresentado e ICPC 09 das 428 companhias da seleção v12. O painel entregue fica em [data/exports/v13_20261018](../../exports/v13_20261018), com 19.211 observações e 428 companhias, as mesmas chaves da v12. A v12 fica preservada.

## Insumos ([preparar_v13.py](preparar_v13.py), recibo [anexos_v13.json](anexos_v13.json))

**Correções necessárias (evidência documental com data de disponibilidade):**
- **Metadados v5** (`documentary_metadata_v5.json`, 151 regras novas sobre a v4):
  - Camil, DFP 147180: o fim da janela comparativa passa a 29/02/2024 (52 linhas);
  - Jalles, DFPs 106100 e 117098: o início das janelas de fluxo passa a 1º de abril (99 linhas).
- **Regras de controle v5** (`documentary_control_rules_v5.json`, 13 regras novas):
  - BrasilAgro, ITR 115809: o sinal do IR/CS e os resultados 3.09 e 3.11 corrigidos pelo comparativo republicado no ITR 126049; as duas linhas de atribuição trocadas ficam restritas;
  - PetroRecôncavo, ITRs 109704 e 119487: o 3.09 informado como zero é corrigido para 3.07 + 3.08, em 8 janelas.
- **Controles v9** (`account_controls_reviewed_v9.parquet`):
  - os documentos dessas regras e os documentos com linhas restringidas pela equação do balanço são recalculados pelo código vigente, 19 documentos de 14 companhias;
  - 53 linhas são substituídas e 8 acrescentadas, todas com causa ([controles_v9_substituidos.csv](controles_v9_substituidos.csv));
  - 2 linhas da Vittia em que só um aviso mudaria ficam como no v8.

**Escolhas metodológicas:**
- **Política B v13** (`policy_B_v13.json`): `operand_revision_action = waive_if_operands_postdate_revision`, por decisão do pesquisador em 18/10/2026.
- **Chave das etapas `method_invariant_cash_flow_totals`**: os totais do DFC são comparáveis entre os métodos direto e indireto, salvo em 13 escopos de companhia com janela publicada pelos dois métodos com totais divergentes em mais de 0,5% ([dfc_metodos_divergentes.csv](dfc_metodos_divergentes.csv)).
- **Código:** commits 54fb7e4 e 539ae44, com testes. As chaves ficam desligadas por padrão, e o piloto A = A0 confirma que a v12 se reproduz.

## Piloto ([piloto/](piloto))

Rodou com 40 companhias, nas versões A0 (código antigo), A (código novo com os insumos da v12) e B (v13):
- A é idêntico a A0;
- os 21 valores esperados dos diagnósticos aparecem em B ([comparacao_piloto_v13.json](piloto/comparacao_piloto_v13.json));
- toda diferença tem causa.

O piloto revelou dois problemas, corrigidos antes da rodada completa:
- a Oi misturando métodos do DFC, resolvido com a exclusão por escopo;
- a atribuição trocada da BrasilAgro, resolvida com as restrições.

## Rodada completa ([rodar_v13.sh](rodar_v13.sh), [log](rodar_v13.log))

- **Duração:** 2 h 11 min, sem interrupção. Os resultados foram copiados para esta pasta com sha256 conferido ([copia_para_o_projeto.json](copia_para_o_projeto.json)).
- **Comparador** ([comparar_v13_v12.py](comparar_v13_v12.py), causas em [causas_v13.py](causas_v13.py), [comparacao_v13_v12.json](comparacao_v13_v12.json)): nenhuma célula sem causa.
  - PIT: 7.743 células de variável em 353 companhias. 6.176 passam de NA a valor, 1.140 mudam de valor e 427 passam de valor a NA.
  - Reapresentado: 925 células em 34 companhias.
  - Causas: waiver (e suas formas derivada, adiada, rota exposta e operando aceito), invariância do DFC, metadados v5, controles v9, derivada (outra célula da mesma observação), ano anterior e trimestre aceito (rota dos trimestres aceitos nas observações anteriores).
- **Lacunas internas do PIT:** de 30.359 para 28.366 (trava contra as lacunas finais da v12).
- **Painel:** sai pelo `release-panel` ([painel/release_panel_v13.json](painel/release_panel_v13.json)). As 354 companhias com mudança documentada levam suas causas.
  - Uma mudança só de rótulo de lacuna (ebit_ttm_yoy da BR_CVM_012530, em que o valor continua NA) está documentada no gerador.
  - O portão de qualidade passa.
