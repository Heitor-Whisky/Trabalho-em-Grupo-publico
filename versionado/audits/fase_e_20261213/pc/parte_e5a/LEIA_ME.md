# E5a: a tesouraria das 669 linhas decidida pela regra do PR 110

Medição no PC em 14/12/2026. Só leitura: nada foi para `versionado/live`, nada foi apagado e não houve download. A pasta da T1 foi só lida.

## A pergunta

O PR 110 (head e23e1ad) leva para o código duas das três provas da T1, o balanço e o FRE (`marketdata/live/tesouraria_prova.py` e `versionado/live/capitalizacao/tesouraria_prova.json`). A composição dos documentos vizinhos deixa de decidir.

A pergunta é o que essa regra dá nos mesmos alvos da T1, comparado com o que o registro do master (145c3c9) diz hoje.

## Resposta curta

1. **Nenhuma discordância entre certa e trocada.** Nenhum documento que o registro dá como certo sai escala trocada, e nenhum que o registro dá como trocado sai certo.
2. **Os casos pedidos saem como esperado:**
   - Grendene 88803 e 90940: escala trocada, pelo balanço e pelo FRE;
   - TAM 17420 e T4F 67652: escala trocada, pelo balanço;
   - 022055 146030: sem prova (o balanço aceita os dois lados e não há FRE datado).
3. **A regra deixa sem prova 59 pares documento-classe**, 221 linhas mensais na v15.3 e 224 na 2.24 bruta. Quase todos já estão resolvidos no registro pela leitura da T2:
   - **CEG 016616, 25 documentos:** o balanço não tem conta de tesouraria, não há movimentação no FRE e não sobrou zip com o item 15.1. A regra não decide; o registro tem escala trocada.
   - **Wetzel 011991:** pela regra principal, sem prova. Com o item 15.1 lido dos zips do RAD, os 7 documentos de 2020 e 2021 saem escala trocada nas duas classes. O registro só tem a ON.
4. **Dois documentos FRE contrariam o registro, e os dois por posição superada, um caso que a regra não trata:**
   - **Metisa 008753, FRE 7355 (11 linhas):** a regra dá escala trocada. O registro diz posição superada: a tesouraria foi cancelada em 2010, e a posição certa é 1.100, não 235.517 / 1.000.
   - **Oi 011312, FRE 82968 (3 linhas):** a regra dá certa. O registro diz posição superada: as ações foram vendidas em 2018.
5. **A regra é idêntica à T1 no balanço:** os 189 alvos dão o mesmo resultado. As diferenças no FRE vêm de três coisas do passo 1b da T1 que `decidir` não faz (ver "Regressão contra a T1").
6. **Tempo e memória:** a rodada principal levou 47 s, com pico de 0,32 GB.

## Como foi feito

**Código.** O worktree `C:/motor_execucoes/wt_e5a_codigo` ficou em e23e1ad, conferido pelo script. Em cada alvo, `tesouraria_prova.decidir` é chamada com a regra do JSON do PR.

**Alvos:** os da T1, `docs_pendentes.csv`.
- 160 pares documento-classe suspeitos (153 documentos), com o fator 1/1000. São as 669 linhas na v15.3 e 676 na 2.24 bruta.
- 29 vizinhos do erro contrário, com o fator 1000.

**Leitores, os da T1** (`e5a_1_provas.py`):
- Índice e balanço: o índice dos zips da CVM e os BPP (contas 2.03* com "tesouraria" no nome, último exercício).
- Composição: só serve para achar o balanço do documento FRE e para a tesouraria da outra classe, como na T1. Não decide.
- Preços: os caches da T1 (`mapa_series` aceito e COTAHIST bruta), só lidos, com sha256 em `fontes_e5a.json`.
- FRE: a movimentação da tesouraria dos trechos do RAD.

**O FRE que decide** é só a movimentação datada do RAD. A posição acionária dos dados abertos ficou fora: desde o passo 1b da T1 ela não decide, porque não tem data.

### O item 15.1 (posição acionária do RAD)

