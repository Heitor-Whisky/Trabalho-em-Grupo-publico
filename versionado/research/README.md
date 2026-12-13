# Insumos da pesquisa

Estas pastas guardam os insumos compartilhados que o motor vivo, a cadeia da base viva e a âncora v17 leem, e as provas que o registro de curadoria e o registro de erro provado citam. Na reorganização de 12/12/2026 saíram do master os insumos superados sem leitor nem citação viva (eventos da B3 das v11 e v12, séries da B3 de 02/10, v11 e v12, `round16` e `round18`); estão na tag `arquivo-pre-reorganizacao` ([lista](../../docs/operacao/PASTAS_ARQUIVADAS.txt)). Algumas pastas desta lista existem só no computador (fora do git, por tamanho); a retenção delas segue o mapa do computador de 12/12/2026. Não apague uma pasta daqui sem procurar o nome dela no código, nas configurações da rodada vigente, no preparo da base, em `data/live` e no registro de curadoria.

## Contas tratadas da CVM

| Pasta | Conteúdo |
|---|---|
| `round3` | ZIPs oficiais (CVM e COTAHIST) com o manifesto `manifest.json` lido pelas rodadas contábeis |
| `round5` | Contas tratadas 2011–2025 (`accounting_released`), referência de companhias, política da pesquisa (`research_policy_v1.json`) e manifesto da entrega |
| `round12` | DFP 2010 tratado pelo mesmo parser e identidade histórica |
| `round13` | ITR 2026 tratado pelo mesmo parser e tratamento do round5 |
| `round14`, `round15`, `round17` | Demonstrações das companhias acrescentadas ao universo, no formato do round5; `round17` tem a referência de companhias, o universo e a seleção das 428 (`selecao_v12.parquet`) lida pelas rodadas contábeis |
| `rad_versoes_20261024` | Coleta e montagem das versões de documentos do RAD (`coletar.py`, `montar_versoes.py`) usadas na v15 |
| `round4_audit` | Cotações classificadas (`cotacoes_classificadas.parquet`) citadas pela política do round5 |
| `round6` | Quebras contábeis externas (`accounting_breaks_v1.json`) |
| `round9` | Fontes primárias citadas no dicionário (`sources/weg_df2023.pdf`, base do mapeamento da WEG) |

## Preços, eventos e séries de retorno

