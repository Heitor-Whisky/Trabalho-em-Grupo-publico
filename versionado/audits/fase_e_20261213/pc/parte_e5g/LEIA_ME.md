# E5g: a posição superada depois dos ajustes de evento, de escala, de classe copiada e de versão

Esta parte continua a E5f e só mede; não propõe nenhuma linha. O código é o master do público em 330aabc, com `marketdata/live/tesouraria_registro.py`, e o script é `scripts/e5g_medir.py`.

Medi três tabelas: a v15.3 contemporânea, a 2.24 bruta e a 2.25 definitiva. A FF3 2.25 terminou às 06:38, e usei `C:/motor_execucoes/ff3_pacote_v2_25/dados/capitalizacao_documental.parquet`, só para leitura.

## O que mudou em relação à E5f

Antes de chamar `tr.posicao_superada`, cada posição datada passa por quatro ajustes.

1. **Fator de evento.** A fonte é `eventos_composicao.parquet` da própria cadeia FF3 da tabela: a 2.24 para a v15.3 e a 2.24, a 2.25 para a 2.25. Usei esse arquivo porque é a razão composta por companhia, classe e data ex que a cadeia aplica. A pasta da v15.3 não tem tabela de eventos própria.
   - A posição recebe o produto das razões com data ex depois da data da posição e até a data a da linha. Para a PN, valem os eventos da PN, ou da PNA/PNB quando a companhia não tem evento PN.
   - **Conferência da fonte.** Nas linhas cujo documento de tesouraria é um ITR/DFP com composição, a quantidade da composição × escala × fator(referência → a) reproduz a tesouraria da tabela. Na v15.3, isso vale em 8.827 casos com escala 1 e em 4.413 com escala 1.000, ou seja, 13.240 de 13.278 (99,7%). Na 2.24 são 13.425 de 13.463 e na 2.25, 13.385 de 13.423. Os casos que sobram estão em `saidas/consistencia_fatores_diferencas.csv`.
   - A razão emitidas/capital não foi necessária.
2. **Escala da composição.** Encontrei isso na conferência acima. A composição dos dados abertos vem em milhares em cerca de um terço dos documentos (1.470 de 4.411 na v15.3), e a tabela converte (`escala_x1000`).
   - A escala de cada documento é a que a própria tabela usou para ele. Um documento que nenhuma linha usa herda a escala do documento mais próximo no tempo, da mesma companhia e classe.
   - Sem isso, uma posição de composição em milhares pareceria uma tesouraria mil vezes menor. A E5c, a E5e e a E5f usaram a composição sem escala; isso afetou só as posições de composição, que lá eram 25 / 8 classes.
3. **Base de ações da posição.** O documento pode trazer a posição em duas bases:
   - nas ações da data da posição. No caso A, o FRE de 2015 traz 2013 em ações de antes do grupamento;
   - nas ações da entrega. No caso D, o FRE entregue depois do grupamento de 2016 traz 2015 já agrupado.

   Medi as duas hipóteses, e a posição só supera se superar nas duas. Travariam só pela base da data 13 classes, e só pela base da entrega 72 (iguais nas três tabelas).
4. **Classe copiada e versão superada.**
   - **Classe copiada.** É a posição de composição com tesouraria ON = PN e capital ON = PN, numa companhia com uma classe só negociada, isto é, só uma classe tem cotação própria (`p_k`) na tabela. Ela foi descartada: 5 posições em cada tabela, da IMC.
   - Não usei q_k > 0 para contar as classes negociadas, porque a própria cópia põe quantidade na PN da IMC em 2026-08 na v15.3.
   - **Versão superada da posição.** Da mesma data vale a última versão entregue até a data a. No caso A, o FRE RAD 39913 v5 trazia 0 em 2013-12-31, e a 43483 v13 voltou a 2.827.206. A função `posicao_superada` sozinha trava pela mais recente que difere, mesmo quando uma versão posterior concorda com a tabela. Isso respondia por 36 classes em cada tabela.

## Resultado

| | v15.3 | 2.24 bruta | 2.25 definitiva |
|---|---:|---:|---:|
| linhas travadas na E5f, com o mesmo código | 1.574 | 1.560 | 1.618 |
| **caem com os ajustes** | **102** | **100** | **100** |
| **linhas travadas depois dos ajustes** | **1.472** | **1.460** | **1.518** |
| companhias | 99 | 95 | 96 |
| linhas novas (não travavam na E5f) | 0 | 0 | 0 |
| efeito < 0,1% | 533 | 568 | 595 |
| efeito 0,1–1% | 563 | 507 | 513 |
| efeito 1–5% | 270 | 267 | 294 |
| efeito > 5% | 60 (9 companhias) | 60 (9) | 50 (10) |
| sem efeito calculado (fora do valor) | 46 | 58 | 66 |
| linhas que já têm linha de tesouraria no registro | 66 | 66 | 67 |
| fonte da posição: RAD / composição (classes) | 1.583 / 17 | 1.583 / 3 | 1.653 / 3 |
| classes com fator de evento ≠ 1 | 130 | 130 | 130 |

