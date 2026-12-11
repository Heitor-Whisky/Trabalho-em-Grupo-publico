# Parte P5c: a DRE consolidada do ITR 3T26 da 004448 vazia, com causa

Data: 10/12/2026. Não abri PR no repositório público, não gravei nada em `vivo_rodada4` nem em `data/live`, e não baixei nada.

**Decisão do pesquisador:** cartão "Vazio com causa", 10/12/2026 às 23:53 UTC. A DRE consolidada do 9M e do 3T isolado do doc 162721 fica NA, com a causa "desmentida pela DVA do mesmo documento". A prova está na parte P5b.

**Código usado:** `publico/master` 58493638, depois do PR 42, exportado em `motor_p5c/`.

## O patch proposto (`patch/`)

- `patch/regras_curadas.json` é o `data/live/regras_curadas.json` do master com 16 regras novas no fim.
- `patch/regras_curadas.diff` só acrescenta linhas, no mesmo formato (indent 1, CRLF).
- As regras, sozinhas, estão em `regras_novas_p5c.json`.

As regras:

- **Alcance.** Uma regra para cada linha da DRE consolidada do 162721, exercício corrente, com fim em 2026-09-30, de qualquer tabela de contas que o motor lê.
  - Contas: 3.01, 3.05, 3.07, 3.08, 3.09, 3.10, 3.11 e 3.11.01.
  - Janelas: o 9M (de 2026-01-01) e o 3T isolado (de 2026-07-01).
  - São 16 linhas no total (`linhas_restritas_162721.csv`).
  - As outras contas da DRE não estão nas tabelas que o motor lê.
- **Campos:**
  - `action: restrict`;
  - `reason: income_statement_contradicted_by_same_document_dva`;
  - `category: documentary_contradiction`;
  - `evidence_available_date: 2026-11-16`, a entrega do 3T26;
  - `expected_normalized_value` igual ao valor da candidata.
- **Seletor:** os 12 campos de `SELECTORS` mais o `canonical_id`.
- **Prova:**
  - `source_sha256` é o do `itr_cia_aberta_2026.zip` dos dados abertos (`6209f0b8…`), onde estão a DRE e a DVA consolidadas;
  - `source_url` é o link do RAD do 162721.
- **O 1T26 não entra.** Ele segue com a trava `first_quarter`.

## O que muda (`celulas_que_mudam.csv`, `celulas_resumo.json`)

Como medi:

1. Refiz os controles do 162721 com o catálogo da v17 mais as regras do master, sem e com as novas. Troquei só as 16 linhas no arquivo de controles da rodada4 (`passo1.json`):
   - as linhas fora delas ficaram idênticas;
   - nenhuma regra casa com linha de outra companhia.
2. Rodei o `regenerate` do master só para a 004448, nas duas visões, com os controles de hoje e com os novos. Foram quatro rodadas pelo `conferir --teto 4`, com pico de 2,1 GB.
3. Apliquei a cada partição o contrato de reintegração da rodada4 com a trava do acumulado do master, refeita sobre as candidatas como no `update.py`.

| | células da 004448 | mudam | datas | a partir de |
|---|---:|---:|---|---|
| PIT | 10.206 | 62 | só 2026-09-30 | 16/11/2026 |
| restated | 10.854 | 50 | só 2026-09-30 | 24/11/2026 (corte da visão) |

- **Nada muda antes de 2026-09.** O 1T26 e o 2T26 ficam como estão.
- **As células que ficam NA**, com a razão `documentary_restriction`:

  | célula | valor de hoje |
  |---|---:|
  | receita do trimestre | 0 |
  | receita TTM | 0,30 mi |
  | EBIT do trimestre | +96 mil |
  | resultado do trimestre | −1.956 mi |
  | resultado TTM | −6.424 mi |
  | LAIR TTM | −6.425 mi |

  Ficam NA também as derivadas: EBITDA, margens, ROA, ROIC, NOPAT, dívida/EBITDA e as variações anuais.
- **Células que já eram NA** (EBIT TTM, ROE e resultado dos controladores TTM): o valor não muda, e a razão ganha `documentary_restriction`.
- **Só no PIT:** as 12 células `*_ytd_same_doc` e `*_quarter_same_doc` de receita, EBIT e resultado ficam NA. Antes, o `net_income_total_ytd_same_doc` era −5.151 mi, o `ebit_ytd_same_doc` +290 mil e o `revenue_ytd_same_doc` 0.

## A trava do acumulado alcança a regra?

**Não.**

- `accumulated.itr_rows` e `company_rows` leem o `analytic_value` das tabelas candidatas, antes dos controles.
- O veredito de 16/11 sobre o 1T26 continua apoiado nas linhas do 162721 que agora estão vazias: `first_quarter_wrong` na 3.07, 3.09 e 3.11, e `inconclusive` na 3.05.
- O resultado não está errado. A DVA do 1T26 confirma o sinal trocado: −1.403.356 mil contra +1.403.811 mil na DRE. Mas a cadeia de prova passa por um documento declarado sem valor.

Para a trava respeitar a regra, as duas leituras teriam de descartar, antes de julgar, as linhas que uma regra `restrict` ou `mark_not_reported_window` de `regras_curadas.json` alcança, pelo `canonical_id`. Uma linha assim não serviria de prova. A forma igual para todas é a mesma do resto: um par que perde a prova fica `inconclusive`.

Aqui isso mudaria o 1T26 restated: ele voltaria ao valor do documento, com a marca do par sem prova. Não fiz essa mudança; é código do motor e decisão do pesquisador.

## Outra coisa que precisa ser feita para a regra valer de fato

`vintage.appended_controls` só aplica o catálogo e as regras curadas às linhas de documentos novos. O 162721 já está nos controles da rodada4, então a próxima atualização incremental não aplica as 16 regras.

Há duas formas, iguais para todas as companhias:

- a preparação completa; ou
- um passo novo na atualização que refaça os controles dos documentos que uma regra nova alcança. É o que o passo 1 desta parte simulou.

Simulação: refiz as 70 linhas de controle do documento sem as regras novas. 62 saem iguais às de hoje. As 8 diferentes (3.11 e 3.11.01 do 9M, do 3T e dos comparativos de 2025) diferem porque a candidata não tem a 3.11.02, e a equação de atribuição precisa dela (`controles_hoje_contra_refeito.csv`). Por isso, no arquivo usado no passo 2, troquei só as 16 linhas restritas.

## Arquivos

- `patch/regras_curadas.json` e `patch/regras_curadas.diff`: o patch.
- `regras_novas_p5c.json`: as 16 regras.
- `linhas_restritas_162721.csv`: as linhas alcançadas, com `canonical_id`, conta, janela, valor e tabelas.
- `passo1.json`: os controles refeitos, o arquivo final e a conferência de que nada fora muda.
- `celulas_que_mudam.csv`: as 112 células, com o valor e o status antes e depois e a razão.
- `celulas_resumo.json`: as contagens por visão e variável e as entradas `first_quarter` da 004448.
- `controles_hoje_contra_refeito.csv`: as 8 linhas de controle que o refeito não reproduz.
- Scripts: `../scripts/p5c_1_regras.py.txt`, `p5c_2_regenerar.py.txt` e `p5c_3_celulas.py.txt`.
