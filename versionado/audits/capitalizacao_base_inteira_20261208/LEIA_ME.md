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

## Levantamento de 23/12/2026 (B2 da fase F)

Os documentos vieram das cópias que já estavam no PC e dos zips dos dados abertos; nada foi baixado. A lista, com a entrega e o sha256, está em `indice_documentos.csv`. O sha256 dos dados abertos é o do zip anual; o do RAD é o do pacote do documento.

**Regras (8).** Sete têm documento entregue até o fim do primeiro mês da regra e estão em `estruturais.json`: GOL (com a `vigencia` 2015-03-23), Azul (fim em 13/01/2026, o fato relevante da conversão das PN), Track & Field, Santos Brasil, Taesa, Alupar e Abril Educação. Sobre a saída do FF3 de 16/10/2026, elas dão nas mensais os mesmos valores da v15, e um mês a mais: a Track & Field de 10/2020, cujo documento é de 23/10/2020. A Iguatemi só tem documento de 03/10/2022, depois dos seus meses, e as 11 linhas dela vão para `casos_para_curadoria.csv`.

**Linhas (45).** São as 41 da lista antiga e 4 com o mesmo documento e o mesmo erro da vizinha (camada `b2_20261223`: 019330 2024-04, 2025-04 e dezembro de 2024; 022055 2017-08). A coluna `destino`:

| destino | linhas | o que falta |
|---|---|---|
| `registro` | 32 | entrar em `erro_provado.csv` (a de dezembro, em `erro_provado_dezembro.csv`), com o `antes` da saída definitiva da FF3 2.25 |
| `registrada` | 4 | nada: já estava no registro |
| `regra` | 4 | nada: a regra da Schulz decide |
| `curadoria` | 3 | decisão: a v12.3 anulou a linha, mas a quantidade está provada (020125 2026-06; 025747 2025-12 e 2026-03) |
| `aguarda_documento` | 2 | a composição da unit da Iguatemi com documento de 2021 (008672 2021-12 e 2022-01) |

- `depois_documental` é a quantidade do documento vezes o preço da linha. Difere do `depois` da v12.3, que só dividia por 10, na Rossi (menos 1,1%, porque a tesouraria não estava na escala errada), na CSN Mineração (mais 0,1%) e no Azzas (menos 0,01%).
- Triunfo e Marisa, que a v12.3 deixou vazias, passam a ter valor: a DFP da Triunfo traz as 176 milhões de ações de antes do grupamento de 4 para 1 de 2023, e o ITR 2T17 da Marisa traz o capital em R$ mil no campo da quantidade.
- `data_prova` é a entrega do último documento citado. Quando ela passa do mês da linha, a correção é marcada como prova posterior (decisão de 13/12/2026, "Corrige, com a data da prova").
- O `antes` é o da saída de 16/10/2026 (2.24). A 2.25 pode já ler certo parte dessas linhas; a linha que ela já corrige não entra no registro.
