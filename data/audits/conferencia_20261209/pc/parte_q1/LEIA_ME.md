# Parte Q1: provas que ficaram soltas (11/12/2026)

Esta parte confere, em documentos baixados do RAD da CVM, linhas da capitalização que ficaram sem prova nas partes anteriores. Nada aqui foi gravado em `data/live`. As propostas estão no formato dos registros e só entram se o pesquisador aprovar.

**Estado.** Passos 0 a 3 feitos (commit 06d592d2). Validação das propostas feita (seção "Validação", abaixo). Os passos 4 e 5 vêm nos próximos commits.

## Passo 0: documentos

- Baixei 40 FRE completos do RAD e 10 documentos do IPE (`indice_fre_baixados.csv`, `indice_ipe_baixados.csv`, com sha256).
- Escolhi as versões pelo índice de dados abertos da CVM (`fre_cia_aberta_AAAA.csv`). A versão vigente num mês é a última entregue até aquela data (`q1_0_lista.csv`, `q1_0_lista2.csv`).
- Os arquivos baixados são dados não confiáveis. Ficam em pasta própria (`C:/motor_execucoes/pendencias_quantidade_20261211/baixados*`), são lidos com `python -I` e nada deles é executado.
- O sha256 de um mesmo FRE pode mudar entre downloads, porque o RAD remonta o zip a cada pedido. Por isso o sha256 citado é o do download de hoje.

## Passo 1: 008427 (Estrela), 9 linhas

- **O que o documento diz.** O 18.1 remete ao 18.2. O 18.2 transcreve o art. 7º do estatuto: a PN participa dos lucros "em igualdade de condições" com a ON e tem prioridade de dividendo de 6% sobre o capital da espécie. Não há múltiplo entre as classes. É o mesmo caso da 000094.
- **O texto não mudou.** O 18.2 é idêntico nas quatro versões vigentes, de 10/2013 a 11/2015 (o script confere o sha256 do texto).
- **As quantidades batem.** As da linha são as do 17.1: 5.388.995 ON e 10.777.990 PN. O 17.3 está vazio, e no COTAHIST o fator é 1 e não há marcador.
- **Proposta:** 9 entradas de `liquidez_conferida` em `proposta_liquidez_conferida_q1_1.json`, cada uma com o FRE vigente no mês.

## Passo 2: units e Renova

**Composição das 7 units.** Está em `proposta_composicao_units_q1_2.json` e `units_q1_2.csv`. O script confere que cada frase citada está no texto do documento.

| Unit | Composição | Documento |
|---|---|---|
| VVAR11 | 1 ON + 2 PN | Estatuto no IPE 397082 (art. 7º §1); os FRE antigos não dizem |
| CPLE11 | 1 ON + 4 PNB | FRE 103665 |
| TAEE11 | 1 + 2 | FRE 18266 |
| KROT11 | 1 ON + 6 PN | FRE 2013 |
| ABRE11 | 1 + 2 | FRE 10293 |
| STBP11 | 1 + 4 | FRE 1786 |
| CTAX11 | 1 + 4 | FRE 28811 |

Ainda falta, e depende do PC: o controle de preço com `conferir_units` e a explicação do desvio de cerca de 6% da CTAX11 em 2015–2016. Uma pista para isso: houve desdobramento de 1 para 5 na migração de 2013. Também falta o documento do fim da STBP11 (unificação em 08/2016), que ainda não baixei.

**Renova (021636), 10 linhas** (22 contando as duas tabelas e a dezembro_formacao). O detalhe está em `renova_classificacao_q1_2.csv`. Todos os documentos citados foram entregues antes do mês da linha.

