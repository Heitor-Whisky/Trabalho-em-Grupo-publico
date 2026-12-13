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
| [estimate_v17.json](estimate_v17.json) | Estimação da entrega vigente (v17) pelo módulo. Gerada por `versionado/audits/estimacao_v17_20261030/gerar_config_estimacao_v17.py`, com [estimate_v17_especificacao_antiga.json](estimate_v17_especificacao_antiga.json) e [estimate_v17_fco_antes_ponte.json](estimate_v17_fco_antes_ponte.json). |
| [prepare_didactic_panel_v17.json](prepare_didactic_panel_v17.json) | Entrega vigente, **achatada**, e [a mesma com o FCO antigo](prepare_didactic_panel_v17_fco_antes_ponte.json). |
| [estimate_v16_2.json](estimate_v16_2.json) | Estimação da v16.2, preservada pelo módulo: `MKL_THREADING_LAYER=sequential python -m marketdata estimate examples/estimate_v16_2.json`. A da v16.1 com a base v16.2 e as variantes de limiar da formação v16.2. Gerada por `versionado/audits/estimacao_v16_2_20261030/gerar_config_estimacao_v16_2.py`; saída em `versionado/audits/estimacao_v16_2_20261030/v16_2`. |
| [prepare_didactic_panel_v16_2.json](prepare_didactic_panel_v16_2.json) | Entrega anterior (v16.2), preservada. **Achatada**, sem `extends`: a da v16.1 com os insumos da v16.2 (painel, formação, linhagem, marcas, regra B3). Gerada por `data/audits/didatico_v16_2_20261030/gerar_config_v16_2.py`; saída em `versionado/exports/mestrado_didatico_v16_2_20261030`. |

As configurações da v16.2 e da v17 são achatadas (sem `extends`). As da v16.2 ficam porque o gerador da estimação v17 (`versionado/audits/estimacao_v17_20261030/gerar_config_estimacao_v17.py`) parte delas. As das versões v9 a v16.1 saíram do master na reorganização de 12/12/2026 e estão na tag `arquivo-pre-reorganizacao` ([lista](../docs/operacao/PASTAS_ARQUIVADAS.txt)).
