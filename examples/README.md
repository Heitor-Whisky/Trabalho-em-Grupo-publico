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
| [prepare_didactic_panel_v15_4.json](prepare_didactic_panel_v15_4.json) | Entrega vigente e modelo da próxima versão; estende a v15.3. Gerada por `data/audits/didatico_v15_4_20261028/gerar_config_v15_4.py`; saída em `data/exports/mestrado_didatico_v15_4_20261028`. |
| [prepare_didactic_panel_v15_3.json](prepare_didactic_panel_v15_3.json) | Entrega anterior (v15.3), preservada; estende a v15.2. Gerada por `data/audits/didatico_v15_3_20261027/gerar_config_v15_3.py`; saída em `data/exports/mestrado_didatico_v15_3_20261027`. |
| [prepare_didactic_panel_v15_2.json](prepare_didactic_panel_v15_2.json) | Entrega anterior (v15.2), preservada; estende a v15.1. Gerada por `data/audits/didatico_v15_2_20261026/gerar_config_v15_2.py`; saída em `data/exports/mestrado_didatico_v15_2_20261026`. |
| [prepare_didactic_panel_v15_1.json](prepare_didactic_panel_v15_1.json) | Entrega anterior (v15.1), preservada; estende a v15. Gerada por `data/audits/didatico_v15_1_20261026/gerar_config_v15_1.py`; saída em `data/exports/mestrado_didatico_v15_1_20261026`. |
| [prepare_didactic_panel_v15.json](prepare_didactic_panel_v15.json) | Entrega anterior (v15), preservada. Gerada por `data/audits/didatico_v15_20261025/gerar_config_v15.py`; saída em `data/exports/mestrado_didatico_v15_20261025`. |
| [prepare_didactic_panel_v14_1.json](prepare_didactic_panel_v14_1.json) | v14.1, preservada; a v15 estende esta configuração. Gerada por `data/audits/didatico_v14_1_20261019/gerar_config_v14_1.py`; saída em `data/exports/mestrado_didatico_v14_1_20261019`. |

As configurações são resolvidas por `extends` (`marketdata/utils/config_files.py`): a v15.4 estende a v15.3, que estende a v15.2, que estende a v15.1, que estende a v15, que estende a v14.1, que estende a v14, que estende a cadeia v13, v12_4, v12_3, v12_2, v12_1, v12, v11_4 e v11_3_1. Esses arquivos e os de v9, v11, v11_1, v11_2 e v11_3 ficam só porque a cadeia de `extends` e a preparação dos metadados da v14.1 (`data/audits/didatico_v14_1_20261019/preparar_metadados_v14_1.py`, de que parte a da v15) os leem. Não são entregas; não os remova enquanto a configuração vigente depender deles.
