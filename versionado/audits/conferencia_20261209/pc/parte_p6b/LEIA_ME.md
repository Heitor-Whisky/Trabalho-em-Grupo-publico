# Parte P6b: conferência do PR 45 no head 4b51bad (a DVA desempata, `dva_decides`)

Data: 11/12/2026, no PC.

- **Código:** PR 45, branch `claude/trava-acumulado-restricao-20261211`, head 4b51bad9, exportado à parte (`motor_p6b`). Comparado com a P6 (PR em 0482a14b; os commits b9bafdd e 5ab78739 só trazem os scripts e as correções da P6) e com o master c6e9c0c1 (`motor_p6m`).
- **Insumos:** os da rodada4, como na P6.
- **Regras:** o catálogo da v17 mais o `regras_curadas.json` do PR (47), como `update._curated_rules` do head. As janelas zero entram porque a política as liga.
- **Como rodou:** pelo `conferir --teto 4`. Não gravei nada em `data/live` nem em `vivo_rodada4`, não baixei nada e não mexi no código do PR.
- **DVA dos dados abertos:** o passo 2 usa os zips `itr_cia_aberta_<ano>.zip` que já estavam no PC: a safra 20261124 e `trava_provas_20261210/baixados`. Os sha256 estão em `p6b_dva_aberta_resumo.json`.

## Resumo

**Na rodada4, a chave nova não faz nada.** `dva_rows` lê a DVA nas tabelas de contas candidatas, e essas tabelas não trazem a conta 7.08.04. As linhas lidas são 0, nenhum par ganha `dva_verdict`, e a trava do head é idêntica, byte a byte, à da P6 (`…-5822d7f7bf26`).

Por isso:
- o 1T26 da 004448 no restated continua em **+1.403,8 mi**, como entregue;
- contra a P6, nenhuma célula muda;
- contra o master, vale a tabela da P6.

Os testes do PR passam porque montam linhas sintéticas de DVA 7.08.04.

Para medir o que a regra faria, montei uma trava hipotética, `pr_dva_aberta`. Nela, a 7.08.04 vem dos dados abertos da CVM, e o resto é o código do PR (`acc.dva_decides`, `acc.guard`, `apply_contract`). **Com ela, o 1T26 da 004448 volta ao implícito, −1.403,4 mi, com a marca.**

## 1. Pares e cobertura da DVA (`p6b_resumo.json`, `pares_quadro.csv`, `p6b_dva_aberta_resumo.json`, `pares_quadro_dva_aberta.csv`)

**Pares do primeiro trimestre na trava: 71.**

| conta | pares |
|---|---:|
| 3.11.01 | 20 |
| 3.09 | 16 |
| 3.11 | 16 |
| 3.05 | 9 |
| 3.08 | 5 |
| 3.07 | 4 |
| 3.01 | 1 |

| estado antes da DVA | pares |
|---|---:|
| `first_quarter_wrong` | 45 |
| `next_document_wrong` | 11 |
| inconclusive | 9 |
| sem desempate | 6 |

**Na DVA das tabelas candidatas:**
- `legacy` só tem a 7.04.01;
- `current` tem 7.01, 7.03, 7.04 e 7.05;
- `basic` tem 154 linhas soltas;
- não há nenhuma 7.08, nem por código nem por nome ("capitais próprios").

**Pares que ganham `dva_verdict` com o PR: 0.**

**Com a 7.08.04 dos dados abertos (trava hipotética):** os 16 pares 3.11 têm a linha, e os 16 ganham `dva_verdict`.

| companhia | pares | veredito da DVA | outro veredito |
|---|---:|---|---|
| 004448, 1T26 consolidado | 1 | `first_quarter_wrong` | sem desempate: **só a DVA decide** |
| 021067, 1T19 individual, v1 a v5 | 13 | `first_quarter_wrong` | concorda |
| 021067 | 2 | `next_document_wrong` | concorda |
| 025704, 1T20 individual | 1 | `next_document_wrong` | concorda |

