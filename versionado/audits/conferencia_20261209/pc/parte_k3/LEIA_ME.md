# Parte K3: o PR 26 (primeiro trimestre contraditado) depois da K2, conferido no PC

Data: 09/12/2026. Só leitura.

- Código: `claude/primeiro-trimestre-contraditado-20261209` em **619b2e4**, no worktree destacado `C:/motor_execucoes/conferencia_20261209_k3n4/k3`.
- Comparação: com a K2 (4fc3227), pelas saídas da K2 no PC.
- Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público.

## As duas correções

- **(a)** Um veredito inconclusivo não apaga a prova anterior. Só vereditos decisivos contrários deixam o par inconclusivo. A mudança está em `accumulated.decided` e `accepted_quarters._first_quarter_state`.
- **(b)** A trava do acumulado lê, nas duas seções, também as versões que só `documents_v16_reapresentado.parquet` guarda. A mudança está em `update._revenue_breaks`. Ao todo, 2.825 versões de 404 companhias entram na lista.

## Como rodei

**A trava.** Refiz a trava como `update._revenue_breaks` faz agora, com a lista da rodada mais as versões que só a lista reapresentada tem.

**Os contratos.** Rodei o contrato de reintegração da rodada 4 com o código do PR, **uma companhia por processo**, nas duas visões. Entraram 33 companhias: as 28 da trava e as 5 de controle da K2. Cada companhia rodou com quatro contratos:

- **A**: o contrato da rodada 4, sem trava;
- **B2**: a trava da K2 sem a seção do primeiro trimestre;
- **B3**: a trava nova sem a seção do primeiro trimestre;
- **C3**: a trava nova com a seção.

**Controles:**

- A refaz a trilha da rodada 4: 0 diferenças, nas duas visões.
- B2 com o código novo é igual a B da K2 com o código antigo: 0 diferenças.
- As 5 companhias de controle dão A = C3.

## 1. A lista de pares

Está em `k3_1_pares_pr_x_k.csv`.

**156 pares, 104 janelas, 28 documentos e 22 companhias: 69 de sinal trocado e 87 de outra escala.** É igual a `k1_pares.csv`. Os 156 pares batem com a medição K um a um, e o caso de cada par também bate.

Os 40 pares novos (contra a K2) são:

| Companhia | Pares novos |
|---|---|
| 021067 | 27 |
| 022608 | 6 |
| 003190 | 4 |
| 013439 | 1 |
| 019100 | 1 |
| 022187 | 1 |

Por estado, esses 40 ficam assim: 33 `first_quarter_wrong`, 4 `inconclusive` e 3 `next_document_wrong`.

## 2. Estado final de cada par contra a opção (b) de K

**156 de 156 são iguais à opção (b): 110 preenchem o implícito, 33 mantêm o 1T e 13 são barrados.** Os 13 barrados são 12 inconclusivos e 1 sem desempate.

Não há nenhuma divergência. Contra a K2, só um par mudou de estado.

### 004820, conta 3.08, 1T19

O par passou de `inconclusive` a **`first_quarter_wrong`**, que é o que a correção (a) pretendia. Os vereditos são:

- 07/08/2019: `first_quarter_wrong`, dado pela versão 2 do 1T;
- 14/11/2019: `inconclusive`, dado pelo ITR do 3T.

O estado por data é `first_quarter_wrong` desde 07/08/2019, sem mudança depois.

**Nenhuma célula muda, nem na K2 nem na K3, nas duas visões.** O motivo: a versão 2 do 1T, entregue em 07/08/2019, é a própria prova e passa a ser a linha que o motor lê desde esse dia. A linha contraditada (versão 1) já não é lida depois da data em que a contradição é conhecida.

### 025704, conta 3.01

O estado é **`first_quarter_wrong` de 21/10/2020 até 01/06/2021 e `inconclusive` a partir de 02/06/2021**, igual à K2.

O veredito de 02/06/2021 é decisivo contrário (`next_document_wrong`, dado pela versão 2 do ITR do 2T20). Ele não era um `inconclusive`. Por isso a correção (a) não muda este caso.

As outras contas da 025704 (3.05, 3.07, 3.08, 3.09 e 3.11) começam `inconclusive` e passam a `next_document_wrong` em 02/06/2021, também igual à K2.

## 3. A seção antiga (acumulado contraditado, PR 20)

Está em `k3_3_acumulados_k2_x_k3.csv`.

**Entradas: 10 → 11.** As 10 da K2 e da I3 continuam iguais campo a campo, inclusive os vereditos e as linhas repetidas.

A entrada nova é a **versão 1 da 020036, ITR de mar/22, conta 3.08 (114676)**:

- caso: sinal trocado;
- veredito: `accumulated_wrong` em 09/05/2023, dado pelo ITR do 1T23.

Na K2, essa linha já entrava como `same_year_to_date` da entrada da versão 2 (115809). Agora ela tem entrada própria.

**Efeito nas células: nenhum.** B2 → B3 dá 0 células nas duas visões. Também não muda nenhuma célula da 008893, da 004448 no 2T25, da 020036 nem da 010472, em nenhum passo (B2 → B3 e C da K2 → C3).

Não há regressão.

## 4. A trilha

Está em `k3_4_mudancas.csv`, com os passos `B2_B3_secao_antiga`, `B3_C3_primeiro_trimestre`, `C_K2_C3_total` e `B2_C3_total_cia_nova`.

