# T1: as linhas paradas pela tesouraria em escala trocada, conferidas documento a documento

Pedido do coordenador, 11/12/2026, tópico "Provar as 669 linhas da tesouraria".

**Como rodou:**
- Só leitura. Cada passo rodou pelo `python -m marketdata conferir --esperar --teto 4`, depois do fim da rodada5. O pico de memória foi de 1,34 GB (`conferencias_t1.jsonl`).
- Não houve download. Nada foi gravado em `data/live`.
- **Código:** o master público e1ca0abb, num worktree destacado em `C:/motor_execucoes/conferencia_t1_20261211/codigo`. O registro e as regras são os de `data/live/capitalizacao` desse commit:
  - 444 linhas de erro provado, das quais 104 tratam da tesouraria;
  - nenhuma tesouraria_conferida.
- **Tabelas:** as mesmas da P16, a v15.3 contemporânea e a 2.24 bruta.

## O mecanismo, em português simples

**Ações em tesouraria** são ações que a própria companhia recomprou. Elas não estão em circulação, por isso saem da quantidade que entra no valor de mercado.

**Onde está o risco.** No ITR, a composição do capital traz numa mesma linha as ações emitidas e as em tesouraria. Muitas companhias digitam os dois números em milhares. Se uma digita as emitidas em milhares e a tesouraria em unidades (ou o contrário), a leitura multiplica as duas por 1.000. Com isso, a tesouraria fica mil vezes maior do que é, e a quantidade em circulação, menor.

**O que o controle faz** (`tesouraria_escala_suspeita`): aponta o documento cuja tesouraria passa de 2% das emitidas e fica cerca de 1.000 vezes acima da do vizinho de outra grandeza.

**O problema do controle:** uma recompra de verdade, de 24 mil para 5 milhões de ações, tem a mesma cara.

## 1. A lista refeita com o master

O master reproduz a lista da P16 exatamente (`passos_<tabela>_tesouraria_escala_master.csv`):

| tabela | linhas suspeitas | resolvidas pelo master | ainda param | documentos | companhias |
|---|---:|---:|---:|---:|---:|
| v15.3 | 682 | 13 | 669 | 146 | 28 |
| 2.24 bruta | 689 | 13 | 676 | 153 | 28 |

A união dá 153 documentos e 160 pares documento-classe (`docs_pendentes.csv`).

## 2. As três provas (regra igual para todos, `t1_1_provas.py.txt` e `t1_1b_fre_digitos.py.txt`)

**A fração** é tesouraria / emitidas, a da tabela. A alternativa é a mesma fração dividida por 1.000. "Mesma grandeza" quer dizer entre 0,2 e 5 vezes.

**(1) Composição do capital nos CSVs da CVM:**
- Fontes: ITR e DFP de 2010 a 2019 em `trava_provas_20261210/baixados`; de 2020 a 2026, a safra 20261207.
- Compara a fração da tabela com a fração crua (tesouraria / capital da mesma linha, que não depende da unidade) de cada outro ITR/DFP da companhia, a até 366 dias.
- Sustenta como está: algum vizinho na mesma grandeza e nenhum na alternativa.
- Sustenta a alternativa:
  - algum vizinho na alternativa e nenhum na mesma grandeza;
  - ou a fração passa de 1;
  - ou a linha do próprio documento no CSV, lida sem fator, dá a fração alternativa.
- As duas coisas juntas são conflito, que não conta para nenhum lado.
- A linha do próprio documento foi achada em 128 dos 149 documentos ITR/DFP, 119 deles na mesma versão.

**(2) Balanço (BPP):**
- A linha é a do último exercício, no documento e na versão do documento: individual e, sem ele, consolidado.
- O valor é a soma das contas 2.03* com "tesouraria" no nome, as de nível mais alto, convertido para R$ pela ESCALA_MOEDA.
- O custo médio é o valor dividido pela tesouraria de todas as classes do documento. Ele é calculado como está e com as classes suspeitas divididas por 1.000.
- A faixa de preço é a das séries da B3 das classes com tesouraria, nos 5 anos até a referência:
  - as séries vêm do `mapa_series` da liquidez da classe, só as aceitas;
  - o preço é PREULT / FATCOT, lido da COTAHIST bruta;
  - a faixa vai do mínimo / 3 ao máximo × 3.
