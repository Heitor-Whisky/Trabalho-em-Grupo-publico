# Painel de fundamentos v10f (03/10/2026)

Abra [PAINEL_FUNDAMENTOS_MESTRADO_v10f.xlsx](../../../PAINEL_FUNDAMENTOS_MESTRADO_v10f.xlsx), aba **Painel**. O arquivo canônico é [painel_fundamentos.parquet](painel_fundamentos.parquet).

**A v10f é a [v10d](../v10d_20261001/LEIA_ME_V10D.md) com os ITR de 2026**, dos dados abertos da CVM baixados em 02/10/2026. São as mesmas 277 companhias e **14.565 observações**: as 14.106 da v10d mais 459 de 2026, de 234 companhias.

| Referência | Observações novas |
|---|---:|
| 2026-03-31 | 232 |
| 2026-06-30 | 226 |
| 2026-05-31 (ano fiscal fora de dezembro) | 1 |

Rodadas, correções e conferências estão em [data/audits/v10f_20261002](../../audits/v10f_20261002/LEIA_ME.md).

## O que é igual à v10d

**Valores point-in-time (PIT).** Em todas as variáveis e nas 14.106 observações anteriores, os valores PIT são idênticos aos da v10d. O script de entrega confere coluna a coluna (assert) as 173 colunas numéricas.

**ICPC 09.** As colunas do ICPC 09 também não mudam nessas observações.

## O que muda nas observações anteriores

**Variante reapresentada.** As colunas da variante reapresentada e as que dependem dela mudam em 2025, e só em 2025:
- 29 colunas `*_restated`;
- os 4 alertas de base (`*_restated__basis_alert`);
- o crescimento em base única (`*_single_basis`, com `__basis` e `__fallback_reason`).

O ITR 2026 publica de novo os trimestres de 2025 na coluna comparativa, e a variante reapresentada usa sempre a publicação mais recente. As colunas do ano anterior reapresentado (`__prior_restated`, `__prior_restatement_pct`) não mudam. As contagens por coluna estão em [manifest.json](manifest.json) (`delivery_columns_changed_on_previous_keys`).

**Sinalizações de lacuna.** Mudam em 340 observações anteriores (2013 a 2025): colunas `*__gap`, `core_internal_gap_count` (315 linhas) e `core_internal_gap_variables`. Em 315 delas são fins de série que viram lacunas internas porque a série volta em 2026. As outras 25 são da BR_CVM_024953 (`net_income_total_ttm_yoy` e `_panel`, 2019 a 2025): a série nunca tinha valor e passa a ter em 2026, então a lacuna passa de "nunca" a "inicial". Exemplos: `net_income_owners_quarter__gap` em 147 linhas e `cfo_ttm_yoy__gap` em 83. Os valores não mudam.

**Metadados da observação, relidos da linhagem da rodada para todas as linhas.**
- `comparability_policy_version` e `comparability_policy_sha256`: a v10d trazia, congelada desde entregas anteriores, a versão de 26/09/2026, mas as rodadas usam a de 29/09/2026 (`policy_B_v10a.json`). As 14.565 linhas agora têm a versão usada.
- `same_day_multiple_documents_alert`: corrigido em 7 linhas de 31/03/2011.

O manifesto registra em `observation_metadata_refreshed_from_lineage` quantas linhas mudaram por coluna.

## As linhas de 2026

**Origem das colunas externas.** Documento, data de recebimento pela CVM, versão, escopo e política vêm da linhagem da própria rodada.

**Colunas vazias.** Ficam vazias as colunas de instrumento e liquidez da v4 (`ticker`, `presence`, `liquidity_95`, `cutoff`…) e as de retorno (`return_yahoo_adj_*`), 82 colunas ao todo. A liquidez e o retorno passam a ser medidos na formação por datas comuns ([formação v8](../../audits/formacao_v8_20261002/LEIA_ME.md)). A coluna de política de comparabilidade traz a versão usada na rodada.

**Cobertura em 2026** ([cobertura_2026.csv](cobertura_2026.csv)):

| Variável | Valores em 459 |
|---|---:|
| Ativo, caixa, PL e dívida identificada | 459 |
| Receita TTM | 450 |
| Lucro líquido total TTM | 450 |
| FCO TTM | 449 |
| Crescimento da receita acumulada no ano (mesmo documento) | 449 |
| ROA | 446 |
| Giro do ativo | 446 |
| EBITDA TTM | 278 |
| Capex TTM | 48 |

**Limitação do Capex em 2026.** O mapeamento semântico de contas do Capex vale até 31/12/2025, e em 2026 há Capex TTM em só 48 das 459 observações. O Capex não faz parte dos modelos da dissertação.

## Lacunas

**Totais.** São 23.468 lacunas internas (22.876 na v10d) e nenhuma sem causa mapeada.

**Trava contra a v10d** ([trava_vs_v10d.csv](trava_vs_v10d.csv)). Só aparecem as falhas que uma extensão produz, e nenhum valor disponível foi perdido:
- 8.298 células de chaves novas de 2026;
- 505 fins de série que viraram lacuna interna, porque a série volta em 2026;
- 53 aumentos de contagem por causa, explicados por esses dois casos.

## Variante reapresentada

[painel_reapresentado.parquet](painel_reapresentado.parquet) tem 15.653 linhas, com corte em 24/08/2026, o último arquivamento.

**Diferenças em relação à v10d.** Estão só em referências de 2025, em 80 companhias: 2.324 valores alterados, 128 ganhos e 354 perdidos. As perdas aparecem quando, com o comparativo do ITR 2026, o valor deixa de ser calculável: base contábil incompatível entre as janelas nos crescimentos (por exemplo, os 30 de `cfo_ttm_yoy`) ou linha ausente no comparativo (como o D&A do EBITDA).

**Uso.** Continua valendo a regra da v10c: o reapresentado serve para níveis comparáveis e nunca para prever retornos.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
$py = "$env:USERPROFILE\anaconda3\envs\P314\python.exe"
& $py data/exports/v10f_20261002/entregar.py
& $py -m marketdata.exporting.documented data/exports/v10f_20261002/exportacao_documentada.json
```

As rodadas que alimentam a entrega estão descritas em [data/audits/v10f_20261002/LEIA_ME.md](../../audits/v10f_20261002/LEIA_ME.md). São longas: a regeneração PIT levou 1h38 e a reapresentada cerca de 4h14 (interrompida pelo vigia de memória e retomada com 2 processos). As reintegrações levaram de 1h a 3h.