| Mês | Classificação | Por quê |
|---|---|---|
| 2013-08 | desmente | A linha tem 156.508.015 ON e 73.523.850 PN. O FRE 31048 traz o capital de 12/08/2013, com o aumento de 356.849 units e a conversão de 30.552 ON em PN (comunicado IPE 390724). Em 27/08 houve mais 10 conversões (IPE 391974). No fim do mês eram 156.834.302 ON e 74.268.110 PN. |
| 2015-08 a 2015-11 | prova | A quantidade da linha é a da RCA de 06/05/2015 (IPE 469746). A ata homologa o aumento por exercício de opções e dá o novo capital: 236.883.455 ON e 81.889.474 PN. Pela regra A, a ação conta desde a homologação. **Ponto para o pesquisador:** o documento da quantidade é a ata; o FRE estava atrasado. |
| 2015-12 e 2016-01 a 2016-04 | desmente | Em 18/12/2015, 9.424 ON foram convertidas em PN (IPE 495791; FRE 52971 a partir de 2016-01). O total de ações está certo, só a divisão entre as classes muda: 236.874.031 ON e 81.898.898 PN. |

As propostas da Renova:

- `proposta_liquidez_conferida_renova_q1_2.json` traz 4 entradas, uma para cada mês de 2015-08 a 2015-11.
- `renova_erro_provado_sem_valor_q1_2.json` traz 6 meses de erro provado, na camada `conferencia_q1_20261211`. Faltam os valores antes/depois. Eles seguem o método da P12b (quantidade do documento × preço por ação da unit) e saem do motor depois da rodada.
- Nos meses de 2015-12 a 2016-04 o total não muda. Se o preço por ação for o mesmo nas duas classes, o valor de mercado fica igual ao da via da conferida.

## Passo 3: 008605 (Metalgráfica Iguaçu)

**Houve grupamento de 50 para 1 em 2015.** Os documentos e o COTAHIST mostram isso:

- A AGE de 29/04/2015 aprovou o grupamento. O 17.1 do FRE 47733, entregue em 26/05/2015, passa de 104.172.000 para 2.083.440 ON e de 208.344.000 para 4.166.880 PN.
- O aviso IPE 467181 diz que as ações passam a ser negociadas grupadas a partir de 29/05/2015.
- No COTAHIST, a MTIG4 vai de 0,05 em 27/05 para 1,90 em 29/05, com o marcador EG (`cotahist_mtig_2015_2016.csv`).

**As linhas de 2015-05 a 2016-06 estão na mesma base.** Têm a quantidade e o preço posteriores ao grupamento (`linhas_008605_2015_2016.csv`). Logo, não há erro provado a propor para 2015/2016.

Há duas observações que não são erro de base:

- Em 2015-12 e 2016-01 a ON não tem preço próprio. Esse é o tratamento de preço da linha, não um problema de base.
- O grupamento de 30 para 1 de 2016 (linhas de 2016-07 a 2017-01) e a linha 2022-12 já estão em `erro_provado.csv`. As linhas 2016-05 e 2016-06 já estão conferidas.

## Scripts

Ficam em `scripts/`, na ordem de execução:

1. `q1_0_lista.py`: escolhe as versões a baixar.
2. `baixar_lista_rad_v2.py` e `q1_baixar_ipe.py`: baixam os documentos.
3. `q1_0b_inventario.py`, `q1_0c_textos.py`, `q1_0d_textos_web.py` e `q1_pdf_texto.py`: extraem os textos, inclusive os PDFs anexos. Rodam com o anaconda base, que tem o pypdf, sempre com `-I`.
4. `q1_1_008427.py`, `q1_2_units.py`, `q1_2b_renova.py` e `q1_3_008605.py`: fazem a leitura e montam as propostas.

## Validação (depois da rodada5)

Rodei `q1_6_validar.py` pelo `conferir --teto 4`, com o código e os registros do master e1ca0abb, numa pasta de rascunho. Nada foi gravado em `data/live`. O pico de memória foi de 1,48 GB. Os resultados estão em `validacao/`.

