# Estimação da base v16.2 (30/10/2026)

A estimação da v16.1 pelo módulo `marketdata/estimation`, refeita sobre a base v16.2. Da raiz:

```
python data/audits/estimacao_v16_2_20261030/gerar_config_estimacao_v16_2.py
python -m marketdata estimate examples/estimate_v16_2.json
```

**`gerar_config_estimacao_v16_2.py`** escreve `examples/estimate_v16_2.json` a partir de `examples/estimate_v16_1.json`. Mudam a base
(`data/exports/mestrado_didatico_v16_2_20261030`), a saída (`v16_2/` nesta pasta) e as variantes de limiar de 3 e 10 pp, que passam a ser
as da formação v16.2. Fica tudo o mais: especificação principal (desde 2012, retorno de 3 meses, winsorização 1/99, variante base), os
conjuntos, as amostras, os mínimos de treino, o início do teste (2020-03-31), a semente (20261028) e as 999 réplicas do bootstrap
selvagem.

**Saídas em `v16_2/`:** as mesmas da v16.1 ([estimacao_v16_1_20261029](../estimacao_v16_1_20261029/LEIA_ME.md)): `grade/`,
`mesma_amostra/`, `analises/` e `manifest.json`. Os `previsoes*.parquet` ficam fora do git; o sha256 deles fica no `manifest.json`.

**Comparação com a v16.1:** `data/audits/didatico_v16_2_20261030/comparar_resultados_v16_2_v16_1.py`, saída em
`comparacao_resultados_v16_2_v16_1.json`. A chave `completa_v16_2_contra_completa_v16_1` mede o efeito só da v16.2 (as amostras completas
das duas versões); `mudancas_contra_a_v16_1` resume as mudanças de t e os cruzamentos de 5% na grade inteira.

**Tempo:** 82 minutos nesta rodada (04:42 a 06:04), contra 39 na v16.1, com o mesmo código e a mesma carga. A causa da diferença não foi
apurada; o conteúdo não depende dela.