- **Discordância:** nenhuma. Nenhum par fica com DVA fora dos dois números, e nenhum fica com duas linhas que discordam.
- **A conta 7.08.04 é a certa?**
  - Nos 16 pares, a 7.08.04 bate com um dos dois lados, dentro de 5%.
  - As 40 linhas dos dados abertos que usei (2012 a 2026) têm todas o nome "Remuneração de Capitais Próprios" no código 7.08.04.
  - Nas tabelas, nenhum documento das companhias dos pares traz essa conta, então só posso afirmar o que vale para os 16 pares.
  - Os 55 pares de outras contas (3.11.01, 3.09, 3.05…) não têm DVA mapeada.
  - Os 20 pares 3.11.01 (controladores) também não estão na chave. A conta da DVA para eles seria a 7.08.04.xx dos controladores (lucros retidos mais dividendos), que não é uma linha só.
- **Versão:** os dados abertos guardam só a última versão.
  - Das 40 linhas que usei, 18 vêm de uma versão posterior à do documento do par: 021067 v1 a v4, onde a última é a v5.
  - Na trava hipotética, essas linhas valem como DVA do documento do par.
  - Com a 7.08.04 de cada versão, esse caso pode mudar.

## 2. 004448, 1T26, no restated (`celulas_p6b.csv`)

| trava | `net_income_total_quarter` | `profit_before_tax_quarter` |
|---|---:|---:|
| master | −1.403.367 mil (implícito) | −1.403.589 mil (implícito) |
| PR 4b51bad, igual à P6 | +1.403.811 mil | +1.403.589 mil |
| hipotética, com a DVA | **−1.403.367 mil**, `first_quarter_implied_by_next_itr_after_contradiction` | +1.403.589 mil |

- As partições da rodada4 e as da P5c com as 16 regras dão o mesmo.
- **Defeito.** Com a DVA, só a 3.11 volta ao implícito.
  - O lucro antes do IR (3.07) fica como entregue, e o mesmo trimestre passa a mostrar lucro antes do IR de +1,4 bi com lucro líquido de −1,4 bi.
  - No master, os dois eram implícitos. Ver o item 4.

## 3. Células

| comparação | partições | células que mudam |
|---|---|---:|
| P6 × PR 4b51bad | 004448 (rodada4 e P5c), 025704 e 021067, nas duas visões (021067 só no PIT) | **0** |
| PR × hipotética com DVA | as mesmas | 16 |
| master × hipotética com DVA | as mesmas | 50 |

**Sem `dva_verdict`, o código novo do PR não muda nenhuma célula.** As duas travas são idênticas, e `_first_quarter_state` só muda quando a entrada tem `dva_verdict`. Por isso não rodei de novo as 430 partições.

**As 16 da hipotética contra o PR:**
- 004448: as 2 células trimestrais do item 2.
- 025704, no PIT: 14 células de TTM e derivados, de 2020-09 a 2022-03.
  - Exemplo: o resultado TTM de 2020-09 = 63,4 mi.
  - Esses valores passam a valer na entrega do ITR do 2T20 (2020-10-21), no mesmo dia do 1T, e não mais na do 3T20.
  - O veredito da DVA concorda com o do 3T, então só a data muda.
- 021067: nada. Os vereditos já existiam nas mesmas datas.

**Contra o master, a hipotética soma a essas as células da P6.** São 17 no PIT e 16 no restated: as células TTM de 2026-09-30 da 004448, que a P6 já mostrou (defeito (a) da P6, que só aparece sem as 16 regras).

## 4. A DVA da 3.11 nos outros pares do mesmo par de documentos (só informação, `extensao_item4.csv`)