**Os leitores aceitam tudo:**
- `liquidez_conferida`: as 13 entradas (9 da 008427 e 4 da Renova). O registro vai de 161 para 174.
- `erro provado` da Renova, camada `conferencia_q1_20261211`: 6 linhas mensais em `erro_provado.csv` e a linha dezembro_formacao de 2015-12 em `erro_provado_dezembro.csv`. Nenhuma delas já estava no registro.

**Só as linhas propostas saem da trava,** nas duas tabelas: as 9 da 008427 e as 10 da Renova. Nenhuma linha entra na trava, e nenhuma outra sai. A trava cai de 51 para 32 linhas na v15.3 e de 53 para 34 na 2.24 bruta.

**Antes e depois da Renova** (`validacao/quadro_erro_provado_q1.csv`). O depois soma, por classe, a quantidade do documento vezes o preço por ação da RNEW11 (unit ÷ 3), como na P12b.

| mês | antes (R$ mi) | depois (R$ mi) | efeito |
|---|---:|---:|---:|
| 2013-08 | 2.463,6 | 3.351,0 | +36% |
| 2015-12 (mensal e dezembro) | 6.694,2 | 2.752,1 | −59% |
| 2016-01 | 6.056,7 | 2.043,3 | −66% |
| 2016-02 | 6.056,7 | 1.185,8 | −80% |
| 2016-03 | 6.056,7 | 1.275,1 | −79% |
| 2016-04 | 6.056,7 | 1.450,4 | −76% |

O efeito vem quase todo do preço. O antes usa o último negócio da ON, pouco negociada; o depois usa a unit, que é o papel líquido. Em 2015-12 e 2016 a quantidade total não muda, só a divisão entre as classes.

**Units: o controle pelos preços (`conferir_units`, uma unit de cada vez):**

| unit | pregões | desvio mediano | resultado |
|---|---:|---:|---|
| VVAR11 | 673 | 0,8% | conferida |
| CPLE11 | 662 | 0,4% | conferida |
| TAEE11 | 2.260 | 0,3% | conferida |
| KROT11 | 9 | 27% | poucos pregões, fica sem conferência pelos preços |
| ABRE11 | 0 | — | sem série da PN, sem conferência |
| STBP11 | 0 | — | sem série da PN, sem conferência |
| CTAX11 | 353 | 2,5% | **reprova** (tolerância de 2%) |

- **CTAX11.** O desvio muda no meio do período: −1,1% em 2013 e −0,5% em 2014, depois +4,3% em 2015 e +5,0% em 2016 (mediana por ano; `validacao/ctax11_precos_diarios.csv`). Os FRE de 12/2015 e 03/2016 (RAD 52443 e 54043) repetem "1 ação ordinária e 4 preferenciais", e nenhum evento do 17.3 muda a proporção depois de 2013. O documento, portanto, não sustenta outra composição. A leitura mais provável é preço velho da ON e da PN: 96% do free float estava em units desde 10/2013, e em 2015–2016 só 69 e 74 pregões tiveram as três negociando. Isso, porém, é hipótese, e não prova. A CTAX11 fica fora da proposta e vai à curadoria.
- **KROT11.** Os FRE de 2010 e de 10/2012 dizem 1 ON + 6 PN. Os 9 pregões com as três negociando não fecham (27%), e a P10 já tinha visto isso. Mantenho a KROT11 na proposta porque o documento é claro, mas com esta ressalva para o pesquisador.
- **Efeito nos casos:** 29 casos mudam, todos de VVAR, KROT e TAEE (`validacao/units_casos_mudam_*.csv`).
  - 18 linhas de VVAR e TAEE deixam de ser caso: a composição registrada resolve o "unit é o papel líquido".
  - 3 linhas de VVAR e 5 de KROT entram na trava, como queda ou alta acima do limite, e só mudam com documento.
  - 3 linhas de KROT ficam como já decididas.

**A proposta final de units é `proposta_composicao_units_q1_6.json`:** VVAR11, CPLE11, TAEE11, KROT11, ABRE11 e STBP11, com `entrega` e `fim`. O fim é a entrega do documento que encerra a unit: comunicado ao mercado ou ata da AGE no IPE, ou o FRE da ABRE11. A TAEE11 segue negociando e fica sem fim.

