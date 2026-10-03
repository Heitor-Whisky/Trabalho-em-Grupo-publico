# Entrega atual — painel único v10f

Abra o [Excel v10f](../../PAINEL_FUNDAMENTOS_MESTRADO_v10f.xlsx) e use a aba **Painel**. Cada linha é uma companhia em uma data; não é preciso combinar arquivos nem abas alternativas.

- [Parquet canônico](../../data/exports/v10f_20261002/painel_fundamentos.parquet) e [CSV](../../data/exports/v10f_20261002/painel_fundamentos.csv).
- O que mudou, resultados e limites: [v10f](../../data/exports/v10f_20261002/LEIA_ME_V10F.md), [v10d](../../data/exports/v10d_20261001/LEIA_ME_V10D.md), [v10c](../../data/exports/v10c_20261001/LEIA_ME_V10C.md) e [v10b](../../data/exports/v10b_20260930/LEIA_ME_V10B.md).
- [Painel reapresentado completo, com 2010](../../data/exports/v10f_20261002/painel_reapresentado.parquet).
- [Definição e causas das lacunas internas](../../docs/pesquisa/LACUNAS_INTERNAS.md).
- [Configuração do exportador](../../data/exports/v10f_20261002/exportacao_documentada.json) e [manifesto](../../data/exports/v10f_20261002/manifest.json).

**Base.** São as mesmas 277 companhias da v9; as 14.106 observações até 2025 são as da v9, e a v10f acrescenta 459 de 2026 (14.565 no total). A v10a acrescentou:
- recuperação no recebimento posterior de ITR/DFP reapresentados;
- crescimento TTM entre observações (`*_ttm_yoy_panel`);
- ano fiscal fora de dezembro (CAMIL).

A v10b soma o DFP 2010 como histórico (TTM de 2011) e corrige datas de início erradas na fonte.

A v10c mantém os valores point-in-time e acrescenta duas coisas:
- a variante reapresentada (`*_restated`), para séries comparáveis e nunca para prever retornos;
- o lucro da controladora pelo ICPC 09, em coluna separada e rotulada.

A v10f é a v10d com os ITR de 2026: 459 observações novas (14.565 no total), com os valores point-in-time das observações anteriores idênticos aos da v10d. Nas linhas de 2026 as colunas de instrumento, liquidez e retorno da v4 ficam vazias (a liquidez e o retorno são medidos na formação por datas comuns).

A v10d mantém receita, EBIT, lucros, FCO, ativo, PL e dívida identificada da v10b e amplia:
- EBITDA (D&A da DVA confirmado pela DFC, rotulado em `ebitda_ttm__dda_scope`): de 54% para 61% das observações;
- Capex e FCL (catálogo de rótulos v2; intangível zero rotulado quando não há linha): de 30% para 48%;
- arrendamentos (`lease_liabilities_identified`) e dívida líquida sem arrendamentos (`net_debt_without_leases`), com `lease_regime`;
- Capex ampliado em coluna separada e crescimentos de EBIT, lucro e FCO (no corte, em base única e no mesmo documento).

**Crescimento.** Use `<var>_ttm_yoy_single_basis` (receita, EBIT, lucro total, FCO): nunca compara anos em bases contábeis diferentes. Na v10f ele muda em algumas linhas de 2025 em relação à v10d, porque usa a variante reapresentada (ver o LEIA_ME da v10f). Não divida colunas `*_restated` de anos diferentes por conta própria; o motivo está no LEIA_ME da v10c. Em 2018–2019, confira `growth_standard_adoption_alert`.

**Hipóteses.** Valores recuperados por hipótese trazem o rótulo em coluna própria (`__dda_scope`, `__intangible`, `__extended_items`, `__outside`) e a hipótese na linhagem.

**Lacunas.** Toda lacuna interna das variáveis principais está sinalizada (`__gap`, `__gap_cause`). Antes do uso preditivo, consulte os avisos de disponibilidade posterior ao corte (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`) e de transição de escopo.

**Status.** Esta é a entrega de consulta atual, não uma aprovação de completude econômica ou estatística. A [v9](../../PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx) e as demais [versões anteriores](../HISTORICO/LEIA_ME.md) estão preservadas. O atalho `ABRIR_EXCEL.cmd` abre a v10f; o [Excel da v10d](../../PAINEL_FUNDAMENTOS_MESTRADO_v10d.xlsx) continua disponível. Os Excel da v10c e da v10b saíram na [limpeza de 02/10/2026](../../data/maintenance/limpeza_20261002b/LEIA_ME.md), mas os painéis em Parquet e as configurações de exportação continuam; a v10a está documentada no [LEIA_ME](../../data/exports/v10a_20260930/LEIA_ME_V10A.md).
