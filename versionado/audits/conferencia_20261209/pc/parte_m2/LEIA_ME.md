# Parte M2: conferência do PR 25 (obra de concessão no capex) no PC

Data: 09/12/2026. Código: worktree do PR 25 em `06efa11f`. Só leitura: nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público.

## O que eu fiz

Para cada uma das 18 companhias que têm ao menos uma linha de investimento da DFC (6.02) classificada como obra de concessão, rodei a cadeia inteira de reintegração com os insumos da rodada 4 (convenções, partição, integração, contrato de reintegração). Rodei duas vezes:

- **controle**: dicionário de hoje (sem a regra);
- **regra**: dicionário com a chave `capex_concession_works` do PR.

O controle refaz a trilha da rodada 4 sem nenhuma diferença, em todas as etapas e nas 18 companhias. Por isso, toda diferença entre regra e controle é efeito da regra.

Tempo: 894 s. Pico de memória: 4.103 MB, um pouco acima do teto de ~4 GB do pedido. Rodei em paralelo com a parte K2, com o OK do pesquisador.

## Item 1: as 408 células da medição M

As 408 são as células de `capex_ttm` da medição M com obra de concessão positiva e sem causa de âncora (arquivo `m2_1_408_celulas.csv`).

| resultado | células |
|---|---|
| a regra conta, com o valor igual ao acréscimo de M | 191 |
| a regra conta, com valor diferente de M | 1 |
| capex NA antes e depois (a célula já era NA no painel) | 159 |
| companhia sem linha de obra pela regra: transmissão (002437) | 19 |
| companhia sem linha de obra pela regra: direito de uso (008192) | 7 |
| sem linha de obra na célula | 13 |
| sem prova | 18 |

Os detalhes de cada grupo:

- **A célula diferente é 014362, 2019-12.** A regra dá 739.603.000 e M traz 739.603. O valor de M parece ter sido lido em milhares, e a regra está na escala certa. O mesmo vale para a 2020-09 dessa companhia em M (58.739.603), que parece misturar duas escalas.
- **O que fica fora por desenho:**
  - Transmissão (002437, "Infraestrutura da transmissão – ativo contratual"): na transmissora, o ativo contratual é um recebível, não uma obra.
  - Direito de uso (008192): não é concessão.
- **Sem linha de obra na célula:**
  - 015539, 2021-1T/2T, 2022-1T/2T e 2023-1T/2T (6 células): nesses ITRs, a linha é a mista "Ativo contratual e financeiro", que fica fora por desenho.
  - 014362, 014524, 017485 e 018139 nos ITRs de 1T20 e 2T20 (7 células): esses documentos não trazem a linha do ativo contratual. Conferi nos zips da CVM: só há "Ativo Financeiro", ou a linha conjunta "Ativo Contratual e Ativo Financeiro" com valor zero. A linha só reaparece no 3T20.
- **Sem prova:**
  - 020010: 12 células. As causas são `overlapping_semantic_sources` e `accounting_basis_context_insufficient`.
  - 014311 ×1 e 018660 ×1: `accounting_basis_unproven_after_restatement`.
  - 014362, 014524 e 018139 (2020-09, e mais 018139 2021-03), 4 células: `account_period_not_available_at_cutoff`.

O resultado por companhia está em `m2_resumo.json`, na chave `item1_408_por_companhia`.

Achei também 5 células que a regra conta e que estão fora das 408 (`m2_1_conta_fora_das_408.csv`). São todas de 003204, onde a linha "Aumento do Ativo Contratual" existe mas vale zero. O valor não muda e a célula só ganha a marca.

## Item 2: 015539, 2019-03 a 2019-09

Sim, as três células saem com a obra, e os acréscimos batem exatamente com M:

| data | acréscimo da regra | M |
|---|---|---|
| 2019-03 | 932.980.000 | 933,0 mi |
| 2019-06 | 2.029.709.000 | 2.029,7 mi |
| 2019-09 | 3.073.801.000 | 3.073,8 mi |
| 2019-12 | 3.881.449.000 | igual a M |

O `capex_intangible_ttm` sobe na mesma medida.

**Essas três células NÃO levam a hipótese de linha ausente antes da primeira aparição.** Elas chegam ao valor por outra rota: a soma de quatro trimestres aceitos (`sum_four_accepted_observation_quarters`). Os trimestres de 2019 levam a obra, porque o ITR de 2019 já tem a linha. A marca `capex_includes_concession_works_in_contract_asset` aparece em `hypotheses_json`, mas não no `calculation_json` da célula: o `calculation_json` guarda só a rota dos trimestres aceitos.

Esse ponto me fez errar na primeira leitura, quando contei essas células como "sem linha". Corrigi a leitura: agora a célula conta quando a marca está na própria célula (`na_propria_celula`) ou quando está nos trimestres aceitos (`pela_soma_dos_trimestres_aceitos`). Com essa correção, o rótulo do painel (`inclui_obra_de_concessao`) e o meu estado coincidem em 837 de 837 células.

## Item 3: hipóteses e causas

- **Linha ausente antes vale zero:** 16 células no total.
  - 6 de `capex_ttm`, em 6 companhias;
  - 9 de `capex_intangible_ttm`, em 7 companhias;
  - 1 de `capex_intangible_quarter`.
  
  A lista está em `m2_3_estados.csv`, nas linhas com `ausente_antes_vale_zero=true`. Dois casos merecem atenção:
  - Em 018309, as 2 células de `capex_intangible_ttm` levam a hipótese, mas a obra vale 0, então o valor não muda.
  - Em 014524 e 017485, 2019-12, o capex de hoje é zero e passa a ser a obra inteira (2,14 bi e 0,67 bi).
