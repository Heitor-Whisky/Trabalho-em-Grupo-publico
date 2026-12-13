# Parte N: as linhas seguradas pela trava da liquidez da classe, uma a uma (só leitura)

Conferência de 09/12/2026. Código do motor: `C:/motor_execucoes/publico_klmn/marketdata/live/liquidez_classe.py` (PR 17, no head do PR 20 com o
PR 21). Regra: `liquidez_classe_20261208`. Nada foi gravado no repositório público, em `data/live` nem em `vivo_rodada4`. Sem download.
Pico de memória: 169 MB (o maior dos cinco scripts; limite da parte: 0,6 GB).

## 1. O mecanismo, em português simples

- O valor de mercado de uma companhia é a soma, classe por classe, de **quantidade de ações × preço da classe**.
- Quando uma classe quase não negocia, o motor troca o preço dela pelo da classe mais líquida.
- Essa troca só faz sentido se **uma ação de uma classe e uma ação da outra estiverem na mesma base**. Não estão quando:
  - o papel líquido é uma **unit** (um pacote: por exemplo, 1 ON + 4 PN). O preço da unit é o do pacote, não o de uma ação;
  - o preço é cotado por **lote de mil** (fator de cotação 1000 na B3) numa classe e por ação na outra;
  - houve **grupamento ou desdobramento** e o preço de uma classe já está na base nova, mas a quantidade da outra ainda é a antiga;
  - o estatuto dá às classes **direitos econômicos em razão diferente de 1 para 1** (a PN da Azul recebe 75 vezes o dividendo da ON).
- A trava (decisão de 09/12/2026) segura a linha em que a troca faria o valor subir mais de 20% ou cair mais de 50%. A linha só muda depois de
  conferida por uma pessoa, com documento (`liquidez_conferida.json`).

## 2. O que foi conferido

**A união das duas listas.** `parte_c/trava_v15_3.csv` e `parte_c/trava_v2_24_bruta.csv` têm 178 linhas cada, mas não são as mesmas.

| | Linhas | Companhias |
|---|---|---|
| Lista da v15.3 | 178 | 37 |
| Lista da FF3 2.24 bruta | 178 | 36 |
| Nas duas | 176 | |
| Só na v15.3 | 2 | 007544 em 2026-10 e 024112 em 2018-03 |
| Só na 2.24 | 2 | 007544 e 012696 em 2026-11 (mês que a v15.3 não tem) |
| **União** | **180** | **37** |

- 007544 em 2026-10: na v15.3 a ON vale 9,00 e a PN 1,96; na 2.24 as duas valem 1,75 e a linha não muda.
- 024112 (Azul) em 2018-03: na 2.24 a linha mensal tem as quantidades e o valor nulos (só o preço da PN, 38,20). Não há o que medir.
- Nas 176 linhas comuns, a classe que muda e os preços são iguais nas duas tabelas em 175. A exceção é 012696 em 2026-10 (ON a 9,13 numa
  e 9,89 na outra).
- Altas: 72. Quedas: 108.

**Controle contra a parte C.** As linhas da lista da v15.3 que são formação da base viva são 12: 3 altas e 9 quedas. É o número da parte C.

**Fontes lidas, todas já no PC.**

- COTAHIST: os 17 zips de `C:/motor_execucoes/cotahist_20261208`, o TXT lido em memória com `python -I`. Foram extraídos os 99.202 pregões à
  vista de todos os papéis dos 48 emissores das linhas (ações, units, recibos), com FATCOT, ESPECI e CODBDI.
- FRE dos dados abertos: `C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_AAAA.zip`, tabela `direito_acao` (direito a dividendo,
  conversão e reembolso de cada espécie e classe). Os 17 sha256 conferem com `fre_baixados.json`. A tabela existe de 2010 a 2023; de 2024 a
  2026 a CVM não a publica.
- Eventos da B3: `ff3_v2_24_insumos_20261207/eventos_b3_20261207_corte/eventos_acoes.parquet`, usado só para conferir o sentido dos
  marcadores. **Ela cobre 27 dos 48 emissores** (faltam, entre outros, KROT, VVAR, MTIG, MLFT, NETC, ENMT, MRSA).
