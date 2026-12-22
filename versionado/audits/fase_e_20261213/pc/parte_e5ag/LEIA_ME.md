# E5ag: leitura do pacote e5af (itens A a F)

Esta parte só lê a saída `C:/motor_execucoes/ff3_pacote_v2_25_e5af`. Não houve rodada nem download, e nada foi apagado.

Os scripts estão em `scripts/` e rodaram por `python -m marketdata conferir --teto 4` (`rodar.sh`). A primeira versão de `e5ag_ler.py` passou de 4 GB e foi refeita com junção por data; a versão final ficou em 0,54 GB.

A quarta leitura (`e5ag_ler4.py`) veio da revisão. Ela refaz a varredura do item B, lista os saltos do item A e lê os fluxos de 025399 e 013765.

Os veredictos estão em `saidas/<item>_veredito*.csv`, com as mesmas colunas em todos: documento usado, quantidade, vizinho, quantidade do vizinho, razão, veredito e prova entregue até a data. As tabelas brutas de cada leitura estão ao lado e os logs em `logs/`. As contagens são de linhas×espécie.

## Critério

Uma linha está **errada** em dois casos:

- a quantidade difere da dos documentos vizinhos (ITR/DFP ou FRE, antes e depois, na mesma base), e esses vizinhos concordam entre si;
- ou ela faz um salto de mais de 20%, sem evento no ledger, que depois volta.

A **prova** é um documento entregue até a data da linha que traga o número certo. Sem essa prova, a regra do projeto deixa a linha NA.

Os saltos sem evento das 7 companhias estão em `A_saltos_sem_evento.csv` (28 linhas×espécie). Só os que voltam foram julgados.

## A. Versões do RAD sem balanço que decida

**Erradas: 25 linhas×espécie.** 11 têm prova entregue até a data; 14 ficam NA.

| Companhia | Linhas | O que está errado | Prova até a data |
|---|---|---|---|
| 021636 ON/PN | 2011-03 e 04 (4) | Os FRE 5763 e 6620 trazem 362.098 / 724.196; antes e depois são 93,0 / 47,7 mi. É um salto que volta. | FRE 4505 |
| 021636 ON/PN | formação 2020-12 e 2021-03 (4) | O FRE 100847 traz 207,0 / 68,4 mi; os ITRs trazem 31,35 / 10,37 mi (razão 6,6). O salto volta em 2021-05. | ITR 98348 |
| 021636 ON/PN | 2021-04 (2) | O FRE 102792 traz o mesmo número. Ele está marcado como descartado e mesmo assim é usado. | Nenhuma: o aumento para 50,85 mi pode ter ocorrido em abril. Ficam NA. |
| 021636 PN | 2020-03 a 05 (3) | 873.950 contra 10,37 mi do ITR. São dois defeitos, descritos abaixo da tabela. | Nenhuma. Ficam NA. |
| 020028 ON | 2010-11 a 2011-04 e formação 2010-12 (7) | 1,5 mi em vez de 51,5 mi: falta um dígito. | Só a formação tem prova: FRE 8410. As 6 mensais ficam NA. |
| 025399 ON | 2020-12 a 2021-04 (5) | 163,66 mi em vez de 238,66 mi. O aumento de 75 mi é de 15/12/2020; o FRE não foi atualizado, e o motor o prefere porque a base dele é mais nova que a da DFP. | 2021-03 e 04: DFP 102369 (entregue 29/03/2021). 2020-12, 2021-01 e 02 ficam NA. |

Os dois defeitos de 021636 PN em 2020-03 a 05:

- O ledger tem o grupamento PN de 22/11/2018 duas vezes (0,100003 e 0,1). Os 87.392.001 do FRE são divididos por 100, e não por 10.
- Mesmo com um só evento, o FRE daria 8,74 mi contra 10,37 mi do ITR, porque houve uma conversão de 1,63 mi de ON em PN. ON mais PN dá 41,72 mi nos dois documentos. Isso também explica o ON 5,2% acima do ITR.

**Não decididas**

- **013765 ON, 2010-08 a 10 (3):** o FRE 2243 traz 483.000, e o FRE 3485 traz 115.920.000.
  - O segundo número é exatamente 483.000 × 240.
  - O 17.2 registra esses 115,92 mi como aumento em 05/11/2010.
  - Pode ser um desdobramento que falta no ledger; nesse caso o FRE 2243 estaria certo na data.
  - Só há um vizinho, e nenhum segundo documento decide.
- **020060, 2014-07 e 08 (2):**
  - os 5,44 bi são de capitalização real, o que o grupamento 500:1 de 2015 confirma;
  - a camada ficou com 157,6 mi;
  - nenhum documento decide entre os 5,44 bi e os 4,70 bi do FRE seguinte.