- Sustenta quando só um dos dois custos cai dentro da faixa.
- Achado de passagem: das 53 séries, só a CEGRACNOR tem FATCOT diferente de 1 (1.000).

**(3) FRE:**
- Decide a movimentação dos valores mantidos em tesouraria das versões coletadas do RAD (`fre_versoes_rad_20261207/trechos`). É o saldo final no fim de cada exercício, dividido pelo capital da classe lido no mesmo trecho.
- Só valem versões entregues a até 366 dias da entrega do documento, com posição a até 366 dias da referência da tesouraria.
- Vale a observação decisiva de data mais próxima. Se duas na mesma distância discordam, é conflito.

**Duas correções feitas depois do passo 1** (o passo 1 está em `*_passo1.csv`):
- **A posição acionária dos dados abertos não decide.** Ela não tem data de posição.
  - Petrobras (009512): o FRE 2024 v26 dá 72.909 PN em tesouraria. O ITR 1T24 dá 134.986.509, em pleno programa de recompra.
  - Eletrobras (002437): o FRE 2023 v28 dá 4.361 PNB, antes da recompra.
  - Na posição acionária, várias companhias também repetem os dígitos do ITR em milhares (016616: 12.206 no ITR, em mil, e 12.206 no FRE). Ela ficou nas observações como `complementar_*`.
- **No documento FRE, a referência da posição é a data da tesouraria que a tabela usa (tes_ref), não a entrega.**
  - Caso 008753: o FRE 7355 tem tesouraria de 2009-12-31.
  - O RAD 8318 dá 235.517 PN em 2009-12-31, compradas a R$ 23,96 com a ação a cerca de R$ 26. A escala está certa.
  - Em 2010 essas ações foram canceladas, e o saldo de 2010-12-31 é 500.

**Veredito:**
- **certa:** alguma prova sustenta como está e nenhuma sustenta a divisão.
- **escala_trocada:** o contrário.
- **outra_causa:**
  - tesouraria igual às emitidas, até 0,5%;
  - ou posição superada, quando a escala está certa mas uma posição datada posterior do RAD já está na outra grandeza.
- **sem_prova:** conflito entre as provas, ou nenhuma evidência.

## 3. Resultado (`contagem_vereditos_t1.csv`, `provas_documentos.csv`)

Linhas mensais que paravam:

| veredito | v15.3 linhas | docs | 2.24 bruta linhas | docs |
|---|---:|---:|---:|---:|
| certa | 464 | 129 | 471 | 136 |
| escala_trocada | 17 | 5 | 17 | 5 |
| outra_causa | 108 | 4 | 108 | 4 |
| sem_prova | 80 | 8 | 80 | 8 |
| **total** | **669** | **146** | **676** | **153** |

**A força da prova nas certas** (v15.3; na 2.24 bruta, só a composição muda: +3 e +4 linhas):

| sustentam | linhas | docs |
|---|---:|---:|
| composição + balanço + FRE | 70 | 25 |
| composição + balanço | 102 | 33 |
| balanço + FRE | 68 | 13 |
| composição + FRE | 5 | 3 |
| só balanço | 16 | 5 |
| só FRE | 61 | 9 |
| **só composição** | **142** | **41** |

**Atenção para "só composição".** É a prova mais fraca: a mesma grandeza nos ITR/DFP vizinhos, sem balanço que separe a conta e sem FRE datado.
- Quase todas as linhas são da 016616 (de 2020 a 2026) e da Wetzel 011991 (de 2020 a 2022), com balanço `sem_conta`.
- A mesma regra as põe em certa. Se o pesquisador quiser exigir balanço ou FRE, basta tirar essas 41 entradas da proposta (a causa está no motivo).

**escala_trocada** (5 documentos, 17 linhas, as mesmas nas duas tabelas):

