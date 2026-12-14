# E9o: a regra do comparativo copiado comparada pelos totais (PR 109, 5693caf)

Esta é a E9n repetida com a regra ajustada. Foi só leitura, feita no PC em 14/12/2026: nada foi gravado em `versionado/live` e nada foi apagado.

Na E9n, a regra exigia igualdade em todas as contas diferentes de zero. Agora ela compara só os 7 totais de 1º e 2º nível do balanço: 1, 1.01, 1.02, 2, 2.01, 2.02 e 2.03. Desses, pelo menos 3 precisam ser diferentes de zero. O resto da regra não mudou:

- o saldo posterior copiado precisa já estar conhecido na entrega do comparativo;
- a regra não vale quando o balanço do próprio período da data do comparativo tem os mesmos valores.

## Resposta curta

1. **O 3T11 da 003174 (12924) entra.** Com isso, os quatro ITR de 2011 que trazem o consolidado de 31/03/2011 como "31/12/2010" ficam NA, e o PL de 2010 da 003174 deixa de entrar com 85.263.
2. **Os 11 blocos da E9n continuam na regra e nenhum sai.** Entram 11 blocos novos. O total fica em 22 blocos, 13 companhias, 22 documentos e 4.937 linhas (4.937 regras novas, nenhuma linha que já tinha regra).
3. **Falsos positivos: 0.** Nenhum bloco novo é saldo que de fato não mudou, e não há companhia casca ou em liquidação com totais parados. Mas, dos 10 blocos novos além do 12924, nenhum é cópia de outra data. Eles se dividem em dois casos:
   - **6 blocos com a data a poucos dias do fim do exercício** (2010-12-01, 2017-12-30, 2018-12-30, 2019-12-01): 011975 (2), 012319, 022780, 023248 e 025062. O comparativo é o próprio balanço de 31/12 do exercício anterior, o que é certo para um ITR, mas com o dia errado. O balanço de 31/12 existe no documento do próprio período (a DFP), então o NA na data errada não tira nenhum valor.
   - **4 blocos com a data do mesmo trimestre do ano anterior**: 013285, 019305 (2) e 022187. É o mesmo caso que a E9n já tinha em 011932, 011975 e 020990. Os valores são do 31/12 anterior, e o balanço do próprio período daquela data existe e é diferente. NA na data informada é o resultado certo.
4. **Todos os 22 blocos têm os 7 totais diferentes de zero.** A contagem ampla, que aceita qualquer bloco com pelo menos 1 total diferente de zero, não encontrou nenhum bloco copiado com 1 a 6 totais.
5. **Tempo e memória:** 141,8 s, com pico de 3,43 GB, numa só tentativa.

## Comparação com a E9n, bloco a bloco (`blocos.json`)

| companhia | documento (versão) | referência | data do comparativo | data copiada (documento) | na E9n | tipo |
|---|---|---|---|---|---|---|
| 003174 | ITR 8687 (v2) | 2011-03-31 | 2010-12-31 | 2011-03-31 (8744 v3) | sim | cópia do 1T11 |
| 003174 | ITR 8744 (v3) | 2011-03-31 | 2010-12-31 | 2011-03-31 (8744 v3) | sim | cópia do 1T11 |
| 003174 | ITR 11093 (v1) | 2011-06-30 | 2010-12-31 | 2011-03-31 (8744 v3) | sim | cópia do 1T11 |
| **003174** | **ITR 12924 (v1)** | **2011-09-30** | **2010-12-31** | **2011-03-31 (8744 v3)** | **novo** | **cópia do 1T11 (3 subcontas reclassificadas)** |
| 011932 | ITR 74178 (v1) | 2018-03-31 | 2017-03-31 | 2017-12-31 (71632) | sim | data do mesmo trimestre do ano anterior |
| **011975** | **ITR 8958 (v2)** | 2011-03-31 | **2010-12-01** | 2010-12-31 (6082 v3) | **novo** | data a dias do fim do exercício |
| **011975** | **ITR 11513 (v3)** | 2011-03-31 | **2010-12-01** | 2010-12-31 (6082 v3) | **novo** | data a dias do fim do exercício |
| 011975 | ITR 104437 (v1) | 2021-03-31 | 2020-03-31 | 2020-12-31 (103282 v2) | sim | data do mesmo trimestre |
| 011975 | ITR 105715 (v2) | 2021-03-31 | 2020-03-31 | 2020-12-31 (103282 v2) | sim | data do mesmo trimestre |
| 011975 | ITR 107503 (v1) | 2021-06-30 | 2020-06-30 | 2020-12-31 (103282 v2) | sim | data do mesmo trimestre |
| 011975 | ITR 107540 (v2) | 2021-06-30 | 2020-06-30 | 2020-12-31 (103282 v2) | sim | data do mesmo trimestre |
| **012319** | **ITR 82250 (v1)** | 2018-09-30 | **2017-12-30** | 2017-12-31 (73126) | **novo** | data a dias do fim do exercício |
| **013285** | **ITR 79247 (v1)** | 2018-09-30 | **2017-09-30** | 2017-12-31 (72967 v2) | **novo** | data do mesmo trimestre |
| **019305** | **ITR 78942 (v1)** | 2018-09-30 | **2017-09-30** | 2017-12-31 (72570) | **novo** | data do mesmo trimestre |
| **019305** | **ITR 78958 (v2)** | 2018-09-30 | **2017-09-30** | 2017-12-31 (72570) | **novo** | data do mesmo trimestre |
| 020036 | ITR 69496 (v1) | 2017-09-30 | 2016-09-30 | 2017-06-30 (68502) | sim | cópia do 2T17 |
| 020990 | ITR 42302 (v1) | 2014-09-30 | 2013-09-30 | 2013-12-31 (35307 v2) | sim | data do mesmo trimestre |
| **022187** | **ITR 20260 (v1)** | 2012-06-30 | **2011-06-30** | 2011-12-31 (14918 v2) | **novo** | data do mesmo trimestre |
| **022780** | **ITR 79115 (v1)** | 2018-09-30 | **2017-12-30** | 2017-12-31 (72316) | **novo** | data a dias do fim do exercício |
| **023248** | **ITR 89241 (v1)** | 2019-09-30 | **2018-12-30** | 2018-12-31 (81393 v2) | **novo** | data a dias do fim do exercício |
| **025062** | **ITR 102044 (v1)** | 2020-12-31 | **2019-12-01** | 2019-12-31 (94644) | **novo** | data a dias do fim do exercício |
| 026077 | ITR 121619 (v1) | 2022-09-30 | 2021-12-31 | 2022-09-30 (121621 v2) | sim | cópia da coluna corrente |

