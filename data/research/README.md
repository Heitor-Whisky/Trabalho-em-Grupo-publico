# Rodadas de pesquisa

Estas pastas registram a evolução da coleta e das definições; não são uma sequência obrigatória para uma nova extração. Os relatórios `REFERENCE_ROUND*.md` e `METHODOLOGY.md` foram retirados na limpeza de 01/10/2026 (ver `data/maintenance/limpeza_20261001/`).

## Insumos vigentes (lidos pelas rodadas da v10)

| Pasta | Papel |
|---|---|
| `round5` | Contas tratadas 2011–2025 (`accounting_released`), referência de companhias (`companies_reference.parquet`, 486), seleção (`included_companies.parquet`, 277), política da pesquisa (`research_policy_v1.json`) |
| `round12` | DFP 2010 tratado com o mesmo parser e a mesma identidade histórica (v10b) |
| `round6` | Quebras contábeis externas (`accounting_breaks_v1.json`) |
| `round9` | Fontes primárias citadas no dicionário (ex.: `sources/weg_df2023.pdf`, base do mapeamento da WEG) |
| `round13` | ITR 2026 tratado com o mesmo parser, identidade histórica e tratamento do round5 (v10f) |
| `round14` | Reavaliação das 60 companhias excluídas na round5 por limites de intervalo de cotação: 58 recuperadas. Seleção das 335 (`selecao_335.parquet`), universo de 337 com a decisão (`universo_v9.parquet`), janelas revisadas (`intervalos_revisados.parquet`) e tabela das 60 (`reavaliacao_60.csv`). Também as demonstrações das 58 no formato do round5 (`contabil_2011_2025`, `contabil_dfp_2010`, `contabil_itr_2026`), insumos da v10g. [LEIA_ME](round14/LEIA_ME.md) |
| `precos_yahoo_20261002` | Preços ajustados diários do Yahoo e capturas locais: coleta v5 (220 símbolos) e coleta v6 em `v6/` (280 papéis e o Ibovespa, 2010–2026); insumo das bases didáticas v5 a v8 (a v9 lê a consolidação em `precos_yahoo_20261003`). [LEIA_ME](precos_yahoo_20261002/LEIA_ME.md) |
| `precos_yahoo_20261003` | Coleta do Yahoo para as companhias recuperadas, consolidada com a coleta v6 sem alteração (`precos.parquet`, `fontes.csv`); insumo da base didática v9. [LEIA_ME](precos_yahoo_20261003/LEIA_ME.md) |
| `cdi_bcb_20261002` | CDI diário do Banco Central (SGS 12), 2010–2026; retorno livre de risco das bases v8 e v9. [LEIA_ME](cdi_bcb_20261002/LEIA_ME.md) |
| `cotahist_b3_20261002` | Cotações diárias oficiais da B3 (COTAHIST 2010–2026) dos papéis candidatos, sem ajuste. [LEIA_ME](cotahist_b3_20261002/LEIA_ME.md) |
| `eventos_b3_20261002` | Proventos em dinheiro e eventos em ações das consultas públicas da B3, por emissor. [LEIA_ME](eventos_b3_20261002/LEIA_ME.md) |
| `serie_b3_20261002` | Séries de retorno total da B3 (COTAHIST + proventos), validadas contra o Yahoo; retornos dos papéis sem Yahoo nas bases v8 e v9. [LEIA_ME](serie_b3_20261002/LEIA_ME.md) |
| `cotahist_b3_recuperadas_20261003` | COTAHIST 2010–2026 dos tickers das companhias recuperadas, pela política de preços v2 (BDI 58 aceito como o mesmo papel, com alerta; as 277 continuam com a política v1). [LEIA_ME](cotahist_b3_recuperadas_20261003/LEIA_ME.md) |
| `eventos_b3_recuperadas_20261003` | Proventos em dinheiro e eventos em ações da B3 dos códigos de emissor das recuperadas, pelo mesmo método da coleta das 277. [LEIA_ME](eventos_b3_recuperadas_20261003/LEIA_ME.md) |
| `serie_b3_recuperadas_20261003` | Séries de retorno total da B3 das recuperadas (COTAHIST + proventos), pelo mesmo método das 277, com os trechos de BDI 58 marcados; retornos das recuperadas sem Yahoo na base v9. [LEIA_ME](serie_b3_recuperadas_20261003/LEIA_ME.md) |

## Histórico

`round3`, `round4_audit`, `round7`, `round8`, `round10` e `round11` registram etapas anteriores (fontes, cotações classificadas, dicionários e matrizes de fontes). Não executar scripts históricos para substituir a receita corrente.
