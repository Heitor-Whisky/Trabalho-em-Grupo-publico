# E5f: posição de tesouraria superada na tabela inteira (M4 da revisão do PR 110)

Esta parte só mede; não propõe nenhuma linha. O código é o master do público em 330aabc, que traz `marketdata/live/tesouraria_registro.py`. O script é `scripts/e5f_medir.py`.

## Tabelas medidas

Medi duas tabelas:

- a contemporânea da v15.3;
- a 2.24 bruta.

A FF3 2.25 definitiva ainda rodava (`sob_trava.py`, pid 34880, na etapa e02), por isso a 2.25 não entrou. Também fica para depois a conta de quantas linhas a 2.25 resolve em relação à 2.24. O script aceita a 2.25 como terceiro argumento e conta à parte as linhas que faltam na 2.25.

## Como medi

O universo é cada linha mensal e cada classe (ON, PN) que tem documento de tesouraria: `tes_doc_<k>` ou, na falta dele, `doc_<k>`.

**Referência do documento.** Se o documento é um FRE, a referência é `tes_ref_<k>`. Nos demais, é o `dt_refer` do documento.

**Posições datadas da mesma classe.** Vêm de duas fontes:

- a composição dos ITR/DFP de todas as companhias. Nos zips só existe a partir de 2020; a data é o `dt_refer` e a entrega é o `DT_RECEB` do índice;
- a movimentação da tesouraria dos FRE do RAD, com os mesmos leitores da E5c. A data é o fim do exercício e a entrega é a da lista do RAD.

São 38.218 posições de composição e 29.058 do RAD.

**A trava.** É `tr.posicao_superada(posicoes, referencia, tes_<k>, a da linha, rule)`, com `limite_posicao_superada` = 0,005.

**Caso inverso.** É a linha com tesouraria 0 ou nula. A chamada é a mesma, com verdadeira = 0. As 20.011 classes inversas cujo único documento é um FRE sem `tes_ref` ficam de fora, porque não há referência.

**Efeito no valor.** É preço × (tesouraria da tabela − posição superadora), em % do `me_documental`. O preço segue a regra da T2:

- me_k / q_k;
- sem quantidade, p_k;
- sem ele, a cotação da classe mais líquida, só se as outras classes têm q = 0.

Uma classe com q = 0 e me_k vazio fica fora do valor.

**Medida conservadora.** Também calculo o efeito pela **última** posição conhecida até a data a, e não só pela posição que superou. Uma ida e volta (100 → 150 → 100) trava, mas não deixa diferença na data a.

**Resposta conhecida.** As 100 linhas que a guarda da E5c travou nos documentos certa travam aqui também, na mesma tabela, companhia, mês e classe: 100 de 100. O leitor portado para todas as companhias reproduz o da E5c.

## Resultado por tabela

| | v15.3 | 2.24 bruta |
|---|---:|---:|
| linhas mensais | 59.650 | 59.971 |
| classes checadas (direto / inverso) | 27.137 / 59.821 | 27.318 / 60.280 |
| classes travadas (direto / inverso) | 1.525 / 198 | 1.510 / 196 |
| **linhas travadas** | **1.574** | **1.560** |
| **companhias** | **106** | **102** |
| efeito < 0,1% | 592 | 639 |
| efeito 0,1–1% | 577 | 521 |
| efeito 1–5% | 276 | 271 |
| efeito > 5% | 129 (13 companhias) | 129 (13 companhias) |
| pela última posição: a última já volta ao valor da tabela | 41 | 41 |
| pela última posição: > 5% | 101 | 101 |
| linhas que já têm linha de tesouraria no registro | 66 | 66 |
| classes de documento já em tesouraria_conferida | 48 | 48 |
| fonte da posição superadora: RAD / composição | 1.698 / 25 | 1.698 / 8 |
| classes fora do valor ou sem preço | 97 / 0 | 97 / 24 |

**Por ano.** As travas ficam em 2011–2020: de 127 a 202 linhas por ano até 2019, 63 em 2020 e nenhuma de 2021 a 2025. Em 2026 são 19 linhas na v15.3 e 5 na 2.24.

A partir de 2020, cada ITR traz a composição, e o documento da tabela é sempre o trimestre mais recente; nada o supera. Antes de 2020, só o FRE anual do RAD pode superar a posição, e ele chega meses depois do documento. A distância mediana entre a referência do documento e a entrega da posição superadora é de 530 dias.

Em 2026, as linhas continuam no ITR do 3T25 depois da entrega do DFP 2025, e o DFP traz composição nova.

**Arquivos.** As 30 maiores linhas de cada tabela estão em `saidas/top30_<tabela>.csv`. As linhas estão em `saidas/linhas_travadas_<tabela>.csv` e as classes em `saidas/classes_travadas.csv`.

