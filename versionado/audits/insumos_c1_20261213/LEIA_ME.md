# Insumos sem data (tarefa C1, 13/12/2026): prova no PC

Decisão do pesquisador (13/12/2026, cartão): "Mover o lido para insumos/ sem data". Das 37 pastas "por ora" da reorganização, os 122 arquivos que a cadeia da base, o motor, a base viva, as conferências e os registros de `versionado/live` leem foram para [versionado/insumos](../../insumos/LEIA_ME.md), com o mesmo conteúdo (sha256 em `movidos.csv`). Os outros 481 saíram do master (tag `arquivo-pre-c1`). Quem cita o caminho antigo (configurações gravadas, recibos, a receita da v17) chega ao novo por `localizar`, que segue o mapa `movidos` de `config/insumos.json`.

Como a lista foi feita: as aberturas reais da cadeia na prova de 13/12/2026 00:46 UTC (privado `claude/project-thread-nw6ypo`, `pc/parte_cadeia/regra_nova_trava/prova_completa/aberturas` e `pc/parte_cadeia/aberturas`), as leituras vivas do mapa do PC de 12/12/2026 (`leituras_vivas.csv`: motor da rodada5, `base_rodada.json` da viva_20261125_rodada4, formação da rodada4_base), a receita da v17 (`examples/prepare_didactic_panel_v17.json`), as configurações da cadeia, os testes, o CI e os registros de `versionado/live`.

## O que muda de identidade

`marketdata/utils/paths.py` está no fecho de imports da rodada e passou a seguir o mapa: a identidade do código muda uma vez (Base X.Y: sobe o X). As configurações da cadeia (`config/cadeia_base/rodada5_base*.json`) passam a citar o lugar novo de `successions` e `recibos_anterior`. Nenhum dado muda.

## Roteiro no PC

Fora de rodada pesada, ambiente do `CLAUDE.md`, na pasta do projeto. Passos 1 e 2 são leves; o 3 é pesado (cerca de 2 GB por lado).

0. `git fetch origin claude/project-thread-bh6iar` e `git switch --detach <commit do PR>`. O git apaga os 481 arquivos de `versionado/` e grava `versionado/insumos/`; o que está em `data/` (fora do git) não muda. Para voltar: `git switch master`.
1. `python -m marketdata conferir versionado/audits/insumos_c1_20261213/conferir_movidos.py`: cada movido com o sha256 registrado e cada caminho das configurações gravadas (motor da rodada5, base viva, formação das bases, receita da v17, cadeia) achado. Espera-se `tudo_ok`; a lista `ausentes` só pode trazer caminhos que já não existiam antes (marca `movido: false`).
2. `python -m marketdata conferir versionado/audits/instrumento_20261031/conferir_leitura.py` e depois `conferir_kit.py`, uma de cada vez: `tudo_ok`.
3. A cadeia da prova, como na regra nova da trava ([cadeia_base_20261212](../cadeia_base_20261212/LEIA_ME.md), "Prova no PC"), com a vigia exigindo: `python -m marketdata cadeia-base config/cadeia_base/rodada5_base_prova.json` etapa por etapa até `trava` e `copiar --so-conferir-trava`; depois `comparar_retrato.py` contra o retrato da prova completa de 13/12/2026 00:46 UTC. Podem diferir só a identidade, o sha256 das configurações e os caminhos de `successions` e `recibos_anterior` gravados nos recibos. Nenhum arquivo de dados (parquet, csv) pode diferir, e a vigia não pode registrar abertura fora da declaração.
   Desde a primeira tentativa (13/12/2026 12:26 UTC, parada em `configurar-formacao`): a cadeia e os motores (`formation`, `prepare-estimation`) acham cada insumo que a configuração gravada cita em `data/...` onde ele está hoje (`comum.real`, `utils.paths.localizar`); o texto das configurações e o `snapshot` das saídas não mudam. Nos manifests do motor o caminho dos insumos movidos aparece na forma nova (`versionado/...`): a comparação lê as duas formas pela mesma chave (`comum.key`). O catálogo da prova foi restaurado pela cópia de mesmo sha256 (8c722b8a…).
4. Publicar no privado, `pc/parte_c1`: a saída do passo 1, os relatórios do 2, a comparação e as aberturas do 3, e o log de cada comando. As pastas `_prova` ficam; apagá-las pede OK.
