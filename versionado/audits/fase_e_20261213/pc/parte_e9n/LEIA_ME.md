# E9n: a regra do comparativo copiado (PR 109), conferida no PC

Conferência só de leitura, feita em 14/12/2026. Usei o gerador do PR 109 (`claude/project-thread-fsu1j0`, commit `6fec893`) sobre as 205 versões liberadas (`accounting_released`) da pasta do projeto. Nada foi gravado em `versionado/live` e nada foi apagado.

## A regra

Foi escolhida pelo Heitor em 14/12, às 20:59 UTC: "Recusar a cópia (NA)". Ela vale assim:

- Um balanço comparativo consolidado vira NA quando repete, em **todas** as contas diferentes de zero (no mínimo 3), o saldo consolidado de uma data posterior. "Balanço" aqui é o BPA mais o BPP de uma versão de um documento.
- Esse saldo posterior precisa já estar conhecido na data de entrega do comparativo.
- A regra não vale quando o balanço do próprio período, na data do comparativo, tem os mesmos valores.

## Resposta curta

1. **11 blocos entram na regra**: 6 companhias, 11 documentos, 3.044 linhas e 3.044 regras novas. Nenhuma dessas linhas já tinha regra.
2. **A 003174 aparece, mas só em parte.** Entram o ITR 1T11 (v2 8687 e v3 8744) e o 2T11 (11093). **O 3T11 (12924) fica fora.** O comparativo de 2010 dele repete 41 das 44 contas não zero do saldo de 31/03/2011, com os mesmos totais (ativo 249.762, PL 85.263). As três contas diferentes são subcontas reclassificadas, listadas abaixo. Na E9l, era justamente o 12924 que ficava no lugar do zero. **Com a regra como está, o PL de 2010 da 003174 continua entrando com o número de 31/03/2011**, agora vindo do 3T11.
3. **Nenhum falso positivo.** Conferi no dado aberto todo bloco cujo documento ainda está nos zips. Em todos, o comparativo é igual ao saldo posterior e diferente do balanço do próprio período, quando ele existe. Nenhuma companhia tem saldo parado.
4. **Os blocos são de dois tipos:**
   - 5 blocos são cópia de verdade: 003174 (3), 020036 (1) e 026077 (1).
   - 6 blocos têm a data errada no comparativo, em 011932 (1), 011975 (4) e 020990 (1). Os valores são do fim do exercício anterior, que é o comparativo certo de um balanço de ITR, mas a data informada é a do mesmo trimestre do ano anterior. NA também é o resultado certo para a data informada.
5. **Não há bloco pequeno.** O menor bloco copiado tem 47 contas não zero. Nenhum tem de 1 a 5 contas, então os itens (c) e (d) da conferência de blocos pequenos dão 0.
6. **Tempo e memória.** A rodada válida levou 147,5 s, com pico de 3,31 GB. Com os 16 lotes do script original, ela passou do teto (4,79 GB); veja "Tempo e memória".

## Os 11 blocos na regra (`blocos.json`, `e9n_linhas.csv`)

| companhia | documento (versão) | referência | data do comparativo | data copiada (documento) | contas não zero | tipo |
|---|---|---|---|---|---:|---|
| 003174 | ITR 8687 (v2) | 2011-03-31 | 2010-12-31 | 2011-03-31 (8744 v3) | 47 | cópia do trimestre |
| 003174 | ITR 8744 (v3) | 2011-03-31 | 2010-12-31 | 2011-03-31 (8744 v3) | 47 | cópia do trimestre |
| 003174 | ITR 11093 (v1) | 2011-06-30 | 2010-12-31 | 2011-03-31 (8744 v3) | 47 | cópia do 1T11 |
| 011932 | ITR 74178 (v1) | 2018-03-31 | 2017-03-31 | 2017-12-31 (71632) | 87 | data errada (fim do exercício anterior) |
| 011975 | ITR 104437 (v1) | 2021-03-31 | 2020-03-31 | 2020-12-31 (103282 v2) | 66 | data errada |
| 011975 | ITR 105715 (v2) | 2021-03-31 | 2020-03-31 | 2020-12-31 (103282 v2) | 66 | data errada |
| 011975 | ITR 107503 (v1) | 2021-06-30 | 2020-06-30 | 2020-12-31 (103282 v2) | 66 | data errada |
| 011975 | ITR 107540 (v2) | 2021-06-30 | 2020-06-30 | 2020-12-31 (103282 v2) | 66 | data errada |
| 020036 | ITR 69496 (v1) | 2017-09-30 | 2016-09-30 | 2017-06-30 (68502) | 60 | cópia do trimestre anterior |
| 020990 | ITR 42302 (v1) | 2014-09-30 | 2013-09-30 | 2013-12-31 (35307 v2) | 78 | data errada (a v3 corrige a data) |
| 026077 | ITR 121619 (v1) | 2022-09-30 | 2021-12-31 | 2022-09-30 (121621 v2) | 64 | cópia da coluna corrente (a v2 corrige) |

Contagens do gerador (`e9n_resumo.json`):

- Blocos por número de contas não zero: 47 (3 blocos), 60 (1), 64 (1), 66 (4), 78 (1), 87 (1).
- Distância entre a data do comparativo e a data copiada: 3 meses (4 blocos), 6 meses (2) e 9 meses (5).

## Conferência no dado aberto (`blocos_dado_aberto.json`, `versoes.json`)

Os zips da CVM no PC (`python -I`, só leitura de CSV) guardam, para cada documento, as linhas de **uma** versão só: a última. As versões anteriores aparecem no índice, mas não têm linhas. Por isso 5 dos 11 blocos não dá para conferir linha a linha nos zips:

- 8687 v2 (003174);
- 104437 v1 e 107503 v1 (011975);
- 42302 v1 (020990);
- 121619 v1 (026077).

Esses 5 vêm das linhas liberadas.

| bloco | no zip | não zero iguais ao saldo copiado | próprio período da data do comparativo | conclusão |
|---|---|---|---|---|
| 003174, 8744 v3 | sim | 47 de 47 | não há consolidado | cópia (E9m) |
| 003174, 11093 | sim | 47 de 47 | não há consolidado | cópia |
| 011932, 74178 | sim | 87 de 87 | 65221 (31/03/2017): 0 iguais; ativo 7.424.542 contra 7.922.248 | data errada; o saldo é o de 31/12/2017 |
| 011975, 105715 v2 | sim | 66 de 66 | 96277 v3 (31/03/2020): 4 iguais; ativo 56.554 contra 63.722 | data errada |
| 011975, 107540 v2 | sim | 66 de 66 | 96737 (30/06/2020): 3 iguais; ativo 56.752 contra 63.722 | data errada |
| 020036, 69496 | sim | 60 de 60 | 60357 (30/09/2016): 1 igual; ativo 852.819 contra 883.293 | cópia do 2T17 |
| 020990, 42302 v1 | só a v3 | — | 33602 v2 (30/09/2013): ativo 5.771.580 | na v3 o comparativo vem datado 31/12/2013, a data certa |
| 026077, 121619 v1 | só a v2 | — | — | na v2 o comparativo de 31/12/2021 é diferente: ativo 646.582 contra 608.616 de 30/09/2022 |
| 003174, 8687 v2; 011975, 104437 v1 e 107503 v1 | só a última versão | — | — | a última versão do mesmo documento confirma (acima) |

**Falsos positivos: 0.** Em nenhum bloco conferido o balanço de fato ficou parado. Nos casos em que há balanço do próprio período, ele é diferente do comparativo copiado.

## O 3T11 da 003174, que a regra deixa passar (`bloco_12924_dado_aberto.json`)

No ITR 12924 (3T11), o comparativo consolidado "31/12/2010" tem 44 contas não zero. Dessas, 41 são iguais ao saldo de 31/03/2011, incluindo ativo total, PL e dívida. As 3 que diferem são subcontas que mudaram de lugar entre os dois ITR:

| conta | 3T11, coluna "2010" | 1T11, 31/03/2011 |
|---|---:|---:|
| BPA 1.02.02.02.07 Outros investimentos | 14 | não existe |
| BPA 1.02.04.01 Intangíveis | 1.177 | 0 |
| BPP 2.01.02.01 Fornecedores nacionais | 7.356 | 0 |

Como a regra exige igualdade em todas as contas não zero, o bloco fica fora. Na E9l, era esse documento que ficava no lugar do zero (`substituicoes_*_D.csv` da E9l). Então a decisão do Heitor ainda não tem efeito no caso que a motivou.

Duas opções iguais para todas as companhias, para decidir:

- (a) Exigir igualdade só nas contas de 1º e 2º nível do balanço: 1, 1.01, 1.02, 2, 2.01, 2.02 e 2.03. Totais iguais indicam a cópia, mesmo que as subcontas tenham sido reclassificadas.
- (b) Aceitar uma fração alta de contas iguais, por exemplo 90%. O 12924 tem 93%.

Qualquer uma das duas precisa de uma nova contagem de falsos positivos antes de entrar.

## Tempo e memória

| tentativa | resultado | tempo | pico |
|---|---|---:|---:|
| 1: gerador com 16 lotes | código 4 (teto) no 5º lote | 24,7 s | 4,79 GB |
| 2: com 64 lotes, catálogo lido do worktree | código 1: o catálogo da v17 é só local (`data/`) e não existe no worktree | 144 s | 2,88 GB |
| 3: com 64 lotes, catálogo da pasta do projeto e regras curadas do worktree | código 0 | 147,5 s | 3,31 GB |
| conferências no dado aberto (`python -I`) | código 0 | alguns minutos | baixo |

Rodei a 3ª tentativa por `scripts/e9n_rodar_pc.py`. Ele usa o código e as regras (`versionado/live`) do worktree no 6fec893, e as linhas liberadas e o catálogo da v17 da pasta do projeto. A pasta do projeto está num commit anterior e não tem `versionado/live/comparativo_copiado.json`; nada foi gravado nela.

O wrapper só muda o número de lotes do gerador, de 16 para 64. O lote é um corte por companhia, e um bloco nunca cruza companhias, então o número de lotes não muda o resultado.

## Arquivos

| arquivo | conteúdo |
|---|---|
| `e9n_resumo.json`, `e9n_linhas.csv`, `e9n_regras_propostas.json` | saídas do gerador do PR 109 (3.044 linhas e 3.044 regras) |
| `blocos.json` | um registro por bloco |
| `blocos_dado_aberto.json` | comparativo contra o saldo copiado e contra o balanço do próprio período, nos zips |
| `versoes.json` | versões e datas por documento nos zips (o que os zips guardam) |
| `bloco_12924_dado_aberto.json` | o 3T11 da 003174 |
| `scripts/e9n_regras_comparativo_copiado.py` | o gerador do PR 109, cópia do 6fec893 |
| `scripts/e9n_rodar_pc.py` | como rodei o gerador no PC |
| `scripts/e9n_2_dado_aberto.py`, `scripts/e9n_3_versoes.py` | as conferências nos zips (`python -I`) |
