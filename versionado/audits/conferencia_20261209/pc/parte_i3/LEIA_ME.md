# Parte I3: checagem final do PR 20 (`claude/acumulado-contraditado-20261209`, 138b270)

Conferência só de leitura, feita em 09/12/2026 na trilha da rodada4 (`C:/motor_execucoes/vivo_rodada4`). Usei dois worktrees destacados do clone do
público, um em e0a065e e outro em 138b270 (`C:/motor_execucoes/conferencia_20261209_i3/<commit>`). O ambiente é o mesmo da I2: P314,
`MKL_THREADING_LAYER=sequential`, `MKL_CBWR=COMPATIBLE`, `PYTHONUTF8=1`, `PYTHONHASHSEED=0` e `POLARS_MAX_THREADS=2`, com um processo por vez.

Os scripts estão em `../scripts/i3_*.py.txt`. As saídas por commit, visão, companhia e contrato (240 MB, em parquet) ficaram no PC, em
`C:/motor_execucoes/conferencia_20261209/saida/parte_i3/saidas`. Valores em R$ mil.

**O que mudou em 138b270.** Em `accepted_quarters.accept_key`, a evidência dura (`_hard_evidence`) só impede a rota do acumulado se estiver fora da
rota barrada pela trava. Para saber isso, a função apaga da cópia do cálculo as rotas listadas em `contradicted` e procura de novo (`other_hard`).
O ramo novo passa a aceitar o bloqueio `existing_ttm_scope_or_conflict_requires_resolution` quando ele vem só da rota barrada, e passa a exigir
`QUARTER_CONTRADICTED` nos bloqueios (ou a soma do motor entre as rotas barradas). Fora isso, nada muda entre e0a065e e 138b270 em `marketdata` e
`data/live` (`git diff --stat`), então a trava e os contratos da I2 (`i2_1_guard_*.json`, `contrato_<visão>_<A|Bt|Bf|C|Dt|Df>.json`) valem para os
dois commits.

## Resumo

1. **008893: as três células passam a ter o valor certo, pela rota do acumulado.** Fica vazia só a 2023-06 do PIT, como a regra manda.

   | Imposto de renda em 12 meses | Valor e0a065e (B e D) | Valor 138b270 (B e D) | Conta |
   |---|---|---|---|
   | Reapresentada 2023-06 | vazio | **−274.311** | −248.588 (1S23) + 35.609 (2022) − 61.332 (1S22) |
   | PIT e reapresentada 2023-09 | vazio | **−260.120** | −235.185 (9M23) + 35.609 − 60.544 (9M22) |
   | PIT e reapresentada 2024-03 | vazio | **−276.408** | −36.628 (1T24) − 247.163 (2023) + 7.383 (1T23) |
   | PIT 2023-06 (corte 14/08/2023) | vazio | vazio | veredito `undecided` até 14/11/2023 |

   - A fórmula é `accumulated_route_where_quarter_sums_read_contradicted_row`, e o estado do veredito no corte é `quarter_alone_wrong`.
   - **Os valores batem com o documento.** Cada acumulado aparece igual no ITR ou DFP do período e no comparativo do ano seguinte. O ITR 3T23
     (`BR_CVM_008893|ITR|2023-09-30|1|132667`) confirma o 1S23 de −248.588 (9M −235.185 menos 3T +13.403; parte G, `g3_documento.json`). O
     isolado do 2T23, +249.133, é que está com o sinal trocado.
   - A rota do acumulado não lê linha barrada. A única exceção é a reapresentada 2023-06: lá ela lê o comparativo do 1S23 no ITR 2T24 (`7d7b…`,
     em `same_year_to_date`), que o veredito `quarter_alone_wrong` libera, porque é o acumulado confirmado.
   - **As outras variáveis dessas linhas voltam ao valor do C.** São 7 TTM por data no PIT e 8 na reapresentada: LAIR, EBIT, `round7__ebit`,
     receita, `round7__revenue`, `discontinued_profit` e `asset_turnover`, mais o próprio imposto na reapresentada. Em e0a065e a rota única da DRE
     as retirava.
   - O lucro líquido em 12 meses (828.071, 884.274 e 924.340) não mudava e continua igual ao C.
   - **Fora das TTM** (de `i3_mudancas.csv`): com o imposto certo, os seis índices de imposto e retorno (`tax_rate_proxy`, `nopat_proxy`,
     `roic_proxy`, `research_tax_rate`, `nopat_research` e `roic_research`) passam a ser preenchidos em B e D nessas datas. Em A ficavam vazios,
     com o imposto de sinal trocado. Em D todos ficam iguais ao C.
   - A única diferença de D para C na 008893 (TTM ou não) é o PIT 2023-06: o imposto e esses seis índices, que ficam vazios até o veredito.
     Os `ebit_ttm_yoy_panel`, `revenue_ttm_yoy_panel`, EBITDA e dívida/EBITDA que mudam entre e0a065e e 138b270 voltam ao valor do C.
   - Em B, sem as regras do branch, o lucro fica no valor do A (1.318.409, 1.374.612 e 1.414.678), como na I2. Isso não depende da trava.
