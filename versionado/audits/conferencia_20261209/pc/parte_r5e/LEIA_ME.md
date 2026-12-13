# R5e: regras de publicação por marca, rodada5 (12/12/2026)

Esta é a montagem de ensaio `atualizar publicar rodada5 --so-montar`, rodada com o código da branch pública `claude/regra-por-marca-20261211` e com arquivos de regra em rascunho.

- **Onde roda o código:** num clone em `C:/motor_execucoes/regra_marca_r5e`, com `MARKETDATA_ROOT` apontando para a pasta do projeto. Assim ele lê `data/live` e não escreve no projeto.
- **Onde fica a montagem:** só em `C:/motor_execucoes/vivo_rodada5/publicacao`.
- **Trava:** cada montagem segura `C:/motor_execucoes/pesado.lock`, via `r5e_publicar.py`.
- **O que não foi feito:** nada foi promovido nem apagado.

## Ensaios

| Ensaio | Código | Onde parou | Sem regra | Pico do processo |
|---|---|---|---:|---:|
| 1 | ddc43864 | portão PIT | 6.907 células | — |
| 2 | ddc43864 + remendo local (`remendo_local.diff`) | portão PIT | 1.083 | — |
| 3 | e7bf17e2, primeira tentativa | falta de memória | — | — |
| 3b | e7bf17e2 + marcas que faltavam | portão PIT | 2 | 23,1 GB (memória livre do PC chegou a 0) |
| 4 | e7bf17e2 + `COMPARE_BATCH=10` local + derivada `ebitda_estimated_quarter` | portão PIT | 1 (017450) | 8,45 GB |
| 5 | 3285dc0b puro | qualidade do painel: `dicionario_painel` | 0 no PIT | 4,68 GB |
| 6 | 3285dc0b + `ebitda_divulgado_20261208` | trava de colunas e lacunas (`rule_check`) | 77 colunas, 5 lacunas | 5,2 GB |

- **Recibo por regra do portão PIT:** `gate_marcas_*.json`, campo `reescritas_por_regra`. Célula a célula, no ensaio 5: `reescritas_por_regra_marcas_5.parquet`.
- **Contagem por regra:** depende da ordem das regras, porque vence a primeira marca encontrada.
- **Marcas lidas só no lado novo:** as marcas largas (por exemplo `dre_single_route`) são lidas na linhagem nova. Uma mesma palavra que já estava na célula antes da regra também conta. Falta conferir uma amostra contra a `vivo_rodada4`.

## Defeitos achados no código da branch (corrigidos pelo coordenador)

1. **Ensaio 1, colunas lidas para marcas.** `update._lineage_text` lia só `calculation_json`, `component_documents` e `integration_recipe_changes`. As regras de 08 e 09/12 gravam as marcas em outras colunas: `formula`, `calculation_route`, `calculation_warnings`, `reasons` e `hypotheses_json`.
   - Caso: 000094, 2015-09-30, `ebit_ttm`.
   - Corrigido em e7bf17e2.
2. **Ensaio 3, memória.** As colunas de marca eram lidas em lotes de 40 companhias e o processo chegou a 23 GB. Corrigido em 3285dc0b: o portão lê só as células que mudaram, 4 companhias por vez.
3. **017450, 2013-09-30, `net_income_owners_ttm` (−613 → −611 mil).** O motivo da DRE fica só em `pit/regeneracao/integration_partitions`, nas `reasons`. Depois os trimestres aceitos repreenchem a célula sem marca.
   - Na R5 é a única célula assim: das 401 com marca da DRE na integração, as outras 400 seguem NA e marcadas (`rastro_dre.csv`).
   - Corrigido em 3285dc0b, que passou a ler também as partições da integração.

## Defeito do master (ensaio 5)

