# Parte K: primeiro trimestre com sinal trocado ou em outra escala

Conferência de 09/12/2026, só leitura. Scripts em `../scripts/k_*.py.txt` (`k1_medir`, `k2_zip`, `k3_veredito`, `k4_celulas`, `k5_rad`,
`k6_resumo`, `k7_ajustes`). Código do motor lido em `C:/motor_execucoes/publico_klmn` (PR 20 com o PR 21, b8976770). Nada foi escrito na rodada4 nem no
worktree público. Não rodei git.

## 1. O mecanismo, em português simples

- O ITR traz, para cada conta da DRE, duas colunas: o trimestre isolado e o acumulado do exercício.
- No primeiro trimestre do exercício as duas colunas são a mesma coisa. O documento não tem, dentro dele, outro número para conferir.
- A regra do PR 20 compara o acumulado com "acumulado do ITR anterior + trimestre isolado". O 1T não tem ITR anterior no exercício, então
  fica fora (o próprio `accumulated.py` declara esse limite).
- Só dá para contradizer o 1T olhando para a frente:
  - **ITR seguinte (2T):** acumulado de seis meses menos o trimestre isolado tem de dar o 1T;
  - **ITR do ano seguinte:** a coluna do exercício anterior (comparativo) repete a janela do 1T.
- Quando o ITR 2T não fecha com o 1T, há três números em jogo (1T, 6M e 2T isolado) e a conta não diz qual está errado. Na 008893
  (parte G) o errado era o isolado. Aqui o errado pode ser o 1T, o 6M ou o 2T isolado.
- O comparativo do ano seguinte que só repete o número suspeito (o "gêmeo" da parte I, D1) não prova nada: o erro costuma ser copiado.
- O 1T do exercício foi definido pela **janela**, não pelo calendário: a linha cuja janela começa no início do trimestre do documento, num
  documento sem acumulado mais longo para a conta, e que é o começo do acumulado do ITR seguinte. Dez companhias têm exercício que não
  começa em janeiro e entram do mesmo jeito.

## 2. Medição (`k1_medir`, `k1_pares.csv`, `resumo_k1.json`)

Seis tabelas de contas da rodada4, todos os ITR de 2011 a 2026, DRE. Teste com a função `case()` do PR e as constantes de
`data/live/acumulado_contraditado.json`: `factor` 1.000, `factor_tolerance` 0,05, `mirror_tolerance` 0,05, piso de R$ 1 milhão,
`confirm_tolerance` 0,05 (a parte G3 usou 1%).

| item | número |
|---|---|
| linhas da DRE de ITR lidas, sem repetição | 786.202 |
| documentos de 1T | 5.762 |
| linhas de 1T com ITR seguinte | 79.638 |
| pares (linha de 1T × versão do ITR seguinte) | 95.990 |
| pares que fecham dentro do piso | 92.129 |
| **pares com caso** | **156** (69 de sinal trocado, 87 de outra escala) |
| janelas (companhia, escopo, conta, 1T) | 104 (23 de sinal trocado, 81 de outra escala) |
| documentos de 1T | 28, de 22 companhias |
| só nas tabelas PIT | 116 pares, 103 janelas, 24 documentos |

- Por conta (janelas): 3.01 (10), 3.05 (16), 3.07 (17), 3.08 (14), 3.09 (17), 3.11 (17), 3.11.01 (13).
- O fator 1.000 pega o documento inteiro: 81 janelas em 9 companhias. O sinal trocado costuma pegar uma conta só.
- **Controle.** A regra do PR 20 refeita com a mesma carga dá 11 linhas (`k1_controle_pr20.csv`): as 10 da parte I e mais a versão 1 do
  ITR de mar/22 da 020036. Essa versão só existe em `documents_v16_reapresentado.parquet`, que o PR não lê. Fora isso, bate linha a linha.
- **Sobreposição com o PR 20:** 1 par (025453, ITR 2T26, 3.11.01). O resto é novo.
- **Âncora 004448, 1T26, consolidado, 3.11:** +1.403.811 mil no ITR 1T; 6M −3.222.887 menos 2T −1.819.520 dá −1.403.367. Bate com o D4
  da parte I. As contas 3.05, 3.07 e 3.09 do mesmo documento também entram.

Pernas gravadas no csv, uma coluna cada:

| perna | o que é | o que prova |
|---|---|---|
| P2 | ITR 2T: 6M − 2T isolado | só cria a contradição |
| P3 | ITR 3T: 9M − 3T isolado | confirma ou derruba o 6M; não inocenta o 2T isolado |
| C1 | comparativo do 1T no ano seguinte | igual ao suspeito é gêmeo; igual ao implicado é 1T refeito |
| C2 | comparativo do 2T no ano seguinte (6M e isolado) | mostra se o 6M ou o 2T isolado foram refeitos |
| V | versão posterior do ITR 1T com a linha refeita | 1T errado |
| V2 | versão posterior do ITR 2T que fecha com o 1T | seguinte errado |
| D1, D2 | outros quadros do mesmo ITR (DRA 4.01, DMPL 5.05.01, DRE individual 3.11, 3.11 − 3.11.02) | contradizem a linha da 3.11 ou da 3.11.01 |
| H | identidade da DRE na coluna | só descritiva: fecha mesmo com o documento inteiro errado |

## 3. Quem está errado, pelo documento (`k3_veredito`, `k3_vereditos_*.csv`, `resumo_k3.json`)

Provas aceitas: V, C1 e D1 para "1T errado"; V2, C2 e D2 para "seguinte errado". Provas dos dois lados, ou nenhuma: inconclusivo. A P2 e
a P3 não entram no veredito (a P3 fica como indício), para não julgar as opções com a mesma perna que elas usam. Os quadros D vêm dos
dados abertos (`k2_zip`, `k2_zip_linhas.csv`), lidos como CSV em memória com `python -I`. Das pernas D só vale o "contradiz".

| veredito | pares | pares PIT | janelas | documentos de 1T |
|---|---|---|---|---|
| `primeiro_errado` | 110 | 77 | 66 | 18 |
| `seguinte_errado` | 37 | 34 | 31 | 8 |
| `inconclusivo` | 9 | 5 | 4 | 4 |
| misto entre versões (021067) | | | 3 | |

Três pares têm leitura manual (colunas `veredito_leitura` e `motivo_leitura`): 004448 3.07 e 3.09, e 025453 3.11.01. Só pelas provas
seriam 108, 36 e 12.

Por companhia e documento:

| companhia, 1T | caso | contas | veredito | prova |
|---|---|---|---|---|
| **004448, 1T26** | sinal | 3.07, 3.09, 3.11 (3.05 inconclusiva) | `primeiro_errado` | DRE consolidada +1.403.811; DRA e DMPL do mesmo ITR −1.365.991; individual −1.365.543; ITR 3T confirma o 6M |
| 001562, 1T22 | sinal | 3.11.01 | `primeiro_errado` | +4.285 na DRE, −4.285 na DMPL; 3.11 = −3.246 só fecha com o sinal trocado |
| 020990, 1T26 | sinal | 3.11.01 | `primeiro_errado` | +329.000 contra 3.11 de −329.000 no mesmo ITR |
| 021148, 1T22 | sinal | 3.11.01 | `primeiro_errado` | +67.341 contra DMPL e individual de −67.341 |
| 004820, 1T19 | sinal | 3.08 | `primeiro_errado` | versão 2 do ITR 1T refaz a linha |
| 013439 1T23, 019100 1T12, 022187 1T20 | sinal | 3.08, 3.08, 3.07 | `primeiro_errado` | comparativo do ano seguinte refeito |
| 021067, 1T19 | sinal | 3.09, 3.11, 3.11.01 | versões 1 a 3: `primeiro_errado`; versões 4 e 5 contra o ITR 2T v1: `seguinte_errado` | 5 versões de cada ITR; a linha refeita decide |
| 011215 1T17, 019771 1T19, 022519 1T11, 022608 1T14, 023426 1T23, 026247 1T21 | escala | DRE inteira | `primeiro_errado` | comparativo do ano seguinte na escala certa |
| 015458, 1T23 | sinal | 3.11.01 | `seguinte_errado` | o ITR 2T traz 3.11.01 negativa com 3.11, DMPL e individual positivos |
| 022691, 1T25 | sinal | 3.11.01 | `seguinte_errado` | o ITR 2T traz +453.839 com individual e DMPL de −453.839 |
| 020125 1T21, 025399 1T21 | escala | DRE inteira | `seguinte_errado` (2 janelas da 025399 inconclusivas) | o ITR 2T veio mil vezes menor; o comparativo de 2022 refaz |
| 025704, 1T20 | sinal | DRE individual | `seguinte_errado` | o ITR 2T trocou as colunas 6M e isolado |
| 025453, 1T26 | escala | 3.11.01 | `seguinte_errado` (leitura) | 6M de 151 mil contra 311.544 mil na DMPL |
| 003190, 1T14 | sinal | 3.05 | `inconclusivo` | nenhuma perna fecha |

