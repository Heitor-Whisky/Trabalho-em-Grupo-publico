# Lacunas internas ("sandwich gaps"): definição, causas e rotas de recuperação

O projeto não aceita lacunas internas silenciosas. Se uma lacuna não pode ser recuperada por uma rota contábil, ela aparece
sinalizada célula a célula, com um motivo de vocabulário fechado. Nenhum valor é interpolado.

## Definição

Uma célula (companhia × data de referência × variável) é **interna** quando está nula e há valor disponível antes e depois dela na
série da mesma companhia. Os demais estados são:

- `leading`: antes do primeiro valor;
- `trailing`: depois do último;
- `never`: série sem valor;
- `available`: com valor.

A definição é a de `FundamentalContinuity` (`marketdata/services/fundamental_continuity.py`), sem uma segunda regra paralela. A grade
inclui trimestres cuja linha de observação não existe entre duas observações da mesma companhia. Esses aparecem com
`row_absent = true`.

Variáveis diagnosticadas (`CORE_VARIABLES` em `marketdata/services/gap_diagnostics.py`):

| Grupo | Variáveis |
|---|---|
| Receita | `revenue_quarter`, `revenue_ttm` |
| EBIT | `ebit_quarter`, `ebit_ttm` |
| Lucro líquido | `net_income_total_quarter`, `net_income_total_ttm`, `net_income_owners_quarter`, `net_income_owners_ttm` |
| FCO | `cfo_quarter`, `cfo_ttm` |
| Crescimento | no corte (`revenue_ttm_yoy`, `ebit_ttm_yoy`, `net_income_total_ttm_yoy`, `cfo_ttm_yoy`) e as variantes de painel `*_ttm_yoy_panel` |

## Como a causa é atribuída

Cada célula nula recebe todas as causas encontradas. A **causa principal** é a primeira na ordem de precedência abaixo. Há duas
fontes de causa:

1. **Motivos da linhagem** (`reasons` e `continuity_not_applied`), traduzidos por tabela fixa (`REASON_CAUSE` em
   `marketdata/services/gap_diagnostics.py`).
2. **Operandos ausentes.** Percorre-se a árvore `calculation_json` até cada operando sem candidato no corte, que recebe papel e
   janela exata. Por exemplo, `YTD9M_ITR` = 2016-01-01 a 2016-09-30. Em seguida, o documento do período dessa janela é localizado em
   `documents.parquet`.

Uma variável de crescimento entre linhas herda a causa do TTM componente que falta, em t ou em t−4. Um motivo que não esteja no
vocabulário vira `unmapped`, e a liberação exige `unmapped = 0` nas células internas.

## Vocabulário fechado (ordem de precedência)

| Causa | Significado |
|---|---|
| `source_refiled_after_cutoff` | O documento da janela existe, mas a versão que sobreviveu nos dados abertos (versão ≥ 2) foi recebida depois do corte. O original existiu; os valores podem estar reapresentados. |
| `source_first_filed_after_cutoff` | Mesmo caso, mas versão 1: arquivamento de fato tardio. |
| `source_window_never_published` | O documento era conhecido no corte, mas não publica essa janela ou conta. |
| `source_filed_under_predecessor` | O trimestre falta no código da companhia, mas foi arquivado pela antecessora declarada (`maturity_predecessors` da base). |
| `source_document_absent` | Não há ITR/DFP para o período; inclui linhas de observação ausentes. |
| `source_value_null_or_conflict` | Valor nulo na fonte, conflito entre linhas iguais ou metadado ambíguo. |
| `documentary_restriction_reviewed` | Restrição documental revisada. |
| `account_identity_divergence` | Identidade contábil divergente; por exemplo, 3.11 ≠ 3.11.01 + 3.11.02. |
| `account_label_not_verified` | Rótulo ou mapeamento da conta não verificado. |
| `scope_transition_blocked` | Transição entre consolidado e individual. Vem antes das causas de base: quando a transição bloqueia os operandos, a evidência de base é calculada sobre origens vazias ou parciais. |
| `basis_operand_restated` | Um período-operando foi reapresentado entre os documentos usados. |
| `basis_restatement_unbridged` | Reapresentação sem ponte de períodos. |
| `basis_context_unwaived` | Contexto de base insuficiente que a política B não dispensa. |
| `basis_incompatible_overlap` | Períodos sobrepostos incompatíveis. |
| `route_disagreement` | Duas rotas válidas discordam acima da tolerância. |
| `dimension_or_scale_mismatch` | Escala, moeda, método ou regime incompatíveis. |
| `non_calendar_fiscal_period` | Período fiscal irregular. |
| `ambiguous_original_documents` | Documentos originais ambíguos no mesmo dia, ou data de recebimento ausente. |
| `external_break_crossed` | Quebra contábil externa cruzada. |
| `vehicle_company_prior_year_stock` | Companhia-veículo de reorganização: o ativo de doze meses antes é menor que 1/20 do atual e é o da casca. Ficam NA todas as médias de estoque da linha e o que se lê delas (ROA, ROE, giro, FCO/ativo, ROIC). Com sucessão documentada e os doze meses inteiros depois da eficácia, entra o estoque da antecessora Sem essa sucessão, os fluxos de doze meses da linha e o crescimento de doze meses que os toma como base um ano depois também ficam NA (regra de 08/12/2026, `marketdata/services/vehicle_stock.py`). |
| `indicator_scope_unresolved` | Escopo de D&A/DVA não resolvido. |
| `ratio_undefined_nonpositive_denominator` | Crescimento ou razão indefinidos por denominador ≤ 0. É legítimo, não é falha de dado. |
| `unmapped` | Causa não reconhecida. Tem de ser zero. |