2. **Cascata da rota única da DRE.**
   - PIT: das 44 células da parte I, nenhuma perde valor. As 44 ficam iguais ao C (eram 14 perdidas na I2, 6 delas não nulas).
   - Reapresentada, C→Dt: a 008893 não perde nenhuma das 24 TTM que perdia na I2. As 24 voltam iguais ao C.
   - Três dessas 24 ainda aparecem como mudança: são os três impostos de renda, que trocam só a fórmula
     (`accumulated_route_preferred…` → `accumulated_route_where…`), com o mesmo valor.
   - Com `false` (Df) o resultado é o mesmo.
3. **Regressão: fora da 008893, só a 010472 muda, e só na reapresentada.** As outras seis companhias (004448, 020036, 003077, 019739, 024848 e
   025453) dão exatamente o resultado da I2, nos seis contratos e nas duas visões (0 linhas diferentes). No PIT, nenhuma companhia além da 008893
   muda.
   - **010472, reapresentada:** o LAIR em 12 meses de 2015-09 e 2016-03 passa a ser preenchido pela rota do acumulado, com −64.335 e −184.764.
     O estado do veredito é `inconclusive`, e a rota não lê nenhuma linha barrada. São 6 linhas em B (o LAIR e, por data, `tax_rate_proxy` e `nopat_proxy`, que mudam de fórmula e continuam vazios) e 38 em D,
     porque a rota da DRE devolve à data os seguidores: receita, imposto, lucro, margens, ROA, ROE, giro e os `yoy_panel` de 2015-09 a 2017-03.
   - **Causa, lida no cálculo de e0a065e:** é o mesmo mecanismo da 008893. A soma barrada de cada data traz duas derivações rejeitadas
     (`compatible_ytd_difference`, `continuity_not_applied: reported_period_reconciliation_conflict`): a do 3T15 (9M15 menos 1S15) e a do 2T15
     (1S15 menos 1T15). As duas leem o 1S15 repetido no ITR 2T16 (`2e4825ab…`), que está na trava (`same_year_to_date`). É o sintoma da
     contradição, não uma prova de outro trimestre. A poda de 138b270 tira exatamente isso.
   - Em D os valores ficam **iguais ao C**, também fora das TTM. De D para C, na 010472 reapresentada, só mudam 2015-06 e a cascata de 2016-06
     (e os `yoy_panel` de 2016-06 e 2017-06), como na I2. Em B o LAIR troca a soma dos trimestres (−61.558 e −181.987), que lê o 2T15 barrado, pela rota do
     acumulado.
   - **Nenhuma célula preenchida pela rota do acumulado é provada errada pelo documento, mas duas são preenchidas sem prova** (010472
     reapresentada, 2015-09 e 2016-03). A lista completa está em
     `i3_rota_do_acumulado.csv`. Nos dois commits, nos seis contratos e nas duas visões, a fórmula aparece em 4 companhias:
     - 020036: as duas células da I2, sem mudança;
     - 003077: só em Bf, as mesmas da I2;
     - 008893: as do item 1;
     - 010472: as duas novas, descritas a seguir.
   - **010472, o que o documento diz.**
     - O LAIR do 2T15 é incoerente dentro dos próprios documentos. Há três leituras do 1S15:
       - acumulado de −11.605 (ITR 2T15, repetido no ITR 2T16);
       - 1T reapresentado de 5.329 mais o isolado de −25.690, que dá −20.361;
       - 9M de −56.275 menos o 3T de −33.137, que dá −23.138.
     - Por isso o veredito é `inconclusive`, e a célula do 2T15 continua vazia.
     - A rota do acumulado de 2015-09 não lê o 2T15: soma o 9M15 (−56.275, ITR 3T15, repetido no ITR 3T16) ao ano de 2014 reapresentado
       (−19.441, comparativo da DFP 2015) e subtrai o 9M14 reapresentado (−11.381, comparativo do ITR 3T15). A de 2016-03 soma o 1T16 (887) ao
       ano de 2015 (−180.322, DFP 2015 e DFP 2016) e subtrai o 1T15 reapresentado (5.329).
     - Os números publicados dão dois totais de 12 meses: −61.558 e −181.987 pelos trimestres isolados (com o 2T15 de −25.690), e −64.335 e
       −184.764 pelos acumulados. A diferença de 2.777 é a incoerência do 2T15, e o documento não diz qual dos dois está certo.
     - **Classifico como sem prova: nenhum dos dois é provado errado, e nenhum é provado certo.** Pela convenção do projeto, o que não tem prova
       fica NA. Isso é uma questão de regra para o pesquisador: um veredito `inconclusive` numa data
       anterior deve ou não deixar a rota do acumulado limpa preencher as datas seguintes? O código de 138b270 deixa, para todas as companhias.
       Antes, essas células só ficavam vazias por acidente, pelo alerta que este commit remove.