## Passo 4: Americel 2010-12 e o preço carregado (ramo 48d8db2 contra o master e1ca0abb)

**Como rodei.** O código do ramo `claude/project-thread-4cfjjs` (48d8db2, regra `liquidez_classe_20261211b`) e o do master (e1ca0abb) foram extraídos por `git archive` em `motor_q1b` e `motor_q1m`. Usei a COTAHIST inteira de 2009 a 2026 e as duas tabelas, tudo pelo `conferir --teto 4`. Os scripts são cópias dos da P17b: `q1_4_giro.py`, `q1_4_comparar.py`, `q1_4b_base_inteira.py` e `q1_4c_comparar.py`. As saídas estão em `passo4/`. O pico de memória foi de 1,47 GB.

**1. O giro sobre a linha-base, sem decididas** (`passo4/giro_ramo_vs_master.json`):

| | v15.3 | 2.24 bruta |
|---|---:|---:|
| linhas julgadas no master | 53.735 | 54.014 |
| linhas julgadas no ramo | 53.996 | 54.275 |
| passam a ser julgadas | 261 | 261 |
| motivo anterior "sem série" | 222 | 222 |
| motivo anterior "classe sem série na janela" | 39 | 39 |
| entre as novas: acima do mínimo | 259 | 259 |
| entre as novas: viram NA | **2** | **2** |
| deixam de ser julgadas | 0 | 0 |

- **As duas NA novas são as esperadas:** Americel (016195) 2010-12, mensal e dezembro_formacao.
  - A ON carrega 19,79, o último negócio da AMCE3, de 04/11/2010.
  - A AMCE3 negociou R$ 264,7 mil em 2010, contra um valor de mercado da linha de R$ 422,8 bi. O giro é de 0,00006%, abaixo do mínimo de 0,001%.
  - As classes PNA e PNB não têm série nem volume.
  - É o mesmo quadro das 22 linhas da Americel de 2011-01 a 2012-09, que já ficavam NA na P17b.
- **Nenhuma outra linha líquida vira NA.**
- **Outras 30 linhas** continuam sem julgamento e só trocam o motivo: de "sem série" para "outra série do emissor negociada" ou "unit negociada". Com o preço carregado a série passa a casar, e a linha cai no filtro seguinte.

**2. A base inteira, ramo contra master** (`passo4/diferencas_ramo_master.json`), como na P17b:
- **Linhas que mudam:** só 2 em cada tabela, as duas da Americel em 2010-12. As duas passam a ser `liquidez_giro` com valor NA, e não tinham correção no master.
- **Nada mais muda.** As linhas já decididas que o giro não toca são 24 na v15.3 e 26 na 2.24, as mesmas nos dois códigos.
- **Duas paradas de controle,** iguais nos dois códigos. O comando oficial parou na tesouraria em escala trocada, com 669 linhas na v15.3 e 676 na 2.24, como na P17b. A base inteira rodou pelo `calcular_base_inteira` com essa parada e a divergência do registro anotadas, e não interrompidas.
- **Pico de memória:** de 1,26 a 1,47 GB por execução.

## Passo 5: regra A (ação emitida conta desde a homologação). Triagem e o caso 008605

A regra é do pesquisador, de 11/12/2026, no cartão "Conta, desde a homologação". Toda ação emitida conta, paga ou não. Está errada a linha com data anterior à homologação que já conta as ações do aumento.

### 5a. Triagem (`q1_5_regra_a.py`, pelo `conferir`, pico 0,23 GB)

A triagem só seleciona. A prova é a ata no IPE, lida caso a caso. Ela segue três passos:

1. **Saltos.** Em cada tabela e finalidade, procuro o mês em que a quantidade total da linha sobe em relação à linha anterior. Achei 6.151 saltos na v15.3 e 6.210 na 2.24.
2. **Aumentos.** Caso o salto com um aumento do quadro 17.2 do FRE (dados abertos, todas as versões) que emite ações e foi deliberado até o fim do mês do salto, no máximo 13 meses antes. O salto não pode passar da quantidade do aumento. Deu 1.836 saltos casados por tabela.
3. **Homologação.** No índice do IPE, pego o primeiro documento da companhia com "homolog" no assunto, entre a deliberação e 18 meses depois. Se ele é posterior ao fim do mês do salto, o salto é candidato.

| classe (v15.3; a 2.24 é quase igual) | saltos |
|---|---:|
| homologação até o fim do mês | 620 |
| homologação depois do mês | 216 (163 eventos) |
| sem homologação no índice | 1.000 (570 eventos) |

**O filtro é largo.** A maior parte dos aumentos "Subscrição particular" é exercício de opção ou incorporação, subscrito no próprio ato. Nesses casos, a ata que delibera já é a homologação. Além disso, a "primeira homologação" do índice pode ser de outro aumento, ou nem tratar de capital, como no Fato Relevante da Vale sobre o acordo com as autoridades.

**Candidatos materiais** (`passo5/candidatos_materiais.csv`) são os que passam por três condições:
- o salto vale pelo menos 1% da quantidade;
- o documento de homologação fala de aumento ou de capital;
- a homologação cai até 12 meses depois da deliberação.

São **49 linhas, de 45 eventos em 33 companhias.** Sem homologação no índice e com salto material, sobram 246 eventos, a maioria provavelmente subscrita no ato.

Cada candidato pede a ata no RAD e a leitura de qual aumento ela homologa e em que data. **Esta leitura não foi feita: espera o pesquisador decidir o escopo.**

### 5b. 008605 (Metalgráfica Iguaçu), 2022-09 a 2022-12

Documentos baixados do IPE e lidos:
- ata do Conselho de 06/09/2022 (IPE 1020734, entregue em 07/10/2022);
- ata da AGE de 06/09/2022;
- avisos de 07/10 e 17/10/2022.

O que dizem:
- **AGE de 06/09/2022.** Aprova a incorporação das ações da companhia pela Prada, que passa a ser subsidiária integral dela.
- **Conselho de 06/09/2022.** Aprova o aumento dentro do capital autorizado: 122.110.092 ON a R$ 1,09, "as quais, neste ato, são integralmente subscritas" pela Prada. A ata diz que o capital "passa" a 122.190.540 ON e 160.896 PN. Subscrição e aprovação no mesmo ato: a ata é a homologação.
- **Aviso de 17/10.** MTIG3 e MTIG4 negociam na B3 até 21/10/2022. O reembolso do recesso (6 ações) é de R$ 1,09 por ação.

**Pela regra A, o caso é o inverso do da triagem.** Desde 06/09/2022 contam 122.190.540 ON:
- as linhas mensais de 2022-09 a 2022-12 têm 80.448 ON, e falta o aumento;
- a linha dezembro_formacao de 2022-12 tem 91.418.464, só as integralizadas segundo o DFP, e faltam 30,77 mi.

A composição do ITR 3T22 (122.190.540) fica certa, como o pesquisador disse.

**Três pontos para o pesquisador, sem proposta minha por enquanto:**
1. **O caso inverso entra na regra A?** É a linha que não conta ações já homologadas, e ela aparece em outras companhias também, como 014605 e 000094 na parte O. A triagem acima só procura o caso direto. Medir o inverso pede outra varredura.
2. **Qual data vale: a da ata (06/09) ou a da entrega à CVM (07/10)?** A parte O usou a data do ato. Com ela, 2022-09 já conta o aumento; com a entrega, só a partir de 2022-10.
3. **O preço.** Os negócios da MTIG4 de 06/10, 11/10 e 20/10/2022, a 23,00, são posteriores à homologação. Ainda assim, 122 mi de ON × 23,00 dá R$ 2,8 bi, para ações emitidas e reembolsadas a R$ 1,09, numa companhia que já era subsidiária integral da Prada desde 06/09.
   - A justificativa da linha dezembro no registro, da P11, de que o negócio de 20/10 é "anterior à integralização", perde a base pela regra A.
   - A NA se sustentaria por outro motivo: a ação deixou de ter mercado com a incorporação. A regra geral é do pesquisador.

