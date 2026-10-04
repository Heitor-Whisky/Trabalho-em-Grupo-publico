# Base didática v9: preparação, travas e comparação com a v8 (03/10/2026)

A entrega fica em [../../exports/mestrado_didatico_v9_20261003](../../exports/mestrado_didatico_v9_20261003/LEIA_ME_BASE_DIDATICA_V9.md).

- **[preparar_metadados.py](preparar_metadados.py):** linhagem PIT da v10g das regressoras ([metadados_v10g.parquet](metadados_v10g.parquet)). As chaves da v10f são idênticas às da v8 em todas as colunas. São 45.304 linhas novas, das 58 recuperadas.
- **[gerar_config_v9.py](gerar_config_v9.py):** gera `examples/prepare_didactic_panel_v9.json` a partir da v8, com as chaves novas dos pontos 2 a 7. As mudanças estão listadas no docstring.
- **Preparação:** `python -m marketdata prepare-estimation examples/prepare_didactic_panel_v9.json`, com log em [prepare_estimation_v9.log](prepare_estimation_v9.log).
- **[travas/](travas/rodar_travas.py):** com o código desta versão e sem as chaves novas, as formações v5 a v8 e as bases v4 a v8 reproduzem todas as tabelas Parquet oficiais ([resultado.json](travas/resultado.json)). Na formação v8, só muda o caminho relocado do arquivo suplementar, que é o mesmo arquivo.
  - **Primeira rodada (03/10/2026):** usou o código anterior aos commits 56b5aac e 7a519ab.
  - **Segunda rodada (04/10/2026):** depois da [limpeza de 04/10/2026 (b)](../../maintenance/limpeza_20261004b/LEIA_ME.md), a trava rodou de novo em modo completo com o código final da v9 ([log](travas/rodar_travas_20261004.log)). O resultado foi o mesmo, `todas_identicas = true`, e `resultado.json` ficou igual byte a byte.
  - **Saídas `saida_*`:** são apagadas depois de cada rodada; os manifestos estão no registro da limpeza. Por isso o modo `--so-comparar` exige antes uma rodada completa.
- **[comparacao_v8_v9/](comparacao_v8_v9/comparar.py):** cada linha ganha ou perdida e cada célula alterada é atribuída a um ponto do plano.
  - **Linhas:** as 7.380 linhas da v8 estão todas na v9. Das 1.299 ganhas, 1.281 são das recuperadas (ponto 7) e 18 da maturação pelas datas elegíveis (ponto 3).
  - **Células fora das winsorizadas:** mudam só nas 18 janelas corrigidas das 277 que já estavam na v8 (ponto 1) e na proveniência das linhas da B3. Das 23 correções da formação, 19 entram na base: essas 18 e 1 das recuperadas.
  - **Winsorizadas:** mudam pela população da formação (ponto 2) e pela composição de cada data (pontos 3 e 7).
  - **Descritivas:** v8, v9, v9 sem as recuperadas e só as recuperadas, em [descritivas_v8_v9.csv](comparacao_v8_v9/descritivas_v8_v9.csv).
- **Gretl:** `gretlcli -b abrir_no_gretl.inp` na pasta da entrega roda sem erro ([gretl_v9.log](gretl_v9.log)).

## Recuperadas sem linhas na base (11 das 58)

Os motivos estão em `cobertura_empresas.csv`.
- **Sem papel com 95% de presença no ano** (perda principal `liquidity_unavailable_or_below_threshold`, várias também com `invalid_liquidity_timing`): Schlosser, Cobrasma, Lix da Cunha, Sultepa, Energisa MT, Fibam, Mendes Júnior e Tecblu. A estimativa da round14 já previa que não teriam linhas.
- **Poucas datas elegíveis** (1, 2 e 0, com 5, 6 e 4 datas com papel elegível), sem completar a maturação, e com janelas sem negócio num extremo: Bardella, Têxtil Renauxview e Wetzel. A estimativa previa 1 e 2 linhas para as duas primeiras.

## Achados de baixa gravidade da revisão do código, ainda em aberto

- **Chave desligada sem aviso:** uma chave nova com dicionário vazio (`{}`) fica desligada sem erro. Use `true` ou um dicionário com valores.
- **Correções sobre a série da B3:** não alcançam janelas que já usam a série suplementar da B3. A regra de correção supõe um retorno original do Yahoo.
- **Etapas de cobertura:** em `cobertura_empresas`, as etapas não são estritamente cumulativas. Retorno observado não exige elegível na formação.
