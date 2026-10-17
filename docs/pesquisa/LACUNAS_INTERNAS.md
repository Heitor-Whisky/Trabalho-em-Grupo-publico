# Lacunas internas ("sandwich gaps"): definição, causas e rotas de recuperação

A partir da v10a, o projeto não aceita lacunas internas silenciosas. Se uma lacuna não pode ser recuperada por uma rota contábil, ela aparece sinalizada célula a célula, com um motivo de vocabulário fechado. Nenhum valor é interpolado.

## Definição

Uma célula (companhia × data de referência × variável) é **interna** quando está nula e há valor disponível antes e depois dela na série da mesma companhia. Os demais estados são:

- `leading`: antes do primeiro valor;
- `trailing`: depois do último;
- `never`: série sem valor;
- `available`: com valor.

A definição é a de `FundamentalContinuity` (`marketdata/services/fundamental_continuity.py`), sem uma segunda regra paralela. A grade inclui trimestres cuja linha de observação não existe entre duas observações da mesma companhia. Esses aparecem com `row_absent = true`.

Variáveis diagnosticadas:

| Grupo | Variáveis |
|---|---|
| Receita | `revenue_quarter`, `revenue_ttm` |
| EBIT | `ebit_quarter`, `ebit_ttm` |
| Lucro líquido | `net_income_total_quarter`, `net_income_total_ttm`, `net_income_owners_quarter`, `net_income_owners_ttm` |
| FCO | `cfo_quarter`, `cfo_ttm` |
| Crescimento | `revenue_ttm_yoy` (no corte) e as variantes de painel `*_ttm_yoy_panel` |

## Como a causa é atribuída

Cada célula nula recebe todas as causas encontradas. A **causa principal** é a primeira na ordem de precedência abaixo. Há duas fontes de causa:

1. **Motivos da linhagem** (`reasons` e `continuity_not_applied`), traduzidos por tabela fixa (`REASON_CAUSE` em `marketdata/services/gap_diagnostics.py`).
2. **Operandos ausentes.** Percorre-se a árvore `calculation_json` até cada operando sem candidato no corte, que recebe papel e janela exata. Por exemplo, `YTD9M_ITR` = 2016-01-01 a 2016-09-30. Em seguida, o documento do período dessa janela é localizado em `documents.parquet`.

Uma variável de crescimento entre linhas herda a causa do TTM componente que falta, em t ou em t−4. Um motivo que não esteja no vocabulário vira `unmapped`, e a liberação exige `unmapped = 0` nas células internas.

## Vocabulário fechado (ordem de precedência)

| Causa | Significado |
|---|---|
| `source_refiled_after_cutoff` | O documento da janela existe, mas a versão que sobreviveu nos dados abertos (versão ≥ 2) foi recebida depois do corte. O original existiu; os valores podem estar reapresentados. |
| `source_first_filed_after_cutoff` | Mesmo caso, mas versão 1: arquivamento de fato tardio. |
| `source_window_never_published` | O documento era conhecido no corte, mas não publica essa janela ou conta. |
| `source_document_absent` | Não há ITR/DFP para o período; inclui linhas de observação ausentes. |
| `source_value_null_or_conflict` | Valor nulo na fonte, conflito entre linhas iguais ou metadado ambíguo. |
| `documentary_restriction_reviewed` | Restrição documental revisada. |
| `account_identity_divergence` | Identidade contábil divergente; por exemplo, 3.11 ≠ 3.11.01 + 3.11.02. |
| `account_label_not_verified` | Rótulo ou mapeamento da conta não verificado. |
| `basis_operand_restated` | Um período-operando foi reapresentado entre os documentos usados. |
| `basis_restatement_unbridged` | Reapresentação sem ponte de períodos. |
| `basis_context_unwaived` | Contexto de base insuficiente que a política B não dispensa. |
| `basis_incompatible_overlap` | Períodos sobrepostos incompatíveis. |
| `route_disagreement` | Duas rotas válidas discordam acima da tolerância. |
| `dimension_or_scale_mismatch` | Escala, moeda, método ou regime incompatíveis. |
| `scope_transition_blocked` | Transição entre consolidado e individual. |
| `non_calendar_fiscal_period` | Período fiscal irregular. |
| `ambiguous_original_documents` | Documentos originais ambíguos no mesmo dia, ou data de recebimento ausente. |
| `external_break_crossed` | Quebra contábil externa cruzada. |
| `indicator_scope_unresolved` | Escopo de D&A/DVA não resolvido. |
| `ratio_undefined_nonpositive_denominator` | Crescimento ou razão indefinidos por denominador ≤ 0. É legítimo, não é falha de dado. |
| `unmapped` | Causa não reconhecida. Tem de ser zero. |

## Fato que orienta as recuperações

Os dados abertos da CVM guardam **uma só versão por documento**, datada pelo próprio recebimento. Nenhum dos 14.111 documentos do universo tem mais de uma versão, e 2.378 (17%) sobreviveram apenas como versão ≥ 2.

Um ITR reapresentado depois do DFP deixa o Q4 = DFP − 9M sem o 9M no corte do DFP. Na CEMIG 2016, os ITRs foram reapresentados em 29/04/2017, e o DFP é de 11/04/2017. Esse foi o principal motivo das lacunas de Q4 da v9.

