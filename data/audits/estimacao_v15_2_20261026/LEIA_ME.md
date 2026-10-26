# Estimação da base v15.2

[estimar_v15_2.py](estimar_v15_2.py) é a estimação da [v15.1](../estimacao_v15_1_20261026/LEIA_ME.md) sem mudança de regra, com a mesma formação e as mesmas variantes de limiar. Entram duas amostras, das marcas novas:
- `desde_2012`: sem as formações de 2011, o recorte contínuo proposto como período principal;
- `sem_revisao_conhecida_nao_usada`: sem as linhas que usam um trimestre de versão já revisada antes da formação.

As demais especificações reproduzem as da v15.1 (conferido por [comparar_resultados_v15_2_v15_1.py](../didatico_v15_2_20261026/comparar_resultados_v15_2_v15_1.py)).

## Como rodar (da raiz, ambiente P314, `MKL_THREADING_LAYER=sequential`)

```
python data/audits/estimacao_v15_2_20261026/estimar_v15_2.py data/exports/mestrado_didatico_v15_2_20261026 data/audits/estimacao_v15_2_20261026/v15_2
python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v15_2_20261026 data/audits/estimacao_v15_2_20261026/v15_2_mesma_amostra
```

Os dois comandos fazem parte de [rodar_base_v15_2.sh](../didatico_v15_2_20261026/rodar_base_v15_2.sh).

Saídas:
- `v15_2/`: 5.040 especificações dentro da amostra e 2.304 fora, mais as previsões e o resumo;
- `v15_2_mesma_amostra/`: os conjuntos nas mesmas observações.