- **O que aconteceu:** o commit 39e0ffa4 (08/12, EBITDA divulgado como último recurso) pôs `ebitda_disclosed_ttm` em `panel_release.RESTATED_VARS`. Com isso surgiu a coluna `ebitda_disclosed_ttm_restated`, sem entrada no dicionário.
- **O que fiz:** escrevi a regra `ebitda_divulgado_20261208`. Ela nomeia só essa coluna e traz `dicionario_ebitda_divulgado_20261208.csv`, no padrão das outras `*_restated`.
- **Pendência:** o campo `dicionario` aponta para um caminho absoluto em `saida_r5e`. Para publicar, o CSV tem de ir para um caminho do projeto, como `data/live/regras_release/`.

## Ensaio 6: a trava de colunas e de lacunas

`r5e_colunas.py` refaz o `rule_check` sem montar de novo, a partir das saídas já gravadas e com o código da branch.

**Quando dá para usar:** só para mudanças em `colunas`, `colunas_derivadas` e `causas`. Mudar `variaveis`, `derivadas` ou `marcas` altera `fontes_mudadas` e exige montar de novo.

### O que acrescentei aos rascunhos

1. **Colunas nomeadas, no padrão das regras já publicadas:**
   - `*_restated` das variáveis diretas;
   - `__dda_scope`, `__intangible` e `__extended_items`;
   - para cada derivada: `*_restated`, `__prior_restated`, `__prior_restatement_pct` e `_restated__basis_alert`.
2. **Derivadas novas:**
   - `icpc09_agreement_ttm` e `icpc09_agreement_quarter`, com fontes `net_income_owners_*` e `net_income_owners_icpc09_*`, como em `panel_release`;
   - `*_ttm_yoy_single_basis*`.
3. **Causa `basis_context_unwaived`** nas regras do veículo, da rota DRE e do acumulado:
   - as 7 células internas novas com essa causa trazem, nas `reasons`, as marcas dessas três regras;
   - as células estão em `basis_context_unwaived_novas.txt`: cfo_ttm de 027570, 027626 e 027650 (veículo), ebit_ttm de 003190 (acumulado) e net_income_owners_ttm de 022519 (rota DRE);
   - com isso as 3 falhas `internal_count_increased_for_cause` passam;
   - ressalva: a contagem é por variável e causa, então a regra que a cobre é a primeira que lista a causa, e não a regra de cada célula.

### O que sobra e depende do código da branch

Os números abaixo vêm de `marcas_fora_fontes.parquet`. A busca leu as colunas de marca da linhagem da rodada5 e da rodada4.

**A. Colunas `*_restated`.**
- `attach_columns` procura as marcas em `fontes_mudadas`, que vem só do portão PIT.
- `base_name` não tira o sufixo `_restated`, então `ebit_ttm_restated` nunca encontra a célula de `ebit_ttm`.
- Há 2.445 células da linhagem reapresentada (`restated/reintegrado`) que mudaram e trazem marcas das regras. Na rodada4 as mesmas células não tinham nenhuma.
- Caso: 006211, 2026-03-31, `ebit_ttm_restated`, de 673.341 para 678.202 mil. A célula reapresentada traz as marcas de `conflito_rotas_20261208` e `rota_dre_20261208`.

**B. Células cuja rota mudou sem o valor mudar.**
- Essas células não entram em `fontes_mudadas`, então a companheira `__route_class` fica sem marca.
- Há 1.050 dessas células do PIT com marca nova.
- Caso: 016292, 2015-09-30, `net_income_total_ttm__route_class` passou de `continuity_hypothesis` para `accepted_vintages`. A célula traz a marca de `rota_dre_20261208`.

**C. Sobras sem marca na célula: 251 do PIT e 729 reapresentadas.**
- Quase todas são de crescimento (`*_yoy`, `*_yoy_panel`) e da companheira `__gap*`.
- A marca está nas fontes, no mesmo trimestre ou 12 meses antes. Para essas colunas o código precisa da derivação, também no lado reapresentado.