- **RAD (`k5_rad`, `k5_rad_linhas.csv`).** 20 documentos dos casos têm pacote já baixado. 19 foram lidos: 45 linhas, todas iguais à tabela
  de contas. Um pacote (013439, 126256) não traz o `InfoFinaDFin.xml`.
- **Fora da parte K:** na 004448 o ITR 3T26 individual traz 9M de +4.484.370 mil com 3T isolado de −1.933.334 mil. Parece outro acumulado
  suspeito.

## 4. Efeito nas células da rodada4 (`k4_celulas`, `k6_resumo`, `k4_celulas_pit.csv`, `k4_celulas_restated.csv`)

Linhas procuradas: as 118 linhas listadas do 1T e 40 gêmeos (`k4_linhas_do_1T_e_gemeos.csv`). Busca do `canonical_id` no
`calculation_json`, com `_ttm_selection` para as rotas, como nas partes G e I. Painel e base pela convenção da `g_efeito`.

| | PIT | reapresentada |
|---|---|---|
| células das companhias lidas | 197.640 | 211.896 |
| células que citam a linha no cálculo | 2.894 | 1.926 |
| delas, TTM | 744 | 429 |
| delas, trimestrais | 446 | 204 |
| com data de conhecimento antes do ITR 2T | 537 | 0 |
| depois do ITR 2T | 2.357 | 1.926 |
| na base (coluna existente) | 77 | não se aplica |
| **valor vem da linha** (TTM pela rota que a lê, ou componente direto) | **672** | **254** |

Células cujo valor vem da linha, por veredito (`k6_celulas_com_valor_que_vem_da_linha_*.csv`):

| | antes do 2T | depois do 2T | na base |
|---|---|---|---|
| PIT, `primeiro_errado` (valor errado hoje) | 218 (25 TTM) | 152 (40 TTM) | 0 |
| PIT, `seguinte_errado` (valor certo hoje) | 73 (9 TTM) | 159 (18 TTM) | 23 |
| PIT, `inconclusivo` ou misto | 30 | 40 | 3 |
| reapresentada, `primeiro_errado` | | 8 (6 TTM) | |
| reapresentada, `seguinte_errado` | | 199 (30 TTM) | |
| reapresentada, `inconclusivo` ou misto | | 47 | |

- **Na base, nenhuma célula tem valor que venha de um 1T provado errado.** As 26 células da base com valor vindo da linha são da 020125 e
  da 025399: 23 de `seguinte_errado` (o 1T está certo) e 3 inconclusivas (025399).
- **Painel.** Toda célula contada está no painel da visão, com a mesma data de conhecimento da linha do painel: 2.894 no PIT e 1.926 na
  reapresentada. Há uma célula por companhia, data e variável.
- Rotas TTM que leem a linha no PIT: soma do motor em 221 células, acumulado em 27, as duas em 80.
- **004448.** O controle reproduz a parte I: em 2026-06 a soma dá −2.806.451 mil e o acumulado −9.503.731 mil. O 1T errado está em
  `net_income_total_quarter` de 2026-03 (+1.403.811 mil) e nos TTM de 2026-03, 2026-06 e 2026-09 de lucro, LAIR e EBIT. Nenhuma está na base.
- As 537 células com data de conhecimento anterior ao ITR 2T não são alcançadas por nenhuma regra: naquela data a contradição não existia.

## 5. Como a trava do PR 20 cobriria isso (só descrição)

- **Mesma chave.** Em `contradicted()`, o quadro `after` já calcula o acumulado menos o isolado do ITR seguinte, por companhia, escopo,
  conta, início e fim anterior, com data de entrega. Hoje o `join(prior)` descarta o 1T. A mudança é uma função irmã com o lado esquerdo
  trocado: as linhas `alone` de documento sem linha `year`, casadas com `after`, testadas com o mesmo `case()`.
- **A linha nasce limpa.** No PR 20 a contradição nasce com o documento da linha. Aqui nasce depois, na entrega do ITR 2T. A entrada da
  trava precisa de uma data de início (`contradicted_since`), e `_contradicted_rows(guard, cutoff)` só barra a partir dela.
