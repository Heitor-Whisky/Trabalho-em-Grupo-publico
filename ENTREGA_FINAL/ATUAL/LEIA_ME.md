# Entrega atual — base v17 sobre o painel v17

A base vigente é a [v17](../../data/exports/mestrado_didatico_v17_20261030/LEIA_ME_BASE_DIDATICA_V17.md), com a planilha [BASE_ESTUDO_MESTRADO_v17.xlsx](../../BASE_ESTUDO_MESTRADO_v17.xlsx). **É a versão final do trabalho: a base fica congelada, salvo erro novo comprovado.**

O painel contábil v17 tem 19.229 observações de 429 companhias (Parquet em `data/exports/v17_20261030`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v17.xlsx`).

**Contagens:**

| Conjunto | Linhas | Desde 2012 (principal) |
|---|---|---|
| Básico | 11.768, de 352 companhias | 11.762, de 351 companhias |
| Ampliado | 11.519 | 11.513 |
| Mercado | 9.518 | 9.518 |

A especificação principal foi fixada antes de estimar em [ESPECIFICACAO_V17.md](../../docs/pesquisa/ESPECIFICACAO_V17.md): desde 2012, t agrupado por companhia e data, família de 8 hipóteses com Benjamini-Hochberg e dependente bruta. Das 8, 5 passam na regra de leitura: ROA (MQO e Fama-MacBeth), momento (os dois) e ln(B/M) no MQO, este com a ressalva de depender da troca de especificação. Fora da amostra, nenhum modelo supera a média.

- **Painel:** [rodada e comparador v17 × v16.2](../../data/audits/v17_20261030/LEIA_ME.md). Nenhuma célula sem causa.
- **Estimação e análises:** [estimacao_v17](../../data/audits/estimacao_v17_20261030/LEIA_ME.md), pelo módulo (`python -m marketdata estimate examples/estimate_v17.json`).
- **Formação:** a [v17](../../data/audits/formacao_v17_20261030/LEIA_ME.md).
- **Cadeia inteira:** `python scripts/rodar_entrega.py data/audits/didatico_v17_20261030/cadeia_v17.json`. Use `--desde copia` para refazer tudo menos a política e a rodada contábil.
- **Atalho:** `ABRIR_EXCEL.cmd` abre o Excel do painel v17 e essa planilha.

A [v16.2](../../data/exports/mestrado_didatico_v16_2_20261030/LEIA_ME_BASE_DIDATICA_V16_2.md), preservada, tem 11.762 observações de 352 companhias (ampliado 11.500, mercado 9.510), sobre o painel v16.2.

A [v16.1](../../data/exports/mestrado_didatico_v16_1_20261029/LEIA_ME_BASE_DIDATICA_V16_1.md), preservada, tem as mesmas 11.762 observações de 352 companhias (ampliado 11.498, mercado 9.508), sobre o painel v16.1 (19.229 observações de 429 companhias; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16_1.xlsx`). Ela estendeu aos fluxos 12 entradas antigas de equivalência individual. A planilha é a [BASE_ESTUDO_MESTRADO_v16_1.xlsx](../../BASE_ESTUDO_MESTRADO_v16_1.xlsx).

