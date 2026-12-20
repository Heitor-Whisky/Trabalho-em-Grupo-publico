# E5w: prova do PR 124 (TESOURARIA_BASE_DAS_EMITIDAS)

PR 124 do repositório público: head `7fe9dd5f`, branch `claude/project-thread-fsu1j0`.

**Head.** O PR 124 recebeu depois o master (PR 123, que mexe no e04), com head novo `1f0d99f4`. Quando o aviso chegou, as duas cadeias já tinham terminado com `7fe9dd5f`, e não refiz. O controle roda no mesmo código da ligada, então continua valendo para atribuir as linhas. O que o PR 123 muda no e04 não está medido aqui. A regra nova vale para ITR e DFP. A tesouraria segue a base pré ou pós que o `alinhar_base` provou para as emitidas do mesmo documento. Sem essa prova, a tesouraria fica na data do balanço. O FRE não muda.

## Como rodei

- **Código:** worktree novo, destacado em `7fe9dd5fe56c8af7ce8ae28e5484b4373e0062c4`, em `C:/motor_execucoes/ff3_fonte_20261213/repo_e5w_7fe9`.
- **Ponto de partida:** duas cópias da `_e5u` (190/190 arquivos conferidos por sha), com as `fontes_e5u_20261220`, as 10 DFP e a declaração `insumos_e5u_largo.csv`.
- **Configs:** `scripts/v2_25_pacote_pc_e5w_ligada.json` e `scripts/v2_25_pacote_pc_e5w_controle.json`. As duas partem da config da E5u e acrescentam as três chaves que o master ganhou depois do d8533d7 (`FRE_DESMENTIDO_PELO_SEGUINTE`, `QUADRO_ANTES_DO_FLUXO`, `FRE_SO_O_AUMENTO`), todas ligadas. `TESOURARIA_BASE_DAS_EMITIDAS` fica `true` na ligada e `false` no controle.
- **Cadeia:** `cadeia --desde e02_documentos_acoes --so-registrar`, numa posse só da trava (`scripts/sob_trava_e5w.py`).

| rodada   | segundos | pico    |
|----------|----------|---------|
| controle | 657      | 2,99 GB |
| ligada   | 603      | 2,97 GB |

- A `_e5u` ficou intacta: o sha foi conferido depois das cadeias (`saidas/sha_e5u_antes.txt`).
- Leituras fora da declaração no e02: 0 nas duas rodadas.
- Log em `saidas/tudo.log`.

## 1. O controle não dá a `_e5u`: comparei a ligada contra o controle

- **Controle × `_e5u`:** 1.649 linhas de capitalização diferentes, em **171 companhias** (`saidas/capitalizacao_controle_x_e5u.csv`).
- **Tabelas:** das 19 tabelas marcadas como diferentes, 7 são iguais fora a ordem das linhas e 3 existem só no controle. As outras 9 diferem de conteúdo: emitidas, emitidas_temporal, fluxos, tesouraria_fre_para_leitura, capitalização, fluxos_conflitantes, reconciliação e reorganizações (`saidas/tabelas_detalhe.csv`, coluna a coluna).
- **Causa provável:** as três chaves do master (PRs 117/119/121/122), que criam as tabelas `acoes_docs_fre_desmentido*` e `acoes_docs_fre_confirmado_depois`. Não atribuí as 1.649 linhas chave a chave.
- **Consequência:** todo o efeito do PR 124 abaixo é **ligada × controle**, não ligada × `_e5u`.
- **Ligada × controle:** das 13 tabelas marcadas, 10 são iguais fora a ordem. Só 3 diferem de conteúdo: `acoes_docs_tesouraria` (base, origem, data efetiva, ln e transformações), `acoes_docs_tesouraria_temporal` (base e data efetiva) e `capitalizacao_documental`. Na capitalização mudam **49 linhas**, de 12 companhias. Destas, 22 mudam de valor, em 6 companhias. As outras 27 mudam só colunas auxiliares (`tes_ref_*`), em 8 companhias. As 49 linhas estão todas atribuídas a uma posição.

## 2. Posições de tesouraria ITR/DFP que mudam

Arquivo: `saidas/posicoes_tesouraria_que_mudam.csv`, com a origem antes e depois.

**Tipos de mudança.** Mudam 77 posições de ITR/DFP e mais 5 de FRE (ver o fim desta seção). Nenhuma muda a quantidade de tesouraria. O que muda é a base, a origem ou a data de referência efetiva:

