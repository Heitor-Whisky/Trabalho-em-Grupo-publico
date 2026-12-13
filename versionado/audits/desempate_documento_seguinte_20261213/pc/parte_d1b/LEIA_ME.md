# D1b: prova do desempate no commit final do PR 91 (13/12/2026)

Pedido: `PEDIDO_D1B.md` (commit c143eec9 do branch `claude/project-thread-ey62gg`). Mesmas entradas e comando da D1 (`../parte_d1/LEIA_ME.md`); só muda o código, agora com a chave `only_original_annual` (decisão de 13/12/2026, "Só com anual da DFP original").

- **Código:** `prova_m1b.py` e `marketdata` no commit c143eec9, rodados num checkout destacado desse commit no worktree `C:/motor_execucoes/wt_desempate`; a saída foi depois gravada neste branch.
- **Execução:** `python -m marketdata conferir --esperar --teto 4`, pico de 2,02 GB, 21,5 s (registro em `conferencias.jsonl`). Saída impressa em `prova_m1b_saida_impressa.txt`.

## Resultado (`prova_m1b_resumo.json`)

| Medida | D1 (8da9623b) | D1b (c143eec9) |
|---|---|---|
| `soma_regra` (veredito `quarter_sum`) | 480 | **49** (o esperado) |
| `anual_refeito` (`annual_restated`) | 0 | 475 |
| `other_leg_unconfirmed` | 44 | 0 |
| `trava.anuais_originais` | — | 7.885 |
| Trava: linhas, listas, documentos | 14.650, 6.625, 20.902 | iguais |

O Q1 dá as 49 com o anual da DFP original em todas (49 de 49) e Yp nunca do ITR da própria data (0 de 49); a linha original bate com a testemunha em 19 e não bate em 30.

## Divergências contra o m1b (`prova_m1b_divergencias.csv`, 460 linhas)

Nenhuma diferença do 49. As 460 linhas são a mudança esperada da regra, não defeito:

- **458** células que o m1b dava como soma dos trimestres agora saem `annual_restated`: o anual é conferido antes da outra perna, e só o anual lido na DFP original da data conta como original.
- **2** células `reconstrucao_divergente` no m1b que a regra decide por soma dos trimestres: as mesmas causas já descritas na D1 (o m1b reconstrói a outra perna com valor diferente).

Cruzamento completo m1b × veredito em `prova_m1b_cruzamento.csv`; as 49 somas são 47 vindas de `soma_trimestres` e 2 de `reconstrucao_divergente`.