## Cinco casos grandes conferidos à mão no documento citado

O script é `scripts/e5f_casos_a_mao.py` e a saída `saidas/casos_a_mao.json`. Ele lê o trecho do RAD (movimentação e capital) e a linha da composição no zip da CVM, sem passar pelas saídas da medição.

| caso | linha | tabela | posição superadora | leitura do documento | trava é |
|---|---|---|---|---|---|
| A | 006173, 2015-01..05, ON e PN | ITR 33044 (ref 2013-09-30): ON 257.018,71, PN 873.536,41 | FRE RAD 43483/45306, 2013-12-31: ON 2.827.206, PN 9.608.901 | A movimentação no FRE é constante de 2011 a 2013 (2.827.206 e 9.608.901; nenhuma compra, venda ou cancelamento). A tabela dividiu por 11 (2.827.206 / 11 = 257.018,7), porque houve um grupamento depois de 2013; o capital do FRE em 19/12/2014 é de 8.439.322 ON. A posição do RAD está em ações antes do grupamento. | **falsa**: a unidade do evento, não uma posição nova; efeito de −68% é artefato |
| B | 020451, 2017-05..2018-04, ON | ITR 60651 (ref 2016-09-30): 16.020.000 | FRE RAD 66936, 2016-12-31: 1.580.963 | Saldo de 1.371.273 em 2015, mais 209.690 comprados em 2016, dá 1.580.963. O saldo nunca passou de 1,9 milhão desde 2014, e o capital é de 25.575.200 ON. Os 16.020.000 da tabela não cabem na história. | **verdadeira**; o número da tabela é suspeito (+52%) |
| C | 016101, 2017-05..10, ON | ITR 60464 (ref 2016-09-30): 1.050.300 | FRE RAD 66322, 2016-12-31: 14.160.532 | Em 2016: saldo inicial de 10.584.756, mais 4.503.600 comprados, menos 927.824 vendidos, dá 14.160.532. No 3T16 o saldo estaria entre 10 e 14 milhões, não em 1,05 milhão. | **verdadeira**; o número da tabela é suspeito (−48,6%) |
| D | 020710, 2016-06..2017-04, ON | FRE 56687 (tes_ref 2014-12-31): 1.218.772,2 | FRE RAD 57251, 2015-12-31: 6.093.861 | A movimentação é constante (6.093.861) de 2013 a 2015, e o capital é de 91.711.620 ON desde 28/04/2014. O FRE não mostra nenhum evento, e mesmo assim a tabela dividiu por 5 (6.093.861 / 5 = 1.218.772,2). | **verdadeira**; o defeito está no fator da tabela (−28,5%); a conferir |
| E | 023574 (IMC), 2026-03..07, PN, caso inverso | ITR 153638 (ref 2025-09-30): PN 0 | composição do DFP 155861, 2025-12-31: PN 9.265.000 | A composição do DFP 2025 repete na PN os números da ON: capital 2.863.695.300 e tesouraria 9.265.000 nas duas classes. A IMC só tem ON. É um erro do dado da CVM, do tipo classe copiada. | **falsa**; sem efeito, porque a PN está fora do valor |

## O que os casos mostram sobre a regra

1. **A trava não ajusta a posição pelo evento.**
   - A tabela converte a quantidade do documento para as ações da data a.
   - A posição do RAD ou da composição está nas ações da sua própria data.
   - Quando há grupamento ou desdobramento entre as duas datas, a trava dispara sem posição nova. Foi o caso A.
   - Há 143 classes travadas com tesouraria fracionária na tabela, sinal de que um fator de evento foi aplicado. Nem todas são artefato: no caso D, o fator é que está errado.
   - Antes de virar regra que bloqueia, a posição superadora precisa passar pelos mesmos fatores de evento que a tabela aplica entre a data da posição e a data a.
2. **A composição pode trazer uma classe copiada.** No caso E, é o mesmo padrão da regra ITR×FRE da 2.25. Uma posição superadora de composição com ON = PN deveria ser conferida contra o capital antes de valer.
3. **As travas verdadeiras grandes (B, C e D) acham defeitos da tabela, não da tesouraria.** Nos três, o número que a tabela usa não cabe na movimentação do FRE. A trava funciona como detector desses casos, e é para isso que serve.

## Como rodou

A medição rodou por `python -m marketdata conferir --esperar --teto 4`, que é o vigia de memória com teto de 4 GB e um trabalho por vez.

- Esperou a FF3 2.25 na fila das 06:05 às 06:39.
- Levou 10,4 s, com pico de 0,34 GB.

Os casos à mão rodaram com `python -I`, só leitura e em menos de 5 s. O índice dos documentos vem do cache de leitores da E5c. A pasta de trabalho é `C:/motor_execucoes/fase_e_20261214/e5f`.

Não baixei nem apaguei nada.