**Por ano.** As travas ficam em 2011–2020 e em 2026. Na v15.3: 155, 159, 130, 122, 189, 126, 158, 179, 181, 58 e 15 em 2026. De 2021 a 2025 não há nenhuma. Na 2.25, 2011 e 2012 têm mais linhas (184 e 180).

**2.25 contra 2.24.** Das 1.460 linhas travadas na 2.24, a 2.25 não resolve nenhuma: as 1.460 estão no mesmo mês da 2.25 e continuam travadas. A 2.25 tem 58 linhas novas travadas, sobretudo em 2011–2012.

**Regra da T2.** A regra é: a posição mais recente entregue até a data a, ajustada como acima, troca a tesouraria da linha se difere dela por mais de 0,5%. O número de linhas trocadas coincide com o de linhas travadas: com os ajustes, a trava e a troca são a mesma coisa.

| | v15.3 | 2.24 bruta | 2.25 |
|---|---:|---:|---:|
| linhas com a tesouraria trocada | 1.472 | 1.460 | 1.518 |
| companhias | 99 | 95 | 96 |
| efeito agregado no me_documental | −R$ 2,91 bi | −R$ 6,22 bi | −R$ 6,92 bi |
| me_documental dessas linhas | R$ 6.438 bi | R$ 7.867 bi | R$ 8.200 bi |
| efeito agregado em % | −0,045% | −0,079% | −0,084% |
| efeito médio por linha, em módulo | 1,25% | 1,24% | 1,20% |
| linhas com efeito > 5% | 60 | 60 | 50 |

## Casos relidos no documento

O script é `scripts/e5g_casos_a_mao.py` e a saída `saidas/casos_a_mao_e5g.json`. Ele lê o trecho do RAD (movimentação, capital, eventos) e a linha da composição no zip da CVM.

**A (006173).** O FRE da companhia tem versões que se contradizem:

- o FRE 2014 v2/v5 (RAD 39217, 39913, entregue em jul/2014) traz o cancelamento de toda a tesouraria em 2013: saldo final 0 nas duas classes;
- as versões v8 a v17 (41085 … 45306, de ago/2014 a mar/2015) desfazem isso: saldo final 2.827.206 ON e 9.608.901 PN;
- em 2015-01, a tabela divide por 11 por causa do grupamento com data ex em 20/01/2015 (eventos da cadeia: GRUPAMENTO 0,090909, aprovado em 19/12/2014). O FRE v17 tem capital de 8.439.322 ON depois do grupamento e continua com a tesouraria de 2013 em ações antigas.

Com os ajustes, as linhas de ago/2014 a abr/2015 não travam mais. Continuam travadas:

- 2014-06/07, enquanto a última versão entregue dizia 0;
- de 2015-05 em diante, porque o FRE 2015 (48174, 48700) traz 0 em 2014-12-31, e a tabela continua no ITR de 2013-09-30.

Essas são travas do documento, não artefatos.

**D (020710): de onde vem o 5.** É o GRUPAMENTO de 5 para 1 com data ex em 02/06/2016, aprovado em 28/04/2016, fonte B3 nos eventos da cadeia (razão 0,2).

- O FRE RAD 57251 v1, entregue em 31/05/2016 (antes da data ex), traz 6.093.861 de 2013 a 2015, com capital de 91.711.620 ON.
- O FRE RAD 57685 v3, entregue em 14/06/2016 (depois da data ex), reapresenta a mesma história já agrupada: 1.218.772 e capital de 18.342.324 (= 91.711.620 / 5).

A tabela está certa: 6.093.861 / 5 = 1.218.772,2. Na E5f eu tinha concluído que o fator da tabela estava errado, e corrijo aqui: a E5f não tinha o evento. Com os ajustes, D não trava mais. Na hipótese da base da data, a v3 seria agrupada duas vezes; por isso exijo as duas hipóteses.

**E (IMC 023574).** A composição dos ITR/DFP da IMC traz a PN copiada da ON:

- DFP 2025: capital 2.863.695.300 e tesouraria 9.265.000 nas duas classes;
- ITR 1T26: capital 2.866.765.400 nas duas;
- ITR 2T26 e 3T26: capital ON 28.667.654.000, que é 10 vezes o da PN, outro erro do dado.

A IMC só tem ON. As 5 posições copiadas foram descartadas, e a trava PN do caso inverso caiu.

Continua uma trava ON em 2026-05..07. A tabela usa o DFP 2025 (ON 9.265.000), mas o ITR 1T26, entregue em 14/05/2026, traz ON 0. Ou a tesouraria foi cancelada no 1T26 (o capital subiu 3.070.100 ações), ou o 1T26 também está errado. A trava vale, e o valor pede leitura.

**Cinco casos novos dentre os maiores que restam.** Todos foram lidos na movimentação do FRE do RAD:

| caso | linha | tabela usa | o documento mostra | leitura |
|---|---|---|---|---|
| F 014460 | 2013-06 ON, −26,8% | ITR 22389 (2012-09-30): 5.453.000 | FRE RAD 29289 v3: saldo inicial de 2012 = 123.362.976, saldo final de 2012 = 115.579.128. Mas o saldo final de 2011 no mesmo FRE é 12.336.297, 10 vezes menor que o inicial de 2012. Capital de 416.658.829 ON. | trava legítima, valor incerto: o FRE é inconsistente consigo mesmo, com um salto de 10 vezes entre 2011 e 2012 sem movimento. Não se troca sem ler o ITR e o DFP de 2012 |
| G 011312 | 2016-06 ON, −18,4% | DFP 45350 (2014-12-31): 8.425.000 | FRE RAD 57877 v5, 2015: saldo inicial de 8.425.069, aquisição de 139.856.935, saldo final de 148.282.004. Capital de 668.033.661 ON. | **verdadeira**: uma recompra grande em 2015, e a tabela ainda usa o DFP de 2014 em 2016-06 |
| H 020575 | 2011-07 ON, −9,9% | FRE 5472 (2009-12-31): 43.990.100 | FRE RAD 10174 v3, 2010: saldo inicial de 43.990.100, aquisição de 44.740.500, saldo final de 88.730.600 | **verdadeira**: recompra em 2010 |
| I 014320 | 2011-05 ON e PN, −0,15% (PN fora do valor) | FRE 8657 (tes_ref 2010-09-28): ON 1.263.334, PN 12.030.178 | FRE RAD 8657 v1, 2010: "aquisição" igual ao saldo inicial (ON +1.263.327, PN +12.030.178), saldo final de 2.526.654 e 24.060.356. Os eventos da cadeia têm um DESDOBRAMENTO 2:1 com data ex em 28/09/2010. | **verdadeira, defeito da tabela na fronteira do evento**: a tes_ref cai no dia da data ex e a tabela não aplica o desdobramento. O FRE registra o desdobramento como aquisição e confirma a quantidade em ações novas |
| J 017892 | 2015-05 ON e PN, sem efeito calculado | FRE 46296 (2013-12-31): ON 128.337, PN 513.348 | FRE RAD 47850 v1, 2014: ON 128.337 + 1.099.412 = 1.227.749; PN 513.348 + 4.397.648 = 4.910.996 | **verdadeira**: recompra em 2014 |

**B e C da E5f.**

- **B (020451)** continua travado em 2017-06..2018-04 com +52%; não há evento nos eventos da cadeia.
- **C (016101) caiu e corrijo a E5f.** Nos eventos da cadeia há um GRUPAMENTO com data ex em 23/03/2017 e razão 0,074167 (data ex estimada pelo FRE). 14.160.532 × 0,074167 = 1.050.240, igual aos 1.050.300 da tabela.
  - O FRE de 2017 traz o capital de 44.500.405 ON já agrupado, mas a movimentação de 2016 está em ações de antes do grupamento: 14 milhões seriam 32% do capital.
  - Só a hipótese da base da entrega travaria, e por isso não trava.
  - A trava de C em 2019-05 (−7,0%) é outra: FRE RAD 84620 com 3.943.420 em 2018-12-31, contra 872.000 no ITR de 2018-09-30. Não a li à mão.
- **Saldo de E5f.** Dos cinco casos da E5f, três eram artefatos de evento ou de cópia (A em 2015-01..04, C e D) e um era classe copiada (E PN). Só B era posição velha de verdade.

## Leitura

- **Ajustes.** Os ajustes de evento, escala, classe copiada e versão derrubam cerca de 100 das ~1.570 linhas da E5f. O grosso continua.
- **O que fica.** É quase todo de 2011–2020: a tabela usa a tesouraria de um ITR/DFP ou FRE velho, quando um FRE posterior (anual, do RAD) já trazia outra posição. A mediana é de 530 dias entre a referência e a entrega.
- **Quem tem razão nos casos lidos.** Nos casos grandes que li, o FRE posterior tem razão (G, H, J e B), e em I a tabela erra na fronteira do evento. As exceções são duas:
  - quando o próprio FRE é inconsistente (F);
  - quando versões do FRE se contradizem (A).
- **O módulo.** `tr.posicao_superada` deveria comparar só a última versão de cada data e levar a posição para a base de ações da linha. Sem isso, trava por versão superada e por evento.
- **A composição dos dados abertos.** Ela precisa da escala de milhares que a tabela já aplica.

## Como rodou

Cada passo rodou por `python -m marketdata conferir --esperar --teto 4`, o vigia de memória, um de cada vez; o registro está em `log_rodadas.txt`.

- A medição final levou 73 s, com pico de 0,38 GB.
- As rodadas anteriores do mesmo script, com os ajustes sendo acrescentados (escala, base, versão), estão no mesmo log.
- Os casos à mão rodaram com `python -I`, só leitura.

Não baixei nem apaguei nada.
