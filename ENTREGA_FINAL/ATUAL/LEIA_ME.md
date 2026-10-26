# Entrega atual — v15 (painel, formação e base)

A base vigente é a [v15](../../data/exports/mestrado_didatico_v15_20261025/LEIA_ME_BASE_DIDATICA_V15.md): 11.744 observações de 351 companhias, ampliado 11.458 e conjunto mercado 9.443, sobre o painel contábil v15 (19.217 observações de 428 companhias; Parquet em `data/exports/v15_20261024`; Excel `PAINEL_FUNDAMENTOS_MESTRADO_v15.xlsx`) e a formação v15 ([configuração](../../data/audits/formacao_v15_20261024/formacao_v15.json); 61 datas). Ela revê as lacunas internas da v14.1: versões originais dos documentos reapresentados recuperadas do RAD, regras mal aplicadas corrigidas, regras B adotadas por decisão do pesquisador (B5 fica desligada) e curadoria documental e de proventos. Contra a v14.1, entram 636 linhas e saem 16, cada uma com a causa; o que muda e as limitações restantes estão no LEIA_ME da base. A planilha é a [BASE_ESTUDO_MESTRADO_v15.xlsx](../../BASE_ESTUDO_MESTRADO_v15.xlsx), a estimação está em [estimacao_v15](../../data/audits/estimacao_v15_20261025/LEIA_ME.md) e os scripts da base em [didatico_v15](../../data/audits/didatico_v15_20261025/LEIA_ME.md). O atalho `ABRIR_EXCEL.cmd` abre o Excel do painel v15 e essa planilha.

Por decisão do pesquisador, a v15 não tem o cenário conjunto dos critérios anteriores, e a interface mostra só a amostra principal. Não há auditoria independente da v15; a última é a [da v14.1](../../data/audits/auditoria_independente_v14_1_20261019/RELATORIO_AUDITORIA_V14_1.md). A v14.1 e as versões anteriores preservadas estão no [histórico](../HISTORICO/LEIA_ME.md).

## Como usar o painel

Cada linha é uma companhia em uma data; não é preciso combinar arquivos nem abas alternativas. O painel traz duas leituras dos mesmos documentos da CVM: os valores point-in-time (o que se sabia na data) e as colunas reapresentadas (`*_restated`), para séries comparáveis e nunca para prever retornos ([variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md)). O lucro da controladora pelo ICPC 09 fica em coluna separada e rotulada.

**Crescimento.** Use `<var>_ttm_yoy_single_basis` (receita, EBIT, lucro total, FCO): nunca compara anos em bases contábeis diferentes. Não divida colunas `*_restated` de anos diferentes por conta própria; o motivo está nas [variantes PIT e reapresentada](../../docs/pesquisa/VARIANTES_PIT_RESTATED.md). Em 2018–2019, confira `growth_standard_adoption_alert`.

**Hipóteses.** Valores recuperados por hipótese trazem o rótulo em coluna própria (`__dda_scope`, `__intangible`, `__extended_items`, `__outside`) e a hipótese na linhagem.

**Lacunas.** Toda lacuna interna das variáveis principais está sinalizada (`__gap`, `__gap_cause`), sem interpolação ([definição e causas](../../docs/pesquisa/LACUNAS_INTERNAS.md)). Antes do uso preditivo, consulte os avisos de disponibilidade posterior ao corte (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`) e de transição de escopo.

**Status.** Esta é a entrega de consulta atual, não uma aprovação de completude econômica ou estatística. Os caminhos canônicos estão no [catálogo](../catalogo.json). O Excel do painel pode ser refeito pela configuração de exportação da pasta: `python -m marketdata.exporting.documented data/exports/v15_20261024/exportacao_documentada.json --output <novo_arquivo>.xlsx` (o exportador não sobrescreve a planilha existente na raiz).
