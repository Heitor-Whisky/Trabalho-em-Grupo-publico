# E6: quantidade de ações, provas soltas (13/12/2026, no PC)

Pedido em `../PEDIDO_E678.md`, itens 1 a 5. São provas de linha, e nada muda regra. Cada linha termina com documento, seja prova ou desmentido, ou fica NA com causa.

**Entradas:**
- lotes 1 a 5 da Q2, do branch privado `claude/project-thread-8p7x8w` (303a3d0d), em `data/audits/conferencia_20261209/pc/parte_q2`;
- triagem do caso inverso (`C:/motor_execucoes/pendencias_quantidade_20261211/saida/q1_5/regra_a_inverso_triagem.csv`);
- FRE 2010–2026 dos dados abertos (`C:/motor_execucoes/fre_capital_20261207`);
- índice do IPE;
- COTAHIST 2010–2026;
- as tabelas v15.3 e 2.24 bruta;
- o registro do master 693d60bb.

**Regras:**
- Downloads novos em `C:/motor_execucoes/provas_e678_20261213`, com sha256 em `registro_downloads_e6.txt`.
- Scripts em `scripts/`, rodados por `python -m marketdata conferir --esperar --teto 4`.
- Camada das propostas: `conferencia_e6_20261213`. A data da prova é a do último documento citado, no campo "entregue em".

## Item 1. As 32 linhas multiclasse do caso inverso

São 32 linhas da Q2 em que a ata prova o ato, mas a linha tem mais de uma classe. A classe das ações emitidas vem do quadro 17.2 do FRE (dados abertos, `capital_social_aumento`): a linha do aumento com a mesma data de deliberação e o mesmo total (`scripts/e6_1_multiclasse.py`, saída `e6_1_multiclasse.csv`).

**Fórmula:** `depois` = valor da linha + Σ (emitidas da classe × preço da classe na linha). O preço é `p_<classe>` ou, se faltar, o implícito, quando a linha tem só ON e uma PN.

**Proposta** só onde as duas tabelas dão o mesmo `antes` e o mesmo `depois`, como na Q2.

**Resultado:**
- **8 propostas mensais** (`e6_1_erro_provado.csv`):

| linha | emitidas (17.2) | efeito |
|---|---|---:|
| 007595, 2022-09 e 2022-10 | 3.572.252 ON | +2,1% |
| 012190 Bombril, 2020-04 | 117.615.317 ON e 88.829.873 PN | +382% |
| 019305 Biomm, 2014-01 | 13.488.488 ON | +78% |
| 020648, 2021-07 a 2021-10 | 58.574.184 ON | +602% a +604% |

- **23 ficam NA com causa:** PN emitida, e a linha separa PNA e PNB (A&T 011975, J.B. Duarte 012319, 016861, RNEW 021636). O 17.2 só diz "preferenciais", sem a classe.
- **1 sem proposta:** TAESA 020257 2012-07, porque a 2.24 bruta não tem o preço de cada classe e as tabelas diferem.

**Os dois efeitos grandes** vêm de ata conferida na Q2:
- Bombril: capitalização de créditos homologada em 27/04/2020, de 54.064.589 para 260.509.779 ações.
- 020648: 9.680.746 → 68.254.930 ações em 05/07/2021.

Nenhuma das duas tem direito ou recibo na B3, então a triagem da entrega (E9e) não as alcança. Se as ações novas só chegaram ao pregão depois do fim do mês, a decisão "Contar desde a entrega" as tiraria. Isso pede o aviso de entrega de cada uma.


## Item 2. Aumentos sem documento do ato: o quadro 17.1 do FRE

São os eventos da triagem sem o ato na Q2. A triagem tem 518 eventos: 132 com o ato na Q2 e 388 aqui. São os 21 sem documento e os 361 sem prova da Q2, mais 6 que a triagem tem e a Q2 não contou.

O documento novo é o quadro 17.1 do FRE (`capital_social`), que dá, para cada capital subscrito ou integralizado, a data da aprovação e a quantidade (`scripts/e6_2_fre.py`).

**O mesmo teste estrito, igual para todas:**
- **O mesmo aumento:** dois registros do 17.1 cuja diferença de quantidade é exatamente o número de emitidas do 17.2, com tolerância de 1 ação.
- **A data do ato:** a do registro de depois, que tem de ser posterior à deliberação. Se o FRE dá a própria data da deliberação, não separa o ato da deliberação, e o evento fica sem prova.
- **O par antes e depois:** as duas quantidades. A linha é provada se o fim do mês é igual ou posterior ao ato e a quantidade da linha é o "antes", com 0,1% de tolerância.