- As duas tabelas de capitalização (documento, versão e data da quantidade de cada classe) e as classes medidas da parte C
  (`conferencia_20261209/saida/parte_c/classes_*.parquet`).
- Registro vivo: `data/live/capitalizacao/erro_provado.csv` e `estruturais.json`. **Nenhuma das 180 linhas já está decidida** por eles.
  Não existe `liquidez_conferida.json` no repositório.

**Sentido dos marcadores do ESPECI, conferido com eventos conhecidos da tabela da B3.**

- `EG`, ex-grupamento: CTKA4 em 29/04/2016 (grupamento de 10 para 1 em 28/04); KROT3 em 05/12/2012.
- `EB`, ex-bonificação ou desdobramento: DOHL4 em 02/05/2011 (desdobramento de 900%); SNSY5 em 28/07/2020. Compostos: `EDB`, `EBG`, `EBS`.
- `EX`, ex-direitos: CEBR3/5/6 em 18/10/2021 (desdobramento de 400% em 15/10).
- `EC`, ex-cisão: AZEV em 14/02/2025 e EEEL em 05/10/2021 (cisão com redução de capital).
- `ED`, `EJ`, `ES` e `ER` (dividendo, juros, subscrição, rendimento) não mudam a base por ação e não entram no teste. `UNT` é unit.

## 3. Os critérios, iguais para todas as companhias

Cada critério é uma coluna de `classificacao_trava.csv`.

| | Critério | Passa |
|---|---|---|
| a | Fator de cotação (FATCOT) igual a 1 em todos os pregões da janela de 12 meses, na série própria e na de referência | 180 de 180 |
| b1 | O preço de referência da linha (`preco_mais_liquida`) é o da classe que o motor mediu como mais líquida | 172 |
| b2 | A classe mais líquida negociou no mês (o preço de referência não é carregado) | 168 |
| c | O tipo do ISIN da série casada é o da classe (OR para ON, PR/PA/PB... para PN) | 179 |
| d | Nenhuma unit do emissor negocia na janela | 171 |
| e | As quantidades das classes da troca vêm do mesmo documento e da mesma data, sem reconstrução (evento, fluxo ou conversão), são inteiras e a tabela as marca como comprovadas | 141 |
| f | Não há marcador EG, EB, EX ou EC depois da data do documento da quantidade | 163 |
| h | O FRE do ano da linha, ou do anterior, traz o direito das classes da troca e não há múltiplo entre elas | 120 |

No critério h, o FRE citado é o recebido até o mês da linha quando há um (ano da linha ou anterior); só na falta dele, o do ano da linha
recebido depois. Na companhia com uma só classe de preferencial, vale a linha "Preferencial" sem classe; com duas ou mais, o FRE tem de
trazer a linha de cada classe da troca.

Os grupos:

- **Grupo 1, a trava acertou.** O documento mostra outra base por ação (razão econômica, ou grupamento com a quantidade antiga).
- **Grupo 1b, a troca não é a da regra.** Falha b1, c ou d: a referência não é a classe mais líquida medida, a série foi casada com a classe
  errada, ou a unit negocia e a referência é o preço de uma ação. A linha fica como está. Este grupo **está fora da definição literal do
  grupo 1** (não é base por ação diferente provada): é defeito de medida ou de referência. Nunca vai ao grupo 2.
- **Grupo 2, a troca é legítima.** Passam a, b1, b2, c, d, e, f e h.
- **Grupo 3, falta prova.** Qualquer outro caso. Sem documento, nunca grupo 2.

## 4. Resultado

| Grupo | Linhas | Companhias | Altas | Quedas | Formações da base viva |
|---|---|---|---|---|---|
| 1, razão econômica documentada no FRE | 2 | 2 | 1 | 1 | 1 |
| 1, grupamento numa classe com a quantidade antiga da outra | 3 | 1 | 3 | 0 | 0 |
| 1b, referência não é a classe mais líquida medida | 8 | 3 | 8 | 0 | 0 |
| 1b, unit negocia e a referência é a ação | 5 | 1 | 5 | 0 | 1 |
| 1b, série da B3 casada com a classe errada | 1 | 1 | 1 | 0 | 0 |
| **2, mesma base por ação provada** | **81** | **22** | 31 | 50 | **6** |
| 3, falta prova | 80 | 22 | 23 | 57 | 4 |
| **Total** | **180** | **37** | 72 | 108 | 12 |

