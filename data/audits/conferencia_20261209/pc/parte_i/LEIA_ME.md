# Parte I: o ITR seguinte desempata o acumulado contraditado (PR 20, `claude/acumulado-contraditado-20261209`, e67009f)

Conferência só de leitura, feita em 09/12/2026 na trilha da rodada4 (`C:/motor_execucoes/vivo_rodada4`). A regra conferida é a decisão de
09/12/2026, do cartão "ITR seguinte desempata; sem ele, vazio".

- **O que a regra faz.** Quando o acumulado do ITR contradiz o trimestre isolado do mesmo documento, nenhuma das duas rotas vale até o ITR
  seguinte ser entregue. Depois da entrega, vale a rota que o ITR seguinte confirma (o acumulado dele menos o isolado dele).
- **Onde rodou.** No clone do público, `C:/motor_execucoes/conferencia_20261209`, em checkout destacado em e67009f.
- **Ambiente.** P314, com `MKL_THREADING_LAYER=sequential`, `MKL_CBWR=COMPATIBLE`, `PYTHONUTF8=1`, `PYTHONHASHSEED=0` e `POLARS_MAX_THREADS=2`.
  Um processo por vez. O pico foi de 3,6 GB, no passo 3 da visão reapresentada.
- **Scripts.** Ficam em `../scripts/i*.py.txt`.
- **Contratos montados.** Os oito `contrato_<visão>_<A-D>.json` (cerca de 330 kB cada) ficaram no PC, em
  `C:/motor_execucoes/conferencia_20261209/saida/parte_i`. O `i3a_contratos.py` os refaz.

## Resumo

1. **A lista bate com a esperada.** São 10 linhas, 8 documentos e 8 companhias. Os vereditos do ITR seguinte não contrariam nenhum documento
   que leiam: a 004448 dá `accumulated_wrong` e a 008893 dá `quarter_alone_wrong`, como na parte G. A 010472 e a 025453 dão `inconclusive`.
   A 020036 e a 003077 não têm ITR seguinte, porque são o 3º trimestre do exercício, e ficam barradas para sempre. Nas duas, o comparativo do
   ano seguinte prova que o errado é o acumulado.
2. **A trava custa pouco.** O passo 1 leva 1,7 s e chega a 1,1 GB. A trava tem 3.255 bytes e acrescenta 3.948 bytes ao contrato.
3. **Controle.** O contrato da rodada4 sem a trava reproduz a trilha reintegrada, linha a linha: 0 diferenças em 68.040 linhas PIT e em
   73.224 linhas reapresentadas.
4. **Defeito 1: a trava não alcança o mesmo número errado com outro canonical_id.** O ITR do ano seguinte repete o número errado como
   comparativo (PENÚLTIMO). Há 17 desses "gêmeos".
   - **Na visão reapresentada a trava não muda nenhum valor.** As células leem o gêmeo, não a linha listada. Com o contrato da rodada4 ficam
     valores errados, como a 008893 em 2023-06, 2023-09 e 2024-03.
   - **No PIT, com as regras do branch,** a 004448 em 2026-06 recebe −9,50 bi pela rota do acumulado, que lê o gêmeo.
5. **Defeito 2: a rota `accumulated_route_confirmed_by_next_quarterly_document` não preencheu nenhuma célula.** Quando o veredito já é
   `quarter_alone_wrong` no corte, as células seguintes só leem a linha barrada pela soma. A rota do acumulado delas é limpa e não lê
   nenhuma linha listada. Mesmo assim, a célula fica vazia em vez de usar essa rota.
   - Isso acontece na 008893 em 2023-09 e 2024-03, e na 020036 em 2022-09 e 2022-12.
   - Com a rota da DRE do branch, o vazio leva junto a DRE dessas datas: mudam mais 44 linhas TTM, das quais 34 perdem o valor (24 não nulos;
     10 eram zero).
