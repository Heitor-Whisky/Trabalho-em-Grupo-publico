# Parte P6c: conferência do PR 45 no head ee99fbc (a DVA vem das linhas liberadas; o veredito do lucro se estende ao par)

Data: 11/12/2026, no PC.

- **Código:** o PR 45 no head ee99fbca, exportado à parte em `C:/motor_execucoes/trava_provas_20261210/motor_p6c`, uma pasta nova.
- **Insumos:** os da rodada4. Não reutilizei `vivo_rodada4_1/_r1/_r2`.
- **Como montei a trava:** como `update._revenue_breaks` do head, linha a linha, nos scripts.
  - Não usei `prepare_vintage`: o preparo da R1c chegou a 9,3 GB, e esta conferência tem teto de 4 GB.
  - Os campos do recibo (`linhas_da_dva`, `pares_sem_dva_na_fonte`, `desempate_pela_dva`) foram calculados como o head os calcula.
- **Regras:** o catálogo da v17 mais o `regras_curadas.json` do head, com as janelas zero pela política.
- **DVA:** `dva_rows` das tabelas da rodada4 mais `released_dva` dos 205 `accounting_released`.
- **Execução:** tudo pelo `conferir --teto 4`, com pico de 2,9 GB. Não baixei nada, não apaguei nada e não gravei nada em `data/live`.

## a) Recibo e pares

| campo | valor |
|---|---|
| `linhas_da_dva` | 39 (0 das tabelas, 39 dos liberados; 1 regra curada aplicada, `V17-SCALE-94368` da 010960) |
| `pares_sem_dva_na_fonte` | **0** |
| `desempate_pela_dva` | `first_quarter_wrong` 2, `next_document_wrong` 30, sem_dva 39 |
| trava | `…-a0d914eeabef`: contradicted 11, first_quarter 71, com `dva_verdict` **32** |

**Os 32 pares com `dva_verdict`:**
- 16 pares 3.11 decididos pela própria DVA, os mesmos 16 da P6b;
- 16 pares por extensão: 004448 3.05, 021067 3.09 (×14) e 025704 3.01.

**O lado do veredito mudou na 021067.** Na hipotética da P6b, que usava os dados abertos (só a última versão), eram 13 `first_quarter_wrong`. Agora são 2 `first_quarter_wrong` e 30 `next_document_wrong`. A razão está no item c.

**Pares sem lado próprio** (sem desempate ou inconclusive) que recebem o veredito: 3.
- 004448 3.11: pela DVA.
- 004448 3.05: por extensão.
- 025704 3.01: por extensão.

**Pares com lado próprio que recebem o veredito:**
- 5 concordam com o lado próprio.
- 24 o contrariam, todos da 021067 v1 a v3 (item d).

## b) 004448, 1T26

| conta | antes da DVA | veredito no head | data |
|---|---|---|---|
| 3.11 | sem desempate | `first_quarter_wrong` (DVA 7.08.04 = −1.403.356 mil; implícito −1.403.367 mil; entregue +1.403.811 mil) | 2026-08-14 = `desde` (início do par) |
| 3.05 | sem desempate | `first_quarter_wrong`, por extensão | 2026-08-14 |
| 3.07 | sem desempate | **nenhum** | — |
| 3.09 | sem desempate | **nenhum** | — |

**Defeito no head.** A 3.07 e a 3.09 ficam sem veredito porque a extensão usa `sides.pop()` sobre o conjunto guardado em `given`:
- a primeira conta não mapeada do par (a 3.05) esvazia o conjunto;
- as seguintes encontram o conjunto vazio.

O mesmo acontece na 025704: só a 3.01 recebe o veredito, e a 3.05, 3.07, 3.08 e 3.09 não. A correção é ler sem tirar, `next(iter(s))`. Fiz assim só no script, na trava "corrigida" (`…-faab1a3899d6`), sem tocar no código do PR. Ela muda 6 entradas (`extensao_head_contra_corrigida.csv`).

**Células trimestrais da 004448 no restated** (partições da rodada4 e da P5c dão o mesmo):

| célula | P6b (= P6) | head | corrigida |
|---|---:|---:|---:|
| `net_income_total_quarter` | +1.403,8 mi | **−1.403,4 mi**, implícito, com a marca | −1.403,4 mi |
| `ebit_quarter` (e `round7__`) | +14,1 mi | **−14,1 mi**, implícito | −14,1 mi |
| `ebitda_estimated_quarter` | +14,8 mi | −13,4 mi | −13,4 mi |
| `profit_before_tax_quarter` | +1.403,6 mi | +1.403,6 mi (**fica como entregue**) | **−1.403,6 mi**, implícito |

**Resultado:** com o head, o trimestre fica com EBIT e lucro líquido negativos e lucro antes do IR positivo. Com a extensão corrigida, as quatro contas ficam do mesmo lado.

## c) 021067 e 025704: o que a DVA decide e se bate com o documento

### 021067, 1T19 individual (cinco versões: 83441, 89998, 90011, 90515, 90791)

**v1 a v3:**
- 1T entregue: −8.860 mil.
- Implícito pelo 2T: +8.579 mil.
- **DVA 7.08.04 da mesma versão: −8.860 mil**, igual ao 1T entregue.
- A DVA diz `next_document_wrong`.
- Os vereditos próprios, desde 2019-12-09 (a data do par), dizem `first_quarter_wrong`.
- **Aqui a DVA repete o erro do próprio documento: não é prova independente.** Na P6b, com os dados abertos (só a v5), a DVA dava +8.589 mil e concordava.