### 5c. As atas dos 45 eventos (`q1_5c_atas.py`, `passo5/regra_a_atas.json`)

Baixei do IPE, um a um e em pasta própria, o documento de homologação de cada evento: 43 documentos, 40 em PDF e 3 em .doc antigo, de onde extraí só o texto. A data que vale é a do ato, decisão do pesquisador de 11/12/2026 às 23:18 UTC ("Date of the act", a mesma da parte O). Mesmo assim medi as duas variantes, ato e entrega.

O teste, para cada evento:
- **O documento é o ato?** Edital, proposta ou convocação não contam.
- **É o mesmo aumento?** A data de deliberação e a quantidade citadas na ata têm de bater com as do FRE.
- **A linha tem a quantidade de depois do ato?** Comparo com o "de N para M" da ata.

**Resultado:**
- **Provados, 6 eventos:** Biomm (019305), Diagnósticos da América (019623), Vanguarda Agro (020354, em 2012 e em 2014), PDG (020478) e OSX (021342). As frases de cada ata são conferidas no script.
- **Sem prova, 37 documentos (39 eventos).** O motivo de cada um está em `ATAS_CLASSIFICACAO`:
  - o documento homologa outro aumento;
  - é edital ou proposta;
  - a linha já tem a quantidade de antes do ato;
  - ou o texto não traz a quantidade.

  Nenhum deles foi desmentido. Só falta o documento certo.

**Linhas provadas** (`passo5/regra_a_linhas_provadas.csv`). São as linhas entre a deliberação e o ato que já contam o aumento, iguais nas duas tabelas:

| companhia | linha | antes (R$) | depois (R$) |
|---|---|---:|---:|
| 019305 Biomm | 2017-05 mensal | 264.815.820 | 231.204.908 |
| 021342 OSX | 2013-05 mensal | 859.549.812 | 842.898.540 |
| 021342 OSX | 2013-06 mensal | 437.588.995 | 429.111.984 |
| 020478 PDG | 2015-05 mensal | 910.062.308 | 489.607.763 |
| 019623 Dasa | 2019-12 dezembro | 27.741.460.100 | 18.175.467.063 |
| 020354 Vanguarda | 2012-12 dezembro | 1.429.592.922 | 951.259.589 |
| 020354 Vanguarda | 2014-12 dezembro | 548.172.480 | 395.172.480 |

**Como calculei o "depois".** Quantidade certa = quantidade da linha − ações do aumento (número da ata), ao mesmo preço da linha. As seis companhias só têm ON. Na Biomm, na OSX e na Vanguarda de 2014, o resultado é exatamente o "antes" da ata.

As propostas estão em `erro_provado_regra_a_proposto.csv` (4) e `erro_provado_dezembro_regra_a_proposto.csv` (3), na camada `conferencia_q1_20261211`.

**As duas variantes de data:**
- Concordam em todas as 7 propostas.
- Divergem em 4 linhas (`regra_a_depende_da_data.csv`): OSX 2013-07 e PDG 2015-06, nas duas tabelas.
  - Pela data do ato, a decidida, essas linhas estão certas: o ato veio antes do fim do mês.
  - PDG 2015-06 já está no registro por outro motivo.

**Fora da regra A:** Biomm 2016-12 dezembro já tem 35.308.776 ON antes da própria deliberação, de 23/03/2017 (`regra_a_conta_antes_da_deliberacao.csv`). É outro erro, sem proposta.

