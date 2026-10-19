# Base didática v3 (30/09/2026)

Para usar no Gretl, abra [base_gretl.csv](base_gretl.csv) ou execute [abrir_no_gretl.inp](abrir_no_gretl.inp) a partir desta pasta. Os nomes de variáveis são os mesmos da v2.

## O que é

É a mesma definição da [base didática v2](../mestrado_didatico_v2_20260927/LEIA_ME_BASE_DIDATICA_V2.md), aplicada ao **painel v10a**:
- retorno futuro de 3 meses;
- regressoras: ROA, dívida financeira/ativo, log do ativo, crescimento da receita e FCO/ativo médio;
- margem EBIT como regressora opcional;
- presença anterior ≥ 95%;
- unidade companhia × trimestre do sinal.

Há duas diferenças em relação à v2:

1. **Crescimento da receita** (`growth_pct`, `growth_w`). Agora vem de `revenue_ttm_yoy_panel`: a receita TTM publicada na observação t ÷ a receita TTM publicada em t−4 − 1.
   - Na v2 era o crescimento "no corte", que só existe quando as duas janelas de 12 meses são comprovadamente comparáveis na mesma data.
   - A nova definição assume a hipótese `cross_vintage_ttm_growth`: não se prova base contábil comum entre as duas safras.
   - A definição da v2 continua disponível como cenário.
2. **Lacunas internas.** Linhas cuja regressora está em lacuna interna do painel saem numa etapa própria (`core_internal_gap_in_feature`, 151 linhas), com a causa em `feature_internal_gap_causes`.
   - As lacunas que sobram dentro da amostra de cada companhia estão listadas em [lacunas_amostra.csv](lacunas_amostra.csv), com o motivo.

## Números

| | v2 | v3 |
|---|---:|---:|
| Observações | 4.499 | **5.158** |
| Companhias | 177 | 178 |
| Mediana de observações por companhia | 23 | 27 |
| Posições faltantes dentro do período de cada companhia | 1.469 (144 cias) | 609 (119 cias) |

Motivos das 609 posições faltantes:

| Motivo | Posições |
|---|---:|
| Nenhuma divulgação no trimestre do sinal | 253 |
| Liquidez | 136 |
| Lacuna interna da regressora | 108 |
| Valor conhecido só depois do sinal | 81 |
| Outros | 31 |

**Cenários** (arquivo [sensibilidade.csv](sensibilidade.csv)):

| Cenário | Observações |
|---|---:|
| Principal | 5.158 |
| Crescimento no corte, como na v2 | 4.484 |
| Sem crescimento | 5.425 |
| Sem exigir negócio B3 nos extremos | 5.175 |
| Referências 2012–2024 | 4.861 |

A sequência completa de filtros está em [filtros_perdas.csv](filtros_perdas.csv).

## Cuidados

- **Valores recuperados no corte adiado** da v10a só ficam disponíveis depois do sinal original. Eles são excluídos automaticamente (`feature_not_known_at_signal`, 94 linhas); não há viés de antecipação.
- **Margem EBIT** (opcional): faltam 2 valores na base Gretl. As demais colunas estão completas.
- **Linhagem:** a v3 deriva da v10a e não substitui o painel completo. A v2 permanece preservada para comparação.

## Reproduzir

```powershell
$env:MKL_THREADING_LAYER = "sequential"   # contorno do defeito atual do MKL no ambiente P314
& "$env:USERPROFILE\anaconda3\envs\P314\python.exe" -m marketdata prepare-estimation examples/prepare_didactic_panel_v3.json
```

A saída precisa ir para uma pasta nova. A configuração, os hashes de entrada e o código estão em `manifest.json`.
