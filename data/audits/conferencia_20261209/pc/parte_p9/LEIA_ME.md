# Parte P9 (tópico da 008605): medição do PR 49, antes com antes e o fracionário que marca o evento

Data: 11/12/2026, no PC. Pedido: `pc/pedidos_008605/PEDIDO_P9.md` (branch `claude/project-thread-ikaxnv`, 54e1061a).

**Código usado:**
- o PR 49, branch `claude/antes-com-antes-20261211`, head fb37a1bd, em `motor_p9`;
- o master público 5cfa6883, em `motor_p9m`.

Dos dois, exportei só `marketdata/` e `data/live/capitalizacao`.

**Como rodou:**
- tudo pelo `conferir --teto 4`, com pico de 2,2 GB;
- sem RAD, sem baixar nada, sem gravar nada em `data/live`;
- as cotações vêm dos 18 zips `C:/motor_execucoes/cotahist_20261208/COTAHIST_A2009..2026.ZIP`, com os sha256 em `p9_1_resultado.json`.

## 1. Cotações novas

| | pregões |
|---|---:|
| antigas: só lote padrão, parquet da P1 | 3.248.883 |
| novas: `ler_cotahist` do branch | 3.254.078 |
| lote padrão das novas igual às antigas, coluna a coluna | **sim** |
| fracionário com marcador (EG/EB/EC, sozinho ou composto) | 5.195, de 289 emissores |

**Fracionário por marcador:**

| marcador | pregões |
|---|---:|
| EB | 2.202 |
| EG | 1.460 |
| EDB | 795 |
| EJB | 222 |
| EC | 175 |
| EBG | 167 |
| outros | 174 |

O fracionário aparece em todos os anos, de 170 pregões (2009) a 489 (2021). A lista está em `fracionario_com_marcador.csv`.

## 2. Liquidez da classe nos três estados

| estado | código | conferidas | cotações | trava v15.3 | trava 2.24 bruta |
|---|---|---|---|---:|---:|
| A | master | master (158) | antigas | 63 (41 altas, 22 quedas) | 65 (41, 24) |
| B | branch | branch (159) | antigas | 62 (41, 21) | 64 (41, 23) |
| C | branch | branch (159) | novas | 62 (41, 21) | 64 (41, 23) |

Para separar as causas, rodei também dois estados de diagnóstico:
- **C0:** C com as conferidas do master. Trava de 63 e 65.
- **Cx:** C com `antes_com_antes` desligada, ou seja, só o marcador do fracionário. Trava de 61 e 63.

## 3. O que muda e por quê (`mudancas_p9.csv`)

As duas tabelas dão o mesmo resultado.

**De A para B.**
- Nenhum preço e nenhuma origem de classe muda.
- Só um caso muda: **008605 2016-05 sai da trava** (`queda_acima_do_limite`).
- A causa é a entrada nova em `liquidez_conferida.json` (`tipo_de_prova: antes_com_antes`), não o código. Com as cotações antigas não existe o marcador do evento, então `antes_com_antes` nem é consultada.
- A prova é o C0: com as conferidas do master, a linha volta à trava.

**De B para C.** Nada muda nas duas tabelas: nem classe, nem origem, nem caso.

O efeito de cada parte do PR só aparece separando os estados:

| | o que acontece | linhas |
|---|---|---|
| **o marcador do fracionário sozinho (B → Cx)** | muda a ON da 008605 em 2016-05 e 2016-06: `passa_a_preco_da_mais_liquida` 0,98 vira `abaixo_do_limite_sem_preco_de_referencia` 5,21, porque o preço próprio de 01/04/2016 fica de antes do evento. Com isso, 2016-06 sairia da trava | 2 |
| **`antes_com_antes` (Cx → C)** | desfaz exatamente essas 2 mudanças | 2 |

**Na base inteira,** os 5.195 pregões do fracionário só alcançam essas duas linhas da 008605, e a regra nova as devolve ao estado de B.

**Efeito na trava:**

| tabela | altas | quedas |
|---|---|---|
| v15.3 | 41 → 41 | 22 → 21 |
| 2.24 bruta | 41 → 41 | 24 → 23 |

A única saída é a 008605 2016-05, pela entrada conferida.

**As duas confirmações do pedido:**
- **008605 2016-05 sai da trava em C:** sim. ON e PN a 0,98, o preço da PN de 27/04/2016, com a quantidade do FRE de 02/12/2015 (2.083.440 ON e 4.166.880 PN).
- **011223 em 2016 continua barrada:** sim, nos cinco estados.
  - Em 2016-02, a ON fica `preco_proprio_antes_de_evento_de_quantidade` (11,00), com a PNA como mais líquida (3,96).
  - Em 2016-01, a ON é `igual` (11,00), com a PNA a 5,00.
  - Nenhum mês de 2016 da 011223 está na trava em nenhum estado: a barra é a do preço, não a da trava.

## 4. Amostra conferida

A regra nova só alcança as duas linhas da 008605, então a amostra são elas.

- **FRE:** o 17.3 do FRE ref 2016 v1 (RAD 56855, entregue em 2016-05-25), já conferido na P7, traz o grupamento de 30 para 1 aprovado em 27/04/2016: 2.083.440 ON e 4.166.880 PN viram 69.448 e 138.896.
- **B3, lote padrão (COTAHIST 2016):** MTIG4 negocia até 27/04/2016 a 0,98 e volta em 06/07/2016 a 21,00.
- **B3, fracionário:** entre essas datas, só a MTIG4F negocia, sempre com `PN  EG`: 28/04 a 21,00, 29/04 a 22,00, 03/05 a 22,00 e 06/05 a 24,98. Isso é cerca de 30 vezes o preço de antes.
- **Linha da tabela (2016-05 e 2016-06):** `ref_efetiva` 2015-12-02 nas duas classes, `n_eventos` 0, e nenhum negócio de classe da linha no lote padrão depois do evento. As condições de `antes_com_antes` valem nos dois meses.

**Observação 1. A 008605 2016-06 continua na trava** (`queda_acima_do_limite`, me_documental 14,94 mi).
- O mecanismo é o mesmo de 2016-05: quantidade de antes, preço de antes, lote padrão parado até 06/07.
- O que a libera em 2016-05 é a entrada em `liquidez_conferida.json`, e 2016-06 não tem entrada.
- `antes_com_antes` só impede que o marcador do fracionário mude a origem; ela não tira a linha da trava.
- Se a regra é tirar da trava a linha inteira de antes do evento, 2016-06 precisa da mesma prova, com a mesma fonte.
- O erro provado da P7 cobre de 2016-07 a 2017-01, não 2016-06.

**Observação 2.** A MTIG4F também traz `PN  EG` em 29/05, 03/06, 09/06 e 10/06/2015. Pode ser um grupamento anterior da 008605. Não muda nenhuma linha (B → Cx só alcança 2016), mas convém conferir no 17.3 do FRE de 2015.

## Arquivos

- `p9_1_resultado.json`: contagens, os estados, as linhas da 008605 e da 011223, os sha256 dos zips.
- `mudancas_p9.csv`: classes e casos que mudam, em todas as comparações (A→B, B→C, B→Cx, Cx→C, C0→C).
- `trava_<tabela>_<A|B|C>.csv`: as linhas da trava em cada estado.
- `fracionario_com_marcador.csv`: os 5.195 pregões do fracionário que o branch lê.
- Script: `scripts/p9_1_medir.py.txt`.
