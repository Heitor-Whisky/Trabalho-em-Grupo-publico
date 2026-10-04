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
| [prepare_didactic_panel_v9.json](prepare_didactic_panel_v9.json) | **Atual e oficial**: v8 sobre o painel v10g, com as companhias recuperadas, retornos conferidos entre o Yahoo e a B3, winsorização sobre a população conhecida na formação, maturação pelas datas elegíveis, alertas por janela, período comparado do crescimento da receita e cobertura por companhia. Gerada por `data/audits/didatico_v9_20261003/gerar_config_v9.py`; formação em `data/audits/formacao_v9_20261003/`. |
| [prepare_didactic_panel_v8.json](prepare_didactic_panel_v8.json) | Anterior: v7 sobre o painel v10f (ITR 2026), com retornos da B3 para papéis sem Yahoo e CDI. Gerada por `data/audits/didatico_v8_20261002/gerar_config_v8.py`; formação em `data/audits/formacao_v8_20261002/`. |
| [prepare_didactic_panel_v7.json](prepare_didactic_panel_v7.json) | Anterior: v6 até junho de 2026, com o retorno do papel mais negociado. Formação em `data/audits/formacao_v7_20261002/`. |
| [prepare_didactic_panel_v6_share_class.json](prepare_didactic_panel_v6_share_class.json) | Anterior: papel ON primeiro, liquidez na formação, Ibovespa e macrossetor. Reproduzível: candidatos e formação em `data/audits/formacao_v6_20261002/`. |
| [prepare_didactic_panel_v5_common_dates.json](prepare_didactic_panel_v5_common_dates.json) | Anterior: datas de formação comuns sobre o painel v10d, papel por volume. Reproduzível: painel de formação (`marketdata.services.formation_panel`), depois `data/audits/didatico_v5_20261002/preparar_metadados.py`. |
| [prepare_didactic_panel_v4_on_v10d.json](prepare_didactic_panel_v4_on_v10d.json) | Anterior (datas de evento), sobre o painel v10d. Reproduzível: primeiro `data/audits/didatico_v4_20261002/preparar_metadados.py`. |
| [prepare_didactic_panel_v3_on_v10b.json](prepare_didactic_panel_v3_on_v10b.json) | Anterior, sobre o painel v10b. A linhagem de que dependia (`v10b_20260930/completo2`) saiu na [limpeza de 02/10/2026](../data/maintenance/limpeza_20261002b/LEIA_ME.md); a saída continua em `data/exports/mestrado_didatico_v3_sobre_v10b_20261001`. |
| `prepare_didactic_panel.json`, `prepare_didactic_panel_v2.json`, `prepare_didactic_panel_v3.json`, `prepare_didactic_panel_v10a_sensitivity.json`, `didactic_context.json` | Históricas. Os insumos intermediários de que dependiam (linhagens da v9 e da v10a, bases didáticas anteriores) foram removidos na [limpeza de 01/10/2026](../data/maintenance/limpeza_20261001/LEIA_ME.md). Ficam como registro do método e não podem mais ser executadas. |
