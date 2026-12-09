# Parte I2: reconferência do PR 20 depois da correção de D1 e D2 (`claude/acumulado-contraditado-20261209`, e0a065e)

Conferência só de leitura, feita em 09/12/2026 na trilha da rodada4 (`C:/motor_execucoes/vivo_rodada4`), no clone do público
(`C:/motor_execucoes/conferencia_20261209`) em checkout destacado em e0a065e. Mesmo ambiente da parte I (P314, `MKL_THREADING_LAYER=sequential`,
`MKL_CBWR=COMPATIBLE`, `PYTHONUTF8=1`, `PYTHONHASHSEED=0`, `POLARS_MAX_THREADS=2`), um processo por vez. Scripts em `../scripts/i2_*.py.txt`.
Os doze contratos (`contrato_<visão>_<A|Bt|Bf|C|Dt|Df>.json`, cerca de 330 kB cada) e `i2_1_company_rows.parquet` ficaram no PC, em
`C:/motor_execucoes/conferencia_20261209/saida/parte_i2`; `i2_3_contratos.py` e `i2_1_lista.py` os refazem.

**O que o PR mudou.** (1) `accumulated.extend` grava em cada entrada da trava `same_year_to_date` e `same_quarter_alone`: toda outra linha da mesma
companhia, conta e janela em que a contradição continua (`case()` contra o esperado). O motor barra essas linhas com o veredito da linha original.
(2) A célula cujas somas leem linha barrada e cuja rota do acumulado é válida e não lê linha barrada recebe a rota do acumulado (fórmula
`accumulated_route_where_quarter_sums_read_contradicted_row`). (3) Com `restated_row_decides=true`, a linha refeita em documento posterior também
desempata, na data de entrega dele. Medi com `true` (a regra do commit) e com `false` (a mesma regra com a chave trocada): contratos `Bt`/`Dt` e `Bf`/`Df`.

## Resumo

1. **D1 corrigido.** As 17 linhas repetidas que a trava passou a levar são exatamente os 17 gêmeos da parte I: nenhum fica de fora, nenhuma linha
   entra que não deveria. As três linhas da mesma janela que ficam fora são os acumulados refeitos (que fecham com o esperado), como deve ser.
   - 004448 2026-06 deixa de receber −9.503.731 (lucro) e −9.504.618 (LAIR) pela rota do acumulado que lia o gêmeo. Fica a soma, −2.806.451 e
     −2.807.782, que também está errada, pelo 1T26 de sinal trocado (D4 da parte I, fora do alcance da regra).
   - Visão reapresentada, 004448 2025-06: com as regras do branch passa de −421.450 (errado) para −4.327.487 (certo), e o LAIR de −422.337 para
     −4.328.374.
   - Visão reapresentada, 008893: a trava agora alcança as células (antes só as da 025453 eram marcadas).
2. **D2 corrigido só em parte.** A rota nova preencheu as duas células da 020036 no PIT (2022-09: −108.589; 2022-12: −59.400; ambas certas). Nas três
   da 008893 (2023-06 na reapresentada, 2023-09 e 2024-03 nas duas visões) a célula continua vazia, embora o veredito no corte seja
   `quarter_alone_wrong` e a rota do acumulado seja válida e limpa (−274.311, −260.120, −276.408, todas certas).
   - **Causa.** `_hard_evidence(original_calc)` acha, dentro da `quarter_sum_route` barrada, a derivação rejeitada do trimestre
     (`continuity_not_applied: reported_period_reconciliation_conflict`) — o próprio sintoma da contradição. Isso põe
     `existing_ttm_scope_or_conflict_requires_resolution` nos alertas (modo completo), e o ramo novo exige que ele não esteja lá. Na 020036 a
     soma não tem essa derivação rejeitada, por isso passa.
   - **Possível correção.** Não contar como prova dura a evidência que está dentro de uma rota que a trava barrou (ou ignorar esse alerta no ramo
     novo quando a rota que o carrega é a barrada).
