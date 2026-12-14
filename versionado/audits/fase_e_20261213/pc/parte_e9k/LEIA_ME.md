# E9k: a medição da E9j refeita sobre o PR 107 corrigido (b958e45)

Medição de 14/12/2026, só leitura de dados; nada gravado em `versionado/live` e nada apagado.

O commit b958e45 do branch `claude/project-thread-fsu1j0` corrige os dois achados da E9j (`parte_e9j/LEIA_ME.md`):
- `AdvancedResearch.factory` passa `contradicted_zero_comparative_rules` ao motor das etapas legacy e current;
- `drop_superseded_warmup` não deixa uma linha marcada no corte (zero desmentido) tirar da história o próprio período.

O código novo só age com a chave. Por isso só o estado C (chave + M3) foi refeito. A e B são os da E9j, e os controles refeitos também, com o mesmo arquivo (sha256 19c0a0dc…).

O código rodou de `C:/motor_execucoes/wt_e9k_codigo`, um worktree em b958e45. Os scripts conferem o caminho do `marketdata` e o commit antes de começar. Cada passo pesado rodou sozinho pelo `conferir`, com teto de 4 GB. Na reapresentada, a integração foi feita companhia por companhia (passo 4, como na E9j).

**O C′ da E9j não serve de comparação aqui.** Ele é do código 70cc903, então C′→C mistura a correção com o M3. O efeito do M3 não foi medido de novo no b958e45; na E9j ele era nulo.

## Resultado A→C (nos 106 blocos e fora)

| visão | par | células que mudam | citam bloco | fora | viram NA | saem de NA | valor muda | NA `documented_window_not_reported` em C |
|---|---|---|---|---|---|---|---|---|
| PIT | A→C, E9j | 335 | 335 | 0 | 74 | 34 | 3 | 130 |
| PIT | A→C, E9k | 297 | 297 | 0 | 55 | 36 | 9 | 81 |
| PIT | B→C, E9k | 139 | 139 | 0 | 0 | 45 | 4 | |
| reapresentada | A→C, E9j | 1.505 | 1.503 | 2 | 272 | 99 | 180 | 671 |
| reapresentada | A→C, E9k | 1.356 | 1.356 | **0** | 135 | 164 | 249 | 207 |
| reapresentada | B→C, E9k | 1.042 | 1.040 | 2 | 12 | 251 | 99 | |

`etapas.json` mostra que, de B para C, agora mudam também as partições das etapas legacy e current:
- PIT: 7 companhias em legacy e 7 em current;
- reapresentada: 15 em cada.

Na E9j não mudava nenhuma. As partições de C conferem com os hashes do `regeneration_checkpoints.json` nas três etapas e nas duas visões.

## K1: as células da etapa current (43 PIT, 567 reapresentada) e o EBITDA da 027650

A lista da E9j tinha todas as células que mudavam de A para C e ficavam NA `documented_window_not_reported` em C vindas da current. Muitas já eram NA em A. Situação de cada uma em C (`k1_<visao>.csv`):

| | PIT | reapresentada |
|---|---|---|
| células | 43 | 567 |
| A tinha valor, C tem o mesmo valor | 0 | 16 |
| A tinha valor, C tem outro valor (o zero de A trocado pelo valor do próprio período) | 1 | 42 |
| A não tinha valor, C tem valor | 2 | 14 |
| ficam NA por outra regra do motor, não pelo zero | 35 | 356 |
| ficam NA ainda `documented_window_not_reported` | 5 | 139 |

- **A PIT** da 020540 2011-12 é a célula que muda de valor: `invested_capital_prior_year` vai de 0 a R$ 1.119,5 milhões.
- **Os NA por outra regra** levam motivos como `own_construction_capitalized_DDA_scope_unresolved`, `estimated_DDA_no_valid_period_candidate`, `accounting_basis_context_insufficient`, `valid_ttm_routes_disagree` e `nonpositive_denominator`. Com o zero fora, a conta passa a ter valor, e as conferências do motor sobre esse valor se aplicam. Os 139 e 5 que seguem `documented_window_not_reported` estão explicados no K4.
- **027650, EBITDA de 2023-12 a 2024-09** (`k1_027650_ebitda.csv`). Em A, o EBITDA era 0 / 27.000 / −45.000 / −110.000 mil. Em C, 2023-12 volta a 0. Os outros três trimestres ficam NA com `own_construction_capitalized_DDA_scope_unresolved`.
  - Em A, a DDA da DVA de 2023 vinha zerada pelo bloco, e a conferência do escopo da DDA não tinha o que conferir.
  - Com a DVA de 2023 do próprio período (DFP 2023), aparece DDA. A regra do motor para DDA com construção própria capitalizada não se resolve, então o NA vem dessa regra, com causa, e não do zero.