- **Não está nos trechos.** Nenhum dos 25.012 trechos traz `ControleAcionario.xml`. A linha `AcoesTesouraria` só existe dentro do `.fre` de cada pacote do RAD.
- **Cobertura:** a lista marca 720 pacotes FRE como não apagados. Para as companhias da T1, 47 estão nessa situação; 25 deles não estão mais no PC e 2 não têm a linha. Sobram 20 pacotes, só de duas companhias: Wetzel 011991 (FRE de 2018 a 2022) e 014460.
- **Como entrou:** foi lido à parte (`e5a_0_item15_1.py`, com `python -I` e só a biblioteca padrão), sem baixar nada.
- **Data:** a de referência do FRE, 1º de janeiro do ano, como pedido.
- **Fração:** quantidade dividida pelo capital da classe. Esses pacotes estão como `sem_leitura` nos trechos, então o capital é a linha Total do topo do próprio item 15.1. Na Wetzel são 686.001 ON e 1.372.002 PN, e a fração da tesouraria fica em 0,0156% e 0,0158%.
- **Uso:** é uma variante (`veredito_com_15_1`), que não muda o veredito principal.

## O registro do master, e um ajuste no que a nota supunha

- **`conferidos.json`, `tesouraria_conferida`:** 111 documentos, todos "certa como está". A entrada é por documento e vale para as classes dele.
- **`erro_provado.csv`, camadas `conferencia_t1_20261211` (17 linhas) e `conferencia_t2_20261211` (227):** essas linhas **não são todas escala trocada**. Pelo motivo, a causa é esta (mapa `CAUSA` em `e5a_2_comparar.py`):

| causa | companhias |
|---|---|
| escala trocada (tesouraria ÷ 1.000) | TAM 016390, Grendene 019615, 022055, T4F 022454, CEG 016616, Wetzel 011991 (só ON) |
| escala trocada contrária (× 1.000) | Contax 019100 (16456), BR Malls 019909, CSU 020044 |
| outra causa: tesouraria igual às emitidas | Celgpar 021393 |
| outra causa: posição superada | Metisa 008753, Oi 011312 |
| outra causa: valor em R$ digitado como quantidade | Plano & Plano 025070 (1.527 → 400.000) |

O documento e a classe vêm do texto (`"ITR 17420 v1 ..."` e `"...): PN: ..."`). O script confere que toda companhia das duas camadas está no mapa.

## Resultado: veredito automático × registro (`tabela_veredito_x_registro.csv`)

Só os suspeitos. Linhas mensais que paravam:

| veredito da regra | registro do master | linhas v15.3 | linhas 2.24 bruta | pares doc-classe |
|---|---|---:|---:|---:|
| certa | certa | 322 | 326 | 92 |
| certa | posição superada (Oi) | 3 | 3 | 1 |
| escala trocada | escala trocada | 15 | 15 | 4 |
| escala trocada | posição superada (Metisa) | 11 | 11 | 1 |
| outra causa | tesouraria igual às emitidas | 97 | 97 | 3 |
| sem prova | certa | 105 | 107 | 19 |
| sem prova | escala trocada | 95 | 96 | 33 |
| sem prova | fora do registro | 21 | 21 | 7 |
| **total** | | **669** | **676** | **160** |

**O controle fecha:** as linhas somam as pendentes de `lista_<tabela>.csv` da T1, 669 e 676. As outras 13 de cada lista o master já resolvia.

### Discordâncias certa × trocada (`discordancias_certa_x_trocada.csv`)

Nenhuma.

### As outras diferenças (`outras_diferencas.csv`), ambas por posição superada

**Metisa 008753, FRE 7355 (PN), 11 linhas: a regra dá escala trocada.**
- A referência é a entrega do FRE, 09/05/2011. A observação mais próxima é a do RAD 8318: 500 PN em 31/12/2010, mil vezes menor que os 235.517 da tabela.
- Só que a posição de 235.517 é de 31/12/2009 e está certa. Em 2010 as ações foram canceladas.
- Se a regra corrigisse sozinha, poria 235,5 no lugar de 1.100 (a posição do ITR 1T11, que é a do registro).
- Com a referência da T1, a data da tesouraria (`tes_ref`), a regra dá certa. Também não seria a resposta do registro: falta a regra da posição superada.