**Calibração** (`scripts/e6_2b_calibrar.py`, `e6_2b_calibracao.csv`). Apliquei o mesmo teste aos 132 eventos cuja ata a Q2 leu. 64 têm o par no 17.1.
- Quando a data do 17.1 é posterior à deliberação (25 casos), ela é igual à da ata em 23 e posterior em 2. Nunca é anterior. Usar essa data não conta ação antes do ato.
- Quando a data do 17.1 é a da deliberação (39 casos), ela é anterior à ata em 8. É por isso que esses casos ficam sem prova.

**Resultado** (`e6_2_eventos.csv` e `e6_2_linhas.csv`):

| eventos | n |
|---|---:|
| com o ato no 17.1 | 64 |
| sem prova: o 17.1 dá a data da deliberação | 87 |
| sem prova: nenhum par do 17.1 com a diferença exata | 237 |

| linhas dos 64 eventos | n |
|---|---:|
| provadas | 86 (21 companhias) |
| antes do ato | 93 |
| a linha não tem o "antes" do FRE | 73 |
| mais de uma classe, sem a classe da PN | 21 |
| já no registro | 18 |

**Propostas:**
- 85 mensais e 1 de dezembro (`e6_2_erro_provado.csv`, `e6_2_erro_provado_dezembro.csv`): 014605 2016-12, de R$ 1,686 bi para R$ 2,107 bi.
- A mediana do efeito é +9,7%, e o mínimo é +1,06%.
- **O maior é a 020060 2015-03, com +2.880%:** 157.604.619 → 4.696.917.000 ações, aprovação de 31/03/2015 no FRE 2014 v10, ao preço de R$ 0,04 da linha. O número é do documento, mas é o caso que mais pede um olhar do pesquisador.

**Limite:** os FREs de 2024 em diante dos dados abertos não trazem o 17.2. Eventos desses anos só entram pelo 17.1, sem a classe das emitidas.


## Item 3. Units

**O registro já mudou desde o pedido.** O master tem, em `composicao_units.json`, as seis units que a P10 deixou sem composição: VVAR11, CPLE11, TAEE11, KROT11, ABRE11 e STBP11, todas pela conferência Q1. Ficam pendentes:
- a CTAX11, na curadoria;
- a KROT11, registrada sem conferência pelos preços.

**Conferi as composições do registro pelos estatutos do IPE.** É uma leitura independente da do FRE. Todos os arquivos estão na pasta dos downloads, com sha256 no registro:

| unit | estatuto (IPE, entrega) | composição | igual ao registro |
|---|---|---|---|
| VVAR11 | 397082 (2013-10-15), art. 7º §1º; e 450970 (2014-12-29) | 1 ON + 2 PN | sim |
| CPLE11 | 841461 (2021-03-11), art. 105 | 1 ON + 4 PNB | sim |
| TAEE11 | 351558 (2012-09-17), art. 44 §1º | 1 ON + 2 PN | sim |
| KROT11 | 305391 (2011-09-21), art. 8º §1º | 1 ON + 6 PN | sim |
| ABRE11 | 298880 (2011-07-25) e 358563 (2012-11-27), art. 51 §1º; PDF escaneado, lido por imagem | 1 ON + 2 PN | sim |
| STBP11 | 267111 (2010-11-26), art. 55 §1º | 1 ON + 4 PN | sim |
| CTAX11 | 373542 (2013-04-02) e 471204 (2015-05-12), art. "Units" §2º | 1 ON + 4 PN nos dois | sim |

O estatuto da TAEE de 2012-06-01 (339714) é escaneado e não o li. O registro já usa a entrega de 2012-05-28 por outro documento.

**CTAX11: a composição não mudou.** O estatuto de 12/05/2015 repete 1 ON + 4 PN e a regra de manter a proporção em aumentos e grupamentos. O desvio de 2015 e 2016 não vem de composição (`scripts/e6_3_units_precos.py`, saída `e6_3_units_precos.csv`):

| ano | pregões com os três papéis | desvio mediano (ON + 4 PN)/unit − 1 | parte da unit no volume do emissor |
|---|---:|---:|---:|
| 2013 | 131 | −1,1% | 48% |
| 2014 | 80 | −0,5% | 95% |
| 2015 | 69 | +4,3% | 97% |
| 2016 | 74 | +5,0% | 35% (a unit acabou em 20/04/2016) |

Em 2015, 97% do volume é da unit, e as classes avulsas negociam a um prêmio estável de 4% a 5% sobre a unit. É um efeito de mercado, não de leitura.

Pela regra do registro, a conferência pelos preços reprova acima de 2%, e por isso a CTAX11 fica na curadoria. **Para o pesquisador:** a composição tem dois documentos, de 2013 e de 2015. A escolha é entre manter a CTAX11 fora, como hoje, ou aceitar a composição documentada quando o desvio é estável e o documento repete a composição no período. Seria uma regra igual para todas, por exemplo: o controle pelos preços só reprova se o desvio mudar de sinal ou se outro documento der outra composição.

