# Estimação da base v16.1 (29/10/2026)

A estimação da v16 pelo módulo `marketdata/estimation`, refeita sobre a base v16.1. Da raiz:

```
python data/audits/estimacao_v16_1_20261029/gerar_config_estimacao_v16_1.py
python -m marketdata estimate examples/estimate_v16_1.json
```

**`gerar_config_estimacao_v16_1.py`** escreve `examples/estimate_v16_1.json` a partir de `examples/estimate_v16.json`. Mudam a base
(`data/exports/mestrado_didatico_v16_1_20261029`), a saída (`v16_1/` nesta pasta) e as variantes de limiar de 3 e 10 pp, que passam a ser
as da formação v16.1. Fica tudo o mais: especificação principal (desde 2012, retorno de 3 meses, winsorização 1/99, variante base), os
conjuntos, as amostras (entre elas `sem_novas_v16`, a base sem a Rumo Logística), os mínimos de treino, o início do teste (2020-03-31), a
semente (20261028) e as 999 réplicas do bootstrap selvagem.

**Saídas em `v16_1/`:** as mesmas da v16 ([estimacao_v16_20261028](../estimacao_v16_20261028/LEIA_ME.md)): `grade/`, `mesma_amostra/`,
`analises/` e `manifest.json`. Os `previsoes*.parquet` ficam fora do git; o sha256 deles fica no `manifest.json`.

**Comparação com a v16:** `data/audits/didatico_v16_1_20261029/comparar_resultados_v16_1_v16.py`, saída em
`comparacao_resultados_v16_1_v16.json`. A chave `completa_v16_1_contra_completa_v16` mede o efeito só da extensão das 12 entradas
(as amostras completas das duas versões); `mudancas_contra_a_v16` resume as mudanças de t e os cruzamentos de 5% na grade inteira.