**Oi 011312, FRE 82968 (ON), 3 linhas: a regra dá certa.**
- A posição decisiva é a de 31/12/2018 (RAD 92169 e 92137): 32.030.599 ON.
- A fração dela, 0,55%, fica na mesma grandeza da fração da tabela.
- O registro troca 148.282.004 por 32.030.000: a posição superada pela venda de 2018.

### Os sem prova (`sem_prova.csv`, 59 pares, com a causa de cada um)

| companhia | pares | linhas v15.3 | registro | por que a regra não decide |
|---|---:|---:|---|---|
| CEG 016616 | 25 | 72 | escala trocada (T2, relatório da administração) | sem conta no balanço e sem FRE datado |
| Wetzel 011991, ON | 7 | 21 | escala trocada (T2, item 15.1) | sem conta no balanço, sem movimentação no FRE; com o 15.1, escala trocada |
| Wetzel 011991, PN | 7 | 21 | fora do registro | o mesmo; com o 15.1, escala trocada (217 PN no FRE) |
| 022055 146030 | 1 | 2 | escala trocada (T1, só pela composição) | o balanço aceita os dois lados: R$ 1,24 milhão dá R$ 0,09 ou R$ 92, numa faixa de R$ 0,17 a 45,8; sem FRE |
| Eletrobras 002437 | 13 | 32 | certa (T2) | o balanço aceita os dois lados (a conta junta ON e PN); sem FRE datado |
| Petrobras 009512, 137205 | 1 | 3 | certa (T2) | sem conta no balanço; sem FRE datado |
| Contax 019100, 44808 | 1 | 62 | certa (T2) | o balanço aceita os dois lados; FRE sem observação decisiva |
| OranjeBTC 027910 | 4 | 8 | certa (T2) | o balanço não decide (ambos ou nenhum); sem FRE |

Em todos, o documento continua parando até ser lido. Mas todos os que estão no registro já foram lidos pela T2 ou pela T1, então o master não para neles.

**Só ficariam parados os 7 pares da Wetzel PN.** Pela regra principal ficam sem prova; com o item 15.1, saem escala trocada.

### Os vizinhos do erro contrário (`vizinhos.csv`, 29)

Erro contrário não é parada, por isso ficam numa tabela à parte.

| veredito da regra | registro | quantos |
|---|---|---:|
| escala trocada contrária | escala trocada contrária (019100 16456, 019909 86211, 020044 136781) | 3 |
| escala trocada contrária | valor em R$ como quantidade (Plano & Plano 109790) | 1 |
| escala trocada contrária | fora do registro (019100 34778, Oi 86745, 021180 126672, 027677 144697) | 4 |
| certa | fora do registro | 10 |
| sem prova | fora do registro | 11 |

- Na **Plano & Plano** a regra multiplicaria 1.527 por 1.000. O registro, pela nota do ITR, põe 400.000: o 1.527 é o valor em R$ mil.
- Os 4 contrários fora do registro **não param** e ficam como informação. Três deles a T1 deixava em conflito pela composição.

## Regressão contra a T1 (`regressao_*.csv`)

**Balanço:** igual à prova (2) da T1 nos 189 alvos (0 diferenças). Mesma regra, mesmos insumos.

**FRE:** 117 diferenças, todas explicadas.
- **113 só no nome.** A T1 dava `sem_observacao_decisiva` quando só havia a posição acionária dos dados abertos, que não decide; `decidir` não a recebe e dá `sem_fre`.
- **4 pela referência do documento FRE.** `decidir` usa a entrega, e a T1 (passo 1b) usava a `tes_ref`: Metisa 7355 e 16543, CEG 74060 e 020990 8004. Com a `tes_ref`, os quatro saem certa (`variante_tes_ref.csv`).

