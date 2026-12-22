# E5ag: leitura do pacote e5af (itens A a F)

Esta parte só lê a saída `C:/motor_execucoes/ff3_pacote_v2_25_e5af`. Não houve rodada nem download, e nada foi apagado.

Os scripts estão em `scripts/` e rodaram por `python -m marketdata conferir --teto 4` (`rodar.sh`). A primeira versão de `e5ag_ler.py` passou de 4 GB e foi refeita com junção por data; a versão final ficou em 0,54 GB.

Os veredictos estão em `saidas/<item>_veredito*.csv`, com as mesmas colunas em todos: documento usado, quantidade, vizinho, quantidade do vizinho, razão, veredito e prova entregue até a data. As tabelas brutas de cada leitura estão ao lado e os logs em `logs/`.

## Critério

Uma linha está **errada** quando a quantidade dela difere da dos documentos vizinhos (ITR/DFP ou FRE, antes e depois, na mesma base) e esses vizinhos concordam entre si.

A **prova** é um documento entregue até a data da linha que traga o número dos vizinhos. Sem essa prova, a regra do projeto deixa a linha NA.

## A. Versões do RAD sem balanço que decida

São 7 companhias. Foram examinadas as 43 linhas que a _r27f não marcou como melhora, e mais as que saíram fora dos vizinhos na e5af.

**Erradas: 21 linhas×espécie.**

| Companhia | Linhas | O que está errado | Prova até a data |
|---|---|---|---|
| 013765 ON | 2010-08 a 10 (3) | FRE 2243 traz 483.000 ações; o FRE 3485 traz 115,92 mi (240 vezes mais). O FRE 2243 está marcado `descartado_por_inconsistencia` e mesmo assim é usado. | Nenhuma; ficam NA. |
| 021636 ON/PN | formação 2020-12 e 2021-03 (4) | FRE 100847 traz 207,0 / 68,4 mi; os ITRs antes e depois trazem 31,35 / 10,37 mi (razão 6,6). | ITR 98348 |
| 021636 PN | 2020-03 a 05 (3) | 873.950 em vez de 8.739.200. O ledger tem o grupamento PN de 22/11/2018 duas vezes (0,100003 e 0,1), e ele é aplicado duas vezes. | Nenhuma até a data, mas o defeito é mecânico: o próprio FRE com um único evento dá o valor certo. |
| 020028 ON | 2010-11 a 2011-04 e formação 2010-12 (7) | 1,5 mi em vez de 51,5 mi. | Só a formação tem prova: FRE 8410, entregue antes de 30/06/2011. As mensais ficam NA. |
| 025399 ON | 2021-01 a 04 (4) | 163,66 mi; a DFP 2020 traz 238,66 mi. O FRE não foi atualizado, e o motor o prefere porque a base dele é mais nova. | 2021-03 e 2021-04: DFP 102369 (entregue 29/03/2021). 2021-01 e 2021-02 ficam NA. |

**Quantidade certa, diferença vem de outro lugar.**

- 013854 (4 linhas, razão 10 contra a camada): o grupamento 10:1 tem ex 28/12/2015, antes das datas das linhas, e os FRE vizinhos concordam.
- 011320 (12 linhas, razão 0,68 contra a camada): todos os FRE e o ITR 11194 concordam.
- 025399 de 2024-11 a 2025-02 (4 linhas): concordam com os vizinhos.
- 020060 de 2014-07 e 08 (2 linhas):
  - os 5,44 bi são de capitalização real, o que o grupamento 500:1 de 2015 confirma;
  - a camada ficou com 157,6 mi;
  - nenhum documento decide entre os 5,44 bi e os 4,70 bi do FRE seguinte.

**Fora dos vizinhos por menos de 20%, não decididas:** 6 linhas.

- 021636 ON 2020-03 a 05 (3 linhas): +5,2%.
- 020028 2023-01 e 02 (2 linhas): exatamente +2 mi de ações.
- 020060 2022-09 (1 linha): −3,8%.

