# v17, Fase 3: rodada contábil e painel (30/10/2026)

A base é o commit `826e8dd`. Nenhuma entrega anterior foi reescrita.

## Resultado

| Etapa | Resultado |
|---|---|
| Rodada completa | 12:35 a 15:25, sem repetição de etapa |
| Cópia | 493 arquivos, nenhuma divergência de sha256 (`copia_para_o_projeto.json`) |
| Comparador | nenhuma célula sem causa e nenhuma observação nova ou retirada: PIT 1.294 células em 36 companhias, ICPC 09 9, reapresentado 1.096 em 24 |
| Release | `data/exports/v17_20261030`: 19.229 observações, 429 companhias, nenhuma mudança inesperada, lacunas internas de 28.127 para 28.006 |
| Excel | `PAINEL_FUNDAMENTOS_MESTRADO_v17.xlsx` |

**Células só com a causa `motor_v17`, lidas uma a uma.** Wilson Sons e Serena: DVA e DFC diferem em poucos milhares de reais, arredondamento de um demonstrativo em R$ mil que a tolerância lia na escala errada. RJ Capital 2013-03-31: a guarda de método do DFC fecha o FCO TTM.

**Escala suspeita.** 6 linhas saem da lista porque foram corrigidas (`painel/explicacao_escala_suspeita_v17.csv`). Duas delas tinham ativo zero e a v16 as explicava como valor confirmado pela companhia. Esse rótulo estava errado.

**Rótulos de operando.** `accumulated_operand_naming` renomeia as colunas `__gap_operand`. O gerador do release falha se um rótulo nascer ou sumir fora das companhias com causa.

**Limitação.** IGB em 2011: ver [formacao_v17_20261030](../formacao_v17_20261030/LEIA_ME.md).

## Preparação

## O que foi gerado

`preparar_v17.py` gera tudo nesta pasta, com recibo em `preparar_v17.json`:

| Passo | Saída | Conteúdo |
|---|---|---|
| `politica` | `scope_policy_v17.json` | v16.2 + 23 entradas novas e a correção da Méliuz 107957: 83 entradas |
| `catalogo` | `documentary_control_rules_v8.json` | v7 + 966 regras de zero + 818 de fator; 3.488 regras do IGB com data, local e motivo novos |
| `politicaB` | `policy_B_v17.json` | `use_analytical_scale` nas duas tolerâncias e `declared_scale_guard` |
| `controles` | `account_controls_reviewed_v12.parquet` | v11 com 55 documentos recalculados pelo catálogo v8 e `mechanical_zero_windows`; nenhuma linha com controle anterior mudou sem regra |
| `contas` | `{basic,legacy,current}_candidate_accounts_v17[_reapresentado].parquet` | conta 2.03.09 acrescentada: 35.160 linhas no PIT, 40.093 no reapresentado; nenhuma linha antiga mudou |
| `dicionario` | `basic_dictionary_v17.json`, `painel/dicionario_suplemento_v17.csv` | variáveis novas |
| `contratos` | `dependency_contract_{integracao,reintegracao}_v17.json` | `dfc_method_guard` (3.095 ids, 13 escopos), `basis_status_evidence`, receitas e identidade da conta nova |
| `configs` | 7 configurações de estágio e 8 em `configs/` | saída em `C:/motor_execucoes/v17_20261030` |
| `scripts` | `rodar_v17.sh`, `rodar_piloto_v17.sh`, `copiar_para_o_projeto.py` | derivados dos da v16.2, com a contagem de cada troca conferida |

Também há `piloto_v17.py`, `rodar_piloto_reapresentado_v17.sh` e `comparar_v17_v16_2.py`.

**Chaves:** `mechanical_zero_windows` entra na política de `AccountingControls`. `MECHANICAL_ZERO_WINDOW_` entra em `prior_year_balance_zero_comparative_rules` nas duas configurações básicas. `accumulated_operand_naming` entra nas três configurações de lacunas. Nenhuma chave `strict` se aplica a esta rodada: `signal_previous_selection_strict` e `event_dates_strict` são da formação, e `strict_checks` é do portão de pesquisa.