- **OTHER_DOCUMENT (a obra lida em outro documento que não o do capex):** 0 células.
- **Sem prova, por causa:** a tabela completa está em `m2_3_estados.csv`. No `capex_ttm` são 25 células:
  - 12 em 020010 (`overlapping_semantic_sources`, com ou sem `accounting_basis_context_insufficient`);
  - 6 em 019445 (sobreposição; capex NA);
  - 4 com `account_period_not_available_at_cutoff` (014362, 014524, 018139);
  - 3 com `accounting_basis_unproven_after_restatement` (003204, 014311, 018660).
  
  Nos trimestres aparece também `unexpected_component_sign:capex_concession_works` (003204, 3 células): a soma da obra no trimestre dá negativa.

## Item 4: alguma célula sem linha de obra muda? Há dupla contagem?

- Mudam só `capex`, `capex_ttm`, `capex_quarter`, `capex_intangible_ttm`, `capex_intangible_quarter`, `fcf`, `fcf_ttm` e `fcf_quarter`. Nenhuma outra variável muda.
- Toda célula da família do capex que muda está no estado "conta" (837 de 837). Nenhuma célula sem linha ou sem prova muda de valor (`m2_4_mudancas_fora_da_obra.csv` está vazio).
- O fcf muda exatamente menos a mudança do capex em todas as 401 células pareadas.
- A linha de obra já lida pelo capex de hoje: 0 células. Nenhuma origem da obra é também origem do capex.
- **Dez células no documento** (`m2_4_dez_celulas_no_documento.csv`):
  - 10 células, 33 linhas de origem, 12 delas de obra.
  - As 12 linhas de obra batem com o zip da CVM: mesma conta, mesma janela, mesmo valor.
  - Nenhuma conta aparece dos dois lados, obra e capex. Não há dupla contagem.

## Item 5: os 110 zeros falsos

- **99 deixam de ser zero.**
- Ficam zero 11 células:
  - 7 sem linha de obra na célula: são os ITRs de 1T20 e 2T20 sem a linha, como no item 1.
  - 4 sem prova, com `account_period_not_available_at_cutoff`.
- Por companhia: 014362 ×3, 014524 ×3, 018139 ×3, 017485 ×2.

A lista está em `m2_5_110_zeros.csv`.

## Item 6: caminho feliz do `prepare` (em rascunho)

Rodei `prepare` com `ENGINE_ROOT` apontando para uma pasta de rascunho. O resultado está em `m2_6_preparo.json`.

- **Com a regra:**
  - O recibo `obra_concessao` existe.
  - O dicionário foi gravado em `insumos/dicionario_obra_concessao.json`. A chave é igual à `policy`, o resto é igual ao dicionário de origem, e o sha256 bate com o recibo.
  - `current_config_v17` e `_reapresentado` apontam para o dicionário novo.
- **Com `--contratos-v17`:** não há recibo nem dicionário, e as configs apontam para o dicionário de origem.
- **Não testei `--dicionario`:** `_dictionary_rows` precisa de arquivos de entrega.

## O que corrigir antes do merge

1. **O dicionário de origem padrão do `prepare`.** Sem `--dicionario`, o `prepare` parte do `current_dictionary_v10d.json` (v10d), e não do dicionário da rodada 4 (`contas_20261130`). Se a ideia é aplicar a regra sobre a rodada viva, a origem deveria ser o dicionário da rodada. A outra saída é documentar a escolha.
2. **A mensagem do recibo.** `regras_de_contrato.motivo` diz "contratos da v17 (--contratos-v17)" mesmo quando a flag não foi passada (sem regras registradas). Quem lê o recibo é enganado.
3. **A marca nas células que contam pela soma dos trimestres aceitos.** Esse ponto é opcional. Nessas células (15, entre elas as três de 015539), a marca fica só em `hypotheses_json`; o `calculation_json` não diz quais trimestres trazem a obra. O rótulo do painel está certo. Só quem audita pela linhagem precisa descer aos trimestres.
4. **A escala de M em 014362** é um erro da medição M, não da regra. Fica como nota para a errata de M.

## Arquivos

| arquivo | conteúdo |
|---|---|
| `m2_1_408_celulas.csv` | as 408 células, com o resultado e a causa |
| `m2_1_conta_fora_das_408.csv` | as 5 células contadas fora das 408 |
| `m2_3_estados.csv` | estado × causa × hipótese, por variável |
| `m2_4_mudancas_fora_da_obra.csv` | mudanças fora do estado "conta" (vazio) |
| `m2_4_dez_celulas_no_documento.csv` | as 10 células conferidas no zip |
| `m2_5_110_zeros.csv` | os 110 zeros falsos |
| `m2_resumo.json` | todos os números desta página |
| `m2_6_preparo.json` | o `prepare` com e sem a regra |

| `m2_0_rotulos_classificados.csv` | cada rótulo 6.02 com ativo contratual e a classe da regra (`concession_works.classify`); feito em linha, define as 18 companhias |

Os scripts estão em `../scripts/m2_*.py.txt`.
