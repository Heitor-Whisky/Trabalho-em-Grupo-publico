# Entrega atual — base v16.1 sobre o painel v16.1

A base vigente é a [v16.1](../../data/exports/mestrado_didatico_v16_1_20261029/LEIA_ME_BASE_DIDATICA_V16_1.md), com a planilha [BASE_ESTUDO_MESTRADO_v16_1.xlsx](../../BASE_ESTUDO_MESTRADO_v16_1.xlsx). É a v16 com a rodada contábil refeita pela política de escopo v16.1 (decisão do pesquisador de 29/10/2026).

O painel contábil v16.1 tem 19.229 observações de 429 companhias (Parquet em `data/exports/v16_1_20261029`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16_1.xlsx`). Em relação ao v16, 12 entradas antigas de equivalência individual (primeira consolidação, acumulado corrente igual nos dois escopos) passam a cobrir também os fluxos da mesma janela. O bloco mecânico dos comparativos zerados da v16 tornava esses valores NA. Voltam a ter valor o FCO e as variáveis do DFC e da DVA de 7 companhias (Unipar, Sabesp, EMAE, Priner, TIM, Petz e Méliuz). Nenhuma observação entra ou sai.

**Contagens:**

| Conjunto | Linhas | Desde 2012 (principal) |
|---|---|---|
| Básico | 11.762, de 352 companhias | 11.756, de 351 companhias |
| Ampliado | 11.498 (Sabesp 2024-06 e 2024-09 e TIM 2023-06 voltam) | 11.492 |
| Mercado | 9.508 | 9.508 |

A especificação principal continua a da v15.5: desde 2012, t agrupado por companhia e data e primeiro divulgado.

- **Painel:** [rodada e comparador v16.1 × v16](../../data/audits/v16_1_20261029/LEIA_ME.md). Nenhuma célula sem causa.
- **Estimação e análises:** [estimacao_v16_1](../../data/audits/estimacao_v16_1_20261029/LEIA_ME.md), pelo módulo (`python -m marketdata estimate examples/estimate_v16_1.json`). Inclui a tabela principal, as magnitudes, o wild bootstrap (também nos efeitos fixos), o Driscoll-Kraay e os testes fora da amostra.
- **Formação:** a [v16.1](../../data/audits/formacao_v16_1_20261029/LEIA_ME.md).
- **Cadeia inteira:** `python scripts/rodar_entrega.py data/audits/didatico_v16_1_20261029/cadeia_v16_1.json`. Use `--desde copia` para refazer tudo menos a política e a rodada contábil.
- **Atalho:** `ABRIR_EXCEL.cmd` abre o Excel do painel v16.1 e essa planilha.

A [v16](../../data/exports/mestrado_didatico_v16_20261028/LEIA_ME_BASE_DIDATICA_V16.md), preservada, tem as mesmas 11.762 observações de 352 companhias (ampliado 11.495, mercado 9.505), sobre o painel v16 (19.229 observações de 429 companhias; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16.xlsx`). Ela é a entrega única do plano v16: a rodada contábil refeita com a Rumo Logística, as correções do motor e os comparativos zerados, os betas emendados à antecessora de outra companhia e a estimação pelo módulo. A planilha é a [BASE_ESTUDO_MESTRADO_v16.xlsx](../../BASE_ESTUDO_MESTRADO_v16.xlsx); a errata do dicionário dela está no [histórico](../HISTORICO/LEIA_ME.md).

A [v15.5](../../data/exports/mestrado_didatico_v15_5_20261028/LEIA_ME_BASE_DIDATICA_V15_5.md), preservada, tem 11.762 observações de 351 companhias (ampliado 11.490, mercado 9.498). Ela fica sobre o painel v15.1, de 19.217 observações de 428 companhias; o Excel é `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx`. A v15.5 corrige o beta das sucessões ELPL3 e PCAR3 e o crescimento de período irregular, e adota a especificação principal. A planilha é a [BASE_ESTUDO_MESTRADO_v15_5.xlsx](../../BASE_ESTUDO_MESTRADO_v15_5.xlsx). A estimação está em [estimacao_v15_5](../../data/audits/estimacao_v15_5_20261028/LEIA_ME.md), e a formação é a [v15.5](../../data/audits/formacao_v15_5_20261028/LEIA_ME.md).