As 81 do grupo 2 estão nas duas listas. Das 80 do grupo 3, 78 estão na v15.3 e 79 na 2.24.

**Grupo 1 (5 linhas).**

- 024112 (Azul), 2018-03, +274%. A ON não tem preço próprio: a linha já a avalia a 1/75 do preço da PN (0,5093 = 38,20 / 75). O FRE 82805
  (referência 2018) diz que a PN recebe 75 vezes o dividendo da ON. A troca levaria a ON ao preço cheio da PN. É formação da base viva.
- 008672 (Iguatemi), 2023-05, −50%. O FRE 125690 (recebido em 03/05/2023) diz que a PN recebe 3 vezes o valor pago a cada ON e que "uma ação
  preferencial possui direitos econômicos equivalentes a 3 ações ordinárias". PN a 9,74, ON a 2,57. A unit IGTI11 fecha a 21,76; a conta
  2,57 + 2 × 9,74 = 22,05 é só aritmética de preço (a composição da unit não foi lida em documento). O preço próprio da PN é o certo.
- 017973 (Kroton), 2012-12 a 2013-02, +413% a +442%. A KROT3 passa a negociar ex-grupamento em 05/12/2012 (ESPECI `ON EG NM`), de 4,99 a 40,90.
  A KROT4 negociou pela última vez em 30/11/2012, a 5,12, e a unit KROT11 em 04/12/2012. A quantidade de PN da linha (482 milhões) vem do
  FRE 18078 de 21/05/2012, antes do evento, e os FRE de 2012 e 2013 dos dados abertos só trazem ação ordinária. A linha fica como está.
  **A quantidade de PN dessas três linhas pede conferência à parte**: o documento indica que a PN já não existia.

**Grupo 1b (14 linhas).**

- CEBR3, 6 linhas; CEPE3, 2011-08; MRSA5B, 2018-03. O `preco_mais_liquida` da tabela é o de uma classe (CEBR5, a 28,50) e a classe que o motor
  mede como mais líquida é outra (CEBR6, a 18,00). O motor troca pelo preço da tabela, não pelo da classe que mediu.
- VVAR4 (006505), 5 linhas de 2015-10 a 2016-04. A unit VVAR11 negocia em todos os pregões e é o papel líquido. A referência da linha é o
  preço da ON (2,90, 10 negócios no dia). Em 30/10/2015: unit a 4,25, ON a 2,90, PN a 1,07. Uma é formação da base viva.
- CASN3 (016861), 2016-07. O casamento pelo preço pôs a série da ON (CASNACNOR) dentro da classe PN.

**Grupo 2 (81 linhas, 22 companhias).** A diferença de preço é de mercado: a classe quase não negocia e o preço dela é de poucos negócios
(40 linhas) ou carregado de mês anterior (41). Por papel: HETA3 19 (a 96,00 com 4 negócios, contra HETA4 a 4,18); DOHL3 7; TXRX3 7; ENMT4 6;
MWET3 5; CEPE3 5; FRAS3 5; CEED3, PATI3, DHBI3 e AZEV3 3 cada; MRSA5B, MTIG3, BDLL3 e ECPR3 2 cada; SGAS3, CTAX3, DOCA3, NETC3, EEEL3, CTKA3
e JOPA3 1 cada. O motivo de cada linha está em `classificacao_trava.csv` e na proposta.

Dois avisos sobre o grupo 2:

- **Natureza do direito.** Em 66 linhas (16 companhias) o FRE diz dividendo igual ou PN 10% maior. Em 15 linhas (6 companhias: CEPE3, CEED3,
  PATI3, BDLL3, EEEL3, CTAX3) a preferencial tem prioridade em dividendo mínimo ou fixo calculado sobre o capital. Não há múltiplo por ação,
  mas é um direito de outra natureza: a diferença de preço pode vir do direito, não só da liquidez. Coluna `h_fre_sub`.
