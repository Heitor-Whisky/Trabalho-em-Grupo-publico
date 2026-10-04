# Cotações diárias da B3 das 58 companhias recuperadas (COTAHIST 2010–2026, 03/10/2026)

Pregões sem ajuste dos 110 tickers das 58 companhias recuperadas na [round14](../round14/LEIA_ME.md), de 04/01/2010 a 01/10/2026: 206.041 linhas. É o insumo das séries de retorno total em [../serie_b3_recuperadas_20261003](../serie_b3_recuperadas_20261003/). Etapa 7c do [plano da base v9](../../../docs/pesquisa/PLANO_BASE_V9_ADIADO.md).

- **Fonte:** as mesmas ZIPs anuais `COTAHIST_A<ano>.ZIP` da extração das 277 ([../cotahist_b3_20261002](../cotahist_b3_20261002/LEIA_ME.md)). O sha256 de cada uma é conferido contra o manifesto daquela extração.
- **Tickers:** os das janelas revisadas da round14 (`intervalos_revisados.parquet`) das 58 companhias. Nenhum deles está entre os 465 da extração das 277, e só entram os pares (ticker, ISIN) dessas janelas.
- **Códigos BDI:** a [política de preços v2](politica_precos_v2.json), cópia da política do round5 com uma única mudança: o BDI 58 ("Outros") passa a ser aceito como o mesmo papel, com alerta, só para as recuperadas. Foi decisão do pesquisador em 03/10/2026. As 277 continuam com a política v1: os 53 pregões BDI 58 delas (FJTA3, FJTA4, HRTP3) não entram em nenhuma série. Resultado por código: 02 = 138.158; 05 = 729; 06 = 818; 07 = 3.597; 08 = 59.845; 58 = 2.894 (coluna `bdi_alert`).
- **Pregões isolados:** os três pregões de preço incompatível descartados das janelas na round14 ficam fora, pela mesma regra (`universe_review.isolated_prints`):
  - TENE7, 08/02/2017;
  - MWET3, 26 e 27/09/2016.

  Estão listados em [pregoes_descartados.csv](pregoes_descartados.csv).
- **Sem recorte de datas:** como na v8, entram os pregões de 2010, que formam o primeiro ano de liquidez, e os de 2026.
- **Tabelas:**
  - `anos/COTAHIST_<ano>.parquet`: linhas como vieram do arquivo. Este cache foi removido na [limpeza de 04/10/2026 (b)](../../maintenance/limpeza_20261004b/LEIA_ME.md). `extrair.py` o recria, mas regrava `cotacoes.parquet`, `manifest.json`, `politica_precos_v2.json` e `pregoes_descartados.csv`, que são versionados: confira com `git diff`;
  - `cotacoes.parquet`: uma linha por ticker e pregão. Nenhum ticker tem mais de um registro no mesmo dia.
- **Script:** [extrair.py](extrair.py). Manifesto: [manifest.json](manifest.json).
