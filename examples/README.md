# Exemplos genéricos

| Configuração | Finalidade |
|---|---|
| [extract_cvm.json](extract_cvm.json) | Extração de fundamentos CVM |
| [extract_cvm_inherit_individual.json](extract_cvm_inherit_individual.json) | Exemplo de herança individual explicitamente identificada quando não há consolidado conhecido |
| [individual_scope_policy.json](individual_scope_policy.json) | Política versionada de herança para os serviços de derivados |
| [extract_b3.json](extract_b3.json) | Cotações B3 |
| [extract_yahoo.json](extract_yahoo.json) | Cotações Yahoo, separadas da B3 |
| [reported_fundamentals.json](reported_fundamentals.json) | Contas reportadas com metadados |

Copie a configuração para uma pasta própria, revise símbolos, períodos e destino e siga o [guia do extrator](../docs/EXTRACTOR_GUIDE.md). São exemplos, não a seleção congelada nem receitas automáticas de reprodução do mestrado.

## Bases didáticas do mestrado

| Configuração | Situação |
|---|---|
| [prepare_didactic_panel_v15.json](prepare_didactic_panel_v15.json) | Entrega vigente e modelo da próxima versão. Gerada por `data/audits/didatico_v15_20261025/gerar_config_v15.py`; saída em `data/exports/mestrado_didatico_v15_20261025`. |
| [prepare_didactic_panel_v14_1.json](prepare_didactic_panel_v14_1.json) | Entrega anterior (v14.1), preservada; a v15 estende esta configuração. Gerada por `data/audits/didatico_v14_1_20261019/gerar_config_v14_1.py`; saída em `data/exports/mestrado_didatico_v14_1_20261019`. |
| [prepare_didactic_panel_v14_1_criterios_anteriores.json](prepare_didactic_panel_v14_1_criterios_anteriores.json) | Cenário conjunto dos critérios anteriores da v14.1, entrega própria com os próprios limites de winsorização; saiu na v15 por decisão do pesquisador. Gerada pelo mesmo script; saída em `data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019`. |

As configurações são resolvidas por `extends` (`marketdata/utils/config_files.py`): a v15 estende a v14.1, que estende a v14, que estende a cadeia v13, v12_4, v12_3, v12_2, v12_1, v12, v11_4 e v11_3_1. Esses arquivos e os de v9, v11, v11_1, v11_2 e v11_3 ficam só porque a cadeia de `extends` e a preparação dos metadados da v14.1 (`data/audits/didatico_v14_1_20261019/preparar_metadados_v14_1.py`, de que parte a da v15) os leem. Não são entregas; não os remova enquanto a configuração vigente depender deles.