- **Data do FRE.** Os dados abertos guardam só a última versão do FRE de cada ano. Em 70 das 81 linhas o FRE citado foi recebido até o mês
  da linha; em 11, depois (coluna `fre_recebido_depois_do_mes`). O texto do direito, da conversão e do reembolso foi lido inteiro em todos
  os anos de 2010 a 2023 das 22 companhias, com busca por "vezes", "razão", "proporção", "múltiplo" e "unit": não há múltiplo, e as
  conversões descritas são de 1 para 1. A categoria não muda dentro de cada companhia, com uma exceção (008672, que passa a ter
  múltiplo em 2021 e por isso tem a linha de 2023 no grupo 1).

**Grupo 3 (80 linhas, 22 companhias), pelo critério que falha.** Uma linha pode falhar em mais de um.

| Causa | Linhas | O que falta |
|---|---|---|
| Sem FRE do ano ou do anterior com o direito das classes da troca | 39 | TXRX3 de 2024 a 2026 (13), ESTR3 (6), MWET3 em 2020-2021 (4), SNSY3 (4), EMAE3 em 2025 (4), CEBR3 em 2015 (3, sem a linha da ON), MAPT3, TEKA3, CEED3 e SOND3 de 2024 em diante, TENE7 (o FRE não separa PNA de PNC). De 2024 em diante a tabela não é publicada: pede o pacote do RAD |
| O texto do FRE não informa ("sim", "vide item 18.2") | 11 | Estatuto ou item 18.1 do FRE: MAPT3 (6), ESTR3 (3), SCLO3 (2) |
| Quantidade reconstruída depois do documento | 16 | ITR ou FRE posterior ao evento: PATI3 em 2016-2017 (6), MWET3 em 2015-2016 (6), CTKA3 em 2016 (2), DOHL3 em 2011-08, EMAE3 em 2025-07. Em 14 há marcador EG/EB depois do documento |
| Quantidade fracionária, sem reconstrução registrada | 12 | A quantidade da classe não é um número inteiro lido do documento (divisão estimada entre classes de PN, ou ajuste): MLFT3 em 2017 (3), CEPE3 em 2020-2021 (3), MRSA5B em 2020-08/09 (2), COCE3, SNSY3, SOND3 |
| A tabela não marca a quantidade como comprovada completa | 2 | ENMT4 em 2016-12 e 2017-02 |
| A classe mais líquida não negociou no mês | 9 | Não é documento: o preço de referência é carregado de mês anterior |

Em 42 das 80 só o FRE falta (passam de a a f). Quatro são formação da base viva: ESTR3 em 2015-12, MLFT3 em 2017-03, MWET3 em 2021-03 e
EMAE3 em 2025-09.

## 5. A proposta de `liquidez_conferida.json`

Arquivo: `parte_n/proposta_liquidez_conferida.json`, com 81 entradas. **Não foi aplicada.**

- Esquema lido do código (`ler_conferidas`): a lista fica na chave `conferidas`; cada entrada exige `company_id`, `ano_mes`, `documento`,
  `sha256` (64 caracteres) e `motivo`; a chave da linha é (companhia, mês) e não pode repetir. Chaves a mais são aceitas.
- `documento` cita o FRE (número, versão, referência, data de recebimento, zip dos dados abertos) e os zips da COTAHIST da janela.
- `sha256` é o do zip do FRE. Os sha256 dos zips da COTAHIST vão na chave `cotahist`. Todos foram recalculados no arquivo do PC e conferem
  com `fre_baixados.json` e com `cotahist_20261208/indice.csv`.
- A entrada vale para as duas tabelas: a liberação é por (companhia, mês). Nas 81, a classe que muda e os preços são iguais nas duas.

**Validação com o código do motor.** A proposta foi gravada numa pasta do scratchpad, lida por `ler_conferidas` (81 entradas) e passada a
`decisoes` sobre as classes das duas tabelas.

