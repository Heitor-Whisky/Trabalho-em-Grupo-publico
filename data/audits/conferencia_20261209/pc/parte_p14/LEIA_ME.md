# P14: os três pontos abertos da P13 (025259, 016195, 020141)

Pedido: `pc/pedidos_008605/PEDIDO_P14.md` (commit privado f80b7a27). Código: master público 40b1275 (`motor_p13`). Tudo só leitura, pelo `conferir --teto 4`, sem RAD e sem download. Fontes:
- COTAHIST bruta (`cotahist_20261208`);
- IPE, DFP e ITR já baixados;
- FRE abertos (`fre_capital_20261207`);
- trechos do FRE do RAD da coleta local (`fre_versoes_rad_20261207`).

## 1. 025259 (ENJOEI): o registro mensal de 2020-11 a 2021-02 está errado, com proposta

**A empresa e a oferta.**
- A IPO foi precificada pelo CA em 2020-11-05, com anúncio de início em 2020-11-06 e de encerramento em 2020-12-09.
- Foram 45.935.000 ON primárias, integralizadas em 2020-11-10.
- O capital passou de 149.533.382 para 195.468.382 ON.

**O que o registro faz hoje.** A camada `correcao_v15_3` corrige a escala (×1000) com a quantidade do ITR 3T20 (posição de 30/09, 149.533.000).

**Onde está o erro.** O FRE ref 2020 v4 (RAD 98935, entregue em **2020-11-27**) já dá 195.468.382 ON integralizadas em 2020-11-10. A linha de 2020-11 tem d = a = 30/11, então esse FRE vale desde 2020-11. Não preciso do FRE v5 de 07/12.

**Lote suplementar.** Se houve, foi secundário: nenhuma versão do FRE muda o capital entre 2020-11-10 e 2021-05-13.

**Proposta.** `erro_provado_proposto_p14.csv` traz 4 linhas na camada `conferencia_p14_20261211`. O antes é o depois da `correcao_v15_3`, e a cadeia do registro encadeia. O depois é 195.468.382 × o preço da linha. O efeito é +30,7% em cada mês:

| mês | antes | depois |
|---|---:|---:|
| 2020-11 | 1.368.226.950 | 1.788.535.695,3 |
| 2020-12 | 1.906.545.750 | 2.492.221.870,5 |
| 2021-01 | 2.370.098.050 | 3.098.173.854,7 |
| 2021-02 | 2.214.583.730 | 2.894.886.737,42 |

**Ficam como estão:**
- 2021-03 e 2021-04: o registro já usa a DFP 2020 (195.468 mil), só 382 ações de arredondamento.
- Dezembro de 2020: a P13 já a dava como certa.

## 2. 016195 (AMERICEL): sem erro de documento, sem proposta

**Cotação.** Na COTAHIST, a AMCE3 tem **FATCOT 1** (preço por ação) em todos os 60 pregões de 2009 a 2012, em lote de 100. O volume confirma: preço × quantidade = volume. Não há cotação por lote de mil.

**Quantidade.** Os FRE abertos dão:
- 21.054.003.010 ON, 177.381.127 PNA e 132.689.911 PNB (capital de 2010-04-27);
- 56.004.204.073 ON depois do aumento de 2011-12-27: 34.950.201.063 ON por R$ 2.283 milhões, ou R$ 0,064 por ação.

Quantidade e preço estão, cada um, certos pelo documento.

**O valor resultante não é plausível.**
- me de 235 a 427 bilhões (2010-12 a 2012-02, mensal), 1,13 trilhão em dezembro de 2011 e em 2012-03/04, e 280 bilhões de 2012-05 a 2012-09.
- PL de 1,41 bilhão (2010) e 3,52 bilhões (2011): preço/valor patrimonial entre 80 e 320 vezes.
- O preço de R$ 20 em 2011 é cerca de 300 vezes o da emissão de 27/12/2011.

São negócios de R$ 500 a R$ 50 mil numa ação quase sem circulação: o preço vale para o lote negociado, não para a companhia.

Nenhum mês tem valor errado por documento, então não proponho registro: valor provado fica. O caso é de filtro de liquidez ou exclusão por regra igual para todas, por exemplo um teto de preço/patrimônio ou um mínimo de negócios. A decisão é do pesquisador.

## 3. 020141 (CREMER) 2015-12: a posição de 31/12/2015 tem prova, com proposta

O FRE ref 2015 v10 (ID 55960, entregue em 2016-05-10, antes de 30/06) traz uma linha de capital, rotulada "Capital Autorizado", com data, quantidade e valor de capital emitido:
- 2015-11-05: **29.952.038 ON**, capital de R$ 116.987.176,44;
- aumentos: **75.625 ON em 2015-12-11** a R$ 18,70586777 (ata do CA de 2015-12-11 no IPE) e 77.500 em 2016-01-29;
- a linha seguinte, de 2016-02-26, dá 30.105.163 = 29.952.038 + 75.625 + 77.500.

Em 31/12/2015: 29.952.038 + 75.625 = **30.027.663 ON**. Em reais, 116.987.176,44 + 75.625 × 18,70586777 = 118.401.807, o capital realizado do balanço de 31/12/2015 (DFP 2015: 118.402 mil). A DMPL de 2015 traz 11.032 mil de exercício de opções, que é 118.402 − 107.370.

Tesouraria: o FRE não publica a posição de 2015 (a última é de 2013). Fica zero, como na linha.

**Proposta.** `erro_provado_dezembro_proposto_p14.csv` traz 1 linha:

| antes | depois | efeito |
|---:|---:|---:|
| 1.041.349.102,5 | 525.484.102,5 (30.027.663 × 17,50) | −49,5% |

A outra opção é NA, se a soma de uma linha datada e um aumento datado, conferida em reais contra o balanço, não for prova bastante. O outro candidato da P13, 29.478.000, fica descartado: é a posição de 2014-10-21.

## Validação (`validacao_p14.json`)

**Leitores:**
- `ler_erro_provado`: 4 linhas sozinha, 428 com o master;
- `ler_erro_provado_dezembro`: 1 linha sozinha, 2 com o master.

**Base inteira** (`erro_provado_base_inteira` + `aplicar_base_inteira`), nas duas tabelas:
- mudam só as 4 linhas mensais e a 1 de dezembro, com o valor proposto;
- as divergências não mudam: 3 (v15_3) e 4 (2.24 bruta) na mensal, 0 em dezembro;
- na v15_3, que já traz a `correcao_v15_3`, a camada nova entra sozinha;
- na 2.24 bruta, a cadeia `correcao_v15_3+conferencia_p14_20261211` vai do valor bruto ao depois novo.

## Arquivos

- `erro_provado_proposto_p14.csv`, `erro_provado_dezembro_proposto_p14.csv`, `efeito_p14.csv`, `validacao_p14.json`.
- `cotahist_p14.json`: os pregões de AMCE3, CREM3 e ENJU3.
- `documentos_p14.json`: IPE, FRE e balanço lidos.
- Scripts: `p14_1_cotahist`, `p14_2_documentos`, `p14_3_proposta` (`.py.txt`).