3. **Linha refeita (`restated_row_decides`).** Três vereditos novos, todos `accumulated_wrong`, todos de acordo com o documento, nenhum vira o
   veredito do ITR seguinte:
   - 020036, ITR mar/22 v2, conta 3.08: em 09/05/2023, pelo ITR de 31/03/2023 (`BR_CVM_020036|ITR|2023-03-31|1|126049`), que traz −126.403 como
     comparativo (o esperado);
   - 003077, ITR 3T22, conta 3.11.01: em 14/11/2023, pelo ITR de 30/09/2023 (`BR_CVM_003077|ITR|2023-09-30|1|132484`), que traz −14.919;
   - 019739, ITR 2T24: em 11/08/2025, pelo ITR de 30/06/2025 (`|150882`), que repete o veredito que o ITR seguinte já dava em 11/11/2024.
   - **Efeito no PIT: nenhum valor muda entre `true` e `false`.** As células do 3T22 e de mar/22 têm corte antes de 2023, e as seguintes não leem a
     linha barrada de modo que mude o valor.
   - **Efeito na reapresentada:** com `false`, a 003077 e a 020036 ficam `undecided` para sempre. Em `Bf` as somas são trocadas pela rota do
     acumulado com o mesmo valor; em `Df` a rota única da DRE derruba três valores certos da 003077 (`net_income_owners_ttm` 2022-09 −20.965,
     2023-03 9.405, 2023-06 48.007, motivo `dre_follower_without_value_on_leader_route`). Com `true` nada disso acontece. **`true` é melhor.**
4. **Contagens (PIT), na mesma base da parte I (células marcadas pela trava).**
   - **A→B: 12 valores retirados e 2 trocados.** Retirados: 6 certos (003077 2022-09; 004448 2025-06 ×2; 019739 2024-06; 020036 2022-03;
     024848 2023-06), 3 errados (008893 ×3) e 3 sem prova (010472). Trocados: 2 errados por certos (020036 2022-09 e 2022-12). Na parte I eram 14
     retirados: 6 certos, 5 errados e 3 sem prova.
   - **Correção do relato parcial:** os "14 retirados" que mandei antes contam todas as linhas TTM que mudam, não só as marcadas. Os 2 a mais
     são `net_margin_ttm` e `roa_ttm` da 004448 em 2025-06, derivados do lucro certo que sai.
   - **C→D: 13 retirados e 2 trocados** entre as marcadas (39 TTM retiradas contando a cascata). Retirados: 3 errados (004448 2025-06 ×2,
     020036 2022-03), 6 certos (008893 ×3, 003077, 019739, 024848) e 4 sem prova (010472 ×4, incluída a 2016-06 que vinha do gêmeo). Trocados: 2
     errados por outros errados (004448 2026-06, D4).
5. **Rota única da DRE.**
   - **PIT.** Das 44 linhas TTM da cascata da parte I, 22 ainda mudam e 14 ainda perdem valor (6 não nulos), todas na 008893 em 2023-09 e
     2024-03. As da 020036 voltaram, porque o income_tax foi preenchido.
   - **Visão reapresentada: aqui o D2' pesa mais.** Como agora a trava alcança a reapresentada (D1), C→Dt muda 164 linhas (na parte I eram 0).
     São 58 TTM retiradas (46 não nulas):
     - 008893: 24 TTM retiradas (12 não nulas), 8 em cada data (2023-06, 2023-09 e 2024-03), entre elas o income_tax que em C estava certo,
       mais 12 trocadas. Pelo C, é uma perda de valores certos causada pelo D2'; em A o income_tax estava errado;
     - 010472: 34 retiradas, sem prova;
     - 004448: 8 trocadas, de errado para certo em 2025-06 e de errado para errado em 2026-06.
6. **Custo.**
   - **Passo 1:** 2,2 s, com pico de 1,15 GB (company_rows 0,45 s; extend 0,04 s).
   - **Trava:** 5.119 bytes em JSON compacto (5.840 com `indent=1`) com `true`, e 4.889 com `false`. Dentro do contrato acrescenta 6.245 bytes
     com `indent=1`; eram 3.948.
   - **Passo 3:** 173 s para 8 companhias × 2 visões × 6 contratos, com **pico de 4,6 GB**. Passa dos ~4 GB porque o script segura as seis
     saídas de uma companhia ao mesmo tempo. Havia cerca de 18 GB livres e nada mais pesado rodando.

## Passo 1: a lista e as linhas repetidas (`i2_1_*`, `i2_2_*`, `resumo_i2_1.json`, `resumo_i2_2.json`)

Rodei `itr_rows`, `contradicted`, `extend(company_rows)` e `guard` como o `update._revenue_breaks` do branch. `company_rows` leu 21.400 linhas das 8
companhias.

| | `true` | `false` |
|---|---|---|
| Linhas listadas | 10 | 10 |
| `same_year_to_date` / `same_quarter_alone` | 7 / 10 | 7 / 10 |
| Último veredito | 7 `accumulated_wrong`, 1 `quarter_alone_wrong`, 2 `inconclusive` | 5, 1, 2 e 2 sem ITR seguinte |
| Bytes (compacto / `indent=1`) | 5.119 / 5.840 | 4.889 / 5.525 |