4. **Contagem final, base das células marcadas pela trava** (a mesma da I2, com 27 células no PIT e 17 na reapresentada).

   | | Retiradas: certas | erradas | sem prova | Trocadas | Preenchidas pela rota do acumulado |
   |---|---|---|---|---|---|
   | **PIT A→Bt** | 6 | 1 | 3 | 4, todas de errado para certo | 4 (as mesmas 4 trocadas) |
   | I2 (e0a065e) | 6 | 3 | 3 | 2 | 2 |
   | **Reapresentada A→Bt** | 0 | 0 | 1 | 5: 3 de errado para certo e 2 sem prova | 5 (as mesmas 5 trocadas) |
   | I2 (e0a065e) | 0 | 3 | 3 | 0 | 0 |

   - **PIT, retiradas certas:** 003077 2022-09; 004448 2025-06, lucro e LAIR; 019739 2024-06; 020036 2022-03; 024848 2023-06. Todas ficam
     vazias até o veredito, como a regra manda.
   - **PIT, retirada errada:** 008893 2023-06 (+216.027; o certo é −274.311, que a regra deixa vazio até 14/11/2023).
   - **PIT, retiradas sem prova:** 010472 2015-06, 2015-09 e 2016-03.
   - **PIT, trocadas:** 020036 2022-09 (−361.395 → −108.589) e 2022-12 (−312.206 → −59.400); 008893 2023-09 (+230.218 → −260.120) e 2024-03
     (+213.930 → −276.408).
   - **Reapresentada, trocadas:** 008893 2023-06, 2023-09 e 2024-03 (de errado para certo); 010472 2015-09 e 2016-03, LAIR (−61.558 → −64.335 e
     −181.987 → −184.764, sem prova). A retirada é a 010472 2015-06, LAIR (−55.270, sem prova).
   - **As preenchidas não somam às trocadas.** Cada uma delas é também uma troca: o valor do A existia e estava errado (ou sem prova).
   - **Contando todas as TTM:** no PIT A→Bt são 12 retiradas e 4 trocadas. As 2 retiradas a mais são `net_margin_ttm` e `roa_ttm` da 004448 em
     2025-06, derivadas do lucro certo que sai. Na reapresentada são 1 retirada e 5 trocadas.
   - **C→Dt** (com as regras do branch, que é como a próxima rodada sairia):
     - **PIT:** 11 retiradas entre as marcadas, que são 4 certas (003077, 008893 2023-06, 019739, 024848), 3 erradas (004448 2025-06 ×2,
       020036 2022-03) e 4 sem prova (010472). Há 2 trocadas de errado para errado (004448 2026-06, D4) e 4 preenchidas com o mesmo valor do C. Ao
       todo são 23 TTM retiradas; na I2 eram 39.
     - **Reapresentada:** 2 retiradas, ambas sem prova (010472 2015-06 e 2016-06, LAIR). Há 4 trocadas da 004448: 2025-06 de errado para certo,
       2026-06 de errado para errado (D4). As 5 preenchidas têm o mesmo valor do C. Ao todo são 12 TTM retiradas (a 010472 2015-06 mais as 11 de
       2016-06); na I2 eram 58.