## Conta 2.03.09

**Evidência** (`preparar_v17.json`, `conta_2_03_09`):
- Todo balanço consolidado traz a linha: são 40.095 linhas de 2.03 e 40.095 de 2.03.09, com um rótulo só. Quem não tem minoritários publica zero.
- Nenhum balanço individual tem a linha, entre 46.867 linhas individuais de 2.03: o formulário individual não tem essa conta.
- Das 19.229 observações da v16.2, 9.849 têm valor, 6.522 têm zero, 2.855 estão em escopo individual e 3 são consolidadas com patrimônio e sem a linha (Rede Energia 2012-09 e 2012-12, CELG Par 2021-03). Nenhuma dessas 3 está na base.
- Na base v16.2, 752 linhas de 41 companhias estão em escopo individual.

**Decisão:**

| Observação | `equity_noncontrolling` | `equity_controlling` |
|---|---|---|
| Consolidado com a linha | 2.03.09 | 2.03 − 2.03.09 |
| Escopo individual, herdado ou por entrada de escopo | NA, nunca zero | 2.03 do individual, que não tem não controladores |
| Consolidado sem a linha, ou com a linha restrita | NA | NA |

Rio 2023-12 é o exemplo: a entrada de saldo substitui a janela, `equity_noncontrolling` fica NA e `equity_controlling` é 1.822.144.000.

**Como a conta é feita sem editar o motor.** O motor não subtrai contas, `estimation_preparation` não tem operação de diferença, e o contrato só reescreve linhas que já existem. Por isso o dicionário cria as linhas e o contrato de integração faz a conta:
- `equity_noncontrolling` lê 2.03.09.
- `equity_controlling` lê 2.03 com o rótulo do individual. No consolidado o rótulo não confere: fica NA, sem nova tentativa em corte adiado.
- `equity_noncontrolling_gate` lê 2.03 com um rótulo impossível: é sempre NA no estágio. O `alias` da 2.03.09 só o muda se a linha foi lida, e as receitas com `only_if_dependency_changed` rodam só nesse caso.

As mesmas regras valem para `_prior_year_at_current_cutoff` e `_average`. Uma identidade do contrato confere a subtração. A rota foi testada no piloto; ainda precisa da aprovação do pesquisador.

**Colunas novas (9):** `equity_noncontrolling`, `equity_controlling` e seus `_prior_year_at_current_cutoff` e `_average`, além de `equity_noncontrolling_gate`, `..._gate_prior_year_at_current_cutoff` e `..._gate_average`. As três últimas são técnicas, e a `_average` do gate é sempre nula. O suplemento do dicionário cobre as nove.

**`RESTATED_VARS`** é fixa em `marketdata/services/panel_release.py:42-47`. Faltariam `equity_noncontrolling` e `equity_controlling`, mas não há exigência de edição para a Fase 3: nenhuma configuração da base lê coluna `*_restated` de patrimônio. Os valores reapresentados ficam em `painel_reapresentado`, que leva todas as variáveis.

## Piloto

16 companhias: Altona, Locamerica, Petz, Telebras, Raia Drogasil, Mater Dei, Armac, CCX, Méliuz, Rio Paranapanema, Springer, IGB, RJ Capital, Gerdau (GOAU), JBS e Schulz. Resultado em `conferencia_piloto_v17.json`.

| Camada | Resultado |
|---|---|
| Simulação da curadoria, nos estágios | 37 células, 37 iguais |
| Valores previstos no plano | 8 de 8 |
| `linhas_recuperadas.csv` | 35 variáveis, todas preenchidas |
| Causas contra a v16.2 | 789 células em 13 companhias, `outra` = 0, nenhuma observação entrou ou saiu |
| Conta nova | 742 observações: 570 conferem, 171 individuais, 1 por entrada de escopo; 0 erros e 0 na direção errada |
| `decisoes.csv` | 22 de 22 entradas lidas; 15 de 22 regras de zero na trilha |

**As 7 regras de zero fora da trilha não são falha.** Em CCX 27002, Armac 114649 e Rio 134350 a entrada de escopo troca as linhas marcadas antes da leitura. As quatro do Rio em 2024 ficam em observações que já leem o individual.