## K2: 020540, fluxos de 2010 e os dois zeros da reapresentada (`k2_020540.csv`)

| célula | A | B | C (E9k) |
|---|---|---|---|
| PIT 2011-12, `revenue_ttm_prior_year_at_current_cutoff` | 0 | NA | 104.167.000 |
| PIT 2011-12, `ebit_ttm_prior_year_at_current_cutoff` | 0 | NA | −10.364.000 |
| PIT 2011-12, `net_income_total_ttm_prior_year_at_current_cutoff` | 0 | NA | −15.713.000 |
| PIT 2011-12, `net_income_owners_ttm_prior_year_at_current_cutoff` | 0 | NA | −15.713.000 |
| PIT 2011-12, `cfo_ttm_prior_year_at_current_cutoff` | 0 | NA | 2.233.000 |
| reapresentada 2010-12, `revenue_ttm` / `ebit_ttm` / `net_income_total_ttm` / `net_income_owners_ttm` / `cfo_ttm` | 0 | NA | os mesmos cinco valores |
| reapresentada 2010-12, `lease_outside` e `capex_intangible_ttm` | 0 | NA | 0 |

- Os valores são os da DFP 2010 (5130), por exemplo a receita consolidada de 104.167.000.
- As variações `*_ttm_yoy` de 2011-12 ficam NA nos três estados: a 020540 não tem receita de 2011 comparável.
- `lease_outside` e `capex_intangible_ttm` voltam a zero, e com isso a reapresentada não tem mais nenhuma célula fora dos blocos (K5).

## K3: 003190, as 17 células PIT de 2014-06-30 (`k3_003190.csv`, `k3_auditoria_diferida.json`)

**Não voltam:** as 17 ficam NA em C. A diferença contra A é por célula, porque A tinha valor e C não tem.
- Exemplos dos valores de A: `revenue_ttm` 1.478.065.000, `ebit_ttm` 282.261.000, `net_income_total_ttm` 986.275.000.
- Os dois valores de cada célula estão no CSV.

**Causa, provada pelo passo 8:** regenerei só a 003190 em C, com a busca diferida instrumentada.
- No corte de 19/09/2014 a célula é NA (`account_period_not_available_at_cutoff`) e a busca diferida tenta 21/11 e 24/11/2014.
- Em 21/11, com a chave, o zero do 1º semestre de 2013 (comparativo marcado do ITR 2T14 v3) sai, e fica o próprio período, o ITR 2T13 v2 (42817). Com isso, a rota acumulada passa a existir: DFP 2013 v2 + 6M14 − 6M13.
- Essa rota não bate com a soma dos quatro trimestres:

  | célula | soma dos trimestres | rota acumulada | diferença |
  |---|---|---|---|
  | receita | 1.478.065.000 | 1.460.134.000 | 17.931.000 |
  | EBIT | 282.261.000 | 280.556.000 | 1.705.000 |

- O motor recusa (`valid_ttm_routes_disagree`, limite de 4.000), e a busca diferida não aceita a célula.
- Em A, a rota acumulada não tinha valor válido e a soma dos trimestres passava sozinha.

**Leitura:** o PR não erra aqui. O valor de A só passava porque o zero escondia uma segunda rota, e essa rota discorda: as versões v2 de 21/11/2014 não fecham entre trimestres e semestre. Pela regra do projeto, sem prova consistente a célula fica NA com causa. Se o pesquisador quiser escolher uma rota quando elas discordam, é uma decisão nova, igual para todas as companhias, e não é do PR 107.

## K4: as NA "outras" da E9j (7 PIT, 31 reapresentada) e as que seguem NA documented_window_not_reported

As NA "outras" da E9j estão em `k4_<visao>.csv`:
- **PIT, 7:** todas da 024929 (FCO de 2022-06 a 2023-06), e todas continuam NA.
- **Reapresentada, 31:** 6 voltam com valor. As 25 restantes ficam NA:
  - 14 por outra regra: `nonpositive_denominator`, `account_period_not_available_at_cutoff`, empresa veículo e base contábil sem prova após reapresentação;
  - 11 ainda com `documented_window_not_reported`, explicadas abaixo.

O passo 6 confere, uma a uma, toda célula que fica NA `documented_window_not_reported` em C: 81 na PIT e 207 na reapresentada (`na_em_C_<visao>_causas.csv`). Para cada zero excluído na linhagem, procura a linha do próprio período entregue até o corte efetivo.

| causa | PIT | reapresentada |
|---|---|---|
| variável `*_same_doc*`, que por definição usa o mesmo documento | 70 | 0 |
| o zero excluído é de outra regra (MECHANICAL_ZERO_COMPARATIVE / _WINDOW, da E9h e anteriores), que a chave não alcança | 6 | 193 |
| zero desmentido sem linha do próprio período no corte | 5 | 14 |
| zero desmentido **com** linha do próprio período, e a célula NA | **0** | **0** |