| mudança | posições | o que acontece |
|---|---|---|
| base trocada, pré ↔ pós | **7 posições / 6 companhias** | exatamente as da E5v (tabela abaixo) |
| mesma base, outra data efetiva | 12 | pós dos dois lados; a referência vai para a entrega do documento, igual às emitidas; nenhuma muda valor |
| só a origem muda | as demais | `documento_anterior` ou `entrega_anterior_da_mesma_referencia` viram `mesma_base_das_emitidas` ou `data_do_balanco_sem_prova_nas_emitidas`; base e data ficam |

As 7 posições com base trocada:

| cia | esp | doc | data_ref | tesouraria | antes | depois | origem nova |
|---|---|---|---|---|---|---|---|
| 004650 | PN | ITR 7087 | 2011-03-31 | 3.560.300 | pós (ref 27/04/2011) | pré | `data_do_balanco_sem_prova_nas_emitidas` |
| 011592 | ON | ITR 136842 | 2024-03-31 | 540.600 | pós (19/04/2024) | pré | `mesma_base_das_emitidas` |
| 011592 | PN | ITR 136842 | 2024-03-31 | 62.699 | pós (19/04/2024) | pré | `mesma_base_das_emitidas` |
| 017671 | ON | ITR 147383 | 2025-03-31 | 10.601.892 | pós (15/04/2025) | pré | `mesma_base_das_emitidas` |
| 020745 | ON | DFP 155268 | 2025-12-31 | 1.925.172 | pré | pós (11/03/2026) | `mesma_base_das_emitidas` |
| 020842 | ON | DFP 53954 | 2015-12-31 | 1.300.000 | pós (15/01/2016) | pré | `data_do_balanco_sem_prova_nas_emitidas` |
| 025399 | ON | ITR 142510 | 2024-09-30 | 57.112 | pós (08/10/2024) | pré | `mesma_base_das_emitidas` |

**Posições ITR/DFP que no controle vinham de `documento_anterior` (65 ao todo):**

| origem na ligada | posições | companhias | data efetiva muda? |
|---|---|---|---|
| `mesma_base_das_emitidas` | 40 | 30 | não |
| `mesma_base_das_emitidas` | 15 | 10 | sim |
| `data_do_balanco_sem_prova_nas_emitidas` | 8 | 5 | não (já eram pré na data do balanço) |
| `data_do_balanco_sem_prova_nas_emitidas` | 2 | 2 | sim: 004650 ITR 7087 e Magnesita DFP 53954, as duas pós → pré |

Quantas mudam de valor:
- As **10** que passam a `data_do_balanco_sem_prova_nas_emitidas` são 8 sem mudança de valor e 2 que mudam:
  - 004650: 4 linhas;
  - Magnesita: 6 linhas.
- Das que passam a `mesma_base_das_emitidas`, mudam de valor só as 5 posições com base trocada da tabela acima. As outras mudam no máximo colunas auxiliares.

**FRE.** Mudam 5 posições de FRE_tesouraria, todas da Magnesita: FRE 57747, 58035, 58850, 59982 e 62077, referência 31/12/2015, tesouraria 2.804.400. Passam de pós (15/01/2016) a pré. O código do FRE não mudou. A mudança vem do comparador do FRE, que se projeta a partir da referência efetiva da DFP 53954, o mesmo mecanismo da E5v. O FRE 57747 mostra os 2.804.400 em ações antes do grupamento (leitura da E5v), então pré está certo. Essas 5 posições não mudam nenhuma linha.

## 3. Linhas que mudam

Arquivo: `saidas/linhas_que_mudam.csv`. A variação está em **%**.

| posição | finalidade | linhas | meses | variação |
|---|---|---|---|---|
| 004650 PN 7087 | dezembro | 1 | 2010-12 | −0,006% |
| 004650 PN 7087 | mensal | 3 | 2011-05..07 | −0,005% |
| 011592 ON+PN 136842 | mensal | 3 | 2024-05..07 | −0,05% |
| 017671 ON 147383 | mensal | 2 | 2025-05..06 | −0,33% |
| 020745 ON 155268 | dezembro | 1 | 2025-12 | +0,05% |
| 020745 ON 155268 | mensal | 2 | 2026-03..04 | +0,05% |
| 020842 ON 53954 | dezembro | 1 | 2015-12 | +1,99% |
| 020842 ON 53954 | mensal | 5 | 2016-03..07 | +1,99% a +2,04% |
| 025399 ON 142510 | mensal | 4 | 2024-11..2025-02 | +0,60% |

Total: **22 linhas** (3 de dezembro), em 6 companhias, igual à previsão da E5v.

**Magnesita** (`saidas/magnesita.csv`): dezembro_formacao 2015-12 passa de R$ 755.917.868 para **R$ 770.997.868,6**. É exatamente o valor que a E5v tirou dos documentos: (267.161.334 − 1.300.000) × 2,90. A tesouraria da linha vai de 6.500.000 (1,3 mi tratados como pós e reconvertidos) para 1.300.000. De 2016-03 a 2016-07, a tesouraria pós-grupamento passa de 1.300.000 para 260.000, também como a E5v previu.