6. **No PIT, a célula do próprio trimestre contraditado nunca é preenchida.** O corte dela é a entrega do próprio ITR, antes do ITR seguinte.
   - Das 14 células TTM retiradas no PIT com o contrato da rodada4, 6 tinham o valor que o documento sustenta, 5 tinham valor errado e 3 ficam
     sem prova.

## Passo 1: a lista (`i1_lista_contraditados.csv`, `i1_guard.json`, `resumo_i1.json`)

Rodei `itr_rows`, `contradicted` e `guard` como o `update.py` do branch faz. As entradas foram:

- as seis tabelas de contas da rodada4: basic, legacy e current, cada uma nas versões pit e `_reapresentado`;
- `insumos/documents_v16.parquet`, com `filing_date`, que é o `DOCUMENTS` do `update.py`;
- a regra `data/live/acumulado_contraditado.json` do commit, com `confirm_tolerance` 0,05.

| | |
|---|---|
| Linhas ITR lidas (DRE, ÚLTIMO, uma por canonical_id) | 354.260 |
| Linhas listadas / documentos / companhias | 10 / 8 / 8 |
| Por caso | 9 `sinal_trocado`, 1 `outra_escala` (025453) |
| Último veredito gravado | 5 `accumulated_wrong`, 1 `quarter_alone_wrong`, 2 `inconclusive`, 2 sem ITR seguinte |
| Tempo | 1,7 s no total (itr_rows 1,0 s, contradicted 0,7 s) |
| Memória | 118 MB no início, 1.104 MB depois de itr_rows (pico de 1.106 MB), 713 MB no fim |

As colunas novas `isolado_canonical_id` e `desempates` estão no csv. `desempates` traz, para cada versão do ITR seguinte, a data de entrega,
o veredito e o documento.

## Passo 2: os vereditos contra os documentos (`i2_desempates.csv`, `i2_desempates.json`)

Valores em R$ mil. O acumulado implicado pelo ITR seguinte é o acumulado dele menos o isolado dele. Para checar a regra por fora, li também o
comparativo (PENÚLTIMO) do ITR do mesmo trimestre do ano seguinte.

| Linha | Acumulado | Isolado | Esperado | Implicado pelo ITR seguinte (entrega) | Veredito da regra | Comparativo do ano seguinte | Contra o documento? |
|---|---|---|---|---|---|---|---|
| 004448 2T25 3.07 | 1.937.029 | −861.883 | −1.969.006 | −1.952.629 (14/11/2025) | `accumulated_wrong` | repete os dois | não |
| 004448 2T25 3.09 | 1.937.473 | −861.661 | −1.968.562 | −1.952.629 (14/11/2025) | `accumulated_wrong` | repete os dois | não |
| 004448 2T25 3.11 | 1.937.473 | −861.661 | −1.968.562 | −1.952.629 (14/11/2025) | `accumulated_wrong` | repete os dois | não |
| 008893 2T23 3.08 | −248.588 | 249.133 | 241.750 | −248.588 (14/11/2023) | `quarter_alone_wrong` | repete os dois | não |
| 010472 2T15 3.07 | −11.605 | −25.690 | 11.297 | −23.138 (12/11/2015) | `inconclusive` | repete os dois | não (ver abaixo) |
| 020036 mar/22 v2 3.08 | 126.403 | −64.346 | −126.403 | não há ITR seguinte | não há (barrada para sempre) | **−126.403: acumulado errado** | sem veredito |
| 003077 3T22 3.11.01 (basic) | 14.919 | 14.956 | −14.919 | não há ITR seguinte | não há (barrada para sempre) | **−14.919: acumulado errado** | sem veredito |
| 019739 2T24 3.11.01 (basic) | −164.345 | −569.471 | 164.345 | 164.345 (11/11/2024) | `accumulated_wrong` | 164.345: acumulado errado | não |
| 024848 2T23 3.11.01 (basic) | 122.121 | 4.224 | −122.121 | −122.121 (09/11/2023) | `accumulated_wrong` | repete os dois | não |
| 025453 2T26 3.11.01 (basic) | 151 | 0 | 153.527 | 311.544 (28/10/2026) | `inconclusive` | não há | não (ver abaixo) |

