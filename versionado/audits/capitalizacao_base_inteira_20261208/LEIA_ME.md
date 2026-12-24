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

Os documentos vieram das cópias que já estavam no PC, dos zips dos dados abertos e, só para a Iguatemi, do RAD (dois PDFs baixados em 23/12/2026). A lista das linhas, com a entrega e o sha256, está em `indice_documentos.csv`. O sha256 dos dados abertos é o do zip anual; o do RAD é o do pacote ou do PDF.

**Regras (8).** Todas têm documento entregue até o fim do primeiro mês da regra e estão em `estruturais.json`: GOL (com a `vigencia` 2015-03-23), Azul (fim em 13/01/2026, o fato relevante da conversão das PN), Track & Field, Santos Brasil, Taesa, Alupar, Abril Educação e Iguatemi (estatuto de 19/10/2021, de antes do primeiro pregão da unit). Sobre a saída do FF3 de 16/10/2026, elas dão nas mensais os mesmos valores da v15, e um mês a mais: a Iguatemi de 11/2021.

**Linhas (49).** São as 41 da lista antiga e 8 com o mesmo erro da vizinha (camada `b2_20261223`). A coluna `destino`:

| destino | linhas | o que falta |
|---|---|---|
| `ja_na_2_25` | 39 | nada: esperavam a FF3 2.25, e a rodada definitiva (e8307ebf, 24/12/2026) já dá o valor certo |
| `registrada` | 4 | nada: já estava no registro |
| `regra` | 4 | nada: a regra da Schulz decide |
| `fica_com_valor` | 2 | nada: a Infracommerce (025747) de 02/2026 fica com o documento que havia na data, porque o FRE do capital maior é de 18/03/2026; a v12.3 anulou a BradSaúde (020125) de 06/2026, mas a quantidade está provada, e o pesquisador decidiu em 23/12/2026 devolver o valor (cartão "Devolver o valor provado"); a linha-base já o traz |

- `depois_documental` é a quantidade do documento vezes o preço da linha; na Iguatemi, mais a PN pela unit. Difere do `depois` da v12.3, que só dividia por 10, na Rossi (menos 1,1%, porque a tesouraria não estava na escala errada), na CSN Mineração (mais 0,1%), no Azzas (menos 0,01%) e na Iguatemi (menos 0,001%).
- Triunfo, Marisa e Infracommerce, que a v12.3 deixou vazias, passam a ter valor. A DFP da Triunfo traz as 176 milhões de ações de antes do grupamento de 4 para 1 de 2023. O ITR 2T17 da Marisa traz o capital em R$ mil no campo da quantidade. A linha da Infracommerce lia o ITR de 30/09/2025, e os FREs seguintes trazem o capital de 15/12/2025 e o de 19/02/2026.
- `data_prova` é a entrega do último documento citado. Quando ela passa do mês da linha, a correção é marcada como prova posterior (decisão de 13/12/2026, "Corrige, com a data da prova").
- O `antes` é o da saída de 16/10/2026 (2.24). A linha que a 2.25 já lê certo não entra no registro e troca o destino para `ja_na_2_25`. Contra `depois_documental`, 37 das 39 diferem até 0,7%; as duas da 027677 diferem 2,2%, porque a 2.25 usa a tesouraria de 31/12/2024 escrita em outro documento (814.600 ações), que os três ITR de 2025 repetem, e não a do quadro da DFP (1.318 mil). As duas da Iguatemi e a da Azul de 03/2018 chegam ao valor pela regra de estrutura.
- `casos_para_curadoria.csv` traz a Track & Field de 10/2020, cuja linha lê o ITR de antes da oferta, só com ON: a fração de 1/10 daria um valor baixo demais.
