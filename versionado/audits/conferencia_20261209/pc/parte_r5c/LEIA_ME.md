# R5c: publicação de ensaio da rodada5 e prova documental (11/12/2026)

Só leitura e montagem dentro de `C:/motor_execucoes/vivo_rodada5/publicacao` (a pasta fica lá). Nada foi para `data/live` nem para o catálogo; nada foi apagado. Uma coisa por vez, pelo `conferir` com teto de 4 GB.

## 1. `atualizar publicar rodada5 --so-montar`

| Tentativa | Resultado |
|---|---|
| sem `--regra` | para no primeiro portão, `pit_no_rewrite` contra `rodada4_base`: 14.446 células reescritas ([log](publicar_so_montar.log), [gate](gate_sem_regra.json)) |
| `--regra data/live/regras_release/veiculo_20261208.json` | para no mesmo portão: 21 células sem regra; 14.425 atribuídas a `veiculo_20261208` ([log](publicar_so_montar_veiculo.log), [gate](gate_regra_veiculo.json)) |

As 14.446 são exatamente as células da R5 com valor mudado ou valor → NA (9.752 + 4.694).

**Portões que a montagem não alcançou** (`marketdata/live/release.py`, depois de `pit_no_rewrite`): corte do reapresentado; `audit-gaps` contra as lacunas de `rodada4_base`; `panel_release.deliver` (trava do painel por companhia); companhias vistas só pelo corte do reapresentado; `rule_check` (colunas e trava das lacunas contra as regras); documentos da linhagem; fila de curadoria. Só `pit_no_rewrite` foi testado de fato.

### As 21 células sem regra registrada

- 19 da 004448 em 2026-09-30, variáveis trimestrais e `*_same_doc` (EBIT, receita, LAIR, IR, lucro), valor → NA. Causa: a DVA do documento 162721 contradiz a DRE (`regras_curadas.json`, DVA_CONTRADICTS). A regra está na curadoria, mas nenhum arquivo de `data/live/regras_release` lista essas variáveis.
- 2 da 025704 em 2020-03-31, `revenue_quarter` e `round7__revenue_quarter`, 1.213 mil → −1.213 mil. Causa: regra do acumulado contraditado no primeiro trimestre (`acumulado_contraditado_20261209`, caso `sinal_trocado`, `insumos/primeiros_trimestres_contraditados.csv` linha 67). Linhas da CVM:
  - ITR 1T20 v1 (97786), `itr_cia_aberta_DRE_ind_2020.csv` linha 90891: 3.01 de 01/01 a 31/03/2020 = +1.213 mil.
  - ITR 2T20 v1 (97787), `InfoFinaDFin.xml` linhas 338–339: 6M20 = 49.725 mil e 2T20 isolado = 50.938 mil, o que implica 1T20 = −1.213 mil.
  - O motor fica com −1.213 porque no corte da célula (21/10/2020) o ITR 3T20 indicava `first_quarter_wrong`. O mesmo registro mostra que os documentos posteriores (ITR 2T20 v2 em 02/06/2021 e ITR 2T21) indicam `next_document_wrong`, isto é, o erro estaria no ITR 2T20 v1 e não no 1T20. **Esperado pela regra no ponto do tempo, mas é uma receita trimestral negativa que documentos posteriores contradizem.** Não é defeito de código; é um caso para o pesquisador olhar.

### Cobertura por padrão, não por causa

O portão confere o nome da variável contra os padrões do arquivo de regra (`*_ttm`, `*_ttm_yoy*`, `roic*`, ...), não a regra que mudou a célula. `veiculo_20261208` "cobre" 14.425 células que a R5b atribui assim (só valor mudado ou valor → NA, derivadas somadas à regra de origem; [pit_cobertura_regra_veiculo.parquet](pit_cobertura_regra_veiculo.parquet)):

| Regra pela R5b | Células |
|---|---:|
| conflito de rotas | 6.956 |
| versão substituída | 2.773 |
| rota única da DRE | 2.528 |
| veículo | 1.462 |
| sem marca (yoy de painel e 18 TTM) | 532 |
| primeiro trimestre | 104 |
| acumulado contraditado | 56 |
| DVA 162721 | 14 |

Publicar assim faria o recibo contar tudo como veículo. As regras de 08 e 09/12 (conflito de rotas, rota da DRE, identidade do lucro, versão substituída, acumulado contraditado, primeiro trimestre, DVA) não têm arquivo em `data/live/regras_release`.

### Estimativa da trava das lacunas, fora da publicação

[r5c_trava.py.txt](r5c_trava.py.txt) aplica as funções do motor que `rule_check` usa (`classify_gate`, `rules.attach_cells`, `GAP_FAILURES`) à trava da própria rodada5, com a regra do veículo e as células de `publicacao/fontes_mudadas.parquet`. É estimativa: a publicação refaz a trava contra as lacunas de `rodada4_base`, e a trava da rodada é contra a v16.2.

