# Rodadas de pesquisa

Estas pastas registram a evolução da coleta e das definições; não são uma sequência obrigatória para uma nova extração. Os relatórios `REFERENCE_ROUND*.md` e `METHODOLOGY.md` foram retirados na limpeza de 01/10/2026 (ver `data/maintenance/limpeza_20261001/`).

## Insumos vigentes (lidos pelas rodadas da v10)

| Pasta | Papel |
|---|---|
| `round5` | Contas tratadas 2011–2025 (`accounting_released`), referência de companhias (`companies_reference.parquet`, 486), seleção (`included_companies.parquet`, 277), política da pesquisa (`research_policy_v1.json`) |
| `round12` | DFP 2010 tratado com o mesmo parser e a mesma identidade histórica (v10b) |
| `round6` | Quebras contábeis externas (`accounting_breaks_v1.json`) |
| `round9` | Fontes primárias citadas no dicionário (ex.: `sources/weg_df2023.pdf`, base do mapeamento da WEG) |
| `precos_yahoo_20261002` | Preços ajustados diários do Yahoo e capturas locais: coleta v5 (220 símbolos) e coleta v6 em `v6/` (281 símbolos e o Ibovespa, 2010–2026); insumo das bases didáticas v5 e v6. [LEIA_ME](precos_yahoo_20261002/LEIA_ME.md) |

## Histórico

`round3`, `round4_audit`, `round7`, `round8`, `round10` e `round11` registram etapas anteriores (fontes, cotações classificadas, dicionários e matrizes de fontes). Não executar scripts históricos para substituir a receita corrente.