| Pasta | Conteúdo |
|---|---|
| `cotahist_b3_20261002`, `cotahist_vista_v11_20261004` | Cotações diárias oficiais da B3 (COTAHIST), sem ajuste: papéis candidatos e mercado à vista por ano |
| `eventos_b3_20261002`, `eventos_b3_recuperadas_20261003` | Proventos em dinheiro e eventos em ações das consultas públicas da B3, por emissor |
| `eventos_documentados_v15_20261024` | Proventos e eventos em ações que a B3 não registra, transcritos dos documentos das companhias no IPE da CVM, com os PDFs. [LEIA_ME](eventos_documentados_v15_20261024/LEIA_ME.md) |
| `serie_b3_recuperadas_20261003`, `serie_b3_fictor_v11_20261004`, `serie_b3_sucessoes_v11_20261004`, `serie_b3_smiles_v11_2_20261005`, `serie_b3_v12_1_20261017` | Séries de retorno total da B3 (COTAHIST + proventos) lidas pela formação |
| `serie_b3_v15_20261024` | Séries da B3 refeitas com os eventos documentados, pelos construtores originais. [LEIA_ME](serie_b3_v15_20261024/LEIA_ME.md) |
| `precos_yahoo_20261002`, `precos_yahoo_20261003`, `precos_yahoo_fictor_v11_20261004`, `precos_yahoo_v11_20261004`, `precos_yahoo_v12_20261017` | Preços diários do Yahoo e as capturas locais (`workspace/snapshots`); `precos_yahoo_v12_20261017/precos.parquet` é o lido pela formação |
| `cdi_bcb_20261002` | CDI diário do Banco Central (SGS 12), retorno livre de risco |
| `nefin_20261018` | Fatores NEFIN (`nefin_factors.csv`) |
| `mercado_vivo_bloco8_20261126` | Insumos de mercado da formação viva do Bloco 8 (`montar.py`): os da formação v17 emendados de 02/10 a 25/11/2026 com as safras de 26/11 (preços do Yahoo, volumes, séries B3, preços suplementares). Os parquet saem do script e não vão para o git; o sha256 está em `manifest.json` |
| `formacao_viva_bloco8_20261126` | Camadas curadas da formação viva do Bloco 8 (`montar.py`): a Brisanet pela regra D1 (candidatos com BRIT3.B3, sucessão de liquidez, BRIT3.B3 nos preços suplementares e volumes) e a correção documental do JCP de 22/12/2025 do BRST3. Os parquet de preços e volumes não vão para o git |
| `documentos_rad_bloco8_20261126` | Documentos do RAD baixados com autorização em 26/11/2026 (`baixar.py`, `fontes.json` com sha256): aviso e relatório de proventos da Brisanet de 16/12/2025 e o ITR 2T26 da Tenda. Dados não confiáveis, lidos com `python -I` |
| `simbolos_bloco8_20261126` | Símbolos da leitura do Bloco 8 (`montar.py`, `mercado.json`): candidatos com a Brisanet separada em 04/12/2024, janelas com o ATMP3 e o CYRE4, datas dos símbolos até 25/11/2026. Lidos pelo release `bloco8_1` e pela formação viva |
| `base_viva_bloco8_20261126` | Camadas da trilha da base viva do Bloco 8 (`montar.py`, `marketdata/live/base.py`): linhagem, revisões conhecidas, regra B3 e marcas sobre a trilha do `bloco8_1`, com as marcas `capitalizacao_viva_corrigida` e `curadoria_pendente`. `manifest.json` com o sha256 das entradas, inclusive a trilha completa da rodada `vivo_bloco7_1` |
| `ff3_capitalizacao_bloco8_20261126` | Capitalização do Bloco 8: a da v17 com a curadoria estendida a 2026-09 (Schulz). Lida pela formação viva de 30/09/2026 |
| `ff3_capitalizacao_auditoria_20261128` | Capitalização do Bloco 8 com 22 linhas de quantidade de ações corrigidas na auditoria de 28/11/2026, pelo documento da CVM entregue até a data. Ainda não lida por nenhuma rodada. [LEIA_ME](../audits/auditoria_20261128/LEIA_ME.md) |
| `cotahist_b3_20261126`, `eventos_b3_20261126`, `precos_yahoo_20261126`, `cdi_bcb_20261126` | Safras de mercado do Bloco 8 (`python -m marketdata fontes b3`, `yahoo`, `cdi`): COTAHIST 2026 e sua parte à vista, eventos B3 dos 492 códigos da v17, Yahoo dos 360 símbolos da v17 e CDI, todos até 25/11/2026. Emendam os insumos da v17 depois de 01/10/2026 (`data/audits/bloco8_20261126`) |
| `ff3_capitalizacao_20261016`, `ff3_capitalizacao_v12_3_20261018`, `ff3_capitalizacao_v12_4_20261018` | Capitalização documental contemporânea e correções de capitalização usadas no Fama-French 3 fatores |
| `ff3_capitalizacao_v15_20261024` | Capitalização da v12.4 com as quantidades documentais da Azul em 2018-03 e 2026-03, lida pela formação v15. [LEIA_ME](ff3_capitalizacao_v15_20261024/LEIA_ME.md) |
| `ff3_capitalizacao_v15_3_20261027` | Capitalização da v15 com a quantidade de ações corrigida por potência de 10 em 11 companhias (documentos em milhares lidos em unidades antes do primeiro FRE), lida pela formação v15.3. [LEIA_ME](ff3_capitalizacao_v15_3_20261027/LEIA_ME.md) |