## B. Emitidas do FRE erradas

**Linhas que usam os documentos citados**

- **020028:** as mesmas 7 linhas do item A.
- **021180:** os FRE 2259, 3264 e 3623 (671.784) entram em 5 linhas mensais, de 2010-08 a 2010-12. Todas já saem NA (estado indeterminado), então nenhuma tem valor errado.
- **022365:**
  - Os FRE com 10.401.002 não estão na tabela de emitidas do pacote, e nenhuma linha os usa.
  - Há outro ponto: 27 linhas, de 2011-03 a 2013-04, trazem 196,47 mi. O FRE de 2013-05 traz 265,81 mi.
  - A diferença é exatamente o aumento de 07/02/2011 (69.340.017), que só entrou no 17.2 em 23/12/2014. É uma questão de data de divulgação; não foi decidida.
- **004537:**
  - A linha 2020-06 ON usa a tesouraria do ITR 94518 v1 (582.361), e a circulação fica 6,9% abaixo dos meses vizinhos.
  - A v2 (23.100) foi entregue em 09/07/2020, depois da data da linha.
  - A linha PN já sai NA.

**Varredura**

- 31 FRE têm o total igual ao último aumento do próprio 17.2.
- Em só 2 deles o documento anterior e o seguinte concordam em outro número: 015369 PN 85671 e 007510 ON 125252. São 2 companhias, e nenhuma linha usa esses documentos: **0 linhas**.
- Outros 10 desses FRE são usados por 46 linhas em 9 companhias, mas não têm documento anterior para comparar, então o critério não os decide.
- O caso conhecido de 021180 escapa da varredura porque o aumento só aparece no 17.2 de um FRE posterior (5863).

## C. Um dígito a mais ou a menos

- Há 1 candidato: 012572 ON, ITR 93340, com 25.409.000. Os FRE vizinhos trazem 3.171.489 (8,01 vezes menos). Ele entra em 1 linha, a formação 2019-12.
- Não é erro de um dígito: três ITR/DFP seguintes repetem 25,4 mi, os FRE repetem 3,17 mi, e o PN bate. Fica não decidido.
- O caso de 021636 PN (razão 0,084) não entra no item C: a causa é o evento duplicado (item A), não um dígito.

## D. 020931, ITR de 30/09/2013 (documento 32740)

- O ITR foi entregue em 13/11/2013, depois de 31/10/2013.
- A linha 2013-10 ainda usa o ITR 30701.
- O 32740 só entra a partir da linha 2013-11 (tesouraria 0), como deve ser.

## E. 021180, DFP 131109 v2

- A data efetiva é 22/09/2023, a data de entrega. A quantidade é igual à da v1: 2.656.000.
- Isso muda o documento da linha 2023-09: sem essa data, a linha usaria o FRE 130908 (2.655.569).
- A diferença é de **431 ações (0,016%)**. Não é zero, mas é desprezível.
- A linha 2023-03 tem o mesmo mecanismo com a v1, e a mesma diferença.

## F. 016101, FRE 148981

- **Antes ou depois do grupamento:** a quantidade do FRE (115.936.297) é anterior ao grupamento 20:1 (ex 16/06/2025). Ela é usada antes dele, na linha 2025-05, então a base é coerente.
- **O número está desatualizado:** o ITR 147900 (31/03/2025, entregue em 15/05/2025) traz 134.576.000.
- **2025-05:** errada em −13,9%, com prova (ITR 147900).
- **2025-03 e 2025-04:** têm o mesmo número antigo, mas nenhuma prova entregue até a data.
- **2025-06 e 2025-07:** 6.728.781, que bate com o ITR 151419. O grupamento é aplicado uma só vez; o defeito do E5y não aparece na e5af.
- **2024-09:** 89,44 mi contra 115,94 mi do ITR seguinte, entregue depois da data. Não decidida.
