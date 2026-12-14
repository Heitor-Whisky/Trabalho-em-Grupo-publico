# E9: medições de leitura (13/12/2026, no PC)

Pedido do coordenador de 13/12/2026, 21:46Z e 23:26Z, resumido em `../PEDIDO_E678.md`. Tudo aqui é só leitura: nada grava em `versionado/live` e nada muda regra. Os scripts estão em `scripts/`, e cada um rodou por `python -m marketdata conferir --esperar --teto 4`. As saídas ficam nesta pasta.

Base: trilha `C:/motor_execucoes/vivo_rodada5` (visões `pit` e `restated`), dados abertos da CVM (ITR/DFP 2011–2026, FRE 2020–2026), COTAHIST 2010–2026 e o registro do master público 693d60bb (`erro_provado.csv`, 830 linhas, e `erro_provado_dezembro.csv`, 18 linhas).

## E9a. Receita trimestral negativa

**O que medi** (`scripts/e9a_receita_negativa.py`, saída `e9a_receita_negativa.csv`). Para cada célula de `revenue_quarter` < 0 da M1, anotei:
- a rota da rodada7 (`formula_round7`);
- o documento lido;
- um documento posterior independente: a coluna PENÚLTIMO do ITR do mesmo trimestre no ano seguinte, ou, para o 4º trimestre, o anual anterior da DFP seguinte menos os 9 meses do ITR 3T seguinte;
- se esse documento confirma o valor, com tolerância de 5%;
- se a célula entra num TTM do painel (`revenue_ttm` em Q, Q+3, Q+6 e Q+9 meses, comparado com a soma dos trimestres).

**Resultado:**

| visão | células | confirma | confirma o sinal negativo, outro valor | desmente | sem documento posterior |
|---|---:|---:|---:|---:|---:|
| PIT | 63 (39 companhias) | 43 | 4 | 10 | 6 |
| reapresentada | 86 (56 companhias) | 80 | 0 | 0 | 6 |

Na visão reapresentada, todas as receitas negativas com documento posterior são confirmadas: são receita negativa de verdade, não artefato da rota.

**Os 10 desmentidos do PIT** são artefatos da rota:
- 7 vêm de `annual_minus_nine_months`: o anual da DFP menos 9 meses do ITR, quando o documento posterior reapresenta um dos dois. Exemplos: Oi (011312) 2020-12, com −4,71 bi contra +3,90 bi, e 2024-12, com −3,25 bi contra +0,65 bi; 003158 2018-12; 016101 2016-12; 020966 2018-12; 008397 2012-12; 020702 2012-12.
- 2 vêm de `reported_checked_against_difference`: 020435 2018-09 e 021393 2012-06.
- 1 é o 025704 1T20, abaixo.

**Confirmam o sinal, com outro valor:** 4 células, 008893 2011-12, 020036 2016-03, 021148 2011-12 e 021342 2015-12. O documento posterior também dá uma receita negativa, mas reapresentada.

**Entrada em TTM:** 62 das 63 células do PIT entram em algum TTM, 61 delas pela soma dos trimestres. Na reapresentada são 85 de 86, 83 pela soma.

O veredito do PR 91 (M1b) leva o trimestre negativo ao TTM reapresentado como "soma_trimestres" em 004863 2013-03, 011991 2025-03 e 018490 2012-06. Nessas três o trimestre negativo é confirmado pelo documento posterior, então a soma está certa.

**025704 1T20 (−1,213 mi, só no PIT).** É artefato, e o mecanismo é este:
- O ITR 2T20 v1 (97787) veio com as colunas trocadas: 49.725 mil como acumulado de seis meses e 50.938 mil como o trimestre. O 1T implícito é 49.725 − 50.938 = −1.213.
- O 1T verdadeiro é +1.213, confirmado pelo comparativo do ITR 1T21.
- O ITR 3T20 implica seis meses de 50.938. Esse número fica dentro dos 5% de `confirm_tolerance` dos dois lados: 1.213 é 2,4% de 49.725, e 1.213 + 50.938 = 52.151 fica tão perto quanto.
- O código testa `FIRST_WRONG` primeiro. Por isso o veredito, de 2020-10-21, saiu `first_quarter_wrong`.
- As versões v2 posteriores (2021-06-02 em diante) dão `next_document_wrong`. O estado fica inconclusivo, e as células conhecidas a partir de 2021-06-02 não são negociadas.
- O −1,213 mi vale para os cortes de 2020-10-21 a 2021-06-01.

**Regra proposta ao pesquisador, igual para todas:** quando o teste do 3º trimestre cabe nos dois lados dentro da tolerância, o veredito é inconclusivo e não `first_quarter_wrong`.

