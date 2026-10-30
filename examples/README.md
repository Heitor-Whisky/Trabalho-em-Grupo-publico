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
| [estimate_v17.json](estimate_v17.json) | Estimação da entrega vigente (v17) pelo módulo. Gerada por `data/audits/estimacao_v17_20261030/gerar_config_estimacao_v17.py`, com [estimate_v17_especificacao_antiga.json](estimate_v17_especificacao_antiga.json) e [estimate_v17_fco_antes_ponte.json](estimate_v17_fco_antes_ponte.json). |
| [prepare_didactic_panel_v17.json](prepare_didactic_panel_v17.json) | Entrega vigente, **achatada**, e [a mesma com o FCO antigo](prepare_didactic_panel_v17_fco_antes_ponte.json). |
| [estimate_v16_2.json](estimate_v16_2.json) | Estimação da v16.2, preservada pelo módulo: `MKL_THREADING_LAYER=sequential python -m marketdata estimate examples/estimate_v16_2.json`. A da v16.1 com a base v16.2 e as variantes de limiar da formação v16.2. Gerada por `data/audits/estimacao_v16_2_20261030/gerar_config_estimacao_v16_2.py`; saída em `data/audits/estimacao_v16_2_20261030/v16_2`. |
| [prepare_didactic_panel_v16_2.json](prepare_didactic_panel_v16_2.json) | Entrega anterior (v16.2), preservada. **Achatada**, sem `extends`: a da v16.1 com os insumos da v16.2 (painel, formação, linhagem, marcas, regra B3). Gerada por `data/audits/didatico_v16_2_20261030/gerar_config_v16_2.py`; saída em `data/exports/mestrado_didatico_v16_2_20261030`. |
| [estimate_v16_1.json](estimate_v16_1.json) | Estimação da v16.1, preservada. Gerada por `data/audits/estimacao_v16_1_20261029/gerar_config_estimacao_v16_1.py`; saída em `data/audits/estimacao_v16_1_20261029/v16_1`. |
| [prepare_didactic_panel_v16_1.json](prepare_didactic_panel_v16_1.json) | Entrega anterior (v16.1), preservada. **Achatada**, sem `extends`: a da v16 com os insumos da v16.1 e a errata do dicionário (`beta_capm`). Gerada por `data/audits/didatico_v16_1_20261029/gerar_config_v16_1.py`; saída em `data/exports/mestrado_didatico_v16_1_20261029`. |
| [estimate_v16.json](estimate_v16.json) | Estimação da v16, preservada. Gerada por `data/audits/estimacao_v16_20261028/gerar_config_estimacao_v16.py`; saída em `data/audits/estimacao_v16_20261028/v16`. |
| [prepare_didactic_panel_v16.json](prepare_didactic_panel_v16.json) | Entrega anterior (v16), preservada. **Achatada** a partir da v15.5, sem `extends`, com `new_v16` e a amostra `sem_novas_v16`. Gerada por `data/audits/didatico_v16_20261028/gerar_config_v16.py`; saída em `data/exports/mestrado_didatico_v16_20261028`. |
| [estimate_v15_5.json](estimate_v15_5.json) | Estimação da v15.5 pelo módulo `marketdata.estimation` (v16, fase 3): `MKL_THREADING_LAYER=sequential python -m marketdata estimate examples/estimate_v15_5.json --output <pasta>`. Gerada por introspecção da cadeia de scripts da v15.5; a trava em `data/audits/estimacao_modulo_v16_20261028` confere que reproduz a estimação entregue. Rode sempre com `--output` numa pasta fora do projeto. A saída padrão (cerca de 100 MB) cai na pasta da trava, e a configuração não muda porque o hash dela está registrado na trava. |
| [prepare_didactic_panel_v15_5.json](prepare_didactic_panel_v15_5.json) | Entrega anterior (v15.5), preservada. **Achatada**: a v15.4 resolvida, sem `extends` (`flattened_from` registra a cadeia), com os caminhos relativos a esta pasta. Gerada por `data/audits/didatico_v15_5_20261028/gerar_config_v15_5.py`; saída em `data/exports/mestrado_didatico_v15_5_20261028`. |
| [prepare_didactic_panel_v15_4.json](prepare_didactic_panel_v15_4.json) | Entrega anterior (v15.4), preservada; estende a v15.3. Gerada por `data/audits/didatico_v15_4_20261028/gerar_config_v15_4.py`; saída em `data/exports/mestrado_didatico_v15_4_20261028`. |
| [prepare_didactic_panel_v15_3.json](prepare_didactic_panel_v15_3.json) | Entrega anterior (v15.3), preservada; estende a v15.2. Gerada por `data/audits/didatico_v15_3_20261027/gerar_config_v15_3.py`; saída em `data/exports/mestrado_didatico_v15_3_20261027`. |
| [prepare_didactic_panel_v15_2.json](prepare_didactic_panel_v15_2.json) | Entrega anterior (v15.2), preservada; estende a v15.1. Gerada por `data/audits/didatico_v15_2_20261026/gerar_config_v15_2.py`; saída em `data/exports/mestrado_didatico_v15_2_20261026`. |
| [prepare_didactic_panel_v15_1.json](prepare_didactic_panel_v15_1.json) | Entrega anterior (v15.1), preservada; estende a v15. Gerada por `data/audits/didatico_v15_1_20261026/gerar_config_v15_1.py`; saída em `data/exports/mestrado_didatico_v15_1_20261026`. |
| [prepare_didactic_panel_v15.json](prepare_didactic_panel_v15.json) | Entrega anterior (v15), preservada. Gerada por `data/audits/didatico_v15_20261025/gerar_config_v15.py`; saída em `data/exports/mestrado_didatico_v15_20261025`. |
| [prepare_didactic_panel_v14_1.json](prepare_didactic_panel_v14_1.json) | v14.1, preservada; a v15 estende esta configuração. Gerada por `data/audits/didatico_v14_1_20261019/gerar_config_v14_1.py`; saída em `data/exports/mestrado_didatico_v14_1_20261019`. |

As configurações são resolvidas por `extends` (`marketdata/utils/config_files.py`), salvo a v15.5, a v16, a v16.1, a v16.2 e a v17, que não dependem de nenhuma: a v15.4 estende a v15.3, que estende a v15.2, que estende a v15.1, que estende a v15, que estende a v14.1, que estende a v14, que estende a cadeia v13, v12_4, v12_3, v12_2, v12_1, v12, v11_4 e v11_3_1. Esses arquivos e os de v9, v11, v11_1, v11_2 e v11_3 ficam só porque a cadeia de `extends` e a preparação dos metadados da v14.1 (`data/audits/didatico_v14_1_20261019/preparar_metadados_v14_1.py`, de que parte a da v15) os leem. Não são entregas. Desde a v15.5 a configuração vigente não depende deles, mas as entregas preservadas sim: não os remova. As configurações da v9 à v12 e a v14.1 isolada são registro e não rodam mais (faltam insumos que saíram nas limpezas, como `previous_sample` ou o painel, os retornos e as demonstrações anteriores da formação).