- Das 3.052 linhas novas da trava, 2.973 casam com os padrões da regra do veículo ([trava_cobertura_por_falha_causa.csv](trava_cobertura_por_falha_causa.csv)).
- 77 são `key_universe_changed` (nenhuma regra cobre essa falha). O universo de chaves das lacunas da rodada4 e da rodada5 é idêntico (352.116 células, nenhuma de um lado só), então contra `rodada4_base` essas linhas não devem aparecer; vêm da comparação com a v16.2.
- 2 são `became_internal_without_reclassification` sem regra: 004723 2012-12-31 `ebit_ttm_yoy_panel` e 022128 2012-06-30 `revenue_ttm_yoy_panel`. O valor continua NA; a lacuna virou interna porque uma célula vizinha ganhou valor, e a regra de derivadas só aceita fonte mudada na mesma data ou 12 meses antes.

## 2. Prova documental: 8 células do conflito de rotas

Fonte: as linhas estruturadas da CVM de cada documento (`*_candidate_accounts_v17.parquet` da rodada5, com `source_csv` e `source_row`), lidas pelos `canonical_components` de cada célula nas duas rodadas ([linhas_dos_documentos.csv](linhas_dos_documentos.csv), [resumo_por_celula.csv](resumo_por_celula.csv)). Não reli PDFs.

Rota acumulada da rodada5: anual da DFP + acumulado do ano no ITR corrente − acumulado do mesmo período do ano anterior (coluna PENÚLTIMO do ITR corrente). Soma da rodada4: quatro trimestres isolados de ITRs diferentes, com o 4º trimestre = DFP − 9M.

Conta em [conta_amostra_conflito.csv](conta_amostra_conflito.csv) (mil R$). O que está provado: em todas as 8, os trimestres isolados que a soma usou não fecham com o acumulado do ano reportado pela companhia. As diferenças vão de 218 a 296.712 mil (a 004448 de 2022 aparece duas vezes).

- 022128: o 2º trimestre de 2015 isolado está zerado no ITR 2T15; o 6M15 menos o 1T15 dá −7.318.
- 016616: no ITR 3T24 o 9M é igual ao 3º trimestre isolado (254.658). A soma 1T+2T+3T dá 551.370 e fecha com a rota acumulada, mas as linhas não dizem qual dos dois campos está errado.
- Nos outros 6, não sei se a diferença é reapresentação de trimestre ou erro de preenchimento. Na 025526 os quatro documentos têm ids seguidos (97536–97539), o que sugere entrega conjunta. Na 000701 e na 004448 de 2021 o 1T veio da coluna comparativa do ITR seguinte, não do ITR original.

O valor da rodada5 é a aritmética dos números do documento mais recente (DFP e ITR corrente). O da rodada4 soma um trimestre isolado que não fecha com o acumulado publicado.

## 3. Prova documental: 18 TTM sem aviso de regra (PIT)

- 16 de 18 têm o mesmo valor nas duas rodadas; muda só a rota e o status (`mapped:*` ou `research_estimate` → `sum_four_accepted_observation_quarters` / `integrated_explicit_dependency_recipe`, `available`): 001686 (2013, IR e descontinuadas, zeros) e 014311 2019-06-30 (EBIT, receita, LAIR, IR, alíquota e ROIC de pesquisa).
- Os dois que mudam de valor têm documento, mas não achei a regra que os mudou; a diferença está no `accepted_quarters` ([diff_tres_celulas.txt](diff_tres_celulas.txt)):
  - 017450 2013-09-30 `net_income_owners_ttm`: −613 → −611 mil. A decisão do candidato passou de `existing_valid_route_preserved` a `selected`. A rodada4 lia o 9M12 do comparativo do ITR 3T13 (257.779); a rodada5 lê o próprio ITR 3T12 v2 (257.777).
  - 014311 2019-06-30 `roic_proxy`: NA → 0,0764. A receita integrada passa a ler o ITR 1T19 v2 (99259). **O próprio JSON marca `result_known_at_observation_cutoff = False` e `result_available_from = 2020-12-17`**: o valor só é conhecido 18 meses depois da data da observação. A camada de leitura trata isso pelas colunas `variables_known_later`, mas convém conferir.

## Arquivos

- [r5c_prova.py.txt](r5c_prova.py.txt): extrai as linhas dos documentos por célula (pico 0,27 GB).
- [r5c_trava.py.txt](r5c_trava.py.txt): estimativa da trava das lacunas (pico 0,25 GB); saídas [trava_cobertura_por_falha_causa.csv](trava_cobertura_por_falha_causa.csv) e [lacunas_sem_regra_variavel_falha.csv](lacunas_sem_regra_variavel_falha.csv).
