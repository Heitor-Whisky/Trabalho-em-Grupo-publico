# P13: as linhas de dezembro marcadas pela triagem da P11

Pedido: `pc/pedidos_008605/PEDIDO_P13.md` e `dezembro_x_registro_mensal.csv` (commit privado 248f1770). Código: master público 40b1275, exportado para `motor_p13`. Tudo só leitura, pelo `conferir --teto 4`, sem RAD e sem download. Fontes: os pacotes abertos de DFP, ITR e FRE já baixados (`fontes_p13.json`, com sha256), os trechos do FRE do RAD da coleta local (`C:/motor_execucoes/fre_versoes_rad_20261207`) e as tabelas v15_3 e 2.24 bruta.

## A regra usada

A linha `dezembro_formacao` tem d = 30/12 e a = 30/06 do ano seguinte: vale a **posição de 31/12**. Um documento entregue até 30/06 que descreve 31/12 (DFP, FRE com tesouraria de fim de exercício) prova. Um evento datado depois de 31/12 (aumento aprovado em fevereiro, cancelamento em março, oferta de janeiro) fica fora. Por isso a prova mensal não passa mecanicamente para dezembro: cada linha foi refeita. A composição do ITR foi conferida com o balanço (capital realizado) e a DMPL.

## Resultado

| parte | linhas | proposta | sem proposta |
|---|---:|---:|---|
| A | 5 | 2 | 020141 sem valor provado; 015458 e 016195 com evento real |
| B | 26 | 8 | 4 certas pela posição de 31/12, 11 iguais à mensal por arredondamento ou preço, 2 sem prova, 1 sem valor |
| C | 23 | (sem proposta) | as 23 conferidas: mesma quantidade e preço da mensal antes da correção |

`erro_provado_dezembro_proposto_p13.csv`: 10 linhas, camada `conferencia_p13_20261211`. Antes é o me_documental da linha de dezembro, igual nas duas tabelas. Depois é a quantidade de 31/12 vezes o preço da própria linha. Efeito em `efeito_p13.csv`.

| companhia | mês | antes (R$ mi) | depois (R$ mi) | efeito | causa |
|---|---|---:|---:|---:|---|
| 014133 | 2017-12 | 82,4 | 14,5 | -82,4% | aumento aprovado em 2018-02-23 |
| 021334 | 2011-12 | 45,8 | 19,3 | -57,9% | aumento aprovado em 2012-04-30 |
| 011207 | 2018-12 | 58,5 | 10,4 | -82,2% | ON antes do grupamento de 15 para 1 |
| 014664 | 2017-12 | 187,8 | 437,8 | +133,1% | PN de código 21 fora da soma |
| 014664 | 2022-12 | 719,2 | 1.682,1 | +133,9% | PN de código 21 fora da soma |
| 016101 | 2024-12 | 98,0 | 136,8 | +39,6% | tesouraria em unidades lida como milhares |
| 017973 | 2012-12 | 6.207,3 | 6.195,9 | -0,2% | tesouraria fracionária |
| 020451 | 2016-12 | 151,2 | 229,9 | +52,0% | 16.020 mil do ITR é o custo da tesouraria em reais |
| 020931 | 2016-12 | 2.792,8 | 2.861,7 | +2,5% | quantidade de 2017-03-20 |
| 020931 | 2019-12 | 6.194,4 | 5.141,7 | -17,0% | ITR 1T20 com a oferta de 2020-01-23 |

### Validação (`validacao_p13.json`)

- `validar_erro_provado` aceita a proposta.
- `ler_erro_provado_dezembro` lê 10 linhas sozinha e 11 somada à linha do master (008605 2022-12).
- `erro_provado_base_inteira(..., "dezembro_formacao")` nas duas tabelas:
  - 11 correções (1 do master e as 10);
  - 0 divergências, antes e depois;
  - só as 10 linhas de dezembro mudam, com o valor proposto.

## Para decidir ou olhar

- **020141 2015-12 (fora do CSV).** A linha soma base e fluxo: 59.505.663 = 29.478.000 + 30.027.663. Nenhum documento dá a quantidade de 31/12/2015. O FRE v10 (29.478.000, aprovação de 2014-10-21) fica cerca de 1,9% abaixo da posição real, por causa dos exercícios de opção de 2015. 30.027.663 só sai subtraindo os aumentos de 2016. Os dois candidatos:
  - 515.865.000 (29.478.000 × 17,50);
  - 525.484.102,5 (30.027.663 × 17,50).
- **020931 2016-12.** A proposta usa a tesouraria de 31/12/2016, 4.313.300 (FRE ref 2017, entregue em 2017-05-31). O registro mensal (unica_A) usa a do ITR 3T16, 2.740.200: são 0,66% no valor.
- **020451 2016-12.** Mesma escolha: a proposta usa 1.580.963 em 31/12/2016. O registro mensal usa 1.371.000.
- **025259 2020-12.** Dezembro está certa: 195,47 milhões de ON depois do IPO de 2020-11-05, no FRE v5 entregue em 2020-12-07. O depois mensal (149.533.000) é de antes do IPO. **O próprio registro mensal de 2020-12 (correcao_v15_3) parece errado.**
- **026620 e 027693, 2024-12.** Dezembro está certa pela posição de 31/12 (DFP). O registro mensal segue a regra do último documento entregue até a data. É diferença de regra, não de prova.
- **021636 2019-12.** O total é igual (41.719.724), mas a divisão ON/PN difere:
  - ITR 3T19: 32.980.224 ON e 8.739.500 PN;
  - ITR 1T20, DFP 2020 e FRE 2020 (emitido em 2016-12-23): 31.352.518 ON e 10.367.206 PN.

  Os documentos se contradizem, e a composição da DFP 2019 não está nos dados abertos: fica sem prova (-1,2%).
- **016195 2011-12.** Fora do escopo. O preço de 20,00 por ação sobre 56 bilhões de ações (me de 1,13 trilhão) parece cotação por lote de mil, nas duas linhas.
- **Parte C.** As 9 linhas da 014664 (2013-2025) também não têm a PN de código 21 em dezembro. A correção mensal dessas linhas vale para dezembro como está, porque o antes é o mesmo.
  - Na 014664 2024-12 dezembro tem 105 ações de tesouraria a mais (DFP 2024), diferença relativa de 6,9e-7, dentro do TOL.
  - Na 009083 a comparação é com a mensal da 2.24 bruta (a v15_3 já traz o ×1000).

## Arquivos

- `classificacao_p13.csv`: as 54 linhas, com classe, ação e causa.
- `erro_provado_dezembro_proposto_p13.csv`, `efeito_p13.csv`, `validacao_p13.json`.
- `tesouraria_fre_p13.json`: as tabelas de tesouraria dos FRE abertos (014664, 020451, 020931).
- `fontes_p13.json` e `dezembro_x_registro_mensal.csv` (a lista do pedido).
- Scripts: `p13_1_coleta`, `p13_2_tesouraria`, `p13_3_proposta`, `p13_4_classificacao` e `ver` (`.py.txt`).