| par | conta | estado hoje | com o veredito da 3.11 |
|---|---|---|---|
| 004448, 1T26 × 2T26 | 3.05 (EBIT) | sem desempate | implícito (−14,1 mi no lugar de +14,1 mi) |
| 004448 | 3.07 (antes do IR) | sem desempate | implícito (−1.403,6 mi) |
| 004448 | 3.09 (operações continuadas) | sem desempate | implícito (−1.403,4 mi) |
| 025704, 1T20 × 2T20 | 3.01 (receita) | inconclusive | entregue (+1,21 mi) |

- Na 004448, a extensão deixaria o trimestre coerente, com as três contas do mesmo lado da 3.11.
- Na 025704, ela decidiria a receita pelo lucro. A DVA traz o lucro, não a receita, e a 7.01 seria a conta da receita. Pela regra que mande a DVA só desempatar a conta que ela traz, esse par fica sem lado.

## 5. Defeitos e riscos

- **(a) A DVA não chega à trava.** As tabelas candidatas não têm a 7.08.04: o dicionário de contas não a seleciona.
  - Duas formas, iguais para todas:
    - ler a 7.08.04 de onde ela existe: os CSVs da DVA dentro dos zips de cada versão, ou os trechos do RAD;
    - incluir a 7.08.04 no dicionário. Isso muda as tabelas e pede rodada inteira.
  - Com os dados abertos, só a última versão de cada ITR está disponível (o caso da 021067 v1 a v4).
- **(b) Silêncio.** Sem nenhuma linha de DVA, a preparação segue e só grava `desempate_pela_dva: {"sem_dva": 71}` no recibo.
  - Sugiro parar, ou avisar, quando a chave estiver ligada e `dva_rows` voltar vazio.
  - Um teste com tabelas reais da rodada (ou com o dicionário) teria pegado.
- **(c) Só a 3.11.** Quando a DVA decide a 3.11, as contas irmãs do mesmo par (3.05, 3.07, 3.09) ficam como estão.
  - Na 004448, isso dá um trimestre com lucro antes do IR positivo e lucro líquido negativo.
  - Opções, iguais para todas:
    1. o veredito da DVA vale para as contas do mesmo par de documentos que repetem a contradição: mesmo sinal trocado, mesma razão;
    2. só a 3.11, e as outras ficam vazias com causa enquanto não tiverem lado;
    3. como está.
- **(d) A data do veredito.** O veredito da DVA tem a data de entrega do 1T, que é anterior ao `since` do par. `_first_quarter_state` só é lido a partir do `since`, então na prática vale da entrega do ITR seguinte (025704: 14 células liberadas mais cedo). Está coerente com a regra, mas a data gravada em `dva_verdict` não é a data em que ele passa a valer.
- **(e) Nada mais.** No código de `dva_decides`, em `guard` e em `validate_accepted_settings`, não achei defeito de tipo nem de janela:
  - consolidado e individual não se misturam;
  - a janela vem do par;
  - a tolerância é a `confirm_tolerance`.

  As correções da P6 que vieram no head também conferem:
  - o catálogo é obrigatório;
  - as janelas zero só entram pela política;
  - linha sem valor fica vazia.

  A trava não mudou com elas porque, na rodada4, o catálogo está presente, a política liga as janelas zero, e nenhuma regra alcança linha sem valor.

## Arquivos

- `travas/`: `pr_trava.json` (head, igual à P6), `pr_sem_dva_trava.json` (head sem a chave, também igual) e `pr_dva_aberta_trava.json` (hipotética).
- `p6b_resumo.json`, `pares_quadro.csv` e `primeiros_trimestres_com_dva.csv`: a trava do head e a cobertura.
- `p6b_dva_aberta_resumo.json`, `pares_quadro_dva_aberta.csv`, `dva_7_08_04_dados_abertos.csv` e `cobertura_dva_3_11.csv`: a hipotética.
- `extensao_item4.csv`: o item 4.
- `celulas_p6b.csv` e `celulas_p6b_resumo.json`: as células.
- Scripts: `../scripts/p6b_1_trava.py.txt`, `p6b_2_dva_aberta.py.txt` e `p6b_3_celulas.py.txt`.
