# Parte N4: as duas correções do PR 23 depois da N3, conferidas no PC

Data: 09/12/2026. Só leitura.

- Código: `claude/liquidez-referencia-20261209` em **702af00**, no worktree destacado `C:/motor_execucoes/conferencia_20261209_k3n4/n4`.
- Comparação: com a N3 (94d615e), pelas saídas da N3 no PC.
- Cotações: a COTAHIST com `especi` da N3. O `ler_cotahist` não mudou.
- Tabelas: as duas de sempre, v15.3 e FF3 2.24 bruta.
- `liquidez_conferida.json` é igual ao da N3 (81 linhas).
- Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público. Não houve download.

## As duas correções

- **(a)** Quando a classe mais líquida não negociou no mês, o último preço dela na B3 só vira referência se a linha der esse mesmo preço a ela, ao centavo.
- **(b)** O `EX` só conta como marcador de evento quando o preço salta mais de 20% contra o pregão anterior do papel (`SALTO_DO_EX`).

## Como isolei cada correção

Rodei três variantes do mesmo arquivo, cada uma com uma única troca de texto:

- `completa`: o código como está;
- `sem_ref_exata`: (a) desligada;
- `ex_sem_salto`: (b) desligada, isto é, todo `EX` conta.

As linhas atribuídas a cada correção são as que mudam de status ou de valor entre a `completa` e a variante sem aquela correção.

O pico de memória foi de 1,19 GB na medição e de 0,74 GB na análise.

## 1. As 9 linhas do defeito da N3

Estão em `n4_3_9_linhas_do_defeito.csv`. **As 9 passam de mudadas a intocadas, nas duas tabelas.** São 009415 2022-04, 011215 2014-01 e 2015-10, 010880 2019-01 e 2024-07, 009040 2019-12, 018708 2015-08 e 2017-09, e 008672 2018-02.

Em todas, a mais líquida fica na linha com o próprio preço e as outras classes vão para `abaixo_do_limite_sem_preco_de_referencia`. A 009415 2022-04, por exemplo, fica com a PNB a 41,20 e não a 27,50.

## 2. Quantas linhas a mais deixam de mudar por (a)

Estão em `n4_3_linhas_que_a_correcao_a_muda.csv`. **Nenhuma linha mudada além das 9.**

A correção (a) afeta 10 linhas (7 companhias), iguais nas duas tabelas:

- as 9 do defeito;
- a **016497 2014-02**, que sai da trava da alta e fica intocada.

Na 016497 2014-02, a ON tinha negócio no mês a 31,86 e iria a 49,00. Esse valor era o último preço da PN, de 01/11/2013, e daria +54%. A linha dá à PN 31,86, estimada.

**Li as 10. Nenhuma era troca legítima.** Em 9 das 10, a linha traz a mais líquida com preço estimado (marca `estimada`). Na 008672, o preço da mais líquida é carregado.

A "referência" seria um preço velho:

- vem de 1 a 4 meses antes;
- difere do preço da linha entre 0,6% e 50% (mediana de 8%);
- em 6 das 10, a classe que mudaria tinha negócio próprio no mês.

Uma observação sem correção pedida: na **008672 2018-02** a linha traz a PN carregada a 21,98, mas o último preço da PN na B3 é 22,85, de 31/01/2018. O preço carregado da própria linha não é o da B3. Vale uma nota na curadoria.

Efeito nas contagens (v15.3):

- sem referência: de 1.008 classes, 872 linhas e 50 companhias para 1.018, 882 e 51;
- trava da alta: de 36 para 35.

## 3. O EX (b)

Os pregões estão em `n4_4_pregoes_EX.csv` e as classes em `n4_4_classes_marcador_n3_x_n4.csv`.

**Pregões.** Há 364 pregões `EX` com negócio. **Só 5 têm salto de mais de 20%**, e são exatamente os 5 desdobramentos verdadeiros da N3, **todos ainda pegos**:

