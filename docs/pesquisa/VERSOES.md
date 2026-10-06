# Correspondência das versões (a partir de 04/10/2026)

Até a v9, três numerações corriam em paralelo: o painel contábil (v10a a v10g), a formação (v5 a v9) e a base didática (v4 a v9). A "base v9", por exemplo, usa o "painel v10g" e a "formação v9". A partir da revisão de 04/10/2026, **um número só identifica um conjunto coerente**: a v11 é o painel contábil v11, a formação v11 e a base didática v11. A base didática pula o "v10" para não colidir com o painel v10x. Nada antigo foi renomeado.

| Conjunto | Painel contábil | Formação | Base didática | Data |
|---|---|---|---|---|
| v11.2 | [v11.2](../../data/exports/v11_2_20261005/LEIA_ME_V11_2.md) (369 companhias: a v11 mais a Smiles S.A.) | [v11.2](../../data/audits/formacao_v11_2_20261005/preparar_formacao_v11_2.py) | [v11.2](../../data/exports/mestrado_didatico_v11_2_20261005/LEIA_ME_BASE_DIDATICA_V11_2.md) | 05 e 06/10/2026 |
| v11.1 | v11 (o mesmo) | [v11.1](../../data/audits/formacao_v11_1_20261004/preparar_formacao_v11_1.py) | [v11.1](../../data/exports/mestrado_didatico_v11_1_20261004/LEIA_ME_BASE_DIDATICA_V11_1.md) | 04/10/2026 |
| v11 | [v11](../../data/exports/v11_20261004/LEIA_ME_V11.md) (368 companhias) | [v11](../../data/audits/formacao_v11_20261004/candidatos/LEIA_ME.md) | [v11](../../data/exports/mestrado_didatico_v11_20261004/LEIA_ME_BASE_DIDATICA_V11.md) | 04/10/2026 |
| v9 | [v10g](../../data/exports/v10g_20261003/LEIA_ME_V10G.md) (335) | [v9](../../data/audits/formacao_v9_20261003/LEIA_ME.md) | [v9](../../data/exports/mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md) | 03/10/2026 |
| v8 | v10f (277) | v8 | v8 | 02 e 03/10/2026 |
| v7 | v10d (277) | v7 | v7 | 02/10/2026 |
| v6 | v10d | v6 | v6 | 02/10/2026 |
| v5 | v10d | v5 | v5 | 02/10/2026 |
| v4 | v10d | — (datas de evento) | v4 | 02/10/2026 |

**Marcos internos da v11** (não são entregas):
- `v11-a`: as correções que não exigem a rodada contábil, aplicadas sobre o painel v10g ([data/audits/didatico_v11_20261004](../../data/audits/didatico_v11_20261004/trava_v11a.py), trava contra a v9);
- `v11`: a entrega, sobre o painel contábil v11.

Correções posteriores pequenas recebem v11.1, v11.2 e assim por diante. O plano da v11 está em [PLANO_V11.md](PLANO_V11.md).

**v11.1** (04/10/2026): ajustes finais pela auditoria independente da v11 ([revisão v11.1](../../data/audits/revisao_v11_1_20261004/LEIA_ME.md)). O painel contábil é o da v11. A formação v11.1 mudou em três pontos: liga seis sucessões de código na liquidez, retira os papéis de outro emissor da AES Tietê Energia e acrescenta 18 correções de retorno verificadas. A base v11.1 tem 9.199 observações de 306 companhias, com a trava contra a v11 sem diferença sem causa.

**v11.2** (05 e 06/10/2026): revisão final pela reavaliação independente da v11.1 ([revisão v11.2](../../data/audits/revisao_v11_2_20261005/LEIA_ME.md)). O painel contábil v11.2 é o v11 mais a Smiles S.A. original (CVM 023140), com as 368 da v11 idênticas. A formação v11.2 liga as conversões PN → ON de Ultrapar, Eletropaulo e GPA com a ON já listada (regra `successor_listed_before`) e acrescenta correções de retorno verificadas (330 no total). A base v11.2 tem 9.212 observações de 307 companhias: 6 da Smiles e 7 das conversões, nenhuma linha saiu. Traz ainda a comparação do básico e do ampliado na mesma amostra, as marcas e os cenários `continuidade_sem_ponte` e `janela_apos_cancelamento_registro` e a errata da documentação dos cenários.