- **004448 e 008893.** Os vereditos coincidem com a leitura da parte G: acumulado errado na 004448 e isolado errado na 008893.
- **020036.** A parte G esperava `accumulated_wrong`, e o comparativo do ITR mar/23 confirma. A regra não chega a nenhum veredito: o exercício
  vai de julho a junho, então o ITR de março é o 3º trimestre, e depois dele vem a DFP. É o limite que a docstring já aponta. As duas rotas
  ficam barradas para sempre, embora o documento do ano seguinte mostre qual número está errado.
- **003077.** Mesmo caso da 020036: ITR do 3T22 e o comparativo do 3T23 dá −14.919.
- **010472.** O resultado `inconclusive` é coerente com os documentos.
  - O acumulado do 1T15 foi refeito: o ITR do 1T16 traz 5.329 como comparativo, contra os 36.987 originais.
  - Assim, nenhum par de números do 2T15 fecha: −11.605 de acumulado, −25.690 de isolado e −23.138 implicado pelo ITR seguinte.
  - O "sinal trocado" pode ser coincidência: 11.297 e −11.605 diferem em só 308.
- **025453.** Os dois números do documento estão errados.
  - O isolado do 2T26 é 0. O acumulado é 151, e o 3T26 implica 311.544, perto do lucro consolidado do semestre (3.11), que é 311.392.
  - O rótulo `outra_escala` vem por acaso, porque 151 / 153.527 fica perto de 1/1.000.
  - Barrar as duas rotas está de acordo com o documento.

Nenhum veredito da regra contraria o documento. O ponto fraco é o contrário: nos dois casos de 3º trimestre a regra não decide, embora haja
prova no ano seguinte.

## Passo 3: efeito na trilha (`i3_*.csv`, `i4_*.csv`, `resumo_i4.json`)

**Como rodei.** Usei `analytical_contract.apply_contract` do branch, que é o mesmo passo de `reintegrate_panel`, sem predecessores. A entrada
foi `<visão>/regeneracao/integration_partitions/<cia>.parquet` das 8 companhias, nas duas visões. Montei quatro contratos (`i3a_contratos.py`):

- **A**: o contrato de reintegração da rodada4;
- **B**: A mais a trava da I1;
- **C**: A mais as regras do branch em `data/live` que o `update.py` grava: identidade do lucro, conflito de rotas, rota da DRE e versão
  substituída. A versão substituída foi calculada como no `update.py`. Deixei de fora `vehicle_prior_year_stock`, que precisa das companhias
  predecessoras e não lê acumulado;
- **D**: C mais a trava.

Comparo A com B, isto é, a trava sobre a rodada4, e C com D, a trava sobre o conjunto do branch. O controle A reproduz a trilha reintegrada:
0 diferenças em valor, status, fórmula e motivos.

Contagens das células TTM das 8 companhias:

| | PIT A→B | PIT C→D | Reapresentada A→B | Reapresentada C→D |
|---|---|---|---|---|
| Células TTM com marca da trava | 23 | 23 | 2 | 2 |
| Rota do acumulado barrada | 9 | 9 | 1 | 1 |
| Soma do motor barrada | 22 | 22 | 2 | 2 |
| Soma dos trimestres aceitos barrada | 18 | 18 | 0 | 0 |
| Valores TTM retirados (só as células marcadas) | 14 | 14 | 0 | 0 |
| Preenchidas por `accumulated_route_confirmed_by_next_quarterly_document` | **0** | **0** | 0 | 0 |
| Estado do veredito no corte (undecided / quarter_alone_wrong / inconclusive) | 16 / 3 / 4 | 16 / 3 / 4 | 0 / 0 / 2 | 0 / 0 / 2 |
| Linhas que mudam, todas as variáveis | 41 (17 TTM, 28 valores retirados) | 156 (61 TTM, 103 retirados) | 0 | 0 |