**D. As 2 falhas `became_internal_without_reclassification`.**
- Casos: 004723, 2012-12-31, `ebit_ttm_yoy_panel`; e 022128, 2012-06-30, `revenue_ttm_yoy_panel`. Ambos têm causa `ratio_undefined_nonpositive_denominator`, que não mudou.
- O que mudou foi o TTM de 2011-09-30, preenchido pela rota única da DRE, com a marca de `rota_dre_20261208` em `fontes_mudadas`:
  - 004723: `ebit_ttm` = 85 mil, soma de quatro trimestres, documentos DFP 2010 v2 6277, ITR 2011-03 v3 8601, ITR 2011-06 11077 e ITR 2011-09 12815;
  - 022128: `revenue_ttm` = 21.675 mil, documentos DFP 2010 v4 6662, ITR 2011-03 7932, ITR 2011-06 11171 e ITR 2011-09 12949.
- Esse valor criou o crescimento de 2012-09-30, e a lacuna seguinte passou de borda a interna.
- A regra explica as duas, mas `GAP_FAILURES` trata essa falha como defeito qualquer que seja a regra. A decisão é do coordenador.

**E. Colunas-resumo:** `core_internal_gap_*` e `variables_*` seguem as outras e devem passar quando A a C passarem.

## Arquivos

- **Regras:** `regras/*.json`, os rascunhos das regras, cada uma com `marcas` e `causas`.
- **Inventário das marcas:** `marcas_*.csv`, nas 14.446 células mudadas.
- **Saídas do ensaio 6:** `colunas_com_regra.parquet`, `colunas_sem_regra.csv` e `lacunas_sem_regra.csv`.
- **Memória:** `memoria_*.log`, a memória livre e o tamanho do processo a cada 4 s.
- **Logs:** `publicar_marcas_*.log`, o final de cada montagem.
- **Scripts:** `*.py.txt`.

## Ensaio 7 (ecccf0c3, 12/12/2026)

- **Portões que passam:** o do PIT e o do painel.
- **Pico de memória do processo:** 4,9 GB.
- **Trava de lacunas:** passa. As duas falhas `became_internal` foram explicadas por `rules.neighbour_gaps`.
- **Trava de colunas:** ainda reprova.

### O que mudou nos arquivos de regra

1. Nas derivadas `*_restated`, as fontes passaram a ser as próprias `*_restated`.
2. `__prior_*` passou a usar as fontes PIT e as reapresentadas.
3. `__dda_scope`, `__intangible` e `__extended_items` passaram a ser derivadas da própria variável, porque `base_name` não reduz esses sufixos.
4. A cópia marcada do veículo ganhou as mesmas colunas derivadas: ICPC 09, `dda_scope`, capex e o lado reapresentado.

### Resultado sem montar de novo

`r5e_colunas.py` foi ajustado ao código novo: junta `fontes_mudadas_reapresentado` e chama `release.rule_check`.

- Restam 255 pares de coluna e companhia em 42 colunas. Estão em `colunas_sem_regra.csv`.
- Linha a linha, com a célula-base e as marcas, estão em `colunas_sem_regra_linhas.parquet`.

### Sobras e casos para o código

**E1. A lacuna de toda a série muda de classe quando uma regra cria ou tira um valor na borda.**
- 016705, `ebit_ttm_yoy__gap`, 60 linhas: o veículo retirou os únicos crescimentos (2024-03 a 2024-09), e a série inteira passou de `leading`/`trailing` para `never`.
- 000701, `net_income_owners_ttm__gap`, 2026-03 e 2026-06: as linhas passaram de `internal` para `trailing` porque 2026-09 ficou NA pela rota única da DRE.
- As colunas-resumo `core_internal_gap_*` vêm daí.

