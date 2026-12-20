# E5v: Magnesita 020842 em 12/2015, base da tesouraria contra base das emitidas

Feito em 20/12/2026 no PC, só por leitura do código (master `d8533d7`, worktree `repo_e5u_d853`) e das tabelas da `_e5u` e da `_e5p`. Nenhuma cadeia foi rodada, e nada foi baixado nem apagado. As medições sobre as tabelas rodaram por `marketdata conferir` com a trava livre. Algumas leituras curtas (grep em XML e um script de 0,04 GB) foram feitas enquanto a trava de outro tópico estava ocupada.

## 1. De onde vem a referência efetiva 15/01/2016 da tesouraria

O e02 decide a base de cada quantidade separadamente, quando há evento entre a data do balanço (`data_ref`) e a entrega (`data_pub`). As duas regras ficam em `marketdata/ff3/etapas/e02_documentos_acoes.py`.

**Emitidas: `alinhar_base`** (chamada na linha 1727, decisão nas linhas 1248-1265)

- Compara a quantidade com a do documento anterior, projetada até o balanço (`ln_pre`) e até a entrega (`ln_post`).
- `pre_evento` só se `|ln_pre| < 0,01`; `pos_evento` só se `|ln_post| < 0,01`, e então a referência efetiva passa a ser a entrega. Se nenhuma das duas cabe, a base fica **`indeterminada`** e a referência continua sendo a do balanço.
- Na DFP 53954, o comparador é o último documento com emitidas e referência anterior, publicado até a entrega: o FRE 52214 (referência 26/11/2015, 283.270.134 ON, a mesma quantidade do ITR 51710). Contra ele, `ln_pre` = −0,0585 e `ln_post` = +1,551. Nenhuma cabe em 1%, então as emitidas ficam `indeterminada`, com referência em 31/12/2015 (base anterior ao grupamento).

**Tesouraria: `alinhar_base_tesouraria`** (chamada na linha 1781, decisão nas linhas 1328-1344)

- O comparador é a entrega anterior da mesma referência ou, se não houver, o documento de tesouraria anterior publicado até a entrega (linha 1334).
- As candidatas são a data do balanço e a data de cada evento entre o balanço e a entrega (linha 1339).
- A regra escolhe a candidata de **menor `|ln|`, sem tolerância** (linha 1342: `melhor = min(lns, key=lambda z: abs(z[0]))`). A referência efetiva é a data dessa candidata (linhas 1343-1344).
- Na DFP 53954, contra o ITR 51710 (15.508.800): `ln_pre` = ln(1.300.000 / 15.508.800) = −2,479 e `ln_pos` = ln(1.300.000 / 3.101.760) = −0,870. Ganha a de menor distância: `pos_evento`, com referência efetiva igual à data ex do grupamento, 15/01/2016.
- A regra da tesouraria só tem a saída "indeterminada" quando não há documento anterior com tesouraria positiva (linhas 1346-1349, que herdam a base das emitidas). Quando há, ela sempre escolhe uma base. Por isso uma queda real (o cancelamento, que é fluxo e não evento de razão) pode ser lida como grupamento.

**Por que as duas diferem no mesmo documento:** a regra das emitidas exige que uma das bases bata em 1% e, se nenhuma bate, mantém a base do balanço. A da tesouraria sempre escolhe a mais próxima. Os comparadores também são diferentes: o FRE 52214 para as emitidas e o ITR 51710 para a tesouraria. Só a regra das emitidas pode recusar uma base.

**A escolha se propaga.** A linha 1337 projeta o comparador a partir da referência efetiva dele (`_ref_ef`). Com a DFP 53954 lida como `pos_evento`, os FRE seguintes com a mesma referência, 31/12/2015 (57747, 58035, 58850, 59982, 62077), também saem `pos_evento` (`ln` −0,84 contra +0,77).

**É regra genérica.** Vale para qualquer ITR ou DFP com evento entre o balanço e a entrega e com tesouraria positiva. Contagem (`e5v_medir.py` e `e5v_refinar.py`):

| | `_e5u` | `_e5p` |
|---|---|---|
| tesouraria > 0 com referência efetiva diferente da das emitidas | 19 posições | 18 posições |
| dessas, com **base trocada** de fato (pré ou indeterminada contra pós) | **7 posições, 6 documentos, 6 companhias** | 6, 5, 5 |
| linhas da capitalização cuja tesouraria vem desses documentos | **22 linhas distintas** (25 blocos linha × espécie; 3 de `dezembro_formacao`) | 16 (19 blocos; 2) |
| tesouraria > 0 com base escolhida sem caber em 1% em nenhuma candidata | 33 posições, 25 companhias | 32, 24 |

