# P17b: o giro mínimo no head novo do PR 58 (9c247b2)

Pedido do tópico da 008605, de 11/12/2026. Foi só leitura, pelo `conferir --teto 4`, sem RAD e sem download. Pico de memória: 1,63 GB.

**Código.** O PR 58 em 9c247b2 (`claude/giro-minimo-20261211`) foi extraído por `git archive` em `motor_p17b`. O master continua 918c2e6 (`motor_p17m`), com as saídas da P17.

**Mudanças desde a P17:**
- `ESTIMADA_SEM_PRECO_ENTRA`: a classe estimada sem preço próprio não barra a linha, desde que ao menos uma classe tenha preço e série próprios e nenhuma outra série do emissor negocie.
- O giro roda por último, depois de B e C, e só nas linhas ainda não decididas.

**Dados:** a mesma COTAHIST de 2009 a 2026 da P17. Os scripts são os da P17, com caminhos trocados: `p17b_*.py.txt`.

**Errata da P17.** No `giro_na_<tabela>.csv` da P17, a junção com o volume do emissor não usava `finalidade`. Por isso o mês com linha mensal e de dezembro saía em dobro, e a coluna `linhas` de `giro_na_por_companhia` ficou inflada. As contagens do `giro_p17.json` e da base inteira estão certas. Aqui a junção já inclui `finalidade`.

## 1. Americel (016195)

**Entram 22 das 24 linhas,** de 2011-01 a 2012-09, com 21 mensais e 1 de dezembro. O giro de 12 meses fica entre 0,000007% e 0,00005% do valor da linha, com no máximo 10,9% dos pregões e 94 negócios.

**As 2 de 2010-12 (mensal e dezembro) não se julgam,** com o motivo `sem_serie`:
- O mapa casa a série AMCE3 com a ON só de 2011-01 a 2012-07. O `de` do mapa é o primeiro mês em que o preço de fim de mês da série casa com o da linha.
- Na janela de 2010-01 a 2010-12, a ON não tem, portanto, série aceita.
- Mas a AMCE3 negociou 32 vezes em 2010, com R$ 264,7 mil.
- É uma limitação do mapa, não da regra nova. Relato, não corrijo.

## 2. O giro sobre a linha-base, sem decididas

| | v15.3 | 2.24 bruta |
|---|---:|---:|
| julgadas | 53.735 de 57.827 | 54.014 de 57.983 |
| abaixo do mínimo | **171 linhas, 12 companhias** (10 de dezembro) | **173 linhas, 12 companhias** (10 de dezembro) |
| na P17, para comparar | 68 linhas | 70 linhas |

**Não julgadas na v15.3:**

| motivo | linhas |
|---|---:|
| unit negociada | 1.236 |
| nenhuma classe com preço próprio | 1.513 |
| sem série | 875 |
| outra série do emissor negociada | 397 |
| classe sem série na janela | 70 |
| classe sem preço | 1 |

**Companhias e linhas NA,** com o emissor inteiro: todas as séries de ação e as units, nos 12 meses (`giro_na_por_companhia_<tabela>.csv`):

| companhia | meses | linhas | giro máximo do emissor | presença máxima | negócios em 12 meses |
|---|---|---:|---:|---:|---:|
| FCA 015369 (nova) | 2016-08 a 2016-10 | 3 | 0,0000001% | 3,2% | 56 |
| Americel 016195 (nova) | 2011-01 a 2012-09 | 22 | 0,00005% | 10,9% | 94 |
| Neoenergia | 2019-06 | 1 | 0,0001% | 0,4% | 3 |
| MRS (mais meses) | 2011-07 a 2020-04 | 23 | 0,0010% | 4,0% | 62 |
| CEG | 2017-07 a 2026-03 | 40 | 0,0010% | 5,7% | 19 |
| Andrade Gutierrez Concessões (nova) | 2019-02 a 2019-04 | 3 | 0,0002% | 0,8% | 2 |
| CASAN (mais meses) | 2011-08 a 2023-06 | 63 (65 na 2.24) | 0,0010% | 4,1% | 13 |
| Ybyrá (nova) | 2023-12 | 1 | 0,0006% | 4,0% | 11 |
| Celgpar | 2024-10 a 2024-12 | 4 | 0,0007% | 1,6% | 6 |
| JPSP (mais meses) | 2013-12 a 2015-11 | 6 | 0,0010% | 1,6% | 5 |
| Clarion (nova) | 2012-05 a 2012-06 | 2 | 0,0006% | 2,0% | 8 |
| Capitalpart | 2015-05 a 2015-07 | 3 | 0,0007% | 0,4% | 1 |

**Nenhuma é líquida.** O giro do emissor inteiro é igual ao da linha, e a presença máxima é de 10,9% dos pregões.

**Cruzamento com a P15** (v15.3, 396 linhas com giro < 0,001% na P15):

| destino | linhas |
|---|---:|
| continuam NA | 171 |
| sem série | 193 |
| unit negociada | 13 |
| outra série do emissor | 4 |
| acima do mínimo | 15 |

As 15 "acima" são da JPSP, MRS e CEEE-D. Nelas o volume do PR 58 é maior que o da P15: são de 2 a 5 vezes o giro da P15 e ficam entre 0,0014% e 0,0034%. A P15 media só a série mais líquida; o PR soma as séries aceitas da linha.

## 3. Base inteira, PR 58 9c247b2 contra master 918c2e6

**O comando oficial** para na trava de tesouraria, nos dois códigos, como na P16 e na P17: 669 linhas na v15.3 e 676 na 2.24 bruta. Usei `calcular_base_inteira` com as mesmas entradas e registrei as duas paradas de controle anteriores.

**B e C não param,** e as contagens deles são as do master:

| | v15.3 | 2.24 bruta |
|---|---:|---:|
| A | 340 | 465 |
| B | 231 | 235 |
| C | 9 | 9 |
| estrutural | 116 | 119 |
| liquidez da classe | 3.952 | 3.975 |

**Linhas que mudam:**

| | v15.3 | 2.24 bruta |
|---|---:|---:|
| linhas que mudam | **147** (137 mensais e 10 de dezembro, 11 companhias) | **147** (as mesmas) |
| todas `liquidez_giro`, com me vazio e sem correção no master | sim | sim |
| `liquidez_giro_linha_ja_decidida` | 24 | 26 |

- As já decididas são 21 de `liquidez_classe` na v15.3 (23 na 2.24) e 3 de C. As 3 de C são a FCA de 2016-08 a 2016-10, já NA por `escala_contradiz_capital`: como o giro roda depois, C decide primeiro.
- Somando, 147 + 24 = 171 e 147 + 26 = 173, os NA do passo 2.

## Arquivos

- `giro_p17.json`.
- `giro_na_<tabela>.csv`, `giro_na_por_companhia_<tabela>.csv`.
- `cruzamento_p15_*.csv`.
- `bi_motor_p17b_<tabela>.json`, `bi_giro_ja_decidida_*.csv`.
- `diferencas_pr58_master_*.csv` e `.json`.
- `p17b_1.log`, que inclui o mapa e as cotações da Americel.