**E2. Só a causa da lacuna muda; o valor não.**
- 015423, 2025-12-31, `cfo_ttm_yoy__gap_cause`: passou de `basis_operand_restated` para `vehicle_company_prior_year_stock`.
- A causa nova está nas `causas` do veículo, mas `attach_columns` não lê a causa da companheira `__gap_cause`.

**E3. A fonte reapresentada mudou fora do painel.**
- 021946, 2011-12-31, `revenue_ttm_yoy_panel_restated` (1,654 → NA) e `_single_basis__basis`.
- A fonte `revenue_ttm_restated` de 2010-12-31 está em `fontes_mudadas_reapresentado` com a marca do veículo (`twelve_month_flow_of_vehicle_company`).
- Mas `attach_columns.marked_rows` exige que a coluna-fonte tenha mudado no próprio painel, e a linha de 2010-12 não existe no painel.

**E4. Um valor some sem marca na célula.**
- 014311, 2018-09-30, `roic_proxy`: passou de 0,0632 para NA.
- Reasons: `accounting_basis_unproven_after_restatement`, `mapping_or_source_unavailable:lease_outside` e `missing_or_restricted_component`.
- Na rodada4 a célula não tinha reasons. Ainda não liguei a mudança a uma regra.

## Ensaio 9 (8c8e1c8a): a montagem passa de ponta a ponta

- **Conferência rápida (`r5e_colunas.py`, só `rules.py` tinha mudado):** passa, com 0 colunas sem regra e 0 lacunas sem regra. No ensaio 8, com 328c5377, sobravam 9 linhas `__gap_operand`. O 8c8e1c8 corrigiu.
- **Montagem completa `atualizar publicar rodada5 --so-montar`, com 8c8e1c8 puro e as 8 regras:** termina sem erro.
  - Passam o portão PIT, o painel, a trava de lacunas, a trava de colunas e as conferências de leitura e de catálogo.
  - O release fica só em `C:/motor_execucoes/vivo_rodada5/publicacao/release`. Nada foi para `data/live`.
- **Pico do processo:** 7,34 GB. A memória livre mínima do PC foi 12,6 GB (`memoria_9.log`).
- **Recibo por regra:** `recibo_regras_9.json`, com o release inteiro em `release_ensaio_9.json`.

| Regra | Reescritas no PIT | Linhas de colunas | Colunas | Falhas de lacuna explicadas |
|---|---:|---:|---:|---:|
| dva_contradiz_20261211 | 36 | 0 | 0 | 11 |
| acumulado_contraditado_20261209 | 123 | 456 | 76 | 43 |
| versao_substituida_20261209 | 2.976 | 6.727 | 108 | 1.392 |
| conflito_rotas_20261208 | 8.055 | 13.936 | 93 | 55 |
| rota_dre_20261208 | 1.862 | 7.759 | 92 | 1.000 |
| identidade_lucro_20261208 | 0 | 0 | 0 | 0 |
| veiculo_20261208_marcas | 1.394 | 3.631 | 163 | 517 |
| ebitda_divulgado_20261208 | 0 | 0 | 0 | 0 |

**Como ler o recibo:**
- **DVA, 0 colunas:** a 004448 é companhia com documento novo, então as colunas dela não passam pela trava de regras.
- **identidade_lucro, tudo zero:** nenhuma célula do PIT mudou por ela.
- **ebitda_divulgado, zeros:** a regra só leva o dicionário da coluna nova `ebitda_disclosed_ttm_restated`.
- **Contagens:** vence a primeira marca, na ordem dos arquivos.

### Arquivos de regra finais

Ficam em `regras_finais/data/live/regras_release/`, para o PR.

- **Origem:** os mesmos rascunhos de `regras/`.
- **Diferença:** o `dicionario` da `ebitda_divulgado_20261208` aponta, por caminho relativo, para `data/live/regras_release/dicionario_ebitda_divulgado_20261208.csv`, que vai junto.
- **Uso:** copiar a pasta para a raiz do projeto, na branch do PR, antes de publicar.