## Controles (`i3_controles.json`)

- **A de 138b270 contra a trilha reintegrada:** 0 diferenças nas 8 companhias e nas duas visões.
- **A e C entre e0a065e e 138b270:** 0 diferenças. Sem trava o ramo novo não é alcançado.
- **e0a065e refeito contra a I2:** reproduz linha a linha o `i3_mudancas.csv` da I2 nos oito pares. São 46, 46, 117 e 117 linhas no PIT e 15, 24,
  164 e 173 na reapresentada, sem nenhuma linha só de um lado. O harness é, portanto, o mesmo da I2.
- **Código que rodou:** cada execução grava `git rev-parse HEAD` e o caminho de `accepted_quarters`, e confere que `other_hard` está no código só em
  138b270 (`log_rodar_<commit>_<visão>.json`).

## Arquivos

| Arquivo | O que tem |
|---|---|
| `i3_regressao.csv` | As 478 linhas que mudam entre e0a065e e 138b270, de qualquer contrato e visão, com as marcas da trava nas TTM. 008893 PIT: 14 (B) e 64 (D); reapresentada: 21 e 96. 010472 reapresentada: 6 e 38. |
| `i3_rota_do_acumulado.csv` | Toda célula com a fórmula da rota do acumulado nos dois commits, com as origens da rota e a interseção com a trava. |
| `i3_foco_008893.csv` | Toda TTM da 008893 em 2023-06, 2023-09, 2023-12 e 2024-03, nos seis contratos e nos dois commits, com as rotas e o estado do veredito. |
| `i3_mudancas.csv`, `i3_celulas_marcadas.csv` | Os mesmos arquivos da I2, com 138b270. |
| `i3_celulas_marcadas_resultado.csv` | As marcadas que mudam de valor ou de fórmula (base do item 4). |
| `resumo_i3_contagens.json` | As contagens do item 4 por visão e par, com o valor da I2 ao lado (`na_i2`) quando difere. |
| `i3_cascata_pit_44.csv`, `i3_cascata_reapresentada_008893_24.csv`, `resumo_i3_cascata.json` | Item 2, em três grupos: ainda vazias, iguais ao C e com outro valor. |

## Custo

- **Passo 1:** uma visão e um commit por processo, uma companhia e um contrato por vez, gravando cada saída em disco antes da próxima. Pico de
  1,9 GB no PIT e 2,6 GB na reapresentada, de 82 a 97 s por execução (4 execuções). Ficou abaixo dos ~4 GB pedidos.
- **Passos 2 e 3:** leem só os parquets enxutos.

## O que fica

- **D2' resolvido.** As três células da 008893 têm o valor certo nas duas visões (o PIT 2023-06 fica vazio pela regra), e a cascata da DRE não perde
  nenhum valor.
- **Decisão nova para o pesquisador:** o veredito `inconclusive` deve ou não impedir a rota do acumulado limpa nas datas seguintes? Hoje é só a
  010472 na reapresentada (2015-09 e 2016-03): o valor é igual ao C e nenhum documento o contradiz, mas também não há prova.
- **D4 inalterado:** 004448 2026-06 continua com −2.806.451.
- **Rodei também `false` (Bf/Df):** muda o mesmo que `true` na 008893 e na 010472. Na reapresentada, `Df` continua derrubando os três valores certos
  da 003077, como na I2.