As outras 12 posições com referência diferente têm `pos_evento` dos dois lados. Só a data difere: a entrega, para as emitidas, e a data do último evento até a entrega, para a tesouraria. A base é a mesma.

As 7 posições com base trocada na `_e5u` (`docs_base_trocada_e5u.csv`; as linhas estão em `linhas_base_trocada_e5u.csv`):

| companhia | doc | ref | tesouraria | base tes. | ln pré / pós | base emitidas | linhas |
|---|---|---|---|---|---|---|---|
| 004650 PN | ITR 7087 | 31/03/2011 | 3.560.300 | pós | 0,181 / 0,174 | indeterminada | 4 |
| 011592 ON | ITR 136842 | 31/03/2024 | 540.600 | pós | 0,528 / 0,432 | pré | 3 |
| 011592 PN | ITR 136842 | 31/03/2024 | 62.699 | pós | 0,817 / 0,722 | pré | 3 |
| 017671 ON | ITR 147383 | 31/03/2025 | 10.601.892 | pós | 0,985 / 0,291 | pré | 2 |
| 020745 ON | DFP 155268 | 31/12/2025 | 1.925.172 | pré | −0,098 / −0,215 | pós | 3 |
| 020842 ON | DFP 53954 | 31/12/2015 | 1.300.000 | pós | −2,479 / −0,870 | indeterminada | 6 |
| 025399 ON | ITR 142510 | 30/09/2024 | 57.112 | pós | −5,179 / −1,960 | pré | 4 |

A coluna "linhas" conta blocos. Na 011592, os mesmos 3 meses aparecem na ON e na PN, então são 22 linhas distintas.

**Fora da contagem acima:**

- **Posições `FRE_tesouraria`.** A mesma regra decide a base delas. Na `_e5u` e na `_e5p` são 4.514 posições com tesouraria > 0 e base decidida, de 78 companhias. Delas, 691 saem `pos_evento` e 85 não cabem em 1% em nenhuma candidata. Nos FRE não há emitidas do mesmo documento para comparar, então elas não entram na tabela.
- **Base `pre_evento_capa_defasada` das emitidas.** É uma base em que as emitidas mudam e a tesouraria não. Contei os ITR e as DFP com essa base: zero, nas duas pastas, porque a regra só vale nas execuções retrospectivas.

Nas 7, a tesouraria foi decidida fora de 1% (algumas quase empatadas, como 004650 com 0,181 contra 0,174). A Magnesita só aparece na `_e5u`, porque a DFP 53954 entrou na E5u. Não li os documentos das outras 5 companhias.

## 2. O que os documentos dizem

### DFP 53954 (Magnesita, 31/12/2015, v1, entregue em 09/03/2016)

O zip veio do RAD na E5t. O PDF completo veio truncado em 8 MiB, mas o texto das 114 páginas foi lido. Os anexos do XML (`AnexoDocumento.xml`, 15 e 68 páginas, completos) trazem o relatório da administração e as notas. Trechos em `saidas/dfp_53954_trechos.txt`.

- **Composição do capital** (XML, `CodigoEscalaQuantidade` 0, e a página 1 do PDF): integralizadas 267.161.334 ON; em tesouraria 1.300.000 ON.
- **Nota 24 a), capital social:** "representado por 267.161.334 ações ordinárias (31/12/2014 - 283.270.134)". A AGE de 14/12/2015 aprovou o grupamento, "com efeito a partir do dia 15 de janeiro de 2016", e já alterou o estatuto para 53.432.265 ações.
- **Cancelamento:** "em 12 de novembro de 2015, o Conselho de Administração aprovou o encerramento do 3º Programa de Recompra [...] bem como o cancelamento da totalidade das ações mantidas em tesouraria em decorrência do 3º Programa de Recompra (16.108.800 ações), sem alteração do capital social". **Os 16.108.800 a menos nas emitidas (283.270.134 − 267.161.334) são exatamente esse cancelamento.**
- **Os 1.300.000:** "Em decorrência do 4º Programa de Recompra [...] até 31 de dezembro de 2015 a Companhia adquiriu 1.300.000 ações, pelo montante de R$3.643". A tabela do 4º programa mostra 1.300.000 ON, preço mínimo, médio e máximo de R$ 2,80, e fechamento de R$ 2,90 (MAGG3, último pregão de dezembro de 2015), o que dá R$ 3.770 mil. O balanço também traz "Ações em Tesouraria" de −3.643 mil.
- **Base dos 1.300.000:** **antes do grupamento.** Foram comprados entre 12/11 e 31/12/2015, antes da data ex (15/01/2016), a R$ 2,80, preço que só existe na base anterior. A cadeia os lê como posteriores (`pos_evento`).