| | v15.3 | 2.24 bruta |
|---|---|---|
| Trava antes / depois | 178 / 97 | 178 / 97 |
| Linhas mudadas antes / depois | 3.127 / 3.208 | 3.139 / 3.220 |
| Saem dos casos e entram nas mudadas | 81 | 81 |
| Só as propostas mudam | sim | sim |
| Soma do valor das 81, antes / depois (R$ bi) | 80,1 / 97,4 | 80,1 / 97,4 |

## 6. Padrões que pedem regra geral em vez de liberação linha a linha

| Padrão | Linhas da união | O que a regra faria |
|---|---|---|
| FATCOT diferente de 1 | **0** | Nada. Todas as séries das 180 linhas cotam por ação. No mercado à vista inteiro, o lote de mil cai de 3.140 pregões em 2010 a 420 em 2016. Ler o FATCOT em `ler_cotahist` é barato, mas não resolve nenhuma linha da trava |
| Unit do emissor negocia na janela | 10 (4 companhias) | 9 falham o critério d (VVAR 5, KROT 3, IGTI 1). A décima (CTAX3) passa ao preço próprio |
| Grupamento numa só classe | **0** achados | Nos 27 emissores que a tabela de eventos da B3 cobre, todo grupamento ou desdobramento tem a mesma data e o mesmo fator nas classes. Nos outros 21 o teste é o marcador do ESPECI |
| Grupamento com a quantidade antiga da outra classe | 3 (KROT) | Marcador EG/EB/EX/EC depois do documento da quantidade: segura a linha. Ao todo, 17 linhas têm o marcador depois do documento |
| Razão econômica entre as classes | 2 (Azul, Iguatemi) | Regra de estrutura com o FRE (como já existe em `estruturais.json` para outros casos) |
| Referência não é a classe mais líquida medida | 8 | Correção do motor: usar o preço da classe medida, ou não trocar |
| Série casada com a classe errada | 1 | Correção do motor: exigir o tipo do ISIN no casamento |
| Classe sem preço na linha e sem marca de estimada (valor por razão) | 1 (Azul) | Correção do motor: não trocar a classe com `p_*` nulo que não está marcada como estimada. Não vale para a classe estimada, que é a do "passa ao preço próprio" |
| Preço próprio carregado, sem marca de estimado | 97 | Nessas linhas a classe não negociou no mês na COTAHIST, a tabela traz um preço próprio e a coluna `estimada_*` é nula (96 das 96 conferidas na v15.3). O motor lê "teve negócio no mês". O texto da regra ("mesmo que tenha tido negócio no mês") não descreve essas linhas |
| Quantidade reconstruída, fracionária ou não comprovada | 39 | A linha não tem a quantidade lida inteira de um documento só |

Em resumo: os padrões sugeridos (lote de mil antes de alguma data, grupamento numa só classe) **não resolvem linha nenhuma**. O que os
documentos mostram é outra coisa: 3 defeitos de medida no motor (10 linhas), a unit (9), a razão econômica (2) e a quantidade antiga (3).

## 7. Opções de regra, iguais para todas as companhias

"Sem documento" é a linha do grupo 3 que a opção liberaria. Nenhuma opção libera linha dos grupos 1 e 1b.

| Opção | Linhas liberadas | Companhias | Altas / quedas | Formações | Sem documento (grupo 3) |
|---|---|---|---|---|---|
| **A. Linha a linha, com FRE** (a proposta) | 81 | 22 | 31 / 50 | 6 | 0 |
| A2. Como A, só com dividendo igual ou PN 10% maior | 66 | 16 | 18 / 48 | 6 | 0 |
| A3. Como A, só com FRE recebido até o mês | 70 | 18 | 27 / 43 | 3 | 0 |
| **B. Regra mecânica no motor, sem FRE**: libera sozinha a linha que passa nos testes a a f | 123 | 30 | 36 / 87 | 9 | 42 |
| **C. Regra mecânica só nas quedas**; as altas continuam linha a linha | 87 | 16 | 0 / 87 | 9 | 37 |