**Saem: nenhum. Entram: 11.**

Contagens do gerador (`e9o_resumo.json`):

- Blocos por número de totais diferentes de zero: 7 totais em todos os 22.
- Distância entre a data do comparativo e a data copiada: 0 meses (3 blocos), 1 mês (3), 3 meses (8), 6 meses (3) e 9 meses (5).

## Os blocos novos no dado aberto (`blocos_novos_dado_aberto.json`)

Li os zips da CVM no PC com `python -I`. Contei todas as contas diferentes de zero do comparativo, não só os totais.

| bloco | contas não zero iguais ao saldo copiado | balanço do próprio período da data do comparativo | conclusão |
|---|---|---|---|
| 003174, 12924 | 41 de 44 (ativo 249.762) | não há consolidado | cópia do 1T11 (E9m e E9n) |
| 011975, 11513 v3 | 56 de 69 (ativo 153.548) | não há balanço em 2010-12-01 | é o 31/12/2010 com a data trocada |
| 011975, 8958 v2 | versão sem linhas nos zips; a v3 do mesmo ITR está acima | — | mesmo caso |
| 012319, 82250 | 33 de 37 (ativo 97.670) | não há balanço em 2017-12-30 | é o 31/12/2017 com a data trocada |
| 013285, 79247 | 85 de 98 (ativo 1.712.639) | 69697 (30/09/2017): 5 iguais; ativo 1.648.105 | data do mesmo trimestre; o saldo é o de 31/12/2017 |
| 019305, 78958 v2 | 53 de 55 (ativo 262.387) | 69670 (30/09/2017): 4 iguais; ativo 267.448 | data do mesmo trimestre |
| 019305, 78942 v1 | versão sem linhas nos zips; a v2 está acima | — | mesmo caso |
| 022187, 20260 | 45 de 47 (ativo 5.390.091) | 10741 (30/06/2011): 0 iguais; ativo 4.379.278 | data do mesmo trimestre |
| 022780, 79115 | 46 de 55 (ativo 216.363) | não há balanço em 2017-12-30 | é o 31/12/2017 com a data trocada |
| 023248, 89241 | 55 de 68 (ativo 1.446.470) | não há balanço em 2018-12-30 | é o 31/12/2018 com a data trocada |
| 025062, 102044 | 78 de 79 (ativo 365.872) | não há balanço em 2019-12-01 | é o 31/12/2019 com a data trocada |

Os zips guardam as linhas só da última versão de cada documento; as versões anteriores (8958 v2 e 78942 v1) foram conferidas pela versão seguinte do mesmo ITR. Nos blocos novos, de 1 a 13 subcontas diferem do saldo copiado (não abri uma a uma; o mais provável é reclassificação entre a DFP e o ITR do ano seguinte, como no 12924); os 7 totais são iguais em todos, pela própria regra.

**Companhia casca ou em liquidação.** Onde existe balanço do próprio período na data do comparativo (013285, 019305 e 022187), ele é diferente: de 0 a 5 contas iguais, com outro ativo total. Nos blocos de data trocada, o saldo copiado é o 31/12 do próprio exercício, e não um saldo que ficou parado. Nenhum bloco novo é de companhia com totais parados.

**Falsos positivos: 0.** Em nenhum bloco a regra põe NA num valor certo para a data informada. Os 6 blocos de data a dias do fim do exercício são um caso à parte: o valor é certo para 31/12, mas a data informada é outra, e o balanço de 31/12 já existe no documento do próprio período.

## Tempo e memória

| passo | resultado | tempo | pico |
|---|---|---:|---:|
| gerador do PR 109 (64 lotes), pelo `conferir` | código 0 | 141,8 s | 3,43 GB |
| conferência nos zips (`python -I`) | código 0 | alguns minutos | baixo |

O gerador rodou por `scripts/e9o_rodar_pc.py`, como na E9n. O código, a regra e as regras curadas (`versionado/live`) vieram do worktree no 5693caf. As linhas liberadas e o catálogo da v17, que é só local, vieram da pasta do projeto.

## Arquivos

| arquivo | conteúdo |
|---|---|
| `e9o_resumo.json`, `e9o_linhas.csv`, `e9o_regras_propostas.json` | saídas do gerador (4.937 linhas e regras) |
| `blocos.json` | um registro por bloco |
| `blocos_novos_dado_aberto.json` | os 11 blocos novos conferidos nos zips |
| `scripts/e9n_regras_comparativo_copiado.py` | o gerador, cópia do 5693caf |
| `scripts/e9o_rodar_pc.py` | como rodei o gerador no PC |
| `scripts/e9o_2_dado_aberto.py` | a conferência nos zips (`python -I`) |
