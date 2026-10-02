# Base didática v3 — oficial sobre o painel v10b (01/10/2026)

**Substituída em 02/10/2026 pela [v4 sobre a v10d](../mestrado_didatico_v4_sobre_v10d_20261002/LEIA_ME_BASE_DIDATICA_V4.md)**, que tem a mesma amostra principal. Abra [base_gretl.csv](base_gretl.csv) no Gretl ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta.

## O que é

É a mesma definição da [v3 sobre a v10a](../mestrado_didatico_v3_20260930/LEIA_ME_BASE_DIDATICA_V3.md): retorno futuro de 3 meses e regressoras ROA, dívida/ativo, log do ativo, crescimento da receita entre observações e FCO/ativo médio. O que muda é o painel de origem, que agora é o [v10b](../v10b_20260930/LEIA_ME_V10B.md). A adoção foi decidida em 01/10/2026.

## Números

- **Observações:** 5336, de 178 companhias.
- **Mediana por companhia:** 27.5 observações.
- **Referências contábeis:** 2012-03-31 a 2025-06-30.
- **Posições faltantes dentro do período de cada companhia:** 646 posições em 120 companhias. Todas têm motivo listado em [lacunas_amostra.csv](lacunas_amostra.csv):

| Motivo | Posições |
|---|---:|
| no_disclosure_in_signal_quarter | 260 |
| liquidity_unavailable_or_below_threshold | 166 |
| core_internal_gap_in_feature | 100 |
| feature_not_known_at_signal | 88 |
| b3_endpoint_not_observed | 15 |
| stale_statement | 8 |
| missing_or_invalid_feature | 6 |
| invalid_denominator | 3 |

**Cenários** ([sensibilidade.csv](sensibilidade.csv)):

| Cenário | Observações | Companhias |
|---|---:|---:|
| main | 5336 | 178 |
| crescimento_no_corte_v2 | 4491 | 177 |
| sem_crescimento | 5429 | 178 |
| sem_exigencia_negocio_b3 | 5353 | 178 |
| referencias_2012_2024 | 5039 | 177 |

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"
& "$env:USERPROFILE\anaconda3\envs\P314\python.exe" -m marketdata prepare-estimation examples/prepare_didactic_panel_v3_on_v10b.json
```

A saída precisa ir para uma pasta nova.