- **Vereditos por data de entrega**, no formato atual `[data, veredito, document_key]`, com dois nomes novos (`first_quarter_wrong`,
  `next_document_wrong`) e as fontes: ITR 3T (9M − 3T isolado contra o 6M) e linha refeita (o `extend()` olhando as janelas do 1T, do 6M e
  do 2T isolado, como já faz com `restated_row_decides`).
- **Gêmeos.** `extend()` leva o comparativo do ano seguinte que repete o 1T (`same_first_quarter`), como já leva `same_year_to_date`.
- **O que barrar.** Até o veredito: a linha do 1T, a do 6M e a do 2T isolado. `first_quarter_wrong` libera as duas últimas;
  `next_document_wrong` libera o 1T.
- **Preencher.** O motor já deriva trimestre por diferença (a célula de 2026-06 da 004448 tem
  `reported_with_incompatible_derivation_rejected`). Preencher é aceitar 6M − 2T isolado como 1T quando o veredito for `first_quarter_wrong`.
- **Arquivo da regra e testes.** Chave nova em `acumulado_contraditado.json`, em `KEYS` e em `validate()`; seção nova em `guard()`, que
  muda a versão da trava; validação em `accepted_quarters.py`.
- **Achado lateral.** `update.py` (linha 457) lê os documentos de `DOCUMENTS` (`documents_v16.parquet`) e o comentário diz que a lista
  tem todas as versões. Na rodada4 a versão 1 do ITR de mar/22 da 020036 só está em `documents_v16_reapresentado.parquet`, e por isso
  fica fora da trava.

## 6. Opções de regra, iguais para todas as companhias

As três agem sobre as mesmas linhas a partir da entrega do ITR 2T: 156 pares, 104 janelas, 28 documentos de 1T (PIT: 116, 103, 24).
A (a) substitui o 1T; a (b) e a (c) barram.

Duas contagens de células, sempre depois do ITR 2T (`k7_ajustes`, `resumo_k7.json`):

- **cita:** a linha aparece em algum ponto do cálculo, inclusive em rota não escolhida. É o teto.
- **vem:** o valor vem da linha (TTM pela rota que a lê, ou componente direto). Não pega a derivada (razão, variação) de um TTM afetado.
  É o piso.

Todas as células estão no painel da visão, com a mesma data de conhecimento (2.894 de 2.894 no PIT). A base só existe para o PIT.

| depois do ITR 2T | cita, PIT | cita, base | vem, PIT | vem, base | cita, reapr. | vem, reapr. |
|---|---|---|---|---|---|---|
| todas | 2.357 | 63 | 351 | 18 | 1.926 | 254 |
| `primeiro_errado` | 1.467 | 3 | 152 | 0 | 1.141 | 8 |
| `seguinte_errado` | 694 | 54 | 159 | 16 | 560 | 199 |
| `inconclusivo` | 110 | 6 | 39 | 2 | 119 | 41 |
| misto | 86 | 0 | 1 | 0 | 106 | 6 |

**(a) O ITR 2T decide.** Na entrega do 2T, o 1T passa a valer 6M − 2T isolado.

| | pares | pares PIT | janelas |
|---|---|---|---|
| acerta (`primeiro_errado`) | 110 | 77 | 66 |
| erra (`seguinte_errado`) | 37 | 34 | 31 |
| sem prova | 9 | 5 | 4 |
| misto | | | 3 |

- Troca um número certo por um errado em 8 documentos.
- Células pelo veredito, na tabela acima: conserta as de `primeiro_errado` e estraga as de `seguinte_errado`. Na base, estraga entre 16
  e 54 células e conserta entre 0 e 3.
- "Acerta" quer dizer dentro de 5%. Na 004448 o implicado (−1.403.367 mil) fica a 2,7% da DRA e da DMPL (−1.365.991 mil).

**(b) Barrar na entrega do 2T; o ITR 3T e a linha refeita desempatam** (a mecânica do PR 20).

| estado final | pares | pares PIT | cita, PIT | cita, base | vem, PIT | vem, base |
|---|---|---|---|---|---|---|
| preenche o implicado, certo | 110 | 77 | 1.467 | 3 | 152 | 0 |
| mantém o 1T, certo | 33 | 30 | 616 | 49 | 146 | 16 |
| fica barrado | 13 | 9 | 176 | 11 | 51 | 2 |
| misto | | | 98 | 0 | 2 | 0 |