A [v16](../../data/exports/mestrado_didatico_v16_20261028/LEIA_ME_BASE_DIDATICA_V16.md), preservada, tem as mesmas 11.762 observações de 352 companhias (ampliado 11.495, mercado 9.505), sobre o painel v16 (19.229 observações de 429 companhias; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16.xlsx`). Ela é a entrega única do plano v16: a rodada contábil refeita com a Rumo Logística, as correções do motor e os comparativos zerados, os betas emendados à antecessora de outra companhia e a estimação pelo módulo. A planilha é a [BASE_ESTUDO_MESTRADO_v16.xlsx](../../BASE_ESTUDO_MESTRADO_v16.xlsx); a errata do dicionário dela está no [histórico](../HISTORICO/LEIA_ME.md).

A [v15.5](../../data/exports/mestrado_didatico_v15_5_20261028/LEIA_ME_BASE_DIDATICA_V15_5.md), preservada, tem 11.762 observações de 351 companhias (ampliado 11.490, mercado 9.498). Ela fica sobre o painel v15.1, de 19.217 observações de 428 companhias; o Excel é `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx`. A v15.5 corrige o beta das sucessões ELPL3 e PCAR3 e o crescimento de período irregular, e adota a especificação principal. A planilha é a [BASE_ESTUDO_MESTRADO_v15_5.xlsx](../../BASE_ESTUDO_MESTRADO_v15_5.xlsx). A estimação está em [estimacao_v15_5](../../data/audits/estimacao_v15_5_20261028/LEIA_ME.md), e a formação é a [v15.5](../../data/audits/formacao_v15_5_20261028/LEIA_ME.md).

A [v15.4](../../data/exports/mestrado_didatico_v15_4_20261028/LEIA_ME_BASE_DIDATICA_V15_4.md), preservada, tem os dados da v15.3, com a descrição da versão do documento da observação corrigida (as 4 linhas da referência repetida) e as propostas metodológicas separadas. A planilha é a [BASE_ESTUDO_MESTRADO_v15_4.xlsx](../../BASE_ESTUDO_MESTRADO_v15_4.xlsx). Ela responde à validação independente da v15.3, de 27/10/2026, que considerou a base apta para o estudo.

A [v15.3](../../data/exports/mestrado_didatico_v15_3_20261027/LEIA_ME_BASE_DIDATICA_V15_3.md), preservada, tem as linhas da v15.2, com a escala do valor de mercado corrigida em 8 linhas de 6 companhias (fora do conjunto mercado) e, na estimação, o t agrupado por data e por companhia e data. Ela responde à auditoria da base v15.2 de 27/10/2026. A planilha é a [BASE_ESTUDO_MESTRADO_v15_3.xlsx](../../BASE_ESTUDO_MESTRADO_v15_3.xlsx). A estimação dela está em [estimacao_v15_3](../../data/audits/estimacao_v15_3_20261027/LEIA_ME.md), e a formação é a [v15.3](../../data/audits/formacao_v15_3_20261027/LEIA_ME.md): a da v15.1 com o valor de mercado da [capitalização v15.3](../../data/research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md). O painel contábil continua o da v15.1.

A [v15.2](../../data/exports/mestrado_didatico_v15_2_20261026/LEIA_ME_BASE_DIDATICA_V15_2.md), preservada, tem as linhas e os valores da v15.1, com o calendário civil no Gretl, a convenção das revisões contábeis documentada e medida, o período principal desde 2012 recomendado e as companhias com poucas observações classificadas. A v15.3 mantém tudo isso. A planilha da v15.2 é a [BASE_ESTUDO_MESTRADO_v15_2.xlsx](../../BASE_ESTUDO_MESTRADO_v15_2.xlsx), e a estimação está em [estimacao_v15_2](../../data/audits/estimacao_v15_2_20261026/LEIA_ME.md). Ela responde à [auditoria independente da v15.1](../../data/audits/auditoria_independente_v15_1_20261026/RELATORIO_AUDITORIA_V15_1.md).

A [v15.1](../../data/exports/mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md), preservada, tem as mesmas 11.762 observações de 351 companhias, ampliado 11.496 e conjunto mercado 9.501, sobre o painel contábil v15.1 (19.217 observações de 428 companhias; Parquet em `data/exports/v15_1_20261026`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx`) e a formação v15.1 ([configuração](../../data/audits/formacao_v15_1_20261026/formacao_v15_1.json); 61 datas). Ela responde à [auditoria independente da v15](../../data/audits/auditoria_independente_v15_20261026/RELATORIO_AUDITORIA_V15.md) e preserva os ganhos de cobertura da v15: saem as versões do RAD que não podem ser a informação de uma formação ([regra e lista](../../data/audits/v15_1_20261026/LEIA_ME.md)), os sinais de mercado seguem o corte estrito, a rastreabilidade documental e o manifesto estão conferidos e a cobertura está descrita. Contra a v15, entram 18 linhas e não sai nenhuma; a comparação objetiva (casos corrigidos, impacto nas observações e nos resultados, limitações que permanecem) está no LEIA_ME da base. A planilha é a [BASE_ESTUDO_MESTRADO_v15_1.xlsx](../../BASE_ESTUDO_MESTRADO_v15_1.xlsx), a estimação está em [estimacao_v15_1](../../data/audits/estimacao_v15_1_20261026/LEIA_ME.md) e os scripts da base em [didatico_v15_1](../../data/audits/didatico_v15_1_20261026/LEIA_ME.md).

Como na v15, não há o cenário conjunto dos critérios anteriores, e a interface mostra só a amostra principal (decisão do pesquisador). A última validação independente é a [da v15.3](../../data/audits/auditoria_independente_v15_3_20261027/RELATORIO_VALIDACAO_V15_3.md), à qual a v15.4 responde; a v15.5 responde à revisão geral do projeto de 28/10/2026, a v16 executa o plano que saiu dela, a v16.1 estende 12 entradas de equivalência aos fluxos e a v16.2 fecha a revisão das outras 9. Antes dela vieram a auditoria da base v15.2, à qual a v15.3 responde e que está descrita no LEIA_ME da v15.3, e a [auditoria independente da v15.1](../../data/audits/auditoria_independente_v15_1_20261026/RELATORIO_AUDITORIA_V15_1.md), à qual a v15.2 responde. A v15, a v14.1 e as versões anteriores preservadas estão no [histórico](../HISTORICO/LEIA_ME.md).