A [v15.4](../../data/exports/mestrado_didatico_v15_4_20261028/LEIA_ME_BASE_DIDATICA_V15_4.md), preservada, tem os dados da v15.3, com a descrição da versão do documento da observação corrigida (as 4 linhas da referência repetida) e as propostas metodológicas separadas. A planilha é a [BASE_ESTUDO_MESTRADO_v15_4.xlsx](../../BASE_ESTUDO_MESTRADO_v15_4.xlsx). Ela responde à validação independente da v15.3, de 27/10/2026, que considerou a base apta para o estudo.

A [v15.3](../../data/exports/mestrado_didatico_v15_3_20261027/LEIA_ME_BASE_DIDATICA_V15_3.md), preservada, tem as linhas da v15.2, com a escala do valor de mercado corrigida em 8 linhas de 6 companhias (fora do conjunto mercado) e, na estimação, o t agrupado por data e por companhia e data. Ela responde à auditoria da base v15.2 de 27/10/2026. A planilha é a [BASE_ESTUDO_MESTRADO_v15_3.xlsx](../../BASE_ESTUDO_MESTRADO_v15_3.xlsx). A estimação dela está em [estimacao_v15_3](../../data/audits/estimacao_v15_3_20261027/LEIA_ME.md), e a formação é a [v15.3](../../data/audits/formacao_v15_3_20261027/LEIA_ME.md): a da v15.1 com o valor de mercado da [capitalização v15.3](../../data/research/ff3_capitalizacao_v15_3_20261027/LEIA_ME.md). O painel contábil continua o da v15.1.

A [v15.2](../../data/exports/mestrado_didatico_v15_2_20261026/LEIA_ME_BASE_DIDATICA_V15_2.md), preservada, tem as linhas e os valores da v15.1, com o calendário civil no Gretl, a convenção das revisões contábeis documentada e medida, o período principal desde 2012 recomendado e as companhias com poucas observações classificadas. A v15.3 mantém tudo isso. A planilha da v15.2 é a [BASE_ESTUDO_MESTRADO_v15_2.xlsx](../../BASE_ESTUDO_MESTRADO_v15_2.xlsx), e a estimação está em [estimacao_v15_2](../../data/audits/estimacao_v15_2_20261026/LEIA_ME.md). Ela responde à [auditoria independente da v15.1](../../data/audits/auditoria_independente_v15_1_20261026/RELATORIO_AUDITORIA_V15_1.md).

