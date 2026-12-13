# Parte P6d: conferência do PR 45 no head 1f11cce

Data: 11/12/2026, no PC. Esta parte confere duas mudanças do head:

- **extensão do veredito:** passa a usar `next(iter(...))`, então todas as contas do par recebem o veredito;
- **cartão "Só quando contradiz a DRE":** a DVA só decide quando bate com o implícito e não com o 1º trimestre entregue, então só dá `first_quarter_wrong`.

O método é o da P6c:

- o código do head foi exportado para uma pasta nova, `motor_p6d`, sobre os insumos da rodada4;
- a trava foi montada como o `_revenue_breaks` do head, linha a linha;
- a DVA veio das tabelas e dos 205 `accounting_released`;
- tudo rodou pelo `conferir --teto 4`, com pico de 2,9 GB;
- não baixei nada, não apaguei nada e não gravei nada em `data/live`.

## a) Pares com `dva_verdict`

| campo | P6c (ee99fbc) | P6d (1f11cce) |
|---|---|---|
| `linhas_da_dva` | 39 | 39 |
| `pares_sem_dva_na_fonte` | 0 | 0 |
| pares com `dva_verdict` | 32 | **4** |
| `desempate_pela_dva` | 2 `first_quarter_wrong`, 30 `next_document_wrong` | 4 `first_quarter_wrong`, 67 sem DVA |
| versão da trava | `…-a0d914eeabef` | `…-a225662e5e7e` |

Os 4 pares são todos da 004448, nenhum deles tinha lado próprio, e nenhum contraria um lado próprio:

- a 3.11 foi decidida pela DVA;
- a 3.05, a 3.07 e a 3.09 foram decididas por extensão.

## b) 004448, 1T26

| conta | veredito | 1T entregue | implícito |
|---|---|---:|---:|
| 3.11 | `first_quarter_wrong`, pela DVA | +1.403.811 mil | −1.403.367 mil |
| 3.09 | `first_quarter_wrong`, por extensão | +1.403.811 mil | −1.403.367 mil |
| 3.07 | `first_quarter_wrong`, por extensão | +1.403.589 mil | −1.403.589 mil |
| 3.05 | `first_quarter_wrong`, por extensão | +14.131 mil | −14.103 mil |

- A DVA 7.08.04 é −1.403.356 mil: bate com o implícito, não com o entregue.
- Todos os vereditos têm data de 2026-08-14, que é o `desde`.
- No restated, o lucro antes do IR passa a ser o implícito: `profit_before_tax_quarter` vai de +1.403,6 mi para −1.403,6 mi, com a marca `first_quarter_implied_by_next_itr_after_contradiction`.
- O trimestre fica todo do mesmo lado: EBIT −14,1 mi, lucro antes do IR −1.403,6 mi, lucro líquido −1.403,4 mi.

## c) 021067 e 025704

Nenhum par das duas tem `dva_verdict`. Nas duas, a DVA repete o 1T entregue, então não decide nada:

- 021067 v1 a v3: −8.860 mil;
- 021067 v4 e v5: +8.589 mil;
- 025704: +1.812 mil.

As 24 entradas da P6c que contrariavam o lado próprio (021067 v1 a v3) desapareceram.

## d) Células: P6c → P6d (`celulas_p6c_contra_p6d.csv`)

| companhia | PIT | restated |
|---|---:|---:|
| 004448 (rodada4 e P5c iguais) | 0 | 1 (`profit_before_tax_quarter` do 1T26) |
| 021067 | 0 | não rodei (passa de 4 GB) |
| 025704 | 14 | 27 |

**025704:** voltam exatamente as 14 células do PIT e as 27 do restated que a P6c tinha liberado contra a P6b. São TTM de 2020-03 a 2022-03, como o resultado TTM de 2020-09, que volta de 63,4 mi para NA. Sem veredito da DVA, o par espera os ITRs seguintes, como na P6b.

**004448:** contra a P6b, ficam as 17 células do PIT e as 21 do restated da P6c, mais o lucro antes do IR do 1T26 no restated.

## Arquivos

- `travas/pr_trava.json`;
- `p6d_resumo.json` (recibo e pares);
- `pares_quadro.csv`;
- `primeiros_trimestres_com_dva.csv`;
- `linhas_dva.csv`;
- `celulas_p6c_contra_p6d.csv` e `celulas_p6d_resumo.json`;
- os scripts em `scripts/`: `p6d_1_trava.py.txt`, que é o da P6c com o motor trocado e grava `p6c_resumo.json`, copiado aqui como `p6d_resumo.json`, e `p6d_2_celulas.py.txt`.