## Como usar a base

**Período (decisão do pesquisador de 28/10/2026).** O período principal é desde 2012 (amostra `desde_2012`, cenário `sem_formacoes_2011`; no Gretl, `smpl ano_2011 == 0 --restrict`). 2011 tem 6 observações, a winsorização por data não corta extremos com 4 ou 2 linhas, e uma linha de 2011 sozinha cria a colinearidade entre PL/ativo e dívida/ativo do ampliado (VIF de 10,9 contra 1,9). A base completa fica como robustez.

**Gretl.** Abra a base com `abrir_no_gretl.inp`, a partir da pasta da entrega. Ele acrescenta `calendario_gretl.csv` antes de `setobs`, e o painel fica com os 61 trimestres civis (2011T4 vazio). Sem esse passo, uma defasagem entre 2011T3 e 2012T1 valeria dois trimestres.

**Revisões contábeis.** Cada referência fica com a versão entregue primeiro (convenção do primeiro divulgado), mesmo quando uma revisão já tinha sido entregue antes da formação. Isso vale para os trimestres anteriores do TTM e também para o próprio documento da observação quando a companhia não entregou o período seguinte e a mesma referência se repete (Tecnosolo 30/06/2012, Blue Tech 31/03/2018, Marisa 30/06/2024 e Grupo Toky 30/06/2026). A marca é `revisao_conhecida_nao_usada`, em 347 linhas. É uma escolha metodológica, não um erro comprovado; o efeito é medido pelo cenário `sem_revisao_conhecida_nao_usada`.

**Inferência (decisão do pesquisador de 28/10/2026).** O t principal é o agrupado por companhia e data nos modelos em painel e o de Newey-West no Fama-MacBeth, com o p pela t de Student (G − 1; cerca de 57 datas, valor crítico 2,00): colunas `t_duplo` e `p_duplo_t` de `dentro_da_amostra.csv` e a [tabela principal](../../data/audits/estimacao_v16_2_20261030/v16_2/analises/tabela_principal.csv). O t por companhia fica para comparação. Desde 2012, o ROA é significativo no básico e no ampliado (MQO e Fama-MacBeth) e o momento no mercado; o B/M e o FCO/ativo do conjunto mercado no MQO não são. Relate o R² incremental do MQO (0,3 a 0,6 ponto percentual), não o total, que é quase todo das dummies de data.

**Fora da amostra.** O R² fica perto de zero ou negativo (máximo +0,0048; 83 de 2.412 positivos), e o Clark-West não rejeita: não há capacidade preditiva do nível do retorno. O IC de Spearman por data é positivo (até 0,11, t = 3,2), o que indica alguma ordenação das empresas na data. Compare modelos nas mesmas observações e não escolha especificações pela significância.

## Como usar o painel

Cada linha é uma companhia em uma data; não é preciso combinar arquivos nem abas alternativas. O painel traz duas leituras dos mesmos documentos da CVM: os valores point-in-time (o que se sabia na data) e as colunas reapresentadas (`*_restated`), para séries comparáveis e nunca para prever retornos ([variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md)). O lucro da controladora pelo ICPC 09 fica em coluna separada e rotulada.

**Crescimento.** Use `<var>_ttm_yoy_single_basis` (receita, EBIT, lucro total, FCO): nunca compara anos em bases contábeis diferentes. Não divida colunas `*_restated` de anos diferentes por conta própria; o motivo está nas [variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md). Em 2018–2019, confira `growth_standard_adoption_alert`.

**Hipóteses.** Valores recuperados por hipótese trazem o rótulo em coluna própria (`__dda_scope`, `__intangible`, `__extended_items`, `__outside`) e a hipótese na linhagem.

**Lacunas.** Toda lacuna interna das variáveis principais está sinalizada (`__gap`, `__gap_cause`), sem interpolação ([definição e causas](../../docs/pesquisa/LACUNAS_INTERNAS.md)). Antes do uso preditivo, consulte os avisos de disponibilidade posterior ao corte (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`) e de transição de escopo.

**Status.** Esta é a entrega de consulta atual, não uma aprovação de completude econômica ou estatística. Os caminhos canônicos estão no [catálogo](../catalogo.json). O Excel do painel pode ser refeito pela configuração de exportação da pasta: `python -m marketdata.exporting.documented data/exports/v16_2_20261030/exportacao_documentada.json --output <novo_arquivo>.xlsx` (o exportador não sobrescreve a planilha existente na raiz).