## 4. Leitura por amostra (três casos fora da Magnesita, e um quarto)

Li os números da composição que estão nos dados abertos e os documentos vizinhos (`saidas/log_e5w_amostra_amostra.txt`). Não li as notas explicativas, porque pediriam download.

**011592, ITR 136842 (31/03/2024): a nova base (pré) está certa, com prova.**
- O evento é uma bonificação de 10%, ex 19/04/2024. As emitidas do ITR (ON 36.308.767, PN 67.567.391) são as de antes. O FRE seguinte já traz × 1,1.
- A tesouraria do ITR seguinte (30/06/2024) é ON 594.660 = 540.600 × 1,1 exato, e PN 68.968 = 62.699 × 1,1 (68.968,9; a fração some).
- Se os 540.600 já fossem pós, o trimestre seguinte não teria o fator 1,1. O controle (pós) estava errado.

**017671, ITR 147383 (31/03/2025): a nova base (pré) está certa por coerência do quadro.**
- O evento é um grupamento 40:1 seguido de desdobramento 1:80 na mesma data, ou seja 2 por 1, ex 15/04/2025.
- As emitidas do mesmo quadro (1.630,6 mi) são as de antes. Os FRE anteriores têm o mesmo número; os de depois, 3.261,3 mi.
- A tesouraria de 10.601.892 está no mesmo quadro, então na mesma unidade. A série também é compatível com recompra antes do evento: 3,96 mi na DFP 2024, 10,6 mi em março e 34,7 mi em junho, já com o fator 2.
- Nada nos dados exige pós.

**025399, ITR 142510 (30/09/2024): a nova base (pré) está ERRADA.**
- O evento é um grupamento 25:1. A data ex curada é 08/10/2024; o IPE do evento é de 28/08/2024.
- As emitidas do ITR são **9.140.948**, que já é o número depois do grupamento: 228.523.689 × 0,04 = 9.140.947,6. A ATA de 29/07 tinha 228.523.689.
- O `alinhar_base` as marcou como pré (`ln_base_pre` = 4e-7) porque o comparador anterior, o FRE 141742 de 16/09/2024, já vinha com o capital agrupado (9.140.944), antes da data ex.
- Ou seja, a "prova" nas emitidas é falsa: o quadro inteiro está em ações agrupadas.
- A regra nova herda esse rótulo e divide a tesouraria por 25: 57.112 → 2.284,48. As 4 linhas mensais de 2024-11 a 2025-02 sobem 0,60%. O controle (57.112 tratados como pós) estava certo em quantidade.
- Até aqui não havia efeito porque as linhas mensais tiram as emitidas dos FRE, não deste ITR. Quem usa o rótulo pré deste documento é só a tesouraria.
- **Defeito anterior ao PR, com a mesma raiz.** A linha mensal de 2024-09 vale R$ 10,4 mi, entre R$ 299 mi (2024-08) e R$ 219 mi (2024-10), igual nas duas rodadas. Ela usa a quantidade já agrupada do FRE 141742 (9.140.944) com preço de antes da data ex, um erro de cerca de 25×. O quadro já está na base nova antes da data ex, mas a cadeia não o marca como antecipado (rótulo `pos_evento_antecipado_confirmado`). Por isso a contagem zero do acréscimo (2) não cobre este caso.

**020745, DFP 155268 (31/12/2025): a nova base (pós) está certa.**
- O evento é uma bonificação de 12,5%, ex 02/01/2026.
- O argumento decisivo: as emitidas do mesmo quadro, 498.745.930 = 443.329.716 × 1,125, já são as de depois. A tesouraria está no mesmo quadro, então também.
- A série é compatível com isso: 1.925.172 aqui e 1.933.359 no ITR de março de 2026. Sozinha, a série não decide.
- O controle (pré) estava errado.

**004650, ITR 7087 (31/03/2011): sem veredito.** É a única posição que muda valor e não está na amostra.
- O evento é uma bonificação de 0,7% (razão 1,007), ex 27/04/2011.
- As emitidas PN do ITR ficaram `indeterminada`: ln pré −1,5%, ln pós −2,2%. As duas distâncias são maiores que o próprio evento.
- A tesouraria PN vai de 1,72 mi no FRE 2010 para 3,56 mi neste ITR e 5,74 mi no ITR seguinte. As recompras dominam a série, e um fator de 0,7% não se distingue nela.
- A regra nova põe a tesouraria na data do balanço, que é a convenção sem prova. O efeito é de −0,005%.

