# Exportações

A release vigente é a do painel vivo (rodada5 em 12/12/2026), em `data/live` no computador (fora do git), aberta por `Fundamentals("latest")`. No git ficam a âncora v17 e o que o código ainda lê.

| Pasta | Conteúdo |
|---|---|
| `v17_20261030` | Painel contábil da âncora v17 (19.229 observações de 429 companhias) |
| `mestrado_didatico_v17_20261030` | **Base didática vigente** no git, a âncora v17, congelada (11.768 observações de 352 companhias, ampliado 11.519, mercado 9.518). [LEIA_ME](mestrado_didatico_v17_20261030/LEIA_ME_BASE_DIDATICA_V17.md) |
| `mestrado_didatico_v17_fco_antes_ponte_20261030` | A mesma base com os valores antigos do FCO, para a robustez `sem_cfo_ponte` (no computador) |
| `mestrado_didatico_v16_2_20261030` | Base didática v16.2, que o preparo da base vigente lê (`base_rodada.json`). [LEIA_ME](mestrado_didatico_v16_2_20261030/LEIA_ME_BASE_DIDATICA_V16_2.md) |
| `v15_20261024`, `v16_20261028` | Manifestos dos painéis v15 e v16, que o código do motor ainda lê (`marketdata/live/market.py`, `release.py`, `update.py`, `fundamentals/release.py`); saem quando o código deixar de ler |

As outras exportações v12 a v16.2 saíram do master na reorganização de 12/12/2026 e estão na tag `arquivo-pre-reorganizacao` ([lista](../../docs/operacao/PASTAS_ARQUIVADAS.txt)).

A seleção das 429 companhias é `data/research/round19/selecao_v16.parquet` ([universo](../../docs/pesquisa/UNIVERSO.md)).
