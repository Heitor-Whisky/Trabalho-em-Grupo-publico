# Parte K2: conferência do PR 26 (primeiro trimestre contraditado pelo ITR seguinte) no PC

Data: 09/12/2026.

- Código do PR: worktree `k2` em `4fc3227b`.
- Código de base: worktree `k2_base` em `a3e28fd7`. Eu o criei com `git worktree add --detach` e não apaguei nada.
- Só leitura: nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público.

## O mecanismo em português simples

Às vezes o ITR do 2T traz, na coluna do semestre, um valor que só fecha com o 1T se o 1T tiver o sinal trocado ou estiver em outra escala. Nesse caso, o ITR do 2T contradiz o 1T. O PR faz três coisas:

1. registra cada par (1T, 2T) contraditado numa trava;
2. barra as rotas de doze meses que leriam a linha contraditada;
3. quando o desempate prova que o 1T está errado, troca o trimestre pelo valor implícito (semestre menos 2T) e põe a marca `first_quarter_implied_by_next_itr_after_contradiction`.

## Como rodei

Rodei o contrato de reintegração em três versões, nas duas visões (pit e reapresentado):

- **A**: o contrato da rodada 4;
- **B**: A mais a trava sem a seção de primeiro trimestre;
- **C**: A mais a trava com a seção de primeiro trimestre.

Rodei com o código do PR e, para B, também com o código de base. Entraram as 27 companhias da trava e mais 5 companhias de controle.

- A refaz a trilha da rodada 4 sem diferença, nas duas visões.
- B do código de base e B do PR são iguais, nas duas visões: 0 diferenças.

Com isso, o efeito do PR é exatamente a passagem de B para C.

## Item 1: a lista de pares contra a medição K

| fonte dos documentos | pares | janelas | documentos | companhias | sinal trocado | outra escala |
|---|---|---|---|---|---|---|
| `documents_v16` (o que o `update` lê) | 116 | 103 | 24 | 21 | 35 | 81 |
| `documents_v16_reapresentado` | 156 | 104 | 28 | 22 | 69 | 87 |
| medição K | 156 | 104 | 28 | 22 | 69 | 87 |

Com o `documents_v16_reapresentado`, a lista é idêntica à da medição K. Com o `documents_v16`, que é o que `update._revenue_breaks` lê, faltam 40 pares. Em todos os 40, uma das versões (do 1T ou do 2T) existe só no arquivo reapresentado. A lista está em `k2_1_resumo.json`, na chave `so_na_k_documentos`. São de 003190, 022187, 021067 (várias versões), 019100, 022608 e 013439.

Como a mesma trava serve às duas visões, a visão reapresentada perde esses 40 pares. É o mesmo achado lateral da parte K.

## Item 2: estado final por par contra a opção (b) de K

Dos 116 pares que o PR enxerga, 115 têm o mesmo estado da opção (b) de K. Pela opção (b), esses 116 ficam assim: 76 preenchem o implícito, 30 mantêm o 1T e 10 são barrados. A mesma comparação nos 156 dá 110/33/13.

**A divergência é BR_CVM_004820, conta 3.08, 1T19.** Os vereditos são:

- 2019-08-07: `first_quarter_wrong`, dado pela reapresentação do ITR do 1T;
- 2019-11-14: `inconclusive`, dado pelo ITR do 3T.

O estado do PR é o do último veredito, de modo que um "inconclusivo" posterior apaga a prova anterior. Para K, o par preenche o implícito.

**Recomendação:** um veredito inconclusivo não deveria derrubar um veredito decisivo anterior. Só dois vereditos decisivos contrários deveriam deixar o par inconclusivo. A mesma lógica está em `accepted_quarters._first_quarter_state` e em `accumulated.first_quarter_state`.

Na lista dos 156 (reapresentado), a contagem fica 109/33/13+1. Uma das diferenças é este mesmo par, e a outra é um par sem desempate.

## Item 3: os casos nomeados

### 004448, lucro líquido (conta 3.11), 1T26

| visão | célula | B | C | como C chega lá |
|---|---|---|---|---|
| pit | `net_income_total_quarter` 2026-03 | +1.403.811.000 | **+1.403.811.000** | `reported`; na data de 15/05 ainda não há contradição |
| pit | `net_income_total_ttm` 2026-03 | −1.848.592.000 | −1.848.592.000 | não muda |
| pit | `net_income_total_ttm` 2026-06 | −2.806.451.000 | **NA** | as rotas válidas discordam |
| pit | `net_income_total_ttm` 2026-09 | −3.644.636.000 | **−6.424.162.000** | rota do acumulado |
| reapresentado | `net_income_total_quarter` 2026-03 | +1.403.811.000 | **−1.403.367.000** | `first_quarter_implied_by_next_itr_after_contradiction` |
| reapresentado | `profit_before_tax_quarter` 2026-03 | +1.403.589.000 | −1.403.589.000 | implícito |
| reapresentado | `net_income_total_ttm` 2026-03 e 2026-06 | −1,85 bi e −2,81 bi | **NA** | barradas |
| reapresentado | `net_income_total_ttm` 2026-09 | −3.644.636.000 | −6.424.162.000 | rota do acumulado |

