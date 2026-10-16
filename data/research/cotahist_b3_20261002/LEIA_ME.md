# Cotações diárias da B3 — COTAHIST 2010–2026 (02/10/2026)

Pregões sem ajuste dos 465 tickers candidatos das bases didáticas e de seus antecessores, de 04/01/2010 a 01/10/2026: 916.449 linhas. É o insumo das séries de retorno total da B3 em [../serie_b3_20261002](../serie_b3_20261002/LEIA_ME.md).

- **Fonte:** arquivos anuais oficiais `COTAHIST_A<ano>.ZIP`. Os de 2011 a 2025 já estavam no repositório (2023 em `data/raw/b3/cotahist`, os demais em `data/research/round3/raw`); 2010 e 2026 foram baixados em 02/10/2026. O sha256 de cada arquivo está em [manifest.json](manifest.json).
- **Filtro:** mercado à vista (010) e os códigos BDI permitidos pela política de preços do round5 (02, 05, 06, 07 e 08). Sem lote fracionário.
- **Preço por ação:** `close_per_unit = close_raw / quote_factor`. O fator de cotação é 1 em 912.163 linhas e 1000 em 4.285; em 1000 o preço vem por lote de mil ações. Uma linha tem fator 1.000.000: VSPT3, em 21/11/2016.
- **Tabelas:**
  - `anos/COTAHIST_<ano>.parquet`: linhas como vieram do arquivo, com número da linha e sha256 da origem. Este cache foi removido na [limpeza de 04/10/2026 (b)](../../maintenance/limpeza_20261004b/LEIA_ME.md). `extrair.py` o recria, mas regrava `cotacoes.parquet` e `manifest.json`: confira com `git diff`.
  - `cotacoes.parquet`: uma linha por ticker e pregão.
- **Script:** [extrair.py](extrair.py).