`i2_2_linhas_das_janelas.csv` traz as 40 linhas das janelas (acumulado e isolado) das 10 entradas: as 20 próprias, as 17 repetidas e 3 acumulados
refeitos. Cada uma tem documento, coluna (ÚLTIMO/PENÚLTIMO), data de entrega, valor, o resultado de `case()` e se entra na trava. As 17 repetidas:
16 são o comparativo PENÚLTIMO do ITR do mesmo trimestre do ano seguinte; 1 é a versão 1 do ITR mar/22 da 020036 (acumulado e isolado; sem data de
entrega em `documents_v16`, então não desempata).

Um detalhe: na 003077 o isolado repetido (14.956, comparativo do 3T23) entra em `same_quarter_alone`, embora o isolado seja o número certo. É
inofensivo: com `true`, a partir de 14/11/2023 o veredito é `accumulated_wrong` e o isolado é liberado; antes disso as duas linhas ficam barradas,
como a regra manda.

## Passo 2: os vereditos novos (`i2_2_vereditos_novos.csv`)

| Linha listada | Data | Veredito | Documento | Comparativo | Contra o documento? |
|---|---|---|---|---|---|
| 020036 mar/22 v2 3.08 | 09/05/2023 | `accumulated_wrong` | ITR 31/03/2023 (126049) | −126.403 = esperado | não |
| 003077 3T22 3.11.01 | 14/11/2023 | `accumulated_wrong` | ITR 30/09/2023 (132484) | −14.919 = esperado | não |
| 019739 2T24 3.11.01 | 11/08/2025 | `accumulated_wrong` | ITR 30/06/2025 (150882) | 164.345 = esperado | não; o ITR seguinte já dava o mesmo em 11/11/2024 |

Nenhum veredito novo na mesma data contradiz outro (o caso `inconclusive` por empate de data não ocorre). Nenhum isolado refeito desempata.

## Passo 3: efeito na trilha (`i3_*`, `i2_5_*`, `i2_6_*`, `resumo_i2_6.json`)

`i2_4_efeito.py` é a I3 da parte I com seis contratos. **Controle:** o contrato A reproduz a trilha reintegrada, 0 diferenças nas 8 companhias nas
duas visões.

| | PIT A→Bt | PIT A→Bf | PIT C→Dt | PIT C→Df | Reap. A→Bt | Reap. A→Bf | Reap. C→Dt | Reap. C→Df |
|---|---|---|---|---|---|---|---|---|
| Células TTM com marca | 27 | 27 | 27 | 27 | 17 | 25 | 17 | 25 |
| Rota do acumulado barrada | 13 | 13 | 13 | 13 | 9 | 9 | 9 | 9 |
| Soma do motor barrada | 22 | 22 | 22 | 22 | 10 | 18 | 10 | 18 |
| Soma dos aceitos barrada | 18 | 18 | 18 | 18 | 8 | 16 | 8 | 16 |
| Preenchidas pela rota nova | 2 | 2 | 2 | 2 | 0 | 6 | 0 | 6 |
| TTM retiradas (todas) | 14 | 14 | 39 | 39 | 6 | 6 | 58 | 61 |
| TTM trocadas | 2 | 2 | 6 | 6 | 0 | 6 | 8 | 11 |
| Linhas que mudam (todas) | 46 | 46 | 117 | 117 | 15 | 24 | 164 | 173 |

(Na parte I: PIT 23 marcadas, 14 retiradas, 0 preenchidas; reapresentada 2 marcadas e nenhuma mudança.) Nas colunas C→D, a maior parte das retiradas
é a cascata da rota única da DRE na 008893 e na 010472.

### Casos-âncora (R$ mil; `i2_5_celulas_foco.csv` traz todos os contratos, rotas, candidato e estado no corte)

**004448** (`net_income_total_ttm`; o LAIR se comporta igual)

| Visão, data | Rota do acumulado | Soma | B (t e f) | D (t e f) | Documento |
|---|---|---|---|---|---|
| PIT 2025-06 (corte 15/08/2025) | −421.450 (errada) | −4.327.487 (certa) | vazio, `undecided` | vazio | o certo é a soma; B e D ficam vazios até o ITR seguinte, como a regra manda |
| PIT 2026-06 (14/08/2026) | −9.503.731 (lê o gêmeo, barrada) | −2.806.451 | −2.806.451 | −2.806.451 (era −9.503.731 em C) | as duas erradas (D4); o documento dá cerca de −5,6 bi |
| Reap. 2025-06 | −421.450 (barrada) | −4.327.487 | −4.327.487 | −4.327.487 (era −421.450 em C) | bate |
| Reap. 2026-06 | −9.503.731 (barrada) | −2.806.451 | −2.806.451 | −2.806.451 | errado pelo D4 |

