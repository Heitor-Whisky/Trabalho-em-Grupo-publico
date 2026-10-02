# Preços diários do Yahoo (coleta de 02/10/2026)

Nova coleta dos preços ajustados diários, porque as capturas anteriores (16/09/2026) saíram na limpeza de 01/10/2026. Serve à base didática com datas de formação comuns.

- **Pedido:** [pedido_yahoo.json](pedido_yahoo.json): 349 símbolos (os mesmos instrumentos da seleção de 16/09, listados em [instrumentos.csv](instrumentos.csv), com o ISIN como associação declarada), de 01/01/2010 a 01/10/2026.
- **Comando (da raiz):** `python -m marketdata extract data/research/precos_yahoo_20261002/pedido_yahoo.json --workspace data/research/precos_yahoo_20261002/workspace --output data/research/precos_yahoo_20261002/extracao.zip`
- **Capturas:** `workspace/yahoo/<chave>/<instante>/chart.json`, com sha256 no `manifest.json` de cada uma. Ficam só na máquina local; `fontes.csv` registra símbolo, captura, hash e situação.
- **Tabelas:** `precos.parquet` (uma linha por símbolo e dia: fechamento, fechamento ajustado e volume do provedor) e `cobertura.csv`.
- **Semântica:** o fechamento ajustado é o do Yahoo na data da coleta, com os ajustes do provedor por desdobramentos e proventos. Retornos entre duas datas usam a razão dos ajustados; níveis não são comparáveis com a COTAHIST.

## Resultado da coleta

- **220 símbolos observados**, 772.382 barras diárias de 04/01/2010 a 01/10/2026 (`precos.parquet`, 11,6 MB, versionado).
- **129 símbolos sem dados no Yahoo** (`provider_symbol_not_found`; 1 `no_price_history_returned`). Eles também não tinham dados na coleta de 16/09/2026 e nenhuma observação da base didática v4 os usava. São sobretudo tickers ilíquidos ou já retirados.
- **Conferência contra a v4** ([validar_contra_v4.py](validar_contra_v4.py), [validacao_v4.json](validacao_v4.json)): nas 5.336 observações da v4, o retorno recalculado nas mesmas datas de entrada e saída coincide com o usado antes (diferença máxima de 1,3 × 10⁻⁶). Dois pregões da B3 (26/04/2013 e 26/07/2013) aparecem com volume em só 3 ou 4 símbolos no Yahoo.
- `extracao.zip` (65 MB) e `workspace/` ficam só na máquina local.
