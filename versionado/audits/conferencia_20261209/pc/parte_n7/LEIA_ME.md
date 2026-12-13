# Parte N7: o PR 27 (mais líquida sem o maior pregão) no PC

Data: 09/12/2026. Só leitura.

- Código: PR 27 em **1ec41ac** (regra `liquidez_classe_20261209c`, `MAIS_LIQUIDA_POR = volume_sem_o_maior_pregao`), sem remendo, no worktree destacado `C:/motor_execucoes/conferencia_20261209_k3n4/n4`. Ele estava em 2377b81 na N6; `git checkout --detach 2377b81` o devolve.
- Insumos: a COTAHIST com `especi` da N3 e a lista das 81. Tabelas: v15.3 e 2.24 bruta, com e sem a lista.
- Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público. A troca para `dias_com_negocio` foi feita só em memória. Sem download de dados; do público, só o código, por `git fetch publico`.
- Pico de memória: 1,35 GB.

## 1. O PR reproduz a N6?

| Rodada | Contra | Classes | Mapa | Fix sem `@documento` | Casos |
|---|---|---|---|---|---|
| PR como está (`volume_sem_o_maior_pregao`) | V2 da N6 | igual | igual | igual | igual |
| Chave trocada para `dias_com_negocio` | V1 da N6 | igual | igual | igual | igual |

Vale para as duas tabelas, com e sem a lista (16 de 16 comparações). Só duas coisas mudam:

- o `@documento` do fix, que agora cita a versão c;
- a ordem das colunas das classes: o PR põe `dias_janela` e `maior_pregao_janela` depois de `volume_janela`. O conteúdo é o mesmo.

**Nenhuma diferença.**

## 2. Contagens com a regra em vigor (com a lista)

| | N5 v15.3 | **PR v15.3** | N5 2.24 bruta | PR 2.24 bruta |
|---|---|---|---|---|
| Linhas em que a mais líquida muda contra a N5 | – | **273** (37 companhias) | – | 275 (38) |
| Linhas com status ou valor diferente da N5 | – | **110** | – | 112 |
| Linhas mudadas / companhias | 3.793 / 95 | **3.822 / 95** | 3.816 / 95 | 3.844 / 95 |
| Trava: alta / queda | 61 / 77 | **56 / 77** | 61 / 80 | 56 / 80 |
| Unit (linhas) | 74 | **74** | 74 | 74 |
| Sem referência: classes / linhas / companhias | 144 / 137 / 34 | **127 / 122 / 34** | 134 / 127 / 25 | 117 / 112 / 25 |

Sem a lista, na v15.3: 3.743 mudadas (93 companhias), trava 85 / 127. Todas em `n7_2_contagens.csv`, junto com as da rodada `dias_com_negocio`.

**Formações da base viva (3.094).**

- Em 6, a mais líquida muda. Em 1 delas, o valor muda: 002437 2016-12, de ON para PNB, com efeito de +0,001%.
- As mudadas ficam em 347 e a trava em 5, como na N5.

**As 81 liberadas.**

- Nenhuma volta à trava, e as 81 continuam mudadas.
- Duas mudam de valor, as duas da 020648, e chegam perto do documento:
  - 2014-03: R$ 387,2 milhões, contra R$ 615,7 milhões na N5 e R$ 391,1 milhões no documento (−1,0%);
  - 2015-10: R$ 193,6 milhões, contra R$ 437,6 milhões na N5 e R$ 197,7 milhões no documento (−2,1%).

A 2.24 bruta dá o mesmo.

## 3. Séries múltiplas e a classe com um só pregão

**Classe com duas séries aceitas.** São 5.059 classes-linha, em 2.631 linhas de 21 companhias.

- Não há nenhum dia em que duas séries da mesma classe negociem juntas. São séries que se sucedem, como o ISIN antigo e o novo.
- Por isso a soma das séries no dia é igual ao maior pregão de uma série só em todas as classes. Rodei o contrafactual em memória e a escolha não muda em nenhuma linha.
- Pelo mesmo motivo, `dias_janela` (que soma os dias de cada série) não conta nenhum dia em dobro hoje.

**A mais líquida com um só pregão na janela** (volume sem o maior pregão = 0). São 7 linhas, de 3 companhias.

- Em todas, as outras classes também têm um pregão só, e o desempate pelo volume inteiro escolhe a classe de maior volume. Nenhuma tem uma classe com volume sem o maior pregão positivo e mesmo assim perde.
  - 012262 2015-10: a PN tem R$ 1.320; a ON, R$ 1.000.
  - 016861 2012-03, 2012-04 e 2017-08: a PN.