- **Outra regra (193 na reapresentada, 6 na PIT).** São quase todas da 020540, de 2011-03 a 2012-09, e da 024929.
  - O zero excluído é um comparativo de 2011 em ITR de 2012 (16665, 20042), com regras `MECHANICAL_ZERO_COMPARATIVE_*`, ou uma janela de 2010 no ITR 3T11 (12778), com `MECHANICAL_ZERO_WINDOW_*`.
  - A chave age só sobre o prefixo `MECHANICAL_ZERO_CONTRADICTED_`, como decidido. Nos comparativos de 2011 o próprio período existe (ITR 1T11 8001, ITR 2T11 10818).
  - Estender a substituição a esses prefixos seria uma decisão nova, não um defeito do b958e45.
- **Sem linha do próprio período (14 na reapresentada, 5 na PIT).** São 024929 (DFC 6.02.03 consolidada, 1º semestre de 2021, ITR 119130) e 026441 (DFC 6.02.03 e 6.01.01.02 individual, 9M21, ITR 121831).
  - O próprio período não traz essa conta, então não há valor com documento e a célula fica NA.

## K5: nada fora dos 106 blocos, e o documento que ficou (agora em todas as etapas)

- **Fora dos blocos.** A→C tem 0 células que não citam linha dos 106 blocos, nas duas visões. As 2 da reapresentada na E9j (`lease_outside` e `capex_intangible_ttm` da 020540 2010-12) voltaram ao valor de A. De B para C elas aparecem como as 2 "fora", porque voltam de NA para 0.
- **O documento que ficou** (`substituicoes_<visao>_C.csv`). Agora a contagem cobre as três etapas: os nós com substituição passam de 524 para 1.195 na PIT e de 1.789 para 7.067 na reapresentada.

| | PIT | reapresentada |
|---|---|---|
| células com substituição | 519 | 2.679 |
| com o documento do próprio período | 459 | 2.488 |
| com outro documento | 60 | 219 |
| outro documento com valor diferente do próprio período | **0** | **0** |
| outro documento sem próprio período conhecido no corte | 0 | 0 |
| zero vindo de outro documento (o próprio período também zero) | 10 | 72 |
| zero confirmado pelo próprio período (N1) | 176 | 1.018 |

Os outros documentos continuam três: ITR 2T11 da 020540, DFP 2011 da 022128 e DFP 2014 da 003190. A maior diferença é zero.

## K6: tempo e memória de C

| rodada | E9j (70cc903) | E9k (b958e45) |
|---|---|---|
| PIT, total | 539 s, pico 3,42 GB | 547 s, pico 3,48 GB |
| PIT, por etapa (basic / legacy / current) | 77 / 100 / 198 s | 80 / 100 / 198 s |
| reapresentada, até o conferir parar no teto (concatenação) | 613 s, 4,18 GB | 714 s, 4,05 GB |
| reapresentada, por etapa | 108 / 144 / 282 s | 107 / 143 / 276 s |
| integração da reapresentada por companhia | 101 s, 1,96 GB | 100 s, 2,04 GB |

- O tempo por etapa foi medido pela data dos arquivos das partições.
- O aquecimento que lê a linha do tempo dos controles não muda o tempo das etapas: diferença de até 3 s por etapa. O pico sobe 0,06 GB na PIT.
- Os 100 s a mais na reapresentada são da concatenação depois da etapa current, até o conferir parar o processo no teto. Não são do motor.

## Arquivos

| arquivo | o que é |
|---|---|
| `comparacao_<visao>.json`, `celulas_<visao>_A_para_C.csv`, `celulas_<visao>_B_para_C.csv` | Contagens e células que mudam. |
| `substituicoes_<visao>_C.csv` | O documento que ficou em cada substituição, com o próprio período e a diferença. |
| `etapas.json` | B×C por etapa e conferência dos checkpoints. |
| `na_em_C_<visao>_causas.csv`, `na_em_C_<visao>_causas.json` | Cada NA `documented_window_not_reported` em C, com os zeros excluídos e a causa. |
| `k1_*.csv`, `k2_020540.csv`, `k3_003190.csv`, `k4_*.csv`, `itens_k.json` | Os itens K1 a K4, célula a célula, com A, B e C. |
| `k3_auditoria_diferida.json` | A busca diferida da 003190 2014-06-30 em C, refeita nos cortes de 21/11 e 24/11 com a linhagem. |
| `rodadas_picos.txt` | Tempos e picos. |
| `scripts/` | Passos 2 a 8: cópias dos da E9j com o código b958e45, mais o 6 (causas do NA), o 7 (itens K) e o 8 (busca diferida da 003190). |

Os arquivos grandes ficaram fora do git, em `C:/motor_execucoes/fase_e_20261214/e9k`.
