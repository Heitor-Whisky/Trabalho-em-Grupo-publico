# Estimação da base v15

[estimar_v15.py](estimar_v15.py) é a estimação da [v14.1](../estimacao_v14_1_20261019/estimar_v14_1.py) sem mudança de regra. Ficam iguais os modelos, a grade, a winsorização 1%/99% e 2,5%/97,5%, as amostras e as variantes. Muda:
- a formação lida, que passa a ser `data/audits/formacao_v15_20261024/resultado/painel_formacao.parquet`;
- a amostra nova `sem_capitalizacao_quantidade_documental`.

Não há estimação nem comparação do cenário dos critérios anteriores, que foi retirado na v15.

As variantes de limiar (`limiar_3pp`, `limiar_10pp`) são procuradas em `data/audits/formacao_v15_20261024/variantes/limiar_<n>pp/resultado`. Quando o arquivo de uma variante não existe, a estimação herdada da v12.3 a pula sem avisar.

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

```
python data/audits/estimacao_v15_20261025/estimar_v15.py data/exports/mestrado_didatico_v15_20261025 data/audits/estimacao_v15_20261025/v15
python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v15_20261025 data/audits/estimacao_v15_20261025/v15_mesma_amostra
```

Os dois comandos fazem parte de [rodar_base_v15.sh](../didatico_v15_20261025/rodar_base_v15.sh).

Saídas:
- `v15/`: `dentro_da_amostra.csv`, `fora_da_amostra.csv`, `fora_da_amostra_por_ano.csv`, `previsoes.parquet` e `resumo.json`;
- `v15_mesma_amostra/`: compara os conjuntos básico, ampliado e mercado nas mesmas observações.