| | pit | reapresentado |
|---|---|---|
| células que mudam (B3 → C3) | 765, em 16 companhias | 174, em 7 companhias |
| células de 12 meses barradas | 229 | 78 |
| células de 12 meses com outro valor (rota `sum_four_consecutive_quarters_at_current_cutoff`) | 21 | 2 |
| trimestres trocados pelo implícito | 2 (025704 3.01 e a cópia `round7`) | 2 (004448 3.09 e 3.11) |
| avisos `first_quarter_proven_wrong_by_next_itr_not_implied` | 0 | 0 |
| mudanças antes da data em que a contradição é conhecida | 0 | 0 |
| mudanças nas 5 companhias de controle | 0 | 0 |
| **C da K2 → C3, nas 32 companhias com saída da K2** | **0** | **0** |

**O que muda contra a K2 é só a 013439, no pit: 7 células.** A 013439 só entra na trava pela correção (b). As 7 células são `income_tax_ttm` de 2023-06 e mais 6 derivadas: `tax_rate_proxy`, `nopat_proxy`, `roic_proxy`, `research_tax_rate`, `nopat_research` e `roic_research`. Todas são barradas com data de conhecimento 11/08/2023, que é o `since` do par. Antes disso nada muda.

Ainda não há veredito em 11/08/2023: o desempate (`first_quarter_wrong`) vem com o ITR do 3T23, em 08/11/2023. Por isso a célula é barrada e não preenchida. As células de 2023-09 em diante não mudam.

**Correção de rótulo na K2.** O LEIA_ME da K2 chamou essas 21 e 2 células de "rota do acumulado". Na verdade, a rota escolhida é `sum_four_consecutive_quarters_at_current_cutoff`: a soma dos quatro trimestres no corte, com o 1T já trocado pelo implícito. O próprio `k2_resumo.json` da K2 dá `ttm_pela_rota_do_acumulado: 0`. São as mesmas células, com os mesmos valores. Por exemplo, a 004448 tem −6.424.162 mil em 2026-09.

### A visão reapresentada com os 40 pares novos: nenhuma célula muda

Li as células do 1T das seis companhias. Em cada caso, o reapresentado já lê uma versão posterior, que traz o número certo, ou o par não chega ao painel:

| Célula (reapresentado) | Valor | Por que a trava não muda nada |
|---|---|---|
| 013439 1T23 `income_tax_quarter` | −7.379.000 | é o implícito do par: a versão lida já está certa (no pit, em 11/05/2023, também −7.379.000) |
| 022187 1T20 `profit_before_tax_quarter` | −52.571.000 | é o implícito; o pit, em 15/05/2020, traz +53.433.000 (antes do `since`, 03/08/2020) |
| 019100 1T12 `income_tax_quarter` | +1.514.000 | é o implícito; o pit, em 26/04/2012, traz −1.583.000 (antes do `since`) |
| 021067 1T19 `net_income_owners_quarter` | 8.589.000 | o reapresentado lê a versão 4 (90515), cujo par é `next_document_wrong`: o 1T fica |
| 022608 1T14 `revenue_quarter` | 955.538.000 | os pares da 022608 são do individual (consolidated = false); a célula, igual nas duas visões, não lê a linha contraditada |

Os pares da 003190 também são do individual, e são inconclusivos.

Resultado: **a visão reapresentada fica com as mesmas 174 células da K2.** A correção (b) não muda nada nela, mas também não causa dano, e deixa a trava completa para uma linha futura que venha só da lista reapresentada.

## 5. Tamanho da trava

| | K2 | **K3** |
|---|---|---|
| versão | `acumulado_contraditado_20261209-6cc1bfec7d6f` | `acumulado_contraditado_20261209-e9cd37c7c7d4` |
| entradas, primeiro trimestre / contraditadas | 116 / 10 | **156 / 11** |
| trava inteira, com indentação 1 | 147.552 bytes | **240.511 bytes** |
| trava inteira, compacta | 130.512 bytes | **210.948 bytes** |
| seção do primeiro trimestre, com indentação 1 | 137.578 bytes | **227.043 bytes** |
| trava sem a seção nova | 5.840 bytes | **6.496 bytes** |
| contrato por visão | ~503 KB | **~601 KB** |

## O que corrigir antes do merge

Nada bloqueia. As duas correções fazem o que dizem:

- a lista é a da medição K;
- os estados são os da opção (b), 156 de 156;
- não há regressão nas células;
- o único efeito novo é o das 7 células da 013439 no pit, no lugar certo e na data certa.

Notas:

1. A correção (a) não muda nenhuma célula hoje (004820: ver item 2). Ela vale como regra.
2. A correção (b) muda só a 013439 no pit. A seção antiga ganha uma entrada que não muda nenhuma célula.
3. Errata da K2: as 21 e 2 células "pela rota do acumulado" são pela soma dos quatro trimestres no corte (item 4). A K2 está preservada; anoto aqui.

## Notas de execução

- **Memória:** cada companhia rodou num processo próprio, com `POLARS_MAX_THREADS=2`. O pico ficou abaixo de 3,2 GB em todas, **menos a 021067 no reapresentado: 5,2 GB**, acima do teto de ~4 GB do pedido. É a maior partição, e os quatro contratos rodam no mesmo processo. A N4 rodou ao mesmo tempo (1,2 GB), com o OK do pesquisador para paralelo.
- Na K3, a `k3_1` ficou em 1,2 GB.
- Scripts em `../scripts/`:
  - `k3_1_trava.py.txt`;
  - `k3_2_rodar.py.txt` e `k3_2_todas.sh.txt`;
  - `k3_3_analisar.py.txt`.
- Arquivos desta pasta:
  - `k3_1_resumo.json` e `k3_resumo.json`: todos os números;
  - `acumulados_contraditados.csv` e `primeiros_trimestres_contraditados.csv`: a trava nova.