- **Abaixo de 20%:**
  - 021636 ON 2020-03 a 05: +5,2%, efeito da conversão;
  - 020028 2023-01 e 02: exatamente +2 mi de ações;
  - 020060 2022-09: −3,8%.

**Quantidade certa, diferença contra a camada vem de outro lugar**

- 013854 (8; razão 10): o grupamento 10:1 tem ex 28/12/2015, antes das linhas.
- 011320 (24; razão 0,68): todos os FRE e o ITR 11194 concordam.
- 025399 de 2024-11 a 2025-02 (4).

## B. Emitidas do FRE erradas

**Linhas que usam os documentos citados**

- **020028:** as mesmas 7 linhas do item A.
- **021180:** os FRE 2259, 3264 e 3623 (671.784) entram em 5 linhas mensais, de 2010-08 a 2010-12. Todas já saem NA (estado indeterminado), então nenhuma tem valor errado.
- **022365:**
  - Os FRE com 10.401.002 não estão na tabela de emitidas do pacote, e nenhuma linha os usa.
  - À parte: 27 linhas, de 2011-03 a 2013-04, trazem 196,47 mi. O FRE de 2013-05 traz 265,81 mi.
  - A diferença é exatamente o aumento de 07/02/2011 (69.340.017), que só entrou no 17.2 em 23/12/2014. Não foi decidido.
- **004537:**
  - A linha 2020-06 ON usa a tesouraria do ITR 94518 v1 (582.361), e a circulação fica 6,9% abaixo dos meses vizinhos.
  - A v2 (23.100) foi entregue em 09/07/2020, depois da data da linha.
  - A linha PN já sai NA.

**Varredura** (`B_varredura_v2.csv`, por companhia×espécie, com aumento de qualquer documento)

- 550 FRE têm o total igual ao último aumento do 17.2 até a data de referência.
- Em 2 deles os vizinhos concordam em outro número: o anterior e o seguinte, ou, sem anterior, os dois seguintes.
- São 2 companhias, 007870 PN (FRE 1424) e 008672 PN (FRE 110516). Os dois documentos entram em 3 linhas, nenhuma NA.
- **A varredura não recupera o caso conhecido de 021180.** O erro se repete em três FRE seguidos, então o vizinho imediato concorda com o erro.
- Por isso, 2 documentos e 3 linhas é um piso, não o total. Os 550 candidatos ficam no CSV para leitura.

## C. Um dígito a mais ou a menos

- Há 1 candidato: 012572 ON, ITR 93340, com 25.409.000. Os FRE vizinhos trazem 3.171.489 (8,01 vezes menos). Ele entra em 1 linha, a formação 2019-12.
- Não é erro de um dígito: três ITR/DFP seguintes repetem 25,4 mi, os FRE repetem 3,17 mi, e o PN bate. Fica não decidido.
- O caso de 021636 PN (razão 0,084) não entra no item C: a causa é o evento duplicado (item A), não um dígito.

## D. 020931, ITR de 30/09/2013 (documento 32740)

- O ITR foi entregue em 13/11/2013, depois de 31/10/2013.
- A linha 2013-10 ainda usa o ITR 30701.
- O 32740 só entra a partir da linha 2013-11 (tesouraria 0), como deve ser.

## E. 021180, DFP 131109 v2

**Não é zero: são 431 ações.**

- A data efetiva da v2 é 22/09/2023, a data de entrega. A quantidade é igual à da v1: 2.656.000.
- Por causa dessa data, a linha 2023-09 ON usa a DFP. Com a data efetiva em 31/12/2022, usaria o FRE 130908 (2.655.569).
- A diferença é de 0,016%.
- A linha 2023-03 tem o mesmo mecanismo com a v1, e a mesma diferença.

## F. 016101, FRE 148981

- **Antes ou depois do grupamento:** a quantidade do FRE (115.936.297) é anterior ao grupamento 20:1 (ex 16/06/2025). Ela é usada antes dele, na linha 2025-05, então a base é coerente.
- **O número está desatualizado:** o ITR 147900 (31/03/2025, entregue em 15/05/2025) traz 134.576.000.
- **2025-05:** errada em −13,9%, com prova (ITR 147900).
- **2025-03 e 2025-04:** têm o mesmo número antigo, mas nenhuma prova entregue até a data.
- **2025-06 e 2025-07:** 6.728.781, que bate com o ITR 151419. O grupamento é aplicado uma só vez; o defeito do E5y não aparece na e5af.
- **2024-09:** 89,44 mi contra 115,94 mi do ITR seguinte, entregue depois da data. Não decidida.