## E9b. Sinal do patrimônio líquido contra a conta 2.03 (2.07 no formato antigo)

**Como comparei** (`scripts/e9b_sinal_pl.py`, `e9b_passo2.py` e `e9b_passo3.py`):
- `equity_total` e `equity_controlling` das duas visões contra o BPP do documento lido;
- coluna ÚLTIMO, consolidado antes do individual;
- controladores = 2.03 menos a linha de não controladores;
- PL da DFP seguinte (PENÚLTIMO), para separar as reapresentações.

Saídas: `e9b_sinal_pl.csv` (87 células, com a causa e a explicação de cada uma), `e9b_sinal_pl_celulas.csv` e `e9b_springer_celulas.csv`.

**Resultado:**

| causa | PIT | reapresentada | o painel está |
|---|---:|---:|---|
| consolidado do formulário zerado; o painel lê o individual | 23 (3 companhias: 018368, 021393, 024929 TIM) | 22 (as mesmas) | certo |
| reapresentado na DFP seguinte; o painel segue o comparativo | — | 26 (13 companhias: 004782, 004863, 007595, 008117, 008605, 011312 Oi, 015458, 019100, 019658, 020702, 020990 Americanas, 022845, 024112 Azul) | certo |
| versão 1 corrigida depois; o PIT guarda a v1, que é o que se sabia | 12 (4 companhias) | — | certo pela data de conhecimento |
| comparativo do primeiro ano zerado | — | 4 (2 companhias) | **errado** |

**Versão 1 corrigida depois:**
- 003336 2011-12, v2 de 2012-11-08;
- 008605 2020-12 e 2021-03, v2 de 2021-08-16;
- 011258 Telebras 2011-12 e 2012-03, v2 de 2012-07-27;
- 016705 2025-12, v2 de 2026-04-16.

Conferi o valor da v1 em `basic_candidate_accounts_v17`.

**O defeito: holdings no primeiro ano.** Na primeira DFP de uma holding nova, a coluna do ano anterior do consolidado vem vazia ou zero. A rota reapresentada lê esse zero como valor.
- 020540 CPFL Renováveis 2010-12: 0 contra 882,6 mi no individual.
- 023140 Smiles 2012-12: 0 contra R$ 100.

Pela regra "Zero conta; vazio usa o fim do exercício" e "Só zero confirmado conta", esse zero não é confirmado: o individual do mesmo documento dá o PL. **Proposta, igual para todas:** um comparativo consolidado zerado, com o individual do mesmo documento diferente de zero, fica NA na reapresentada ou passa ao individual. A escolha é do pesquisador.

**Springer (010960):** 38 células no PIT e 39 na reapresentada, todas positivas e com o mesmo sinal do 2.03. Não há diferença de sinal.

## E9c. Capital subscrito e não integralizado (2020 em diante)

**Como comparei** (`scripts/e9c_subscrito.py`):
- FRE 2020–2026 dos dados abertos (a versão que ficou de cada ano), quadro 17.1: capital subscrito contra integralizado, nas companhias da tabela 2.24;
- a quantidade que a tabela usa no mês da entrega do FRE;
- o capital realizado do balanço (2.03.01).

Saídas: `e9c_subscrito_integralizado.csv` (50 registros, 26 companhias) e `e9c_fre_subscrito_difere_todos.csv` (todas as diferenças, inclusive as que não tocam a tabela).

**Resultado:**
- **A diferença é quase sempre do preenchimento do FRE, não do capital:**
  - 14 registros com a mesma quantidade e valores diferentes;
  - 6 com o subscrito igual ao dobro do integralizado, e 3 com o triplo (ON e PN somadas de novo no total);
  - 2 com integralizado zero.
- **A tabela usa o integralizado em 34 registros,** a mesma quantidade nos dois em 10, e não tem linha em 3.
- **Só a 012572 usa o subscrito,** em 3 registros: 75.823.374 contra 53.585.913 aprovados em 2019-04-26, e 31.822.294 contra 0 em 2022-12-21. Nos dois casos a aprovação, o ato pela regra A, é anterior a todas as linhas que usam a quantidade.
- **Nenhuma linha conta ações cuja homologação seja posterior à linha** (0 casos). Ação subscrita e não integralizada já existe desde o ato, e a regra A não depende do pagamento.


## E9d. 003190, ITR 3T12 e DFP 2012: a hipótese `operand_surviving_version_filed_after_cutoff`

**Mecanismo.** A 003190 é a Rede Energia. Em 21/11/2014 ela reapresentou de uma vez o ITR 3T12, a DFP 2012 e os ITRs de 2013 e do 1T14 (IDs 42813 a 42819, `versoes_substituidas.csv` da trilha). Os dados abertos da CVM só guardam a versão que sobreviveu, então do ITR 3T12 e da DFP 2012 só existem lá as versões de 2014.

