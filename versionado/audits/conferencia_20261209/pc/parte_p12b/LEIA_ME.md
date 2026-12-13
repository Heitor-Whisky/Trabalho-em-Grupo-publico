# P12b: erro provado das 10 linhas que a P12 deu como desmentidas pela quantidade

**Escopo:** só leitura, pelo `conferir --teto 4`, sem RAD. Código e regras do PR 53 em 07be4e1, exportado em `motor_p12b`. COTAHIST inteira, nas duas tabelas (v15.3 e 2.24 bruta).

**Arquivos:**
- `erro_provado_proposto_p12b.csv`: 10 linhas, camada `conferencia_p12b_20261211`;
- `quadro_p12b.csv`: o detalhe por classe;
- `validacao_p12b.json`.

## Como o "depois" foi montado

**Fórmula:** depois = Σ por classe (quantidade do FRE vigente no fim do mês × preço por ação da unit que o PR 53 dá à classe).

**Quantidade:**
- É o capital integralizado do trecho `CapitalSocial` da coleta local, com o sha256 conferido contra `trechos.csv`.
- Nenhum desses FRE declara tesouraria.
- O "depois" é o mesmo nas duas tabelas.

**Preço:**
- É o `preco_novo` de `liquidez_classe.medir`, com o `composicao_units.json` do PR: fechamento da unit no último pregão do mês, dividido por 3 (1 ON + 2 PN).
- A linha registrada no erro provado entra em `decididas` e não recebe a troca da liquidez, por isso o "depois" já leva esse preço.

**Antes:** é o `me_documental`, igual nas duas tabelas, com uma exceção, explicada a seguir.

**2016-06 e 2016-12 já estavam no registro do PR, na camada `unica_A`.** Essa camada trocou a quantidade (aumento de 21/06/2016), mas deixou o preço velho da ON (19,00 e 14,50) nas duas classes. A linha nova encadeia: o "antes" é o "depois" da `unica_A`. Pela regra da cadeia do registro, vale o último "depois"; o `@correcao` sai `unica_A+conferencia_p12b_20261211`.

| companhia | mês | FRE vigente | ON | PN | preço por ação (unit no pregão) | me na tabela | antes | depois | efeito R$ mi | efeito % |
|---|---|---|---:|---:|---|---:|---:|---:|---:|---:|
| 021490 | 2016-09 | 59443 v4 (31/08/2016) | 554.233.455 | 196.652.815 | 5,39 (ALUP11 16,17 em 30/09) | 2.267,4 | 2.267,4 | 4.047,3 | +1.779,8 | +78,5% |
| 021636 | 2016-06 | 57854 v5 (27/06/2016) | 278.916.250 | 81.899.063 | 5,917 (RNEW11 17,75 em 30/06) | 6.056,7 | 6.855,5 (unica_A) | 2.134,8 | −4.720,7 | −68,9% |
| 021636 | 2016-07 | 58325 v7 | idem | idem | 5,283 (15,85 em 29/07) | 4.462,8 | 4.462,8 | 1.906,3 | −2.556,5 | −57,3% |
| 021636 | 2016-08 | 58325 v7 | idem | idem | 4,417 (13,25 em 31/08) | 4.462,8 | 4.462,8 | 1.593,6 | −2.869,2 | −64,3% |
| 021636 | 2016-09 | 58325 v7 | idem | idem | 3,98 (11,94 em 30/09) | 4.462,8 | 4.462,8 | 1.436,0 | −3.026,8 | −67,8% |
| 021636 | 2016-10 | 60002 v9 | idem | idem | 3,84 (11,52 em 31/10) | 4.622,2 | 4.622,2 | 1.385,5 | −3.236,7 | −70,0% |
| 021636 | 2016-11 | 61298 v12 | idem | idem | 2,50 (7,50 em 30/11) | 4.622,2 | 4.622,2 | 902,0 | −3.720,2 | −80,5% |
| 021636 | 2016-12 | 61298 v12 | idem | idem | 2,00 (6,00 em 29/12) | 4.622,2 | 5.231,8 (unica_A) | 721,6 | −4.510,2 | −86,2% |
| 021636 | 2017-01 | 62009 v14 | idem | idem | 2,043 (6,13 em 31/01) | 4.622,2 | 4.622,2 | 737,3 | −3.884,9 | −84,0% |
| 021636 | 2017-02 | 62473 v16 | idem | idem | 1,707 (5,12 em 24/02) | 4.622,2 | 4.622,2 | 615,8 | −4.006,4 | −86,7% |

**Por que os efeitos são grandes.** Na Renova, o efeito vem quase todo do preço: o "antes" usa o último negócio isolado da ON (19,00 em janeiro, 14,00 ou 14,50 depois), e a unit caiu de 17,75 para 5,12 no período. Na Alupar, vem da quantidade (+63 mi de ON e +11 mi de PN) e do preço (3,35 → 5,39).

## Validação (`validacao_p12b.json`)

**`validar_erro_provado`:** aceita o arquivo sozinho (10 linhas) e junto do registro do PR (424 + 10 = 434).

**Base inteira, passo 1 mais a liquidez da classe**, comparando o registro do PR com o registro do PR mais a proposta:

| | v15.3 | 2.24 bruta |
|---|---:|---:|
| linhas cujo `me_documental` muda | 10 (só as propostas, cada uma no seu "depois") | 10 |
| divergências do registro | 3 → 3 | 4 → 4 |
| trava | 59 → 51 | 61 → 53 |
| saem da trava | as 8 que estavam nela | as 8 |
| entram | 0 | 0 |

**As 2 que não saem da trava não estavam nela:** 2016-06 e 2016-12 já eram decididas pela `unica_A`.

## Correção da P12

**Na P12 medi a trava sem o registro do erro provado em `decididas`.** No caminho da base inteira, o registro decide antes da liquidez. Com o registro e as conferidas do PR (07be4e1), das 21 linhas novas da P12 ficam 18 na trava:
- 2016-05 sai pela conferida que o PR já traz;
- 2016-06 e 2016-12 saem pela `unica_A`.

As contagens absolutas da P12 (82 e 84) também não descontam o registro; com ele e com a conferida de 2016-05, são 59 e 61.