| companhia | documento | tesouraria na tabela | provas | o que dizem |
|---|---|---:|---|---|
| Grendene 019615 | ITR 3T19 88803 (ON) | 130.000.000 | composição, balanço e FRE | custo médio de R$ 0,007 como está contra R$ 7,35 dividido, numa faixa de R$ 2,20 a 90; RAD 96890 e 96248: 370.000 em 2019-12-31 |
| Grendene 019615 | DFP 2019 90940 (ON) | 370.000.000 | as três | R$ 3,93 milhões no balanço: R$ 0,011 contra R$ 10,6; RAD: 370.000 |
| TAM 016390 | ITR 1T12 17420 (PN) | 27.151.000 | balanço (FRE em conflito) | R$ 866 mil: R$ 0,03 contra R$ 31,9, numa faixa de R$ 4,2 a 136 |
| T4F 022454 | ITR 2T17 67652 (ON) | 6.000.000 | balanço | R$ 37 mil: R$ 0,006 contra R$ 6,17, numa faixa de R$ 0,67 a 52,8 |
| 022055 | DFP 2024 146030 (ON) | 13.458.000 | composição (5 vizinhos na grandeza dividida) | o balanço não decide: R$ 1,24 milhão dá R$ 0,09 ou R$ 92, e a faixa vai de R$ 0,17 a 45,8 |

**outra_causa:**
- **021393**, FREs 16548, 21435 e 31876: tesouraria igual às emitidas, 97 linhas. A quantidade em circulação vira zero. É defeito de leitura do FRE, não de escala.
- **008753**, FRE 7355 (PN), 11 linhas, de 2011-05 a 2012-03: posição superada.
  - A escala está certa: 235.517 PN em 2009-12-31.
  - O cancelamento de 2010 está no FRE RAD 8318, entregue em 2011-05-19.
  - As linhas usam uma tesouraria que já não existia em 2010-12-31. É defeito de atualização da posição, não de escala; fica para a curadoria (sem proposta).

**sem_prova** (`ainda_para_<tabela>.csv`):

| companhia | documento | linhas | por quê |
|---|---|---:|---|
| Eletrobras 002437 | 5 ITR/DFP de 2023-08 a 2024-07 (PN) | 12 | composição em conflito (recompra de verdade); o balanço aceita os dois, de R$ 37 e de R$ 42,7, porque a conta junta ON e PN; o FRE datado não alcança |
| Petrobras 009512 | ITR 1T24 137205 (PN) | 3 | composição em conflito, sem conta no balanço; recompra real, pelo programa de 2023-2024 |
| 019100 | DFP 2014 44808 (PN) | 62 | sem vizinho na composição; o balanço aceita os dois (R$ 3,4 e R$ 17,1 numa faixa de R$ 0,6 a 330); sem FRE datado |
| 011312 | FRE 82968 (ON) | 3 | o RAD 76604 dá 148.282.004 em 2017-12-31 (como está); a composição tem 1 vizinho na grandeza dividida |

**Nas duas tabelas, na Eletrobras e na Petrobras, q_PN = 0:** a PN não entra no valor de mercado dessas linhas, então a tesouraria da PN não muda o número. A trava para mesmo assim.

## 4. Erro contrário (`erro_contrario_t1.csv`)

São os documentos vizinhos, com a tesouraria mil vezes menor, conferidos pelas mesmas provas com a alternativa ×1.000. Seis saem `escala_trocada_contraria`:
- **019909** ITR 2T19 86211 (ON): 29.604. Composição e balanço sustentam ×1.000.
- **020044** ITR 1T24 136781 (ON): 544. Composição e balanço.
- **025070** ITR 3T21 109790 (ON): 1.527. Composição e FRE (RAD 119509 e 116613: 2.350.000 em 2021-12-31).
- **019100** ITR 1T12 16456 (ON): 352. Balanço e FRE (RAD 19291 e seguintes: 351.796 em 2011-12-31).
- **019100** DFP 2013 34778 (PN): 1.408. Balanço.
- **002437** ITR 1T23 125782 (PN): 4.000. Composição.

**Os que não confirmam:**
- 022055 147889 e 150868 não estão entre os vizinhos usados pelo controle, por isso não foram conferidos aqui.
- 027677 DFP 144697 sai sem_prova (composição contra balanço).

**Erro contrário não é parada.** Esses documentos não estão na trava e não entram nas propostas.

## 5. Propostas (fora de `data/live`)

**`tesouraria_conferida_proposta.json`:** 136 documentos, que são todos os documentos certos (143 pares documento-classe). Em cada um, todas as classes suspeitas são `certa`.
- Cada motivo traz as três provas, com o número e o sha256 de cada zip, do trecho do RAD e da COTAHIST.
- A entrada é por documento, não por classe. Nenhum documento tem uma classe certa e outra não.