**v4 e v5:**
- 1T reapresentado: +8.589 mil.
- Implícito: −8.860 mil.
- DVA: +8.589 mil, igual ao 1T. A DVA diz `next_document_wrong`.
- O próprio estado era `inconclusive` de 2020-01-21 a 2020-08-13. Depois disso, `next_document_wrong` pelos documentos seguintes, que concordam com a DVA.

**Efeito:**
- No PIT, nenhuma célula da 021067 muda contra a P6b. Nas v1 a v3, o veredito próprio já vale na mesma data, e ganha da DVA. Nas v4 e v5, a DVA só antecipa um lado que os documentos depois confirmam.
- O restated da 021067 não rodou (passa de 4 GB, como na P6 e na P6b).

### 025704, 1T20 individual (97786)

- 3.11: entregue +1.812 mil; implícito −1.812 mil; **DVA +1.812 mil**. A DVA diz `next_document_wrong`.
- Os vereditos próprios do 3T20 também dizem `next_document_wrong`: bate.
- Por extensão, a 3.01 (receita, `inconclusive`: +1.213 mil contra −1.213 mil) recebe `next_document_wrong`.
- No head, a 3.05, a 3.07, a 3.08 e a 3.09 ficam sem a extensão (o defeito do b). Elas já têm lado próprio igual, mas só a partir da entrega do 3T.

## d) Veredito estendido que contraria o veredito próprio da conta

- **Na trava:** sim, 24 entradas, todas da 021067 v1 a v3. São 12 da 3.11 (pela DVA) e 12 da 3.09 (por extensão).
  - A DVA dessas versões diz `next_document_wrong`.
  - O lado próprio é `first_quarter_wrong`, desde a data do par.
  - O head grava `dva_verdict` mesmo quando a conta já tem lado.
- **Nas células:** não. `_first_quarter_state` só usa `dva_verdict` quando o estado próprio não decide. Nas 24 entradas, o lado próprio já existe na data do `dva_verdict`, então nenhuma célula muda.
- **Risco:** se um documento tiver a DVA com o mesmo erro e o lado próprio chegar depois da data do par, a DVA decide errado até o lado próprio chegar.
  - Opções, iguais para todas:
    1. a DVA só decide quando bate com o implícito, isto é, quando contraria o documento que a traz;
    2. não gravar `dva_verdict` quando a conta já tem veredito próprio no `desde`;
    3. como está.
- **`inconclusive` também é desempatado pela DVA,** e não só o par sem desempate. É o caso da 021067 v4 e v5 e da 025704 3.01. O código trata `inconclusive` como sem lado.

## e) Células que mudam (`celulas_p6c.csv`, `celulas_p6c_resumo.json`)

Comparei as companhias com `dva_verdict` nas duas visões. A 021067 só no PIT.

| comparação | visão | companhia | células |
|---|---|---|---:|
| P6b → head | PIT | 004448 (rodada4 e P5c, iguais) | 17 |
| P6b → head | PIT | 021067 | 0 |
| P6b → head | PIT | 025704 | 14 |
| P6b → head | restated | 004448 (rodada4 e P5c, iguais) | 21 |
| P6b → head | restated | 025704 | 27 |
| head → corrigida | PIT | 025704 | 63 |
| head → corrigida | restated | 004448 | 1 (`profit_before_tax_quarter`) |

**004448, PIT.** As 17 células são de 2026-06-30, conhecidas em 2026-08-14. As TTM antes vazias passam a ter valor, com o 1T implícito: EBIT TTM 23,8 mi, EBITDA estimado TTM 26,6 mi, margem EBIT 60,1.

**004448, restated.** As 21 células são as trimestrais do b mais as TTM que delas dependem.

**025704.**
- PIT: 14 células TTM de 2020-09 a 2022-03, como na P6b.
- Restated: 27 células, margens e TTM de 2020-03 a 2021-09, que antes ficavam vazias.
- Com a extensão corrigida, mais 63 células no PIT, conhecidas na entrega do 2T20 (2020-10-21) e não mais na do 3T20: EBIT TTM de 2020-09 = 102,4 mi, entre outras.

**Pico de memória:** 2,9 GB (teto 4 GB).

## Outros pontos

- **A safra nova não entra na leitura da DVA.** `released_dva` lê só os 205 `accounting_released` da v17. O cartão diz "v17 e safra nova".
  - O 1T de um documento novo de safra (a 1T27, por exemplo) fica sem DVA.
  - Isso aparece em `pares_sem_dva_na_fonte`, que agora avisa.
  - Na rodada4, todos os documentos dos pares são da v17, por isso deu 0.
- **Valor `Decimal`:** `released_dva` devolve `analytic_value` como `Decimal` (a coluna dos liberados). O `dva_decides` converte, mas o concat com as tabelas (Float64) depende de `vertical_relaxed`. Funcionou aqui.

## Arquivos

- `travas/`: `pr_trava.json` (head) e `corrigida_trava.json` (extensão sem o `pop`).
- `p6c_resumo.json`, `pares_quadro.csv`, `primeiros_trimestres_com_dva.csv`, `linhas_dva.csv` e `dva_linhas_com_regra_curada.csv`: a trava do head e a DVA lida.
- `extensao_head_contra_corrigida.csv`: as 6 entradas que o `pop` deixa sem veredito.
- `celulas_p6c.csv` e `celulas_p6c_resumo.json`: as células.
- Scripts: `scripts/p6c_1_trava.py.txt` e `scripts/p6c_2_celulas.py.txt`.