### ITR 51710 (30/09/2015, v1)

Só tenho no PC o XML de composição (`recuperacoes_v213/composicao/xml/51710`, `CodigoEscalaQuantidade` 0): 283.270.134 ON integralizadas e 15.508.800 em tesouraria. As notas desse ITR não estão no PC. Ler essas notas exige baixar o ITR do RAD, o que depende do OK do pesquisador, então essa parte do item 2 ficou aberta. A nota da DFP fecha a conta: até 12/11/2015 o 3º programa chegou a 16.108.800 ações, 600.000 a mais que em 30/09, e todas foram canceladas.

### Doc 57747 (FRE 2016, v3, entregue em 17/06/2016)

Lido dos trechos do RAD guardados em `C:/motor_execucoes/fre_versoes_rad_20261207/trechos/57747`. O quadro de movimentação da tesouraria do exercício de 2015 traz, para as ON:

| saldo inicial | aquisição (preço médio) | cancelamento | saldo final |
|---|---|---|---|
| 0 | 18.913.200 (R$ 2,80) | 16.108.800 | **2.804.400** |

- **Base dos 2.804.400:** **antes do grupamento**, a mesma do resto do quadro: o preço médio é R$ 2,80 e o cancelamento de 16.108.800 é o da nota da DFP. A cadeia também os lê como `pos_evento`.
- **Por que diferem dos 1.300.000 da DFP:** o FRE soma 18.913.200 de aquisições. Pela nota da DFP seriam 16.108.800 + 1.300.000 = 17.408.800, ou seja, 1.504.400 a menos. Os documentos lidos não explicam essa diferença.
- **Versões do FRE para 31/12/2015:**
  - de v3 a v12 (57747, 58035, 58850, 59982 e 62077, até 19/01/2017), o FRE repete 2.804.400;
  - da v16 (64439, 26/04/2017) em diante, o quadro de 2015 passa a 2.858.140 adquiridas a R$ 19,90, todas canceladas, saldo 0. O preço já é da base posterior, o que parece movimentação de 2016 lançada no exercício de 2015.
- O e02 já marca a posição 57747 de 31/12/2015 como "para leitura" (`fre_contraditorio_entre_versoes`, desde 26/04/2017). As linhas de 2016-06 e 2016-07 usam a tesouraria da DFP 53954, não a do FRE.

## Sem decisão: o que isso implica

- **Com os números como os documentos dizem** (emitidas 267.161.334 e tesouraria 1.300.000, ambas antes do grupamento), dezembro de 2015 daria (267.161.334 − 1.300.000) × 2,90 = R$ 770.997.868,6. A cadeia dá R$ 755.917.868, com a tesouraria levada para 6.500.000,2.
- **De 2016-03 em diante**, a tesouraria na base nova seria 260.000, e não 1.300.000.
- **A regra genérica**, menor distância sem tolerância, afeta 7 posições ITR/DFP em 6 companhias e 22 linhas da `_e5u`, além do que ela decide nos FRE. As opções são regras iguais para todas as companhias, por exemplo:
  - (a) exigir 1% também na tesouraria e, fora disso, herdar a base das emitidas ou marcar como indeterminada;
  - (b) considerar os fluxos (cancelamentos e recompras do FRE ou das notas) antes de comparar.

  A decisão fica com o pesquisador.

## Arquivos

- `scripts/`:
  - `e5v_medir.py`, `e5v_refinar.py`, `e5v_docs_magnesita.py` e `rodar.sh`, executados por `marketdata conferir` com teto de 4 GB;
  - `ler_anexos.py` e `pdf_trechos.py`, executados com `python -I` sobre cópias em pasta própria;
  - `fila*.sh`, as filas que esperaram a trava.
- `saidas/`:
  - `docs_bases_diferentes_*.csv` (todas as posições com referência efetiva diferente);
  - `docs_base_trocada_*.csv` e `linhas_base_trocada_*.csv` (só as de base trocada);
  - `linhas_com_tes_desses_docs_*.csv`, os logs e `dfp_53954_trechos.txt`.

O texto completo extraído dos PDFs ficou no PC, em `C:/motor_execucoes/fase_e_20261214/e5v/leitura/`.