- Em 3 linhas, o volume inteiro também empata, e o `max` fica com a primeira classe da lista.
  - É a 017949, de 2015-07 a 2015-09: a ON e a PNB têm R$ 11.010 cada uma, a 11,01.
  - O preço é o mesmo, e nenhum valor muda.
- As 7 ficam intocadas e são iguais às da N5. Estão em `n7_3b_um_pregao_so.csv`.

**Empate no volume sem o maior pregão** (positivo). São 221 linhas.

- Em todas, a mesma série da B3 está aceita para duas classes:
  - 002461: CLSCACNPR, para a PNA e a PNB;
  - 004081: CTSAACNPR, para a PNA e a PND.
- As duas classes têm volume e preço iguais, então a ordem da lista decide sem efeito no valor.
- Já era assim na N5 e não vem do PR.

## 4. Os casos

| Linha | Mais líquida (N5 → PR) | Resultado no PR |
|---|---|---|
| CIQU 002909 2013-12 | ON → PNA (sem o maior pregão: PNA R$ 252 mil, ON R$ 55 mil) | trava da alta (a ON iria de 7,08 para 15,09); o valor fica o do documento |
| CIQU 002909 2014-03 | ON → PNA (R$ 296 mil contra R$ 56 mil) | trava da alta (de 6,64 para 14,00); o valor fica o do documento |
| CEED 020648 2015-10 | PN → ON (R$ 8,0 mil contra R$ 6,7 mil) | mudada: a PN vai de 1,13 para 0,50, total de R$ 193,6 milhões (−2,1% contra o documento) |
| CEED 020648 2014-03 | PN → ON | mudada: R$ 387,2 milhões (−1,0% contra o documento) |
| 014605 2018-01 | ON → ON | intocada |
| 014605 2018-02, 2018-03 | PN → ON | intocada. A ON é a mais líquida, mas não tem preço na linha nem negócio no mês, então não há preço de referência e a PN fica como está. |
| 014605 2018-04 a 2019-01 (10 linhas) | PN → PN | mudada: a ON passa ao preço da PN, de −6,5% (2018-04) a +3,5% (2019-01) contra o documento. É o caso dos dois blocos: tirado o de R$ 88,6 milhões, o de R$ 31,1 milhões mantém a PN à frente (sem o maior pregão: R$ 31 a 32 milhões, contra R$ 1,8 a 4,5 milhões da ON). |
| 014605 2019-02, 2019-03 | PN → ON | intocada |

Detalhe por classe em `n7_4_casos.csv`.

## O que corrigir antes do merge

**Nada impede o merge.** O código faz o que a V2 da N6 fazia, e a troca da chave faz o que a V1 fazia. Três observações, nenhuma com efeito hoje:

1. **`dias_com_negocio` conta dias de série, não dias da classe.** `dias_janela` soma os dias de cada série. Hoje não há nenhum dia com duas séries da mesma classe, então dá o mesmo. Se a chave for usada um dia, vale contar dias distintos da classe, como o maior pregão já faz (soma das séries no dia).
2. **Empate exato decidido pela ordem da lista de classes:** nas 221 linhas com série compartilhada e nas 3 da 017949. Não tem efeito no valor. Se quiser um desempate explícito e igual para todas, a terceira chave pode ser a ordem ON > PN... já usada na escolha da classe da base.
3. **A 014605 de 2018-04 a 2019-01 fica sem resolver**, como a N6 previa. A regra tira só o maior pregão, e o segundo bloco mantém a PN.

## Arquivos

- `n7_2_contagens.csv`: N5, PR e `dias_com_negocio` por tabela e lista.
- `n7_2_formacoes_e_81.csv`: as formações e as liberadas que mudam contra a N5.
- `n7_3a_soma_vs_maior_serie.csv`: as linhas em que a escolha muda com a maior série no lugar da soma (vazio).
- `n7_3b_um_pregao_so.csv`: as 7 linhas com a mais líquida de um pregão só, com todas as classes.
- `n7_4_casos.csv`: CIQU, CEED e 014605.
- `resumo_n7_1.json`: os controles contra a N6. `resumo_n7_2.json`: as contagens e as medidas do item 3.
- Scripts: `../scripts/n7_1_rodar.py.txt` e `../scripts/n7_2_analisar.py.txt`.
- No PC, as saídas completas estão em `C:/motor_execucoes/conferencia_20261209_k3n4/saida/parte_n7`.