As três células pedidas saem como o esperado:

- o trimestre pit continua +1.403.811;
- o trimestre reapresentado vira −1.403.367, com a marca;
- o 2026-09 sai pela rota do acumulado.

O valor de −6,42 bi é coerente: a soma de B com o 1T corrigido daria −3,64 − 2,81 = −6,45 bi.

Na célula de 2026-06, o PR barra e não preenche. Isso acontece porque a rota do acumulado também é contraditada pelo próprio documento (`accumulated_route_year_to_date_contradicted_by_own_document`).

`net_income_owners_quarter` 2026-03 já era NA, por divergência de conciliação, e continua NA.

### 025704, receita (conta 3.01), 1T20

- O estado do par por data (`k2_resumo.json`, em `casos`) é:
  - de 21/10/2020 até 01/06/2021: `first_quarter_wrong`;
  - a partir de 02/06/2021: `inconclusive`, porque a reapresentação do ITR do 2T20 dá `next_document_wrong`.
- **pit:**
  - `revenue_quarter` 2020-03 passa de 1.213.000 para −1.213.000, implícito, com conhecimento em 21/10/2020;
  - `revenue_ttm` 2020-09 passa de 562.167.000 para 560.954.000, pela rota do acumulado.
- **Reapresentado:** o trimestre não é trocado, porque o estado final é inconclusivo, e as rotas de doze meses são barradas.

As outras contas da companhia (3.05, 3.07, 3.08, 3.09 e 3.11) começam como `inconclusive` e terminam como `next_document_wrong`. Por isso não são trocadas.

## Item 4: a trilha

| | pit | reapresentado |
|---|---|---|
| células que mudam (B → C) | 758, em 15 companhias | 174, em 7 companhias |
| células de 12 meses barradas (tinham valor, ficam NA) | 228 | 78 |
| células de 12 meses que passam à rota do acumulado | 21 | 2 |
| trimestres trocados pelo implícito | 2 (025704 3.01; e a cópia round7) | 2 (004448 3.11 e 3.09) |
| avisos `first_quarter_proven_wrong_by_next_itr_not_implied` | 0 | 0 |
| mudanças antes da data em que a contradição é conhecida | 0 | 0 |
| mudanças nas 5 companhias de controle | 0 | 0 |

As 21 células pit que passam à rota do acumulado são de 004448 ×2, 019100 ×1, 019771 ×6, 022608 ×5, 023426 ×5 e 025704 ×2.

O resto das mudanças:

- 171 células pit e 41 reapresentadas mudam só status, fórmula ou motivo, porque já eram NA.
- O restante são derivadas: margens, giro, ROE e crescimento.

O detalhe está em `k2_4_mudancas_B_para_C.csv`.

**Nenhuma companhia sem contradição muda.** As 5 companhias de controle (000094, 009989, 017892, 021008, 025100) ficam iguais.

**Regressão contra I3:** 008893, 004448 (2T25) e 020036 estão entre as rodadas. Entre B do código de base e B do PR há 0 diferenças, nas duas visões.

## Item 5: tamanho da trava

- Versão: `acumulado_contraditado_20261209-6cc1bfec7d6f`.
- Conteúdo: 116 entradas de primeiro trimestre e 10 entradas contraditadas.
- 147.552 bytes com indentação 1, e 130.512 bytes na forma compacta.
- A trava sem a seção nova tinha 5.840 bytes. A seção do primeiro trimestre sozinha tem 137.578 bytes.
- O contrato inteiro fica em ~503 KB por visão.

## O que corrigir antes do merge

1. **Um veredito inconclusivo apaga a prova anterior.** O caso é 004820 3.08 1T19. A correção é igual para todas as companhias: o estado do par só fica inconclusivo quando há vereditos decisivos contrários. Um inconclusivo isolado mantém o estado anterior.
2. **A lista de pares vem do `documents_v16`.** Faltam 40 pares, de 6 companhias, cujos documentos existem só no `documents_v16_reapresentado`. Para a visão reapresentada, a trava deveria ser montada com o arquivo reapresentado, ou com a união dos dois.

## Notas de execução

- O pico de memória da rodada dos contratos (`k2_2`) foi de 5,3 GB, acima do teto de ~4 GB do pedido. A parte K2 rodou em paralelo com a M2, com o OK do pesquisador. A `k2_1` ficou em 1,5 GB.
- Arquivos desta pasta:
  - `k2_1_pares_pr_x_k.csv`: cada par, com o estado no PR e na opção (b) de K;
  - `primeiros_trimestres_contraditados.csv` e `acumulados_contraditados.csv`: as entradas da trava;
  - `k2_1_resumo.json`: as contagens dos itens 1, 2 e 5;
  - `k2_4_mudancas_B_para_C.csv` e `k2_resumo.json`: os itens 3 e 4.
- Os scripts estão em `../scripts/k2_*.py.txt`.