## Rotas de recuperação (v10a)

Todas vêm desligadas por padrão. Com elas desligadas, o código reproduz a v9 valor a valor: no piloto de 12 empresas, as 70.668 linhas são idênticas em valor, motivos, fórmula, rota e disponibilidade.

- **A1 — corte adiado** (`marketdata/analytics/deferred_knowledge.py`).
  - **Quando se aplica:** a célula tem operando ausente no corte.
  - **O que faz:** a célula é recalculada no menor recebimento posterior de um documento de período anterior (retrospecção de até 9 trimestres).
  - **Restrições:** o documento da observação continua fixado, e comparativos de períodos posteriores não entram.
  - **Quando o resultado é aceito:** só se sair válido pelas mesmas regras e se nenhum operando tardio substituir janela já conhecida com outro valor. Valores válidos no corte original nunca são trocados.
  - **Hipótese registrada:** `operand_surviving_version_filed_after_cutoff`.
  - **Marcação temporal:** `result_available_from` recebe a data adiada e `result_known_at_observation_cutoff` fica `false`. A disponibilidade anterior de uma primeira versão não é verificável nos dados abertos.
- **A3 — crescimento entre linhas** (`marketdata/services/panel_growth.py`).
  - **Fórmula:** `*_ttm_yoy_panel` = TTM(t) / TTM(t−4) − 1, usando os TTMs publicados em cada observação.
  - **Coluna separada:** nunca substitui o `revenue_ttm_yoy` no corte.
  - **Alertas:** `yoy_basis_alert` informa por que o YoY no corte foi bloqueado. `yoy_restatement_gap` mede a reapresentação entre safras quando mensurável.
  - **Hipótese registrada:** `cross_vintage_ttm_growth`.
- **A4 — ano fiscal fora de dezembro** (política `fiscal_calendar: document_derived`).
  - **O que faz:** trimestres e TTM acumulado passam a usar o início do ano fiscal derivado do mês do último DFP conhecido no corte (caso CAMIL, março a fevereiro).
  - **Controles:** são os mesmos do caso civil.
- **A2 — dispensa de reapresentação de operando** (`operand_revision_action`). Implementada, mas **desligada na v10a**.
  - **No piloto:** trouxe pouco ganho e gerou conflitos entre rotas. Houve inclusive um IR TTM com sinal invertido em relação à soma de trimestres aceitos.
  - **Onde fica:** `data/audits/v10a_20260929/policy_B_experimento_A2.json`.

## Acréscimos da v10b

- **DFP 2010 como histórico** (`observation_start`): linhas de antes da janela de observação completam operandos ausentes, como o FY2010 do TTM de 2011, e saem do histórico quando um documento da janela, já conhecido no corte, publica a mesma janela.
- **Datas de início corrigidas** por regras do catálogo de metadados v2, com evidência estruturada E1 ou E2. Os detalhes estão em `data/audits/v10b_20260930/gerar_catalogo_datas.py`.
- **Diagnóstico de escopo:** um documento conhecido que publica só o outro escopo leva a `scope_transition_blocked`.
- **Reclassificações aceitas pela trava**, cada uma verificada célula a célula:
  - **R1:** recuperação parcial.
  - **R2:** refinamento do diagnóstico de escopo.
  - **R3:** operando que passou a existir por correção de data ou pelo histórico de 2010.

## Trava de liberação

`marketdata audit-gaps CONFIG SAÍDA`, com `baseline` apontando para as células da release anterior. A trava falha quando:

- um valor disponível na release anterior deixa de estar disponível;
- uma célula passa a interna sem estar listada em `reclassificacoes.csv`. Uma recuperação parcial pode transformar lacuna inicial ou final em interna;
- o número de células internas aumenta para alguma variável × causa;
- há célula interna `unmapped`.

Variáveis novas, sem linha de base, são relatadas mas não entram na trava.

## Colunas no painel

Por variável V:

| Coluna | Conteúdo |
|---|---|
| `V__gap` | estado da célula |
| `V__gap_cause` | causa principal |
| `V__gap_operand` | papel do operando ausente |
| `V__route_class` | família da rota do valor: `reported`, `same_cutoff_derivation`, `continuity_hypothesis`, `accepted_vintages`, `deferred_knowledge` etc. |

Por linha:

| Coluna | Conteúdo |
|---|---|
| `core_internal_gap_count` | número de células internas da linha |
| `core_internal_gap_variables` | quais variáveis estão com lacuna interna |
| `knowledge_date_after_next_observation` | algum valor da linha ficou disponível só depois do corte da observação seguinte |

## Situação na v12 (17/10/2026)

O painel v12 tem 30.359 lacunas internas, contra 31.812 na v11.2, e nenhuma com causa não mapeada. As companhias novas têm 487 delas. A trava das lacunas contra a v11.2 ([trava_vs_v11_2](../../data/exports/v12_20261017/trava_vs_v11_2.csv)) não tem falha inesperada: as falhas são das companhias novas ou das companhias com mudança documentada, ou aumentos de contagem por causa explicados por essas companhias. As lacunas por divergência de identidade contábil (977 células em 144 empresas) estão no [portão de qualidade](../../data/exports/v12_20261017/qualidade/qualidade.json).