- **De onde vem a diferença entre A→B e C→D.** Vem da rota da DRE do branch. Quando `income_tax_ttm` fica sem rota na 008893 (2023-09 e
  2024-03) e na 020036 (2022-09 e 2022-12), receita, EBIT, LAIR e EBITDA dessas datas também saem, com o motivo
  `dre_routes_without_common_route`. Os demais motivos são os índices que dependem delas.
- **Células dos trimestres seguintes.** As que só leem o isolado estão em `i3_celulas_marcadas_pit.csv`, com a soma marcada e o estado no
  corte. Exemplos: 008893 2023-09, 2023-12 e 2024-03 (`quarter_alone_wrong`), e 020036 2022-06 a 2023-03.
- **A lista completa, por célula.** Fica em `i3_celulas_marcadas_<visão>.csv`, com o valor antes e depois, a fórmula depois, os motivos, as
  rotas, o candidato e o estado no corte. As mudanças de todas as variáveis estão em `i3_mudancas_pit.csv`.

As 14 células TTM retiradas no PIT, contra o documento:

| Antes do valor retirado | Células | Quais |
|---|---|---|
| Valor que o documento sustenta (com A) | 6 | 003077 2022-09; 004448 2025-06 (2); 019739 2024-06; 020036 2022-03; 024848 2023-06 |
| Valor errado (com A) | 5 | 008893 2023-06, 2023-09, 2024-03 (somas com o isolado errado); 020036 2022-09 e 2022-12 (ver abaixo) |

Na 020036 em 2022-09 e 2022-12, a soma lê o trimestre abr–jun/22, que é derivado do acumulado de nove meses (o número errado): anual de
jun/22 menos o acumulado de mar/22. Por isso a soma e a rota do acumulado diferem em −252.806 = −2 × 126.403 nas cinco datas da 020036.
Em 2022-06, a DFP dá −117.217, que é o valor da rota do acumulado; a soma daria −370.023.
| Sem prova | 3 | 010472 2015-06, 2015-09, 2016-03 |

Com C, a conta muda:

- passam a ser retirados 3 valores errados, que tinham vindo da rota do acumulado errado: 004448 2025-06 (2), pela regra de conflito, e
  020036 2022-03, pela rota do próprio motor;
- são retirados 8 valores certos: 003077, 008893 (3), 019739, 020036 2022-09 e 2022-12, e 024848;
- ficam 3 sem prova.

### As duas células pedidas

Valores em R$ mil.

**004448 2025-06, `net_income_total_ttm`** (corte 15/08/2025; o ITR seguinte é de 14/11/2025)

| Rota | Valor | Contra o documento |
|---|---|---|
| Rota do acumulado | −421.450 | errada: lê o +1.937.473 |
| Soma do motor e soma dos aceitos | −4.327.487 | certa: o acumulado corrigido dá −421.450 − 3.906.035 = −4.327.485 |
| A (rodada4) | −4.327.487 | bate |
| B | vazio (`undecided`) | — |
| C (branch) | −421.450 (`accumulated_route_preferred_over_disagreeing_quarter_sum`) | errado |
| D | vazio | — |

`profit_before_tax_ttm` se comporta igual: −422.337 na rota do acumulado e −4.328.374 nas somas. Na trilha PIT a célula de 2025-06 tem uma
única data de conhecimento, então nunca chega a ver o ITR seguinte e fica vazia. A trava troca um valor certo (A) ou errado (C) por vazio.

**008893 2023-06, `income_tax_ttm`** (corte 14/08/2023; o ITR seguinte é de 14/11/2023)