**JBS, Gerdau e Schulz** não têm nenhuma célula diferente: só ganham as colunas novas. Servem de controle de que as linhas 2.03.09 nas candidatas não mexem em mais nada.

**Mudanças de valor por companhia:**

| Companhia | Mudança | Causa |
|---|---|---|
| Armac 2022-03 | Receita, FCO e EBIT TTM previstos | `escopo_v17`, `regra_zero_v17` |
| Rio 2023-12 | Ativo de 0 a 3,69 bi e PL de 0 a 1,82 bi | `escopo_v17`, `regra_zero_v17` |
| Locamerica 2T17, 3T17 e 1T18 | FCO TTM previsto | `escopo_v17` |
| Raia 1T12 a 3T12 | TTM e crescimento voltam | `escopo_v17` |
| Springer 1T20 e 2T20 | Ativo de 32.852 a 32.852.000; TTM do 2T20 corrigido | `escala_v17` |
| IGB 1T11, 2T11 e 2012 | Ativo de 134.374 a 134.374.000; TTM de 2012 refeitos | `escala_v17`, `motor_v17` |

**Perdas com causa, a ler com atenção:**
- Armac 2022-03: `net_income_owners_ttm` de 86.029.000 para NA. O valor antigo somava comparativo zerado, e o individual não tem 3.11.01. `net_income_total_ttm` vai de 86.029.000 para 78.364.000.
- CCX 2013-03: `capex_ttm` e `fcf_ttm` para NA. O FCO vai de 414.044.000 para 414.092.000, como previsto.
- RJ Capital 2013-03: `cfo_ttm` de −1.142.416 para NA por `dfc_method_guard`, nas 2 células diretas, além de 2 derivadas.

**Reapresentado** (Petz, Locamerica, Armac; `conferencia_piloto_reapresentado_v17.json`): FCO da Petz no 3T21 igual nas duas versões, 191.509.000, sem entrada na v3. São 18 células, todas com causa, `outra` = 0.

**ICPC 09 e lacunas:** as configurações rodaram no recorte do piloto. O ICPC 09 muda 6 células de lucro, em IGB e Springer, pela correção de escala. O gate de lacunas acusa 27 itens, sem interromper a rodada: 20 de IGB, CCX, RJ Capital e Armac, todas com mudança no comparador, e 7 contagens por causa e variável. O release terá de classificar essa lista; `allowed_changes` cobre as companhias.

**Comparador:** a causa `motor_v17` por documento com escala corrigida é larga, porque só vê o documento. Por isso as células com ela como causa única saem em `motor_v17_so`, para leitura uma a uma. As 3 células do IGB em 2012-09, que passaram a fechar, foram lidas assim: a trilha da v16.2 citava 9734 e 10485 como reapresentação com valores 1000× menores. A causa é `escala_v17`, e o comparador agora as classifica assim.

## Tempo e recursos

| Medida | Valor |
|---|---|
| Piloto PIT (16 companhias, 742 observações) | regeneração 194 s, reintegração 34 s |
| Piloto reapresentado (3 companhias) | 1 min 41 s |
| Menor memória livre no piloto | 12,6 GB, sem interrupção |
| Rodada v16.2 inteira | 2 h 28 min (PIT 53 min, reapresentado 73 min) |
| Estimativa da v17 | 2 h 30 a 2 h 40 |
| Disco livre | 78 GB |

A estimativa parte da duração da v16.2 e soma o aumento das candidatas (5,7% no básico, 2,3% no legado, 1,6% no corrente). A proporção por observação do piloto não serve para projetar, porque ele concentra companhias grandes.

O NA novo nas observações individuais não pesa: essas observações já eram refeitas em corte adiado, porque `net_income_owners` nunca existe no individual (342 células NA nas 171 observações individuais do piloto). Telebras, com 47 de 62 observações individuais, custa 0,045 s por observação no básico; JBS e Schulz, só consolidadas, custam 0,21 s. Nenhuma célula da conta nova veio de corte adiado.