- **A** é a decisão de 09/12 como está: a trava fica, e a lista entra por um PR com a proposta. Sobram 99 linhas seguradas (6 formações).
  A2 deixa de fora as 15 linhas em que a preferencial tem prioridade sobre o capital. A3 deixa de fora as 11 com FRE posterior ao mês.
- **B** troca a conferência manual por testes que o motor consegue fazer com o que já lê (COTAHIST e a tabela). Pede mudanças de código:
  ler FATCOT e ESPECI, comparar a referência com a classe medida, olhar a unit, o tipo do ISIN e as colunas de documento da quantidade.
  Libera 42 linhas sem o FRE. Nas 180, os testes a a f seguram as 5 do grupo 1 (a Azul cai no teste e, porque a tabela não marca a
  quantidade como comprovada). O risco de B é a companhia com múltiplo entre as classes que passe nos seis testes: só o FRE pega.
- **C** parte do que os documentos mostraram: os erros que a trava pegou são quase todos altas (4 das 5 do grupo 1 e as 14 do 1b). Na queda,
  a classe pouco líquida tem preço maior que o da líquida, e o único caso com documento contra é a Iguatemi, que o teste da unit segura.
  Libera 87 quedas (50 do grupo 2 e 37 do grupo 3) e deixa as 72 altas na trava, das quais 31 saem pela proposta.
- Em todas as opções as 19 linhas dos grupos 1 e 1b ficam como estão. As 3 da Kroton pedem a conferência da quantidade de PN.

## 8. O que não foi feito

- Não foi lido o estatuto nem o pacote do RAD de nenhuma companhia: só a tabela `direito_acao` dos dados abertos. As 50 linhas do grupo 3
  por falta ou silêncio do FRE podem mudar de grupo com esse documento.
- A classificação do texto do FRE em "sem múltiplo", "não informa" e "múltiplo" foi feita por leitura, companhia a companhia (37), e está
  fixada no script `n_4_classificar.py.txt` (conjuntos `E1`, `E1B`, `EU`). O texto lido está em
  `C:/motor_execucoes/conferencia_20261209_klmn/saida/parte_n/fre_direito_acao.csv` (884 linhas).
- "Sem múltiplo" não quer dizer direito igual: inclui a PN com dividendo 10% maior e a com prioridade em dividendo mínimo.
- As formações são as da medição L5 (`conferencia_20261209/saida/l5_classes_formacoes.csv`), como na parte C.
- Não foi medido o efeito nos fatores nem na base viva. A camada do motor (erro provado e estrutura antes da liquidez) não foi rodada: só
  `decisoes`, como na parte C.

## 9. Arquivos

Em `parte_n/`:

- `LEIA_ME.md`, este arquivo.
- `classificacao_trava.csv`: 180 linhas, com a lista de origem, o grupo, o subgrupo, o motivo, as classes que mudam, cada critério, o
  documento da quantidade, o FRE e os zips da COTAHIST com sha256.
- `proposta_liquidez_conferida.json`: 81 entradas no esquema de `ler_conferidas`.
- `resumo_parte_n.json`: os números deste arquivo, a validação e as opções.

Em `scripts/`:

- `n_1_extrair_cotahist.py.txt`: une as duas listas e extrai da COTAHIST os pregões dos emissores, com FATCOT e ESPECI.
- `n_2_evidencia.py.txt`: evidência bruta por linha (preços do mês e da janela, papel do preço de referência, unit).
- `n_3_documentos.py.txt`: direitos das ações no FRE dos dados abertos e sha256 dos zips.
- `n_4_classificar.py.txt`: os critérios e a classificação.
- `n_5_proposta.py.txt`: a proposta, a validação com `ler_conferidas` e `decisoes`, e os números das opções.

No PC, em `C:/motor_execucoes/conferencia_20261209_klmn/saida/parte_n/`: `cotahist_emissores_trava.parquet`, `cotahist_mensal_emissores.parquet`,
`uniao_trava.parquet`, `evidencia_bruta.csv`, `fre_direito_acao.csv`, `fre_documentos.csv`, `fre_zips_sha256.json`, `classificacao_trava.parquet`.