**008893** (`income_tax_ttm`)

| Visão, data | Rota do acumulado | Soma | Estado | B | D | Documento |
|---|---|---|---|---|---|---|
| PIT 2023-06 (14/08/2023) | −274.311 (barrada) | 216.027 (barrada) | `undecided` | vazio | vazio | certo −274.311; vazio pela regra |
| PIT 2023-09 (14/11/2023) | −260.120 (limpa) | 230.218 (barrada) | `quarter_alone_wrong` | vazio | vazio | certo −260.120; **D2 não preenche** |
| PIT 2024-03 | −276.408 (limpa) | 213.930 (barrada) | `quarter_alone_wrong` | vazio | vazio | certo −276.408; **D2 não preenche** |
| Reap. 2023-06 | −274.311 (lê outra linha, limpa) | 216.027 (barrada) | `quarter_alone_wrong` | vazio | vazio | certo −274.311; **D2 não preenche** |
| Reap. 2023-09 e 2024-03 | −260.120 e −276.408 | barradas | `quarter_alone_wrong` | vazio | vazio | idem |

Em C (sem trava) as três têm o valor certo, pela regra de conflito; a trava os retira. Em A tinham o valor errado.

**020036** (`income_tax_ttm`)

| Visão, data | Rota do acumulado | Soma | Estado | B (t e f) | D (t e f) | Documento |
|---|---|---|---|---|---|---|
| PIT 2022-03 (27/05/2022) | 179.608 (barrada, errada) | −73.198 (barrada, certa) | `undecided` | vazio | vazio | certo −73.198; vazio pela regra (o veredito só vem em 2023) |
| PIT 2022-09 (09/11/2022) | −108.589 (limpa) | −361.395 (barrada) | `undecided` | **−108.589, rota nova** | −108.589, rota nova | bate |
| PIT 2022-12 (15/02/2023) | −59.400 (limpa) | −312.206 (barrada) | `undecided` | **−59.400, rota nova** | −59.400, rota nova | bate |
| PIT 2023-03 (09/05/2023) | −13.589 | −13.589 | t: `accumulated_wrong`; f: `undecided` | −13.589 | −13.589 | sem mudança |
| Reap. 2022-09 e 2022-12 | −108.589 e −59.400 | iguais | t: liberada; f: `undecided` | t: igual a A; f: mesmo valor pela rota nova | idem | bate |

**003077** (`net_income_owners_ttm`): PIT 2022-09 (14/11/2022), soma −20.965 certa, vazio em B e D (`undecided`, corte antes de 14/11/2023).
Reapresentada: com `true` fica −20.965 em todos; com `false`, `Bf` usa a rota nova com o mesmo valor e `Df` fica vazio (seção 1, item 3).

## Passo 4: rota única da DRE (`i2_7_cascata_dre_44.csv`, `resumo_i2_7.json`)

As 44 linhas TTM da parte I (PIT, C→D, 008893 2023-09 e 2024-03, 020036 2022-09 e 2022-12, fora o income_tax): com e0a065e 22 ainda mudam e 14
perdem o valor (6 não nulos), 7 em cada data da 008893. Na parte I eram 34 (24 não nulos). `true` e `false` dão o mesmo.

## Defeitos que ficam

- **D2' (novo nome do resto do D2).** A célula da 008893 com veredito `quarter_alone_wrong` e rota do acumulado limpa continua vazia, porque a
  derivação rejeitada dentro da soma barrada conta como prova dura (`_hard_evidence`) e vira o alerta que o ramo novo não aceita. São 3 células
  de `income_tax_ttm` (2 no PIT, 3 na reapresentada) e, pela rota da DRE, 14 TTM no PIT e 24 na reapresentada, todas da 008893.
- **D3 resolvido para 020036 e 003077 com `true`**, na data do documento do ano seguinte. No PIT a célula do próprio trimestre continua vazia,
  porque o corte dela é anterior.
- **D4 inalterado:** 004448 2026-06 fica com a soma −2.806.451 (errada pelo 1T26), agora sem a alternativa de −9,5 bi.