**Resumo da amostra:** de quatro casos, três a regra acerta e um erra (025399). O erro não está na ideia de seguir as emitidas. Está numa prova falsa das emitidas: o comparador "anterior" foi publicado depois que o evento já tinha mudado o capital.

Uma regra igual para todas as companhias resolveria isso: um comparador pré só prova pré se tiver sido publicado antes da aprovação ou divulgação do evento (o IPE). Se não for, a base das emitidas fica sem prova, e a tesouraria fica na data do balanço. No 025399, "data do balanço" ainda daria pré na quantidade. Para acertar esse caso é preciso reconhecer que o capital já estava agrupado na data do balanço, ou seja, uma data de efeito societário anterior à data ex. Isso fica para decisão; não mexi no código.

## 5. Acréscimo da revisão independente

Nenhuma das 7 trocas de base da seção 2 cabia em 1% na decisão antiga.

**(1) Decisão antiga dentro de 1% e a regra nova muda base ou data efetiva.** São **8 posições / 6 companhias** (`saidas/extra1_posicoes_em_1pct_que_mudam.csv` e `saidas/extra1_linhas.csv`).

| posição | data efetiva antes → depois |
|---|---|
| 002453 PN ITR 104325 | 03/05 → 14/05/2021 |
| 011592 ON/PN DFP 44923 | 12/01 → 11/03/2015 |
| 021180 ON DFP 131109 v2 | 27/01 → 22/09/2023, a data da reapresentação |
| 024627 ON DFP 155446 e 157378 v2 | 06/01 → 17/03/2026 e 14/05/2026 |
| 025658 ON ITR 149371 | 06/05 → 09/06/2025 |
| 026077 ON ITR 141184 | 22/07 → 14/08/2024 |

- Em **todas**, a base é pós antes e depois. A quantidade de tesouraria bate com o comparador pós a menos de 0,72% (|ln| de 0 a 0,0072), e isso é a prova da base, que não mudou.
- Muda só a data de referência efetiva: sai da data projetada do documento anterior e vai para a entrega do próprio documento, igual às emitidas.
- Linhas afetadas: **15**, todas "só colunas auxiliares" (`tes_ref_*`), com valor antes = depois. Nenhum valor muda.
- **Qual base está certa:** pós, nas duas versões. O veredito vem da distância (ln) entre a quantidade de tesouraria da composição e o comparador pós. Não li a composição de cada documento separadamente.
- **Qual data está certa:** não dá para afirmar sem ler as notas, que pediriam download. Um quadro pós-evento só garante que a contagem é de algum dia entre a data ex e a entrega. A data nova, a entrega, é a mesma das emitidas do quadro, então é a escolha coerente. Mas é metadado: não muda valor.
- Um ponto para a revisão: no 021180, a reapresentação (v2) leva a data para 8 meses depois.

**(2) Emitidas com base `pos_evento_antecipado_confirmado` em ITR/DFP com tesouraria positiva.** A rodada usa o critério `contemporanea`. Resultado: **0** no controle e **0** na ligada (`saidas/extra2_antecipado_confirmado_*.csv`).
- A base existe no código (e02, linha 1314, regra D35) e vale para qualquer tipo de documento.
- Nesta rodada, ela só aparece em 8 posições de FRE.
- Não há linha a listar.
- O 025399 da seção 4 é um quadro antecipado que a cadeia rotulou `pre_evento`, então fica fora desta contagem.

## O que ficou no PC (não apaguei nada)

| pasta | tamanho |
|---|---|
| `C:/motor_execucoes/ff3_pacote_v2_25_e5w` (ligada) | 358 MB |
| `C:/motor_execucoes/ff3_pacote_v2_25_e5w_controle` | 358 MB |
| `C:/motor_execucoes/ff3_fonte_20261213/repo_e5w_7fe9` (worktree) | 554 MB |
| `C:/motor_execucoes/fase_e_20261214/e5w` (logs e saídas) | — |

A `_e5u`, as `fontes_e5u_20261220` e o `repo_e5u_d853` ficaram como estavam.

## Scripts

Todos em `scripts/`:

- `tudo_e5w.sh`: o encadeamento completo;
- `sob_trava_e5w.py`: as duas cadeias numa posse da trava;
- `e5w_comparar.py`: tabelas, capitalização, posições, linhas e Magnesita;
- `e5w_amostra.py`: amostra e FRE;
- `e5w_extra.py`: o acréscimo da revisão e o 025399;
- `e5w_tabelas.py`: tabelas coluna a coluna, contagem de companhias e o 004650;
- `rodar.sh`: comparações por `marketdata conferir --teto 4`.
