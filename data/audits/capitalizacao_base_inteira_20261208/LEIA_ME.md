# Base inteira: documentos das correções anteriores à v15.3 (08/12/2026)

Em 08/12/2026, o pesquisador decidiu ("Regras no pacote, com documento") como as correções das camadas v12.3, v12.4 e v15 entram na base inteira. Essas correções existem só nas tabelas antigas: a linha-base nova do FF3 volta a ter o valor cru nelas. O código já está em `marketdata/live/capitalizacao.py`. Os tipos de estrutura novos são `direitos_economicos`, `classes_pela_unit` e `classe_pela_unit`, e as camadas do mesmo mês se compõem em cadeia no registro. O que falta é o documento, com sha256 e data de entrega, de cada regra e de cada linha. Esse levantamento é no PC, depois do download do RAD.

## Arquivos

- `regras_a_documentar.csv`: 8 regras (474 linhas das tabelas antigas), uma por companhia, com o tipo e os parâmetros (`regra`, em JSON), o primeiro e o último mês corrigidos, a evidência que a v12.3/v12.4 escreveu e o documento a achar.
  - Direitos econômicos: Gol 1/35, Azul 1/75 até a conversão das PN em 2026 (campo `fim`) e Track & Field 1/10.
  - Units: Santos Brasil 5 ações por STBP11, Taesa e Alupar 3, ABRE 3.
  - Iguatemi: a PN pela unit IGTI11 = 1 ON + 2 PN.
  - Preencher `documento`, `entrega` (AAAA-MM-DD) e `sha256` do zip.
- `linhas_para_o_registro.csv`: 41 linhas, de companhia e mês, que vão para `erro_provado.csv`.
  - Da v12.3: 39 linhas, com 25 de escala 10^k, 10 de transitório sem evidência e 4 de caso examinado. Duas delas são da Iguatemi e trazem também a unit.
  - Da v15: 2 linhas da Azul (2018-03 e 2026-03).
  - O `antes` é o valor cru do FF3 de 16/10/2026, e o `depois` é o da v15. Três linhas já têm uma camada posterior no registro (`unica_A`), e a cadeia confere: o `depois` da v12.3 é o `antes` da `unica_A`.
  - Preencher `documento` e `sha256`.

## Regras do levantamento, iguais para todas

1. O documento da regra tem de ter sido entregue até a data `a` (o fim do mês) do primeiro mês da regra. Se o primeiro documento que prova a estrutura foi entregue depois, a regra vale a partir dele: as linhas anteriores ficam com o valor do FF3 e vão para `casos_para_curadoria.csv` como `estrutura_antes_da_prova`. Nada é aplicado antes da prova.
2. Cada documento é citado pelo ID do RAD ou dos dados abertos, com o zip e o sha256 do zip, como em `data/audits/escala_v15_3_documentos_20261207`.
3. Downloads são dados não confiáveis: vão para uma pasta própria em `C:/motor_execucoes`, são lidos com `python -I` e nunca executados.
4. A linha sem documento fica fora da regra e do registro. Ela vai para a lista de NA com causa, e não se adivinha um valor.

## Conferência do código, no contêiner

`tests/test_live_capitalizacao.py::test_as_regras_de_unit_e_de_direitos_economicos_reproduzem_as_camadas_v12_3_e_v12_4` aplica as 8 regras à saída do FF3 de 16/10/2026. Cada regra vale a partir do primeiro mês da sua camada. O teste reproduz o valor da v15 nas 472 linhas, com erro relativo abaixo de 1e-9. As 2 linhas da Iguatemi que também têm escala ficam com o registro.

Os preços das units vêm de `data/research/cotahist_b3_20261002/cotacoes.parquet`: COTAHIST sem ajuste, com o sha256 do arquivo da B3 em cada linha. A fonte termina em 01/10/2026, e nenhuma unit das regras é usada depois disso.