## Fato que orienta as recuperações

Os dados abertos da CVM guardam **uma só versão por documento**, datada pelo próprio recebimento, e parte dos documentos sobreviveu
apenas como versão ≥ 2. Um ITR reapresentado depois do DFP deixa o Q4 = DFP − 9M sem o 9M no corte do DFP. Exemplo: na CEMIG 2016,
os ITRs foram reapresentados em 29/04/2017, e o DFP é de 11/04/2017.

A v15 acrescenta ao PIT as versões anteriores dos documentos reapresentados, baixadas do RAD da CVM
(`versionado/research/rad_versoes_20261024`); com elas, parte das causas `source_refiled_after_cutoff` e `basis_operand_restated` passa a
ter valor no corte.

## Rotas de recuperação

Todas vêm desligadas por padrão e são ativadas por configuração. Na v15, a política B
(`data/audits/v15_20261024/policy_B_v15.json`) e a configuração do PIT (`data/audits/v15_20261024/configs/run_pit_v15.json`) ligam
A1, A2 e A4.

- **A1 — corte adiado** (`marketdata/analytics/deferred_knowledge.py`; chave `deferred_knowledge` da regeneração).
  - **Quando se aplica:** a célula tem operando ausente no corte.
  - **O que faz:** a célula é recalculada no menor recebimento posterior de um documento de período anterior (retrospecção de até 9
    trimestres).
  - **Restrições:** o documento da observação continua fixado, e comparativos de períodos posteriores não entram.
  - **Quando o resultado é aceito:** só se sair válido pelas mesmas regras e se nenhum operando tardio substituir janela já conhecida
    com outro valor. Valores válidos no corte original nunca são trocados.
  - **Hipótese registrada:** `operand_surviving_version_filed_after_cutoff`.
  - **Marcação temporal:** `result_available_from` recebe a data adiada e `result_known_at_observation_cutoff` fica `false`.
- **A2 — dispensa de reapresentação de operando** (`operand_revision_action` da política B). Dispensa a reapresentação quando os
  operandos são posteriores à revisão.
- **A3 — crescimento entre linhas** (`marketdata/services/panel_growth.py`).
  - **Fórmula:** `*_ttm_yoy_panel` = TTM(t) / TTM(t−4) − 1, usando os TTMs publicados em cada observação.
  - **Coluna separada:** nunca substitui o `revenue_ttm_yoy` no corte.
  - **Alertas:** `yoy_basis_alert` informa por que o YoY no corte foi bloqueado. `yoy_restatement_gap` mede a reapresentação entre
    safras quando mensurável.
  - **Hipótese registrada:** `cross_vintage_ttm_growth`.
- **A4 — ano fiscal fora de dezembro** (política `fiscal_calendar: document_derived`).
  - **O que faz:** trimestres e TTM acumulado passam a usar o início do ano fiscal derivado do mês do último DFP conhecido no corte
    (caso CAMIL, março a fevereiro).
  - **Controles:** são os mesmos do caso civil.

## Regras complementares

- **DFP 2010 como histórico** (`observation_start`): linhas de antes da janela de observação completam operandos ausentes, como o
  FY2010 do TTM de 2011, e saem do histórico quando um documento da janela, já conhecido no corte, publica a mesma janela.
- **Datas de início corrigidas** por regras do catálogo de metadados documentais, com evidência estruturada.
- **Diagnóstico de escopo:** um documento conhecido que publica só o outro escopo leva a `scope_transition_blocked`.
- **Reclassificações aceitas pela trava**, cada uma verificada célula a célula e listada em `reclassificacoes.csv`:
  - **R1:** recuperação parcial.
  - **R2:** refinamento do diagnóstico de escopo.
  - **R3:** operando que passou a existir por correção de data ou pelo histórico de 2010.

## Trava de liberação

`marketdata audit-gaps CONFIG SAÍDA`, com `baseline` apontando para as células da release anterior. A trava falha quando:

- o universo de chaves muda entre as duas releases;
- um valor disponível na release anterior deixa de estar disponível;
- uma célula passa a interna sem estar listada em `reclassificacoes.csv`. Uma recuperação parcial pode transformar lacuna inicial ou
  final em interna;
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
