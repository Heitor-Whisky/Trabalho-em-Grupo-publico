# Exportações

| Pasta | Conteúdo |
|---|---|
| `v10g_20261003` | **Entrega vigente**: v10f + 58 companhias recuperadas na [round14](../research/round14/LEIA_ME.md) (17.801 observações de 335 companhias; as 14.565 observações das 277 idênticas à v10f). O Excel ainda não foi gerado. [LEIA_ME](v10g_20261003/LEIA_ME_V10G.md) |
| `v10f_20261002` | Entrega anterior: v10d + ITR 2026 (14.565 observações de 277 companhias; PIT anterior idêntico à v10d); o Excel v10f é o disponível. [LEIA_ME](v10f_20261002/LEIA_ME_V10F.md) |
| `v10d_20261001` | Entrega anterior (PIT, colunas reapresentadas, ICPC 09), até 2025. [LEIA_ME](v10d_20261001/LEIA_ME_V10D.md) |
| `v10c_20261001`, `v10b_20260930`, `v10a_20260930` | Releases anteriores da v10, com LEIA_ME, configuração do Excel e manifesto |
| `ttm_integrado_20260926` | v9: TTM por trimestres aceitos (linha de base da v10). [LEIA_ME](ttm_integrado_20260926/LEIA_ME_TTM.md) |
| `mestrado_didatico_v9_20261003` | **Base didática oficial** (8.679 observações de 277 companhias, sendo 230 da v8 e 47 recuperadas; 54 datas até junho de 2026): v8 sobre o painel v10g, com as companhias recuperadas, retornos conferidos entre o Yahoo e a B3, winsorização sobre a população conhecida na formação, alertas por janela e cobertura por companhia. [LEIA_ME](mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md) |
| `mestrado_didatico_v8_20261002` | Base didática anterior (7.380 observações, 230 companhias, 54 datas até junho de 2026): v7 + ITR 2026, retornos da B3 para empresas que saíram da bolsa e CDI. [LEIA_ME](mestrado_didatico_v8_20261002/LEIA_ME_BASE_DIDATICA_V8.md) |
| `mestrado_didatico_v7_20261002` | Base didática anterior (6.378 observações, 187 companhias, 54 datas até junho de 2026): v6 + data de 30/06/2026 e retorno do papel mais negociado como sensibilidade. [LEIA_ME](mestrado_didatico_v7_20261002/LEIA_ME_BASE_DIDATICA_V7.md) |
| `mestrado_didatico_v6_classe_on_20261002` | Base didática anterior (6.209 observações até março de 2026): papel ON primeiro, liquidez medida na formação, Ibovespa e macrossetor. [LEIA_ME](mestrado_didatico_v6_classe_on_20261002/LEIA_ME_BASE_DIDATICA_V6.md) |
| `mestrado_didatico_v5_datas_comuns_20261002` | Base didática anterior (5.344 observações), com o papel escolhido por volume. [LEIA_ME](mestrado_didatico_v5_datas_comuns_20261002/LEIA_ME_BASE_DIDATICA_V5.md) |
| `mestrado_didatico_v4_sobre_v10d_20261002` | Base didática anterior, com datas de evento (5.336 observações). [LEIA_ME](mestrado_didatico_v4_sobre_v10d_20261002/LEIA_ME_BASE_DIDATICA_V4.md) |
| `mestrado_didatico_v3_sobre_v10b_20261001` | Base didática anterior, sobre a v10b, com a mesma amostra principal. [LEIA_ME](mestrado_didatico_v3_sobre_v10b_20261001/LEIA_ME_BASE_DIDATICA_V3.md) |
| `mestrado_didatico_v3_20260930`, `mestrado_didatico_v2_20260927`, `mestrado_didatico_20260926_final` | Bases didáticas anteriores (parcialmente aposentadas) |
| `mestrado_20260916_200025` | Extração operacional original: seleção congelada (`painel_validado_v4/empresas_277.parquet`), CVM, B3, Yahoo, liquidez |
| `painel_unificado_20260926` | Restos da v8 (navegação e visual) |

A seleção congelada das 277 companhias continua em `mestrado_20260916_200025/painel_validado_v4/empresas_277.parquet` e é lida pelas rodadas até a v10f; as rodadas da v10g leem as 335 de `data/research/round14/selecao_335.parquet` (as mesmas 277 mais as 58 recuperadas). Ver [o universo](../../docs/pesquisa/UNIVERSO_277.md). Arquivos retirados nas limpezas estão registrados em `data/maintenance`.
