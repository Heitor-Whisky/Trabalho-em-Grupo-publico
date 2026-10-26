# Entrega atual — base v15.2 sobre o painel e a formação v15.1

A base vigente é a [v15.2](../../data/exports/mestrado_didatico_v15_2_20261026/LEIA_ME_BASE_DIDATICA_V15_2.md): as linhas e os valores da v15.1, com o calendário civil no Gretl, a convenção das revisões contábeis documentada e medida, o período principal desde 2012 recomendado e as companhias com poucas observações classificadas. A planilha é a [BASE_ESTUDO_MESTRADO_v15_2.xlsx](../../BASE_ESTUDO_MESTRADO_v15_2.xlsx), e a estimação está em [estimacao_v15_2](../../data/audits/estimacao_v15_2_20261026/LEIA_ME.md). Ela responde à [auditoria independente da v15.1](../../data/audits/auditoria_independente_v15_1_20261026/RELATORIO_AUDITORIA_V15_1.md).

A [v15.1](../../data/exports/mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md), preservada, tem as mesmas 11.762 observações de 351 companhias, ampliado 11.496 e conjunto mercado 9.501, sobre o painel contábil v15.1 (19.217 observações de 428 companhias; Parquet em `data/exports/v15_1_20261026`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx`) e a formação v15.1 ([configuração](../../data/audits/formacao_v15_1_20261026/formacao_v15_1.json); 61 datas). Ela responde à [auditoria independente da v15](../../data/audits/auditoria_independente_v15_20261026/RELATORIO_AUDITORIA_V15.md) e preserva os ganhos de cobertura da v15: saem as versões do RAD que não podem ser a informação de uma formação ([regra e lista](../../data/audits/v15_1_20261026/LEIA_ME.md)), os sinais de mercado seguem o corte estrito, a rastreabilidade documental e o manifesto estão conferidos e a cobertura está descrita. Contra a v15, entram 18 linhas e não sai nenhuma; a comparação objetiva (casos corrigidos, impacto nas observações e nos resultados, limitações que permanecem) está no LEIA_ME da base. A planilha é a [BASE_ESTUDO_MESTRADO_v15_1.xlsx](../../BASE_ESTUDO_MESTRADO_v15_1.xlsx), a estimação está em [estimacao_v15_1](../../data/audits/estimacao_v15_1_20261026/LEIA_ME.md) e os scripts da base em [didatico_v15_1](../../data/audits/didatico_v15_1_20261026/LEIA_ME.md). O atalho `ABRIR_EXCEL.cmd` abre o Excel do painel v15.1 e essa planilha.

Como na v15, não há o cenário conjunto dos critérios anteriores, e a interface mostra só a amostra principal (decisão do pesquisador). A última auditoria independente é a [da v15.1](../../data/audits/auditoria_independente_v15_1_20261026/RELATORIO_AUDITORIA_V15_1.md), à qual a v15.2 responde. A v15, a v14.1 e as versões anteriores preservadas estão no [histórico](../HISTORICO/LEIA_ME.md).

## Como usar a base

**Período.** Use como principal o recorte desde 2012 (cenário `sem_formacoes_2011`, amostra `desde_2012`; no Gretl, `smpl ano_2011 == 0 --restrict`). 2011 tem 6 observações, e a winsorização por data não corta extremos com 4 ou 2 linhas.

**Gretl.** Abra a base com `abrir_no_gretl.inp`, a partir da pasta da entrega. Ele acrescenta `calendario_gretl.csv` antes de `setobs`, e o painel fica com os 61 trimestres civis (2011T4 vazio). Sem esse passo, uma defasagem entre 2011T3 e 2012T1 valeria dois trimestres.

**Revisões contábeis.** Os trimestres anteriores do TTM seguem a convenção do primeiro divulgado, mesmo quando uma revisão já tinha sido entregue antes da formação (marca `revisao_conhecida_nao_usada`). É uma escolha metodológica, não um erro; o efeito é medido pelo cenário `sem_revisao_conhecida_nao_usada`.

**Fora da amostra.** R² perto de zero (máximo +0,0047; 83 de 2.304 positivos) não mostra capacidade preditiva relevante. Compare modelos nas mesmas observações e não escolha especificações pela significância.

## Como usar o painel

Cada linha é uma companhia em uma data; não é preciso combinar arquivos nem abas alternativas. O painel traz duas leituras dos mesmos documentos da CVM: os valores point-in-time (o que se sabia na data) e as colunas reapresentadas (`*_restated`), para séries comparáveis e nunca para prever retornos ([variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md)). O lucro da controladora pelo ICPC 09 fica em coluna separada e rotulada.

**Crescimento.** Use `<var>_ttm_yoy_single_basis` (receita, EBIT, lucro total, FCO): nunca compara anos em bases contábeis diferentes. Não divida colunas `*_restated` de anos diferentes por conta própria; o motivo está nas [variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md). Em 2018–2019, confira `growth_standard_adoption_alert`.

**Hipóteses.** Valores recuperados por hipótese trazem o rótulo em coluna própria (`__dda_scope`, `__intangible`, `__extended_items`, `__outside`) e a hipótese na linhagem.

**Lacunas.** Toda lacuna interna das variáveis principais está sinalizada (`__gap`, `__gap_cause`), sem interpolação ([definição e causas](../../docs/pesquisa/LACUNAS_INTERNAS.md)). Antes do uso preditivo, consulte os avisos de disponibilidade posterior ao corte (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`) e de transição de escopo.

**Status.** Esta é a entrega de consulta atual, não uma aprovação de completude econômica ou estatística. Os caminhos canônicos estão no [catálogo](../catalogo.json). O Excel do painel pode ser refeito pela configuração de exportação da pasta: `python -m marketdata.exporting.documented data/exports/v15_1_20261026/exportacao_documentada.json --output <novo_arquivo>.xlsx` (o exportador não sobrescreve a planilha existente na raiz).
