# R5d: regras de publicação por causa e os casos 014311 e 017450 (11/12/2026)

Só leitura. Nada foi escrito em `data/live`, nada promovido, nada apagado. Os arquivos de regra **não** foram escritos: o formato não aceita cobertura por causa (seção 1), e o pedido era dizer isso antes.

## 1. O formato do arquivo de regra só aceita padrão de nome

`marketdata/live/rules.py` (docstring e `FIELDS`): uma regra tem `id`, `data`, `descricao`, `decisao`, `documentos`, `variaveis`, `colunas` e, opcionais, `dicionario`, `derivadas` e `colunas_derivadas`. A ligação de uma célula a uma regra é feita por:

- `rules.attach` / `rule_of`: o nome da variável contra os padrões fnmatch de `variaveis` (a primeira regra que casa leva a célula);
- `rules.attach_cells`: o mesmo, mais derivadas presas a uma fonte mudada na mesma companhia e data (ou `meses` antes);
- `rules.attach_columns`: colunas do painel contra `colunas` e `colunas_derivadas`.

Nenhum desses lê a rota, os avisos, as chaves do `calculation_json` ou os documentos da célula. O próprio formato proíbe nomear companhia ("uma regra não lista companhia"). Com o formato atual, uma regra por causa só existe se cada regra tiver variáveis próprias. As de 08 e 09/12 mexem nas mesmas variáveis (`*_ttm`, `*_quarter`), então a primeira regra da lista levaria tudo, como a do veículo levou 14.425 células na R5c.

### O que precisaria mudar no código

1. **Campo novo em `rules.py`**, por exemplo `marcas`: rotas (`calculation_route`/`formula`), avisos (`calculation_warnings`), chaves de regra do JSON (`accumulated_contradiction_guard`, `superseded_version_guard`, `vehicle_prior_year_stock`, `dre_single_route`...) e documentos (162721). Seria checado em `load`, com a mesma exigência de não nomear companhia.
2. **`update.rewrite_gate`** precisaria ler essas colunas da linhagem nova (hoje lê valor e chave) e passá-las a `attach_cells`, que casaria primeiro por marca e só depois por nome.
3. **A marca às vezes some.** A 017450 (seção 3) foi esvaziada pela rota única da DRE (`integration_recipe_changes.parquet`, motivo `dre_follower_without_value_on_leader_route`) e depois preenchida pelos trimestres aceitos, e a célula final não guarda a primeira marca. O gate também precisaria ler `pit/regeneracao/integration_recipe_changes.parquet` e as decisões do `accepted_quarters_candidate`.
4. **Trava das lacunas e do painel.** `rule_check` casa `variable`/`failure` da trava e `coluna` do painel. Por causa, a trava teria de herdar a regra da célula da linhagem (a `primary_cause` já existe, por exemplo `route_disagreement` → rota da DRE, `basis_operand_restated` → versão substituída). As colunas do painel herdariam da variável da mesma linha.
5. **Testes:** `tests/` de `rules.py` e `release.py`.

`marketdata/live/rules.py` e `release.py` estão fora do fecho de imports da v17 (`marketdata/live`), então a mudança não toca a âncora; confirmar com `import_closure` antes de editar.

**Alternativa sem código:** um arquivo de regra só, "regras de 08 e 09/12", com os padrões de nome das variáveis afetadas. O recibo contaria tudo numa regra, sem separar a causa. A atribuição por causa ficaria no relatório da R5b (`pc/parte_r5b`), fora do recibo.

## 2. 014311 em 2019-06-30, `roic_proxy` (NA → 0,0764)

- A leitura usa `conhecimento_celulas.parquet`, que a publicação grava com `tables.known_later`: `known_from = max(knowledge_date, result_available_from, data de entrega de cada documento da célula)`. Com `as_of` anterior a `known_from`, `Fundamentals.value` devolve vazio com `gap = nao_conhecido_na_data`. O mesmo vale para o corte transversal (`_hide_unknown`).
- O `result_available_from` da célula é 2020-12-17, a entrega do ITR 1T19 v2 (99259). Os dados abertos da CVM guardam só a versão que sobreviveu, então a v1 do 1T19 não está lá. Portanto, pela leitura com `as_of`, o valor fica escondido até 17/12/2020. Sem `as_of` (a última posição) ele aparece, como qualquer célula.
- No painel, a linha leva `has_values_known_after_cutoff` e `variables_known_later` com `roic_proxy`, e `knowledge_date_after_next_observation` (`panel_delivery.py`).
- Conferência numérica: [r5d_conhecimento.py.txt](r5d_conhecimento.py.txt) aplica `known_later` à linhagem da rodada5 só da 014311. Resultado em `conhecimento_014311_20190630.csv`, quando rodar.

## 3. 017450 em 2013-09-30, `net_income_owners_ttm` (−613 → −611 mil)

A regra é a **rota única da DRE** (commit 8a91971f), não o conflito de rotas:

- `pit/regeneracao/basic/companies/BR_CVM_017450.parquet`, nas duas rodadas: −613 mil, rota `sum_four_consecutive_quarters_at_current_cutoff`.
- `pit/regeneracao/integration_partitions/BR_CVM_017450.parquet`: na rodada4 continua −613; na rodada5 vira NA, motivo `dre_follower_without_value_on_leader_route`. Está em `integration_recipe_changes.parquet` da rodada5 (−613 → NA).
- `accepted_quarters`: com a célula vazia, a série de trimestres aceitos (decisão `selected`, −611 mil, lendo o 9M12 do próprio ITR 3T12 v2) preenche a célula. Na rodada4 ela ficava só como alternativa (`existing_valid_route_preserved`, diferença de 2 mil).

A R5b a contou como "sem marca" porque a célula final perdeu o motivo da DRE. Pelo mesmo caminho podem existir outras células da DRE preenchidas depois pelos trimestres aceitos; a contagem da R5b para a rota única da DRE é um piso.