As versões originais (ITR 3T12 v1, 23412, de 21/12/2012; DFP 2012 v2, 26437, de 30/04/2013) vêm dos trechos do RAD. Esses trechos têm só as contas de resumo: 1, 2.03, 2.03.09, 3.01, 3.05, 3.11 e 6.01.

Daí o que acontece no motor. Para as contas que só existem na versão de 2014 (caixa, dívida, EBIT do trimestre e as demais), o motor usa o valor de 2014 na observação de 2012 e registra a hipótese `operand_surviving_version_filed_after_cutoff`, com:
- `cutoff_original` 2012-12-21 (ou 2013-04-30);
- `cutoff_deferred` 2014-11-21;
- `not_performed`: `first_version_values_from_RAD_ENET` e `proof_of_availability_before_original_cutoff`.

O `component_documents` fica vazio porque a célula é lida direto da observação. A versão de 2014 aparece só em `hypotheses_json` (`same_reference_documents` e `late_documents`).

**O que medi** (`scripts/e9d_003190.py` e `scripts/e9d_2_versoes.py`). Não rodei o motor de novo: li as células da trilha e os insumos do próprio motor (`basic_candidate_accounts_v17`). Saídas: `e9d_003190_celulas.parquet`, `e9d_resumo_celulas.csv` e `e9d_versoes_original_e_2014.csv`.
- **Células com a hipótese:** 215, todas no PIT. 121 são de 2012-09 e 2012-12. As outras são TTM e variações de 2013 a 2015 que puxam esses trimestres como operando. A visão reapresentada não usa a hipótese.
- **Com `component_documents` vazio:** 101, todas em 2012-09 e 2012-12. Entre elas estão caixa (43,2 mi e 22,6 mi), caixa elegível, dívida, ativo, EBIT e PL.
- **A versão de 2014 não é a original com outra data:** ela reapresentou os números.
  - Nas contas que existem nas duas, 21 de 53 diferem.
  - O PL (2.03) do 3T12 era +123,2 mi no v1 e é −295,6 mi na versão de 2014. O painel PIT tem −289,8 mi.
  - O PL da DFP 2012 era −47,6 mi no v2 original e é −530,9 mi na de 2014. O painel tem −525,1 mi.
  - O prejuízo de 2012 era −665,8 mi e é −1.149,1 mi.
  - A receita de 2011, no comparativo, era 7,78 bi e é 5,35 bi.

**Conclusão.** No PIT, as células de 2012-09 (conhecidas em 21/12/2012) e de 2012-12 (conhecidas em 30/04/2013) carregam números que só foram publicados em 21/11/2014, e o sinal do PL muda. É olhar para a frente. A hipótese está registrada, mas a data de conhecimento da célula não foi adiada para 2014-11-21.

**Proposta ao pesquisador, igual para todas:** célula que depende de `operand_surviving_version_filed_after_cutoff` passa a ter data de conhecimento igual ao `cutoff_deferred`. A alternativa é ficar NA no PIT até essa data quando a versão original tem conta de resumo diferente da tardia. Não medi quantas companhias além da 003190 têm a hipótese.


## E9e. Linhas que contam ações entregues ao mercado depois do preço

**Sinal de entrega** (`scripts/e9e_entrega.py`, saídas `e9e_entrega_depois_do_preco.csv` e `e9e_sem_sinal_b3.csv`). A regra é igual para todas. Os direitos e recibos de subscrição (CODBDI 10, mesma raiz de quatro letras) negociam enquanto as ações novas não chegaram ao pregão. A entrega é o primeiro pregão do papel principal depois do último negócio do direito ou recibo.

Uma linha entra se negócios do mesmo evento começam até o fim do mês e terminam depois do último pregão do mês, que é o do preço. Li só as linhas em que a correção aumenta o valor, isto é, as que contam ações a mais:
- 791 linhas do registro mensal e de dezembro do master;
- as propostas abertas da E7 e da E8.

**Resultado:** 11 linhas com o sinal. Li o motivo de cada uma, para ver se as ações somadas são as do evento cujo direito negociou depois do preço:

| linha | ações que a correção soma | evento com o direito | afetada pela decisão |
|---|---|---|---|
| **023310 CVC 2021-08** (camada `conferencia_q2_20261212`) | 23.757.551 homologadas em 31/08/2021 | recibos CVCB9 até 01/09/2021; entrega em 02/09, depois do preço de 31/08 | **sim**: vale a quantidade antiga, R$ 4.282.847.622,87 (o `antes`) em vez de R$ 4.788.645.883,66 |
| 019569 GOL 2025-06 (decisão da E8) | aumento do Chapter 11 | GOLL2 até 09/07/2025 | sim, já decidido: fica em R$ 455 mi |
| 014320 Usiminas 2016-06 | 39.292.918 PNA homologadas em 03/06/2016 | USIM11 e USIM12 param em 03/06, o dia da homologação da PNA; quem negocia até 19/07 é a USIM9, que acompanha o aumento da ON homologado em 19/07 e não contado na linha (leitura pelos códigos e datas, sem documento da B3 sobre cada código) | não |
| 020702 Viver 2021-09, 2022-09 e 2022-10 | aumentos homologados em 08/07/2021 e 16/09/2022 | VIVR1 negocia sem parar de 06/2021 a 11/2022: é bônus de subscrição, não direito de preferência | não; o sinal não se aplica |
| 021636 Renova 2016-12 e 2017-03 | aumento de 21/06/2016 | RNEW12 e 13 a partir de 27/12/2016, de outro aumento | não |
| 023485 Cosan Logística 2016-06 | 405.856.814 ações anteriores, que o motor deixou fora | RLOG1 (27/06 a 19/07), do aumento aprovado em 22/06/2016, que a linha não conta | não |
| 016101 Gafisa 2026-04 | tesouraria lida em milhares | GFSA1, exercício de bônus homologado em 11/05, que a linha não conta | não |
| 021393 Celgpar 2014-10 | tesouraria (antes zero) | GPAR11 | não; não é emissão |

**Para o registro:** uma linha muda pela decisão "Contar desde a entrega", 023310 2021-08. A proposta é tirar a linha do registro, porque o valor correto é o da tabela.

**Limite do sinal:** 683 linhas não têm o sinal na B3. Ele não serve para elas, e essas linhas não foram conferidas:
- 379 não têm direito nem recibo na B3: subscrição privada sem negociação de direito, opções, capitalização de créditos;
- 235 não têm pregão no mês, porque o preço é carregado;
- 69 não têm raiz de ticker.

A mesma triagem nas propostas da E6 (mensal e dezembro) não acha nenhuma linha com o sinal.


## E9f. GOL de 2025-07 a 2025-10: qual tabela e qual estatuto

**A tabela de cada leitura:**
- A base da rodada (formação A da rodada5) lê `versionado/research/ff3_capitalizacao_unica_20261203/capitalizacao_documental_contemporanea.parquet`. Essa tabela tem a ON da GOL a PN/35, da camada v12.3 `direitos_economicos_classe` 1/35.
- A base inteira do live lê a linha-base do FF3 (`--base-capitalizacao`), que é a 2.24 bruta, e aplica `estruturais.json`. Esse arquivo não tem regra para a GOL. A 1/35 da GOL está entre as regras estruturais que ainda pedem documento (`versionado/audits/capitalizacao_base_inteira_20261208/LEIA_ME.md`).
- O FF3 2.25 parte da 2.24 bruta.

**O estatuto.** O estatuto consolidado na AGE de 30/05/2025, art. 5º §3º, diz:
- c) a PN recebe dividendos 35 vezes os da ON;
- a), b) e d) também dão 35 vezes os direitos da ON;
- o capital é de 2.863.682.500 ON e 338.594.335 PN.

Documento: IPE 1385204&909916&1, sha256 `88a181acbc7e1baa8e7896350d07d095931b6677991221d328470cbd0b91be63`, em `C:/motor_execucoes/provas_e678_20261213/BR_CVM_019569/estatuto_20250530`.

**O `depois` nas duas leituras** (`e9f_gol_duas_leituras.csv`), com a quantidade antiga de 2025-07 a 10, pela decisão "Contar desde a entrega":

| leitura | antes 2025-07 | 2025-07 | 2025-08 | 2025-09 | 2025-10 |
|---|---:|---:|---:|---:|---:|
| ON a PN/35 (v15.3 e capunica) | 2,75 mi | 7,88 bi | 6,16 bi | 6,85 bi | 6,13 bi |
| ON ao preço da linha (2.24 bruta) | 21,0 mi | 60,0 bi | 46,9 bi | 52,2 bi | 46,7 bi |

Cada leitura casa com o 2025-11 da própria tabela: 6,21 bi e 47,3 bi. A 2025-06 fica como está (R$ 455 mi), pela decisão do pesquisador.

**O que falta decidir:** antes de registrar a GOL de 2025-07 a 10, é preciso escolher a leitura da ON. A 1/35 tem agora documento, o estatuto de 30/05/2025, mas a regra estrutural da GOL ainda não está em `estruturais.json`. Pelo pedido, não registro a GOL antes disso.