| Pregão | Papel | Preço |
|---|---|---|
| 10/12/2019 | CGAS5 | 140,00 → 108,45 (−22,5%) |
| 18/10/2021 | CEBR3, CEBR5 e CEBR6 | ~120 → ~24 |
| 15/04/2025 | VIVT3 | 51,00 → 25,46 |

**Atenção à CGAS5:** o salto de 22,5% fica perto do limite de 20%.

Saem 284 datas de evento, de 38 emissores. São todas datas de `EX` sem salto. Os outros marcadores (EG, EB, EC) não mudam: a variante `ex_sem_salto` marca as mesmas 98 classes da N3.

**Classes marcadas: 98 → 91, nas duas tabelas.** As 7 que saem são todas da **018627 (Sanepar), que deixou de ser marcada**. Nenhuma classe entra.

Classes ainda marcadas, por companhia:

- 010960: 13
- 006629: 10
- 008427: 10
- 011223 (Teka): 7
- 005207: 6
- 011991: 5
- 017973: 5
- mais 22 companhias com 1 a 4 classes cada

Nenhuma delas é marcada só por `EX` sem salto.

**A correção (b) não muda nenhuma decisão nem nenhuma linha**, nas duas tabelas. Ela previne o falso positivo, como a N3 pedia.

## 4. Contagens finais

Estão em `n4_1_contagens.csv`.

| | N3 com lista | **N4 com lista** | N4 sem lista |
|---|---|---|---|
| Linhas mudadas (v15.3) | 3.145 | **3.136** | 3.065 |
| Companhias | 89 | **89** | 87 |
| Trava alta / queda | 36 / 68 | **35 / 68** | 60 / 114 |
| Trava, companhias | 22 | **21** | 28 |
| Unit (linhas) | 74 | **74** | 74 |
| Sem referência: classes / linhas / companhias | 1.008 / 872 / 50 | **1.018 / 882 / 51** | igual |
| Soma não fecha | 1 | 1 | 1 |
| Linhas mudadas (2.24 bruta) | 3.162 | **3.153** | 3.082 |
| Trava 2.24, alta / queda | 36 / 71 | **35 / 71** | 60 / 117 |
| Sem referência 2.24 | 1.004 / 868 / 41 | **1.014 / 878 / 42** | igual |

Da N3 para a N4 mudam só as 10 linhas da seção 2 (`n4_2_linhas_n3_para_n4.csv`).

## 5. As formações da base viva e as 81 liberadas

**Formações (3.094):** **nenhuma muda da N3 para a N4**, nas duas tabelas. Continuam 347 mudadas e 5 na trava. O arquivo `n4_5_formacoes_que_mudam_n3_para_n4.csv` está vazio.

**As 81 liberadas:** **71 mudam e 10 ficam intocadas**, as mesmas da N3, nas duas tabelas. Nenhuma diferença.

## O que corrigir antes do merge

Nada bloqueia. As duas correções fazem o que dizem:

- (a) tira as 9 linhas do defeito, e só elas, mais 1 linha da trava, sem perder troca legítima;
- (b) tira a Sanepar e mantém os 5 desdobramentos.

Observações:

1. **CGAS5:** o salto de 22,5% passa por pouco do limite de 20%. Um desdobramento de 1 para 1,25 passaria despercebido, mas a N3 não achou nenhum nos dados.
2. **Docstring:** convém registrar no docstring ou em `liquidez_classe.json` o efeito medido aqui: 10 linhas pela (a) e 0 pela (b).
3. **Curadoria da 008672 2018-02:** a PN está carregada a um preço que não é o último da B3 (ver seção 2).

## Arquivos

- `resumo_n4.json` e `resumo_n4_1.json`: as contagens do próprio código por variante.
- `n4_1_contagens.csv`, `n4_2_linhas_n3_para_n4.csv`, `n4_3_*`, `n4_4_*` e `n4_5_*`: descritos acima.
- Scripts em `../scripts/`: `n4_1_medir.py.txt` (as variantes) e `n4_2_analisar.py.txt`.
- No PC, em `C:/motor_execucoes/conferencia_20261209_k3n4/saida/parte_n4`: as classes, os mapas, o fix e os casos de cada variante, e os eventos de cada variante.
