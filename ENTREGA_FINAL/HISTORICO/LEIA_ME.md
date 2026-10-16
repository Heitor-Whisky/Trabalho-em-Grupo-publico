# Comparadores e histórico

## Preservados

- v10f: v10d + ITR 2026 (14.565 observações de 277 companhias); as colunas dessas observações são idênticas na v10g. Excel retirado em 16/10/2026 (refazível pela exportação documentada). [Relatório](../../data/exports/v10f_20261002/LEIA_ME_V10F.md).
- v10d: v10c + EBITDA (D&A da DVA confirmado pela DFC), Capex e FCL, arrendamentos e crescimentos novos; até 2025. Excel retirado em 16/10/2026 (refazível pela exportação documentada). [Relatório](../../data/exports/v10d_20261001/LEIA_ME_V10D.md).
- v10c: v10b + variante reapresentada e ICPC 09; EBITDA, Capex e arrendamentos ainda sem as regras da v10d. [Relatório](../../data/exports/v10c_20261001/LEIA_ME_V10C.md).
- v10b: v10a + DFP 2010 como histórico e correção de datas de início; mesmos valores PIT das variáveis obrigatórias da v10d. [Relatório](../../data/exports/v10b_20260930/LEIA_ME_V10B.md).
- Os Excel da v10b e da v10c saíram na [limpeza de 02/10/2026](../../data/maintenance/limpeza_20261002b/LEIA_ME.md). Os painéis em Parquet continuam nas pastas das entregas. Cada Excel pode ser refeito com `python -m marketdata.exporting.documented data/exports/<pasta>/exportacao_documentada.json`.
- v9 (Excel retirado na [limpeza de 16/10/2026](../../data/maintenance/limpeza_20261016/LEIA_ME.md), refazível pela exportação documentada): TTM por quatro trimestres aceitos; linha de base das comparações da v10. [Relatório](../../data/exports/ttm_integrado_20260926/LEIA_ME_TTM.md).
- v10a: corte adiado, crescimento entre observações, ano fiscal fora de dezembro e sinalização de todas as lacunas internas. [Relatório](../../data/exports/v10a_20260930/LEIA_ME_V10A.md); o Excel foi aposentado.

## Aposentados na limpeza de 01/10/2026

Os Excel v3 a v8 e o primeiro Excel do mestrado, além dos relatórios das etapas correspondentes (painel único v8, herança individual v7, candidata v4, fechamento A/B), foram retirados. O [registro da limpeza](../../data/maintenance/limpeza_20261001/LEIA_ME.md) e o inventário anterior em [consolidação](../../data/maintenance/consolidacao_20260926/RELATORIO_CONSOLIDACAO.md) dizem o que existia e por quê.

- Ainda disponível: [relatório da flexibilização (v5)](../../data/audits/flexibilidade_fundamentos_B_20260926/RELATORIO_FLEXIBILIZACAO.md).
- [Auditorias](../../data/audits/README.md) e [rodadas](../../data/research/README.md): decisões, evidências e insumos vigentes.

Um relatório antigo descreve o estado da época e não garante que todos os seus checkpoints ainda sejam retomáveis. Consulte [manutenção](../../data/maintenance/README.md).
