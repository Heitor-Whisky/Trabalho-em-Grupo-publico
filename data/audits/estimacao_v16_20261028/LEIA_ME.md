# Estimação da base v16 (29/10/2026)

Esta é a primeira entrega estimada pelo módulo `marketdata/estimation`, em vez de scripts de versão. O módulo foi criado na Fase 3 do plano v16 e, aplicado à base v15.5, reproduz a grade, as mesmas observações e as análises dela até 1e-9.

Para rodar, da raiz:

```
python data/audits/estimacao_v16_20261028/gerar_config_estimacao_v16.py
python -m marketdata estimate examples/estimate_v16.json
```

**`gerar_config_estimacao_v16.py`** escreve `examples/estimate_v16.json` a partir da configuração da v15.5 (`examples/estimate_v15_5.json`). Mudam:

- a base: `data/exports/mestrado_didatico_v16_20261028`;
- a saída: `v16/` nesta pasta;
- as variantes de limiar de 3 e 10 pp, que passam a ser as da formação v16;
- a amostra nova `sem_novas_v16` (sem a Rumo Logística), na grade e na comparação nas mesmas observações.

Ficam como na v15.5:

- a especificação principal: desde 2012, retorno de 3 meses, winsorização 1/99, variante base;
- os conjuntos, os mínimos de treino e o início do teste (2020-03-31);
- a semente (20261028) e as 999 réplicas do bootstrap selvagem.

**Saídas em `v16/`:**

| Pasta ou arquivo | Conteúdo |
|---|---|
| `grade/dentro_da_amostra.csv`, `grade/fora_da_amostra.csv`, `grade/fora_da_amostra_por_ano.csv` | A grade, com as mesmas colunas da v15.5: t por companhia, por data e duplo, `p_t`, `p_data_t`, `p_duplo_t`, `r2_tipo`, `r2_datas`, `r2_incremental` |
| `mesma_amostra/comparacao_mesma_amostra.csv`, `..._por_ano.csv` | Os conjuntos aninhados nas mesmas observações (Diebold-Mariano e Clark-West) |
| `analises/` | `tabela_principal.csv`, `magnitudes.csv`, `bootstrap_selvagem.csv`, `driscoll_kraay.csv`, `fora_da_amostra_testes.csv`, `quintis.csv`, `vif_por_periodo.csv` e `analises.json`, com o mesmo conteúdo das análises da v15.5 |
| `manifest.json` | O sha256 da configuração, da base estimada e de cada saída, e a identidade do código |

**Novo na v16:** o `bootstrap_selvagem.csv` ganha a coluna `modelo`.
- `mqo_efeito_data`: o mesmo algoritmo da v15.5.
- `efeitos_fixos_companhia_data`: o wild cluster bootstrap restrito por data também nos efeitos fixos de empresa e de data. Em cada réplica, a dupla projeção é refeita só para a coluna `e_r ∘ w`. Os dois modelos de um conjunto usam os mesmos pesos de Webb.

Os `previsoes*.parquet` ficam fora do git, como desde a v15.5 (60 a 80 MB e regeneráveis). O sha256 deles fica no `manifest.json`, e o selo (`data/audits/didatico_v16_20261028/selar_entrega_v16.py`) só os confere quando eles existem.

**Comparação com a v15.5:** `data/audits/didatico_v16_20261028/comparar_resultados_v16_v15_5.py`, saída em `comparacao_resultados_v16_v15_5.json`.
- Nenhuma especificação precisa ser idêntica à da v15.5: a Rumo Logística entra em todas as amostras, exceto `sem_novas_v16`, e as correções contábeis mudam linhas das 428 companhias.
- A chave `sem_novas_v16_contra_completa_v15_5` mede o efeito das correções sem a Rumo: compara a amostra `sem_novas_v16` da v16 com a completa da v15.5.

Os testes do módulo estão em `tests/test_estimation_module.py`.
