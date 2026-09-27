# Entrega atual — painel único v9

Abra [Excel v9](../../PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx) e use a aba **Painel**: uma linha por companhia e data, sem combinar arquivos ou abas alternativas.

- [Parquet canônico](../../data/exports/ttm_integrado_20260926/painel_fundamentos.parquet) e [CSV](../../data/exports/ttm_integrado_20260926/painel_fundamentos.csv).
- [Diagnóstico, alternativas, limites e comandos](../../data/exports/ttm_integrado_20260926/LEIA_ME_TTM.md).
- [Configuração do exportador](../../data/exports/ttm_integrado_20260926/exportacao_documentada.json).
- [Manifesto e fontes](../../data/exports/ttm_integrado_20260926/manifesto_entrega.json).

São 277 companhias e 14.106 observações. TTM recuperados e herança individual estão na base principal. Presença de 95% é uma flag. Variantes de EBITDA e ROIC ocupam colunas distintas da mesma linha, com definições explícitas. Todos os casos de quatro trimestres consecutivos aceitos possuem TTM. Consulte os avisos de disponibilidade posterior ao corte e de transição de escopo antes do uso preditivo.

Esta é a entrega de consulta atual, não aprovação de completude econômica ou estatística. [Versões anteriores preservadas](../HISTORICO/LEIA_ME.md). O atalho ABRIR_EXCEL.cmd abre a v9 sem recalcular.