**Veredito:** 65 diferenças.
- 51 suspeitos e 7 vizinhos passam de certa para sem prova, porque só a composição os sustentava.
- 022055 146030 passa de escala trocada para sem prova, pelo mesmo motivo.
- O vizinho 002437 125782 perde a escala trocada contrária, que também vinha só da composição.
- Oi 82968 passa de sem prova para certa: o conflito vinha da composição.
- Três vizinhos (Oi 86745, 021180 126672 e 027677 144697) passam de sem prova para escala trocada contrária, pelo mesmo motivo.
- Metisa 7355 passa de outra causa para escala trocada: posição superada e `tes_ref`.

**O que `decidir` não traz do passo 1b da T1:**
- **a `tes_ref` como referência do documento FRE:** muda a Metisa 7355 e 3 vizinhos;
- **a posição superada:** muda a Metisa 7355; a Oi 82968 é o mesmo caso, que a T1 também não tratava;
- **o filtro dos dígitos do ITR em milhares:** não mudou nenhum veredito aqui, porque ele só agia sobre a posição acionária, que não entra.

**Wetzel e CEG, o que a regra dá:**
- CEG 016616: sem prova nos 25 documentos e no vizinho 74060. Não há conta no balanço nem FRE datado, e não há zip com o 15.1.
- Wetzel 011991: sem prova pela regra principal. Com o 15.1, escala trocada nos 7 documentos de 2020 e 2021, ON e PN. O ITR 130113 (2023), vizinho, continua sem prova: a posição mais próxima é a de 01/01/2022, a mais de 366 dias.

## Tempo e memória (`rodadas_picos.txt`)

| passo | tempo | pico |
|---|---:|---:|
| e5a_0, item 15.1 dos zips do RAD | 0,8 a 1,1 s | 0,06 GB |
| e5a_1, provas (lendo os zips da CVM e guardando o cache dos leitores) | 47 s | 0,32 GB |
| e5a_1, provas (com o cache, rodada final) | 3,9 s | 0,32 GB |
| e5a_2, comparação | 0,5 s | 0,04 GB |

Tudo rodou pelo `conferir --teto 4`, um passo por vez.

A T1 levou 62 minutos, porque montava o `mapa_series` e lia a COTAHIST. Aqui esses caches da T1 foram só lidos.

Na lista acima há duas falhas, nenhuma com efeito na saída:
- a primeira rodada do e5a_0 caiu porque `leitura_trecho` vem `null`;
- a primeira do e5a_2 caiu no controle das 669 linhas, que contava a lista inteira em vez das pendentes.

## Arquivos

| arquivo | o que é |
|---|---|
| `provas_e5a.csv` | um alvo por linha: balanço (valor, custos, faixa, contas), FRE (decisivas, sha256), veredito e as duas variantes |
| `fre_observacoes_e5a.csv` | todas as observações do FRE de cada alvo, por variante |
| `item15_1_rad.csv`, `item15_1_rad_sem_linha.csv` | o item 15.1 lido dos zips, e os pacotes sem ele |
| `veredito_e_registro.csv` | o veredito, o registro e o da T1, alvo a alvo |
| `tabela_veredito_x_registro.csv`, `comparacao_e5a.json` | a tabela acima |
| `discordancias_certa_x_trocada.csv`, `outras_diferencas.csv`, `sem_prova.csv`, `vizinhos.csv` | as listas |
| `casos_pedidos.csv` | Grendene, TAM, T4F, 022055, CEG e Wetzel |
| `variante_com_15_1.csv`, `variante_tes_ref.csv` | onde as variantes mudam o veredito |
| `regressao_*.csv` | as diferenças contra a T1 |
| `fontes_e5a.json` | sha256 de cada zip, dos caches da T1, dos trechos e do item 15.1 |
| `scripts/` | `e5a_0_item15_1.py`, `e5a_isolado.py` (lançador com `python -I`), `e5a_1_provas.py`, `e5a_2_comparar.py`, `rodar.sh` |

A pasta de trabalho é `C:/motor_execucoes/fase_e_20261214/e5a`. Ela guarda o cache dos leitores e a cópia do registro; não foi apagada.