- Por janela: 96 certas e 8 barradas.
- **Por data de entrega, (b) erra em 1 par por 224 dias** (`k7_opcao_b_por_data.csv`). Na 025704 3.01 os ITR 1T, 2T e 3T foram entregues
  no mesmo dia (21/10/2020). O ITR 3T confirma o 6M e (b) preencheria o implicado errado até 02/06/2021, quando a linha refeita chega.
  Depois o par fica barrado, porque as duas fontes discordam.
- O ITR 3T fala antes da linha refeita em 104 pares.
- Quem decide no estado final: ITR 3T e linha refeita juntos em 103 pares, só linha refeita em 34, só ITR 3T em 6.
- **ITR 3T sozinho** contra o veredito: confirma o 6M em 110 pares. 107 estão certos por veredito que não usa essa perna, 2 estão certos
  por leitura manual que cita o próprio ITR 3T (004448 3.07 e 3.09) e 1 está errado (025704 3.01). Não decide em 45 e não existe em 1.
- **Só linha refeita**, sem o ITR 3T: 138 certos e 18 barrados. O acerto é por construção, porque o veredito usa as mesmas pernas. A
  mesma ressalva vale para os 137 pares de (b) em que a linha refeita participa.
- A prova chega, na mediana, 273 dias depois do ITR 2T (o comparativo do ano seguinte). O ITR 3T chega em cerca de 90 dias.

**(c) Só barrar, sem preencher.** 156 pares barrados para sempre. No PIT, entre 351 e 2.357 células são tocadas (18 a 63 na base). Das
351 com valor vindo da linha, 152 estavam erradas e 159 estavam certas.

Resumo: (a) erra em 37 pares e de forma permanente. (b) erra em 1 par por 224 dias e devolve o valor em 143 dos 156. (c) não grava número
errado e não devolve nenhum.

**Os números de (b) e (c) são piso.** O item 5 barra também a linha do 6M e a do 2T isolado até o veredito. Aqui só rastreei quem lê o 1T
e os gêmeos dele.

## Memória e tempo

| script | pico | tempo |
|---|---|---|
| `k1_medir` | 1.131 MB | 3 s |
| `k4_celulas` PIT | 980 MB | 18 s |
| `k4_celulas` reapresentada | 1.053 MB | 22 s |
| `k2_zip`, `k3_veredito`, `k5_rad`, `k6_resumo`, `k7_ajustes` | pequenos, não medidos | |

**Passei do orçamento em rodadas descartadas.** A primeira `k1` chegou a 1.233 MB. A primeira `k4` leu o `analytical_long.parquet`
inteiro e chegou a 4.704 MB no PIT (40 s) e 5.717 MB na reapresentada (57 s). A versão final lê `reintegrado/partitions/<cia>.parquet` e
gera csv idênticos byte a byte. Esses picos ocorreram enquanto as outras partes rodavam.

## Escolhas que mudam números

- Tolerância de confirmação de 5%, a do arquivo da regra.
- "Repetido" é diferença de até R$ 4.000.
- As pernas D só existem para 3.11 e 3.11.01, e só para a versão que sobrevive nos dados abertos.
- O efeito nas células é contagem de quem lê a linha. Não simulei o motor com a trava nova.
- A decisão da opção (b) nas células não leva em conta a data do veredito: entre o ITR 2T e a prova, a célula fica barrada.

## Arquivos

- `k1_pares.csv`, `k1_controle_pr20.csv`, `resumo_k1.json`
- `k2_zip_linhas.csv`
- `k3_vereditos_pares.csv`, `k3_vereditos_janelas.csv`, `k3_vereditos_documentos.csv`, `resumo_k3.json`
- `k4_linhas_do_1T_e_gemeos.csv`, `k4_celulas_pit.csv`, `k4_celulas_restated.csv`, `resumo_k4_pit.json`, `resumo_k4_restated.json`
- `k5_rad_linhas.csv`
- `k6_celulas_com_valor_que_vem_da_linha_pit.csv`, `k6_celulas_com_valor_que_vem_da_linha_restated.csv`, `resumo_k4_k6.json`
- `k7_opcao_b_por_data.csv`, `resumo_k7.json`
- `resumo_k.json` (resumo único das etapas 1 a 6; as contas da revisão final estão em `resumo_k7.json`)