A [v15.1](../../data/exports/mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md), preservada, tem as mesmas 11.762 observações de 351 companhias, ampliado 11.496 e conjunto mercado 9.501, sobre o painel contábil v15.1 (19.217 observações de 428 companhias; Parquet em `data/exports/v15_1_20261026`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx`) e a formação v15.1 ([configuração](../../data/audits/formacao_v15_1_20261026/formacao_v15_1.json); 61 datas). Ela responde à [auditoria independente da v15](../../data/audits/auditoria_independente_v15_20261026/RELATORIO_AUDITORIA_V15.md) e preserva os ganhos de cobertura da v15: saem as versões do RAD que não podem ser a informação de uma formação ([regra e lista](../../data/audits/v15_1_20261026/LEIA_ME.md)), os sinais de mercado seguem o corte estrito, a rastreabilidade documental e o manifesto estão conferidos e a cobertura está descrita. Contra a v15, entram 18 linhas e não sai nenhuma; a comparação objetiva (casos corrigidos, impacto nas observações e nos resultados, limitações que permanecem) está no LEIA_ME da base. A planilha é a [BASE_ESTUDO_MESTRADO_v15_1.xlsx](../../BASE_ESTUDO_MESTRADO_v15_1.xlsx), a estimação está em [estimacao_v15_1](../../data/audits/estimacao_v15_1_20261026/LEIA_ME.md) e os scripts da base em [didatico_v15_1](../../data/audits/didatico_v15_1_20261026/LEIA_ME.md).

Como na v15, não há o cenário conjunto dos critérios anteriores, e a interface mostra só a amostra principal (decisão do pesquisador). A última validação independente é a [da v15.3](../../data/audits/auditoria_independente_v15_3_20261027/RELATORIO_VALIDACAO_V15_3.md), à qual a v15.4 responde; a v15.5 responde à revisão geral do projeto de 28/10/2026, a v16 executa o plano que saiu dela e a v16.1 estende 12 entradas de equivalência aos fluxos. Antes dela vieram a auditoria da base v15.2, à qual a v15.3 responde e que está descrita no LEIA_ME da v15.3, e a [auditoria independente da v15.1](../../data/audits/auditoria_independente_v15_1_20261026/RELATORIO_AUDITORIA_V15_1.md), à qual a v15.2 responde. A v15, a v14.1 e as versões anteriores preservadas estão no [histórico](../HISTORICO/LEIA_ME.md).

## Como usar a base

**Período (decisão do pesquisador de 28/10/2026).** O período principal é desde 2012 (amostra `desde_2012`, cenário `sem_formacoes_2011`; no Gretl, `smpl ano_2011 == 0 --restrict`). 2011 tem 6 observações, a winsorização por data não corta extremos com 4 ou 2 linhas, e uma linha de 2011 sozinha cria a colinearidade entre PL/ativo e dívida/ativo do ampliado (VIF de 10,9 contra 1,9). A base completa fica como robustez.

**Gretl.** Abra a base com `abrir_no_gretl.inp`, a partir da pasta da entrega. Ele acrescenta `calendario_gretl.csv` antes de `setobs`, e o painel fica com os 61 trimestres civis (2011T4 vazio). Sem esse passo, uma defasagem entre 2011T3 e 2012T1 valeria dois trimestres.

**Revisões contábeis.** Cada referência fica com a versão entregue primeiro (convenção do primeiro divulgado), mesmo quando uma revisão já tinha sido entregue antes da formação. Isso vale para os trimestres anteriores do TTM e também para o próprio documento da observação quando a companhia não entregou o período seguinte e a mesma referência se repete (Tecnosolo 30/06/2012, Blue Tech 31/03/2018, Marisa 30/06/2024 e Grupo Toky 30/06/2026). A marca é `revisao_conhecida_nao_usada`, em 347 linhas. É uma escolha metodológica, não um erro comprovado; o efeito é medido pelo cenário `sem_revisao_conhecida_nao_usada`.

**Inferência (decisão do pesquisador de 28/10/2026).** O t principal é o agrupado por companhia e data nos modelos em painel e o de Newey-West no Fama-MacBeth, com o p pela t de Student (G − 1; cerca de 57 datas, valor crítico 2,00): colunas `t_duplo` e `p_duplo_t` de `dentro_da_amostra.csv` e a [tabela principal](../../data/audits/estimacao_v16_1_20261029/v16_1/analises/tabela_principal.csv). O t por companhia fica para comparação. Desde 2012, o ROA é significativo no básico e no ampliado (MQO e Fama-MacBeth) e o momento no mercado; o B/M e o FCO/ativo do conjunto mercado no MQO não são. Relate o R² incremental do MQO (0,3 a 0,6 ponto percentual), não o total, que é quase todo das dummies de data.

**Fora da amostra.** O R² fica perto de zero ou negativo (máximo +0,0048; 83 de 2.412 positivos), e o Clark-West não rejeita: não há capacidade preditiva do nível do retorno. O IC de Spearman por data é positivo (até 0,11, t = 3,2), o que indica alguma ordenação das empresas na data. Compare modelos nas mesmas observações e não escolha especificações pela significância.

## Como usar o painel

Cada linha é uma companhia em uma data; não é preciso combinar arquivos nem abas alternativas. O painel traz duas leituras dos mesmos documentos da CVM: os valores point-in-time (o que se sabia na data) e as colunas reapresentadas (`*_restated`), para séries comparáveis e nunca para prever retornos ([variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md)). O lucro da controladora pelo ICPC 09 fica em coluna separada e rotulada.

**Crescimento.** Use `<var>_ttm_yoy_single_basis` (receita, EBIT, lucro total, FCO): nunca compara anos em bases contábeis diferentes. Não divida colunas `*_restated` de anos diferentes por conta própria; o motivo está nas [variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md). Em 2018–2019, confira `growth_standard_adoption_alert`.

**Hipóteses.** Valores recuperados por hipótese trazem o rótulo em coluna própria (`__dda_scope`, `__intangible`, `__extended_items`, `__outside`) e a hipótese na linhagem.

**Lacunas.** Toda lacuna interna das variáveis principais está sinalizada (`__gap`, `__gap_cause`), sem interpolação ([definição e causas](../../docs/pesquisa/LACUNAS_INTERNAS.md)). Antes do uso preditivo, consulte os avisos de disponibilidade posterior ao corte (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`) e de transição de escopo.

**Status.** Esta é a entrega de consulta atual, não uma aprovação de completude econômica ou estatística. Os caminhos canônicos estão no [catálogo](../catalogo.json). O Excel do painel pode ser refeito pela configuração de exportação da pasta: `python -m marketdata.exporting.documented data/exports/v16_1_20261029/exportacao_documentada.json --output <novo_arquivo>.xlsx` (o exportador não sobrescreve a planilha existente na raiz).
