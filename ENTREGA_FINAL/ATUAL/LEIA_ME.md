# Entrega atual — painel único v10b

Abra o [Excel v10b](../../PAINEL_FUNDAMENTOS_MESTRADO_v10b.xlsx) e use a aba **Painel**. Cada linha é uma companhia em uma data; não é preciso combinar arquivos nem abas alternativas.

- [Parquet canônico](../../data/exports/v10b_20260930/painel_fundamentos.parquet) e [CSV](../../data/exports/v10b_20260930/painel_fundamentos.csv).
- [O que mudou, resultados e limites](../../data/exports/v10b_20260930/LEIA_ME_V10B.md).
- [Definição e causas das lacunas internas](../../docs/pesquisa/LACUNAS_INTERNAS.md).
- [Configuração do exportador](../../data/exports/v10b_20260930/exportacao_documentada.json) e [manifesto](../../data/exports/v10b_20260930/manifest.json).

**Base.** São as mesmas 277 companhias e 14.106 observações da v9. A v10a acrescentou:
- recuperação no recebimento posterior de ITR/DFP reapresentados;
- crescimento TTM entre observações (`*_ttm_yoy_panel`);
- ano fiscal fora de dezembro (CAMIL).

A v10b soma o DFP 2010 como histórico (TTM de 2011) e corrige datas de início erradas na fonte.

**Lacunas.** Toda lacuna interna das variáveis principais está sinalizada (`__gap`, `__gap_cause`). Antes do uso preditivo, consulte os avisos de disponibilidade posterior ao corte (`has_values_known_after_cutoff`, `knowledge_date_after_next_observation`) e de transição de escopo.

**Status.** Esta é a entrega de consulta atual, não uma aprovação de completude econômica ou estatística. A [v9](../../PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx) e as demais [versões anteriores](../HISTORICO/LEIA_ME.md) estão preservadas. O atalho `ABRIR_EXCEL.cmd` abre a v10b; a [v10a](../../PAINEL_FUNDAMENTOS_MESTRADO_v10a.xlsx) também está preservada.
