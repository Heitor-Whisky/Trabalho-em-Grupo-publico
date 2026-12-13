# Estimação da base v17 (30/10/2026)

A estimação pela especificação congelada antes de estimar, [ESPECIFICACAO_V17.md](../../../docs/pesquisa/ESPECIFICACAO_V17.md), commit `88a10eb`. Da raiz:

```
python data/audits/estimacao_v17_20261030/gerar_config_estimacao_v17.py
python -m marketdata estimate examples/estimate_v17.json
python -m marketdata estimate examples/estimate_v17_especificacao_antiga.json
python -m marketdata estimate examples/estimate_v17_fco_antes_ponte.json
python data/audits/estimacao_v17_20261030/ler_familia_v17.py
python data/audits/estimacao_v17_20261030/decompor_v17.py
python data/audits/estimacao_v17_20261030/reproducao/reexecutar_revisao_v17.py
```

| Pasta ou arquivo | Conteúdo |
|---|---|
| `v17/` | Principal: `grade/`, `mesma_amostra/`, `analises/`, `manifest.json`. Os `previsoes*.parquet` ficam fora do git, com o sha256 no manifesto |
| `especificacao_antiga/` | A grade da v16.2 sobre a base v17, com `bm_pl_total_winsor`, dois tamanhos e `complete_mercado_anterior`. Só para decompor; não troca a principal |
| `fco_antes_ponte/` | A principal sobre a base com os valores antigos do FCO |
| `leitura_familia_v17.csv` | A regra de leitura aplicada às 8 hipóteses, condição por condição |
| `decomposicao_v17.csv` | Conjunto mercado: v16.2, especificação antiga na base v17 e v17 |
| `fco_antes_ponte_v17.csv`, `resumo_leituras_v17.json` | Robustez do FCO e fora da amostra |
| `reproducao/` | `v1_` a `v4_` da revisão geral reexecutados na v17; os originais não foram editados |

**Tempo:** a principal levou 58 minutos (17:01 a 17:59), com 26 amostras, 5 dependentes e 4 conjuntos. As outras duas, 2 e 3 minutos.

**Configuração.** Dependente bruta ao lado da winsorizada; `mercado` com `ln_bm_winsor` e `ln_me`; `mercado_anterior` como robustez; 8 testes em `multiple_testing.family`; treino por `formation_known_date`; `limits_population` pelas linhas elegíveis da formação. `bm_com_pl_negativo`, `convencao_ff3` e os limiares leem B/M em nível, então rodam em `mercado_anterior` (`variants_set`), com PL total. **Macrossetor × data** usa `macrossetor_fca_na_data`, e as 28 linhas sem macrossetor saem da variante.

**Código acrescentado depois da rodada contábil, antes de estimar:** `retorno_alternativo`, `macrossetor_data`, `efeitos_fixos_sem_tamanho`, `variants_set`, `variants_bm` e `equity_column`, todos atrás de chave. A especificação citava macrossetor × data, que não existia no módulo.

**Comparação com a v16.2:** `data/audits/didatico_v17_20261030/comparacao_resultados_v17_v16_2.json`. As chaves da v16.2 ausentes são 1.080 dentro da amostra e 180 fora, todas do conjunto `mercado`, cuja definição mudou.

O resultado está no [LEIA_ME da base](../../exports/mestrado_didatico_v17_20261030/LEIA_ME_BASE_DIDATICA_V17.md).