**KROT11:**
- o estatuto de 21/09/2011 confirma 1 ON + 6 PN;
- só 10 pregões de 2012 têm os três papéis, contra o mínimo de 20 do registro;
- a KROT4 negociou R$ 95 mil no ano inteiro, em 22 pregões. O preço dela é velho: o desvio vai de +1% em março a −29% em junho;
- não há conferência pelos preços possível, e a composição fica pelo documento, como o registro já está.

**As 5 linhas da KROT na trava** (017973, 2012-05 a 09) e as 10 da RNEW11 de 2016-17 já foram tratadas na E7:
- a 2012-09 tem erro provado pela nota 28 do ITR 3T12;
- a 2012-06 tem diferença abaixo de 0,01%;
- 2012-05, 07 e 08 ficam com a quantidade reconstruída, sem documento no fim do mês;
- as 10 linhas da RNEW não estão na trava, porque as 15 linhas da RNEW na trava já estão no registro.

## Item 4. Biomm (019305) 2016-12, dezembro_formacao

**Mecanismo.** O CA de 23/03/2017 aprovou um aumento de 4.481.455 ON por subscrição particular. O mesmo CA homologou o aumento em 12/06/2017 (IPE 568141).

Pela regra A, a ação conta desde o ato que a homologa. Em 31/12/2016, portanto, havia 30.827.321 ON. Esse é o capital integralizado de 30/01/2014 no quadro 17.1 do FRE 2016 v2, e é a quantidade da linha mensal do mesmo mês.

**A linha de dezembro de 2016 da formação está errada.** Ela usa 35.308.776 ON, do FRE 2017 v1 (ID 66540, entregue em 31/05/2017), que já soma o aumento. Conta ações antes da própria deliberação.

**Proposta** (`scripts/e6_4_biomm.py`, `erro_provado_dezembro_proposto_e6.csv`):

| | |
|---|---|
| antes | R$ 227.741.605,20 |
| depois | 30.827.321 × R$ 6,45 = R$ 198.836.220,45 |
| variação | −12,69% |
| tabelas | v15.3 e 2.24 bruta, idênticas |

A linha mensal de 2017-05 já está no registro (Q1), pelo mesmo ato.

## Item 5. Americel (016195) 2010-12

**Quantidade: documentada.**
- O FRE 2010 (ID 3763, entregue em 10/12/2010) dá 21.054.003.010 ON, 177.381.127 PNA e 132.689.911 PNB. A linha mensal usa esses números.
- A linha de dezembro usa a DFP em milhares, com as PN divididas por estimativa. A diferença é menor que 0,0001% e fica abaixo do corte de 0,01%, sem proposta.

**Preço: documentado, mas é o de um lote.**
- A ON carrega R$ 19,79, o último negócio da AMCE3 em 04/11/2010 na COTAHIST: 6 negócios, 1.000 ações, R$ 19.790.
- Em 2010 inteiro a AMCE3 negociou R$ 264,7 mil em 32 pregões, contra um valor de mercado da linha de R$ 422,8 bi.
- As PNA e PNB não têm série nem negócio de 2010 a 2012.

**Conclusão: fica NA com causa.** O caso é `liquidez_giro`: giro de 0,00006%, abaixo do mínimo de 0,001%, com as classes PN sem preço. Não há documento de preço de mercado para as PN, e o preço da ON é o de um lote quase sem circulação, não o da companhia. A quantidade está certa e não há valor a propor.

## Validação

Script `scripts/e6_5_juntar_validar.py`, saída `validacao_e6.json`. Os leitores do master são `validar_erro_provado` e `ler_erro_provado`.

| | mensal | dezembro |
|---|---:|---:|
| propostas | 93 (item 1: 8, item 2: 85), 24 companhias | 2 (item 2: 1, item 4: 1) |
| abaixo de 0,01% | 0 | 0 |
| sozinhas | passam | passam |
| já no registro | 0 | 0 |
| somadas ao registro | passam (923) | passam (20) |
| somadas ao registro e às propostas abertas da E7 e E8 | passam (1.005) | passam (27) |

`linhas_e6.csv` (`scripts/e6_6_linhas.py`) junta, uma linha por linha da tabela, os itens 1 (32), 2 (291), 4 (1) e 5 (2): são 326 linhas, com a situação de cada uma e a marca das 95 que viraram proposta. O item 3 não tem linha, porque as composições das units conferem com os estatutos.

Triagem da entrega (E9e) nas propostas da E6: nenhuma linha com direito ou recibo negociado depois do preço. 54 linhas ficam sem o sinal: 36 sem direito ou recibo na B3 e 18 sem pregão no mês.

