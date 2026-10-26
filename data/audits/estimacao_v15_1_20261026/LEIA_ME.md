# Estimação da base v15.1

[estimar_v15_1.py](estimar_v15_1.py) é a [estimação da v15](../estimacao_v15_20261025/estimar_v15.py) sem mudança de regra. Ficam iguais os modelos, a grade, a winsorização e as amostras. Mudam só a formação lida (`data/audits/formacao_v15_1_20261026/resultado/painel_formacao.parquet`) e as variantes de limiar, que passam a ser as refeitas sobre ela (`data/audits/formacao_v15_1_20261026/variantes`).

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

```
python data/audits/estimacao_v15_1_20261026/estimar_v15_1.py data/exports/mestrado_didatico_v15_1_20261026 data/audits/estimacao_v15_1_20261026/v15_1
python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v15_1_20261026 data/audits/estimacao_v15_1_20261026/v15_1_mesma_amostra
```

Os dois comandos fazem parte de [rodar_base_v15_1.sh](../didatico_v15_1_20261026/rodar_base_v15_1.sh).

Saídas:
- `v15_1/`: `dentro_da_amostra.csv` (4.584 especificações), `fora_da_amostra.csv` (2.088), `fora_da_amostra_por_ano.csv`, `previsoes.parquet` e `resumo.json`;
- `v15_1_mesma_amostra/`: os conjuntos nas mesmas observações.

A comparação com a v15 está em [comparar_resultados_v15_1_v15.py](../didatico_v15_1_20261026/comparar_resultados_v15_1_v15.py).