**`erro_provado_proposto_t1.csv`:** 17 linhas mensais, na camada `conferencia_t1_20261211`, com a palavra tesouraria no motivo. São as 5 escala_trocada:
- TAM, 2012-05 a 2012-09;
- Grendene, 2019-10 a 2020-04;
- 022055, 2025-03 e 2025-04;
- T4F, 2017-08 a 2017-10.

Como cada linha foi calculada:
- `depois = antes + preço da classe × (tesouraria − tesouraria/1000)`.
- Só onde a linha reconcilia: q = emitidas − tesouraria, e o me é a soma de q × p.
- E só onde as duas tabelas trazem o mesmo antes.
- Nenhuma cai em mês já registrado no master.
- A variação vai de +2,7% (022055) a +69,5% (Grendene, 2020-02).

**Validação (`validacao_t1.json`):**
- `validar_erro_provado`, sozinha: ok.
- `ler_erro_provado` e `ler_regras` numa cópia das regras com o master mais as propostas: 461 linhas (444 + 17), conferidos válido.
- `erro_provado_base_inteira`:
  - as 17 entram como fix nas duas tabelas (v15.3: 309 para 326; 2.24 bruta: 434 para 451);
  - nenhuma divergência nova;
  - as do master seguem as mesmas: 3 na v15.3, 4 na 2.24 bruta.

## 6. Efeito na base inteira (cópia das regras, `executar_base_inteira`, com liquidez da classe)

Nas duas tabelas, a base **ainda para na trava da tesouraria**: 188 linhas, 12 documentos e 6 companhias (`trava_restante_<tabela>.csv`). São exatamente as 80 sem_prova e as 108 outra_causa. As 17 escala_trocada e as 464 ou 471 certas saem.

| tabela | antes | depois das propostas |
|---|---:|---:|
| v15.3 | 669 linhas, 146 docs | 188 linhas, 12 docs |
| 2.24 bruta | 676 linhas, 153 docs | 188 linhas, 12 docs |

**A próxima parada** (`proxima_parada_t1.json`) foi medida só como teste. Numa cópia descartável, os 12 documentos entraram como conferidos com motivo TESTE, que não é proposta. A base para no registro do erro provado do master:
- 3 linhas na v15.3: 023574, 025534 e 016101, todas em 2026-10;
- 4 na 2.24 bruta: 021148 2026-09, 014320 2016-09 e 023485 2017-06 e 2017-09.

São as mesmas divergências da P14 e da P16 (`bi_teste_<tabela>.erro_provado_divergente.csv`).

## Arquivos

- **Lista:** `lista_<tabela>.csv`, `passos_<tabela>_tesouraria_escala_master.csv`, `docs_pendentes.csv`.
- **Provas:**
  - `provas_documentos.csv`: uma linha por documento-classe, com papel suspeito ou vizinho;
  - `prova1_vizinhos.csv`, `prova3_fre_observacoes.csv`;
  - `*_passo1.csv`: antes das duas correções do passo 1b;
  - `fontes_t1.json`: sha256 de todo zip da CVM e da COTAHIST lido.
- **Contagens:** `contagem_vereditos_t1.csv`, `ainda_para_<tabela>.csv`, `erro_contrario_t1.csv`.
- **Propostas:** `tesouraria_conferida_proposta.json`, `erro_provado_proposto_t1.csv`, `linhas_sem_proposta_t1.csv` (as pendentes sem linha proposta e o porquê).
- **Efeito:** `validacao_t1.json`, `trava_restante_<tabela>.csv`, `proxima_parada_t1.json`, `bi_teste_<tabela>.erro_provado_divergente.csv`.
- **Scripts** (`.py.txt`, na ordem):
  - `t1_0_lista`, `t1_1_provas` (62 min, pela leitura dos BPP de 2010 a 2026), `t1_1b_fre_digitos`, `t1_2_propostas`, `t1_3_proxima_parada` e `t1_4_resumo`;
  - `rodar.sh.txt` é o lançador pelo `conferir --esperar --teto 4`;
  - `logs_t1.txt` e `conferencias_t1.jsonl`.
- **Caches e cópias de regras** ficaram só no PC, em `C:/motor_execucoes/conferencia_t1_20261211/saida`.