**Validação com os leitores do master** (`q1_5e_validar.py`, `passo5/validacao_regra_a.json`, pico 0,36 GB):
- os leitores aceitam as 7 sozinhas e também somadas ao registro e às propostas da Renova (mensal 454, contra 444 no master; dezembro 17, contra 13);
- nenhuma já está no registro;
- nas duas tabelas, as 7 se aplicam, com 0 divergentes.

**008605 2022-09..12:** nenhuma proposta, como combinado. A decisão 3, sobre o preço, está com o pesquisador.

### 5d. Varredura do caso inverso (`q1_5d_inverso.py`, `passo5/regra_a_inverso_triagem.*`)

A decisão de 11/12/2026 vale para o caso inverso também: a linha que não conta ações já homologadas.

**Como varri.** Para cada aumento do 17.2 que emite pelo menos 1% da quantidade de antes:
- H é a data do primeiro documento do IPE com "homolog" no assunto em até 18 meses. Sem documento, H é a própria deliberação, como num aumento subscrito no ato.
- Candidatas são as linhas de H até 12 meses depois que não chegam a "antes + metade do aumento".

**Resultado na v15.3:** 2.490 linhas, de 514 eventos em 217 companhias. Em 318 eventos o aumento passa de 10%.

**Controles:**
- 008605 2022-09..12 e 014605 2016-11..2017-02 são recuperados inteiros.
- 000094 2016-12..2017-03 fica de fora porque o aumento, de 136.965 ações, é 0,79% da quantidade, abaixo do piso de 1%.

**É grande demais para ler sem decisão.** Seriam centenas de downloads. A triagem está pronta, e a leitura espera o pesquisador decidir o escopo.

### 5f. 008605, de 2022-09 a 2022-12, pelas decisões do pesquisador (`q1_5f_008605.py`)

Decisões de 11/12/2026: vale a data do ato (23:18 UTC) e "New quantity x 23.00" (23:20 UTC).
- **Quantidade.** Desde a ata do CA de 06/09/2022 (IPE 1020734), a companhia tem 122.190.540 ON e 160.896 PN, num total de 122.351.436 ações.
- **Preço.** É o da própria linha: o último negócio da MTIG4 até o fim do mês, que a linha já dá às duas classes.
  - 2022-09: 25,00, de 29/09.
  - 2022-10 a 2022-12: 23,00, de 20/10, o último negócio.
  - Em setembro não usei 23,00. Esse preço é de 20/10, e usá-lo daria à linha um preço posterior ao fim do mês.

| linha | antes (R$) | depois (R$) |
|---|---:|---:|
| 2022-09 mensal | 6.033.600 | 3.058.785.900 |
| 2022-10, 2022-11 e 2022-12 mensal | 5.550.912 | 2.814.083.028 |
| 2022-12 dezembro | NA (camada P11) | 2.814.083.028 |

- **Camadas.** As mensais vão em `erro_provado_008605_proposto.csv`, camada `conferencia_q1_20261211`. A dezembro vai em `erro_provado_dezembro_008605_proposto.csv`, na mesma camada. Ela encadeia com `conferencia_p11_20261211`: o "antes" vazio é o NA da P11.
- **Validação.** Os leitores do master aceitam as 5 sozinhas. Também aceitam todas as propostas Q1 somadas ao registro: mensal 458, contra 444; dezembro 18, contra 13.

**Base inteira com o registro somado** (`passo5/bi_diferencas_q1.*`). Rodei o `q1_4b_base_inteira.py` com uma cópia do motor do master (`motor_q1m_q1`), cujo registro tem tudo da Q1, e comparei com o master:
- **Nas duas tabelas mudam exatamente 19 linhas** (14 mensais e 5 dezembro), e nenhuma outra:
  - Renova: 7;
  - regra A: 7;
  - 008605: 5.
- As divergentes do registro são as mesmas do master (3 na v15.3 e 4 na 2.24).
- O pico de memória foi de 1,43 GB.

`q2_ler_inverso.py` é a leitura do caso inverso, que vem a seguir, por lotes.
