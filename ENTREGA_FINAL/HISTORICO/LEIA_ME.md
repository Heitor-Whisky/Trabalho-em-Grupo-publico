# Comparadores e histórico

## Preservados

- Base v12.1 e formação v12.1: as mesmas 9.317 observações da v12.2, com os sinais de mercado sem as correções de eventos; substituídas pela v12.2 em 18/10/2026. [Base](../../data/exports/mestrado_didatico_v12_1_20261017/LEIA_ME_BASE_DIDATICA_V12_1.md), [formação](../../data/audits/formacao_v12_1_20261017/LEIA_ME.md), Excel `BASE_ESTUDO_MESTRADO_v12_1.xlsx`.
- Base v12 e formação v12: base de 9.293 observações de 320 companhias, substituída pela v12.1 em 17/10/2026 (o painel v12 continua o vigente). [Base](../../data/exports/mestrado_didatico_v12_20261017/LEIA_ME_BASE_DIDATICA_V12.md), [formação](../../data/audits/formacao_v12_20261017/LEIA_ME.md), Excel `BASE_ESTUDO_MESTRADO_v12.xlsx`.
- v11.2 e base v11.4: painel de 18.591 observações de 369 companhias e base de 9.211 de 307, substituídos pela v12 em 17/10/2026. [Painel](../../docs/historico/entregas_removidas/v11_2_20261005/LEIA_ME_V11_2.md), [base](../../docs/historico/entregas_removidas/mestrado_didatico_v11_4_20261016/LEIA_ME_BASE_DIDATICA_V11_4.md), Excel `PAINEL_FUNDAMENTOS_MESTRADO_v11_2.xlsx`.
- v10f: v10d + ITR 2026 (14.565 observações de 277 companhias); as colunas dessas observações são idênticas na v10g. Excel retirado em 16/10/2026 (refazível pela exportação documentada). [Relatório](../../docs/historico/entregas_removidas/v10f_20261002/LEIA_ME_V10F.md).
- v10d: v10c + EBITDA (D&A da DVA confirmado pela DFC), Capex e FCL, arrendamentos e crescimentos novos; até 2025. Excel retirado em 16/10/2026 (refazível pela exportação documentada). [Relatório](../../docs/historico/entregas_removidas/v10d_20261001/LEIA_ME_V10D.md).
- v10c: v10b + variante reapresentada e ICPC 09; EBITDA, Capex e arrendamentos ainda sem as regras da v10d. [Relatório](../../docs/historico/entregas_removidas/v10c_20261001/LEIA_ME_V10C.md).
- v10b: v10a + DFP 2010 como histórico e correção de datas de início; mesmos valores PIT das variáveis obrigatórias da v10d. [Relatório](../../docs/historico/entregas_removidas/v10b_20260930/LEIA_ME_V10B.md).
- Os Excel da v10b e da v10c saíram na [limpeza de 02/10/2026](../../data/maintenance/limpeza_20261002b/LEIA_ME.md). Os painéis em Parquet continuam nas pastas das entregas. Cada Excel pode ser refeito com `python -m marketdata.exporting.documented data/exports/<pasta>/exportacao_documentada.json`.
- v9 (Excel retirado na [limpeza de 16/10/2026](../../data/maintenance/limpeza_20261016/LEIA_ME.md), refazível pela exportação documentada): TTM por quatro trimestres aceitos; linha de base das comparações da v10. Relatório (removido na [limpeza de 19/10/2026](../../data/maintenance/limpeza_20261019/LEIA_ME.md)).
- v10a: corte adiado, crescimento entre observações, ano fiscal fora de dezembro e sinalização de todas as lacunas internas. [Relatório](../../docs/historico/entregas_removidas/v10a_20260930/LEIA_ME_V10A.md); o Excel foi aposentado.

## Aposentados na limpeza de 01/10/2026

Os Excel v3 a v8 e o primeiro Excel do mestrado, além dos relatórios das etapas correspondentes (painel único v8, herança individual v7, candidata v4, fechamento A/B), foram retirados. O [registro da limpeza](../../data/maintenance/limpeza_20261001/LEIA_ME.md) e o inventário anterior em [consolidação](../../data/maintenance/consolidacao_20260926/RELATORIO_CONSOLIDACAO.md) dizem o que existia e por quê.

- Ainda disponível: [relatório da flexibilização (v5)](../../data/audits/flexibilidade_fundamentos_B_20260926/RELATORIO_FLEXIBILIZACAO.md).
- [Auditorias](../../data/audits/README.md) e [rodadas](../../data/research/README.md): decisões, evidências e insumos vigentes.

Um relatório antigo descreve o estado da época e não garante que todos os seus checkpoints ainda sejam retomáveis. Consulte [manutenção](../../data/maintenance/README.md).
