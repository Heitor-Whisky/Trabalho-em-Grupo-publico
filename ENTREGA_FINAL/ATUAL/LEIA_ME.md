# Entrega atual — v14.1 (painel, formação e base)

A base vigente é a [v14.1](../../data/exports/mestrado_didatico_v14_1_20261019/LEIA_ME_BASE_DIDATICA_V14_1.md): 11.124 observações de 346 companhias, ampliado 10.891 e conjunto mercado 9.002, sobre o [painel contábil v14.1](../../data/audits/v14_1_20261019/LEIA_ME.md) (19.211 observações de 428 companhias; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v14_1.xlsx`) e a [formação v14.1](../../data/audits/formacao_v14_1_20261019/LEIA_ME.md). Ela responde à [auditoria independente da v14](../../data/audits/auditoria_independente_v14_20261019/RELATORIO_AUDITORIA_V14.md): correção do FCO da Sinqia por regra uniforme, capitalização por units marcada, redação correta da liquidez e o cenário conjunto dos critérios anteriores como [entrega própria](../../data/exports/mestrado_didatico_v14_1_criterios_anteriores_20261019) (9.399 observações de 320 companhias), estimado com os próprios limites. A escolha da amostra do texto do trabalho é do pesquisador (ver o LEIA_ME da base). A planilha é a [BASE_ESTUDO_MESTRADO_v14_1.xlsx](../../BASE_ESTUDO_MESTRADO_v14_1.xlsx), e a estimação está em [estimacao_v14_1](../../data/audits/estimacao_v14_1_20261019). A [auditoria independente da v14.1](../../data/audits/auditoria_independente_v14_1_20261019/RELATORIO_AUDITORIA_V14_1.md) confere a entrega e o cenário conjunto. O atalho `ABRIR_EXCEL.cmd` abre o Excel do painel v14.1 e essa planilha.

A v15 está em preparação e vai substituir a v14.1 ([data/audits](../../data/audits/README.md)).

## Como usar o painel

Cada linha é uma companhia em uma data; não é preciso combinar arquivos nem abas alternativas. O painel traz duas leituras dos mesmos documentos da CVM: os valores point-in-time (o que se sabia na data) e as colunas reapresentadas (`*_restated`), para séries comparáveis e nunca para prever retornos ([variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md)). O lucro da controladora pelo ICPC 09 fica em coluna separada e rotulada.

**Crescimento.** Use `<var>_ttm_yoy_single_basis` (receita, EBIT, lucro total, FCO): nunca compara anos em bases contábeis diferentes. Não divida colunas `*_restated` de anos diferentes por conta própria; o motivo está nas [variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md). Em 2018–2019, confira `growth_standard_adoption_alert`.

**Hipóteses.** Valores recuperados por hipótese trazem o rótulo em coluna própria (`__dda_scope`, `__intangible`, `__extended_items`, `__outside`) e a hipótese na linhagem.

**Lacunas.** Toda lacuna interna das variáveis principais está sinalizada (`__gap`, `__gap_cause`), sem interpolação ([definição e causas](../../docs/pesquisa/LACUNAS_INTERNAS.md)). Antes do uso preditivo, consulte os avisos de disponibilidade posterior ao corte (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`) e de transição de escopo.

**Status.** Esta é a entrega de consulta atual, não uma aprovação de completude econômica ou estatística. Os caminhos canônicos estão no [catálogo](../catalogo.json). O Excel do painel pode ser refeito pela configuração de exportação da pasta: `python -m marketdata.exporting.documented data/exports/v14_1_20261019/exportacao_documentada.json --output <novo_arquivo>.xlsx` (o exportador não sobrescreve a planilha existente na raiz).