| Rota | Valor | Contra o documento |
|---|---|---|
| Rota do acumulado | −274.311 | certa: o ITR seguinte confirma o acumulado |
| Soma do motor e soma dos aceitos | 216.027 | errada: usa o isolado +249.133, quando o certo é −248.588 − (−7.383) = −241.205; diferença de 490.338 |
| A | 216.027 | errado |
| B | vazio | — |
| C | −274.311 | bate |
| D | vazio | — |

**As células seguintes da 008893.** Em 2023-09 (corte 14/11/2023, mesmo dia do ITR seguinte, então o veredito já vale) e em 2024-03:

- **A** tem 230.218 e 213.930. Os dois estão errados, porque as somas leem o isolado do 2T23.
- **B e D** ficam vazios.
- **C** usa a rota do acumulado, −260.120 e −276.408. Ela não lê nenhuma linha listada e está certa.

É o defeito 2, descrito abaixo.

## Passo 4: tamanho e custo

- **Tamanho da trava (`i1_guard.json`).** 3.255 bytes em JSON compacto e 3.683 bytes com `indent=1`. Dentro do contrato, como o `update.py`
  grava (`indent=1`), acrescenta 3.948 bytes. Em JSON compacto acrescenta 3.292 bytes (316.225 → 319.517 no PIT A→B). Fica igual nas duas
  visões.
- **Passo 1.** 1,7 s, com pico de 1,1 GB.
- **Passo 3.** 51 s com pico de 2,8 GB no PIT e 61 s com pico de 3,6 GB na visão reapresentada, para as 8 companhias × 4 contratos.

## Passo 5: defeitos

**D1. O mesmo número errado com outro canonical_id passa pela trava.** Arquivos: `i3_gemeos.csv`, `i4_reapresentada_celulas_que_leem_gemeos.csv`
e `i5_celulas_que_leem_gemeos*.csv`.

- **Por que a trava não pega.** O guard guarda só o canonical_id da linha ÚLTIMO do ITR listado. O ITR do mesmo trimestre do ano seguinte
  repete o acumulado e o isolado como comparativo (PENÚLTIMO), com outro canonical_id. São 17 gêmeos nas 8 companhias. Na 020036 há também
  a versão 1 do mesmo ITR, que nenhuma célula lê.
- **Visão reapresentada.** É ela que lê esses comparativos: 49 células TTM leem um gêmeo, e em 39 o gêmeo está numa rota. A trava só marca
  as 2 células da 025453. Ficam, por exemplo:
  - **008893 `income_tax_ttm` com o contrato da rodada4:** 216.027 em 2023-06, 230.218 em 2023-09 e 213.930 em 2024-03. Os três estão
    errados e ficam em B. Em D ficam −274.311, −260.120 e −276.408, que estão certos, mas por causa da regra de conflito, não da trava;
  - **004448 2025-06, com as regras do branch:** em D, −421.450 (lucro) e −422.337 (LAIR), pela rota do acumulado errado;
  - **004448 2026-06, com as regras do branch:** em D, −9.503.731 (lucro) e −9.504.618 (LAIR).
- **PIT.** 20 células TTM leem um gêmeo, em datas um ano depois. Com as regras do branch, 3 recebem o valor de uma rota que lê o gêmeo,
  pela regra de conflito:
  - **004448 2026-06 `net_income_total_ttm` = −9.503.731.** A conta é anual de 2025 (−4.343.371) + 1S26 (−3.222.887) − 1S25 do comparativo
    do 2T26 (+1.937.473). A soma dos trimestres dá −2.806.451;
  - **`profit_before_tax_ttm` na mesma data** = −9.504.618;
  - **010472 2016-06 `profit_before_tax_ttm`** = −193.075.
- **Possível correção.** A trava teria de listar também as linhas de mesma companhia, escopo, conta, janela e valor (os comparativos que
  repetem o número), ou ser conferida por período e conta em vez de por canonical_id.

