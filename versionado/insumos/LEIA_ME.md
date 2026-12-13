# Insumos sem data

Arquivos curados que a cadeia, o motor, a base ou as conferências leem hoje e que moravam em pastas datadas de rodadas antigas (tarefa C1 do [plano de implementação](../../docs/pesquisa/PLANO_IMPLEMENTACAO_20261212.md), decisão do pesquisador de 13/12/2026: "Mover o lido para insumos/ sem data"). O conteúdo não mudou: cada arquivo tem o mesmo sha256 de antes, listado em [movidos.csv](movidos.csv) com o caminho antigo.

| Pasta | O que tem | Quem lê |
| --- | --- | --- |
| `formacao/` | candidatos, correções de retorno e sucessões da formação viva do Bloco 8, mercado do Bloco 8, séries da B3 (v11, v12.1, v15, Fictor, Smiles), eventos da B3 recuperados, preços do Yahoo da v11 (captura que o Yahoo não reproduz), universo da v12, candidatos da v16 | formação da base, leitura da v17 (`instruments`), conferências |
| `base/` | alertas e retornos das janelas testadas (v12.1), alertas de janela (v12.1), base principal da v16.2, reconstruções das subscrições (E10), FCA de 2010 a 2026 | preparo da base (`base_rodada.json`) |
| `motor/` | quebras contábeis (round6), valores divulgados (políticas A/B), dicionário e política B, dicionário ICPC 09 individual, documentos da v16 | configurações do motor (rodada5), `update.py`, conferências |
| `cadeia/recibos_rodada4_base/` | os recibos da base viva da rodada4 | cadeia da base (`recibos_anterior`) |
| `provas/` | curadoria da capitalização do Bloco 8 (atestados do erro provado), sucessão RUMO3/RAIL3, textos do setor predominante (v12.3), revisões conhecidas (v15.2), documento da observação (v15.4) | registros de `versionado/live` e textos da base |

**Caminhos antigos continuam valendo.** Configurações, recibos e manifestos gravados (inclusive os da v17, que não mudam) citam o caminho antigo. `marketdata.utils.paths.localizar` segue o mapa `movidos` de `config/insumos.json` quando o caminho antigo não existe. O código do pacote pede o insumo pelo nome (`marketdata.utils.insumos.insumo`).

**O resto das 37 pastas saiu do master** (481 arquivos, scripts e saídas de rodadas antigas). Fica no histórico do git e na tag `arquivo-pre-c1`: `git checkout arquivo-pre-c1 -- <pasta>`. A lista está em [docs/operacao/PASTAS_ARQUIVADAS.txt](../../docs/operacao/PASTAS_ARQUIVADAS.txt).