**D2. A rota do acumulado confirmada nunca é usada; com isso, a célula fica vazia mesmo com uma rota limpa.**

- **Quando o caminho `accumulated_route_confirmed_by_next_quarterly_document` dispara.** Só quando a rota do acumulado da célula lê uma linha
  listada e o veredito no corte é `quarter_alone_wrong`. No PIT isso não acontece: a célula do trimestre listado tem corte antes do ITR
  seguinte. Na visão reapresentada, as células leem o gêmeo.
- **As células seguintes.** A 008893 em 2023-09 e 2024-03 lê o isolado errado só pelas somas. A rota do acumulado delas não lê linha
  listada, então `confirmed` fica `None` e a célula fica vazia.
- **O mesmo acontece com o veredito `undecided`.** É o caso da 020036 em 2022-09 e 2022-12. Lá as somas leem o acumulado errado, pelo
  trimestre abr–jun/22 derivado dele. A rota do acumulado limpa existe (−108.589 e −59.400), está certa e não é usada.
- **Valores perdidos.** São 4 valores certos de `income_tax_ttm`, que com o contrato da rodada4 eram 2 errados na 008893 e 2 errados na
  020036 (as somas). Com a rota da DRE, mudam mais 44 linhas TTM dessas datas: 34 perdem o valor (24 não nulos, 10 eram zero), entre
  receita, EBIT, LAIR, EBITDA, as `round7__` e os índices que dependem delas.
- **Possível correção.** Quando só as somas leem uma linha barrada e a rota do acumulado não lê nenhuma, a rota do acumulado poderia ser
  usada nas mesmas condições do ramo `CONFIRMED`.

**D3. Terceiro trimestre do exercício: barrado para sempre, mesmo com prova no ano seguinte.**

- **Casos.** A 003077 (3T22) e a 020036 (mar/22, exercício de julho a junho) ficam sem veredito.
- **Efeito.**
  - Com o contrato da rodada4, saem 2 valores certos que vinham das somas: 003077 2022-09 (−20.965) e 020036 2022-03 (−73.198). As somas
    da 020036 em 2022-09 e 2022-12 (−361.395 e −312.206) estavam erradas e saem, corretamente.
  - Com as regras do branch, a 020036 em 2022-03 tinha 179.608, da rota do acumulado errado, e esse valor sai, corretamente. Mas em
    2022-09 e 2022-12 saem os valores certos da rota do acumulado (D2).
- **A prova que existe.** O comparativo do ITR do mesmo trimestre do ano seguinte desempataria os dois: −126.403 e −14.919, iguais ao
  esperado.

**D4. Fora do alcance da regra, mas da mesma família: o 1T26 da 004448 com sinal trocado.**

- **O que está errado.** O ITR do 1T26 traz lucro de +1.403.811 mil no 3.11. O 2T26 implica −1.403.367: acumulado −3.222.887 menos
  isolado −1.819.520.
- **Por que a regra não pega.** O primeiro trimestre não tem acumulado anterior.
- **Efeito.** Por isso, em 2026-06 as duas rotas da 004448 estão erradas: a soma dá −2.806.451 e o acumulado dá −9.503.731. O valor que os
  documentos sustentam fica perto de −5,6 bi. O erro do 1T26 já está na rodada4 e não foi criado pelo PR.
- **Possível correção.** Aplicar o mesmo teste do ITR seguinte ao 1T, comparando o acumulado do 2T menos o isolado do 2T com o 1T.

**Escolhas que tomei e que mudam números:**

- a visão reapresentada usa a mesma trava (o `update.py` grava um guard só para as duas visões);
- a "leitura documental" do passo 2 é o comparativo do ITR do ano seguinte, não o PDF;
- "valor que o documento sustenta" no passo 3 é a rota cujas linhas o veredito ou o comparativo não contradizem.
