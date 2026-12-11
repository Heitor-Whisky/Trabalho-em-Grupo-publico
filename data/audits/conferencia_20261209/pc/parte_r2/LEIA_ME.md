# Parte R2: PR 46, equação julgada antes das regras documentais (parada no passo 3)

Data: 11/12/2026, no PC. Pedido R2 do coordenador.

**Código:**
- PR 46, branch `claude/project-thread-0i1cuk`, head 876ca7f4, em `motor_r2`;
- para o passo 3b, master público 5cfa6883, em `motor_p6m`.

**Como rodou:**
- só leitura, pelo `conferir --teto 4`, com pico de 1,9 GB;
- nada foi gravado na rodada4 nem em `data/live`;
- não baixei nada.

## 1. Documentos alcançados por regra documental

Contei as regras `restrict` e `mark_not_reported_window`:

| fonte | regras |
|---|---:|
| catálogo v8 | 30.024 |
| `regras_curadas.json` do head | 47 |

Juntas, alcançam **164 documentos** (documento e versão) de 52 companhias.

## 2. Linhas

| origem | documentos | linhas |
|---|---:|---:|
| 205 arquivos `accounting_released` da v17 | 162 | 328.104 |
| safra 20261124 | 2 | |

Os dois da safra são 162684 v1 (021393) e 162721 v1 (004448). Para eles, li só o ano de 2026 e só essas duas companhias. Com a seleção inteira, o parse dos arquivos anuais passa de 4 GB.

Os controles rodaram documento a documento, como o `refreshed_controls` do head. Com a base inteira de uma vez, também passa de 4 GB.

## 3. Reprodução com a política desligada: PARADA

**Como refiz:** catálogo v8 mais as regras curadas cujos ids as linhas do arquivo mostram, como o `refreshed_controls` sem livro. A política da rodada4 (`ledger_policy`) é igual à do head.

**a) Cortado por `kept_controls`, como o build: 162 de 164 documentos diferem do arquivo.** Quase tudo é convenção de conjunto de linhas, não conteúdo:

| tipo | linhas |
|---|---:|
| só no arquivo, sem nenhum controle na refeita | 244.181 |
| só na refeita | 2.624 |
| conteúdo diferente | 7 |

O próprio `kept_controls` avisa que o arquivo é a soma das regras desde a v12 e que nenhum filtro o devolve. As 2.624 linhas só da refeita se dividem assim:
- 2.264 entram só pelo código da conta;
- 360 são do 115809 v2 (ver c).

**b) Sem o filtro (a refeita nos ids do arquivo contra o arquivo, coluna a coluna): 163 de 164 documentos são iguais.**
- Todo id do arquivo tem linha na refeita.
- O único que difere é o **115809 v2** (BrasilAgro, ITR 1T22).

**c) O 115809 v2.**
- A regra v8 `V13-BRASILAGRO-115809-3.08` (`correct`, sinal do IR/CS, `evidence_available_date` 2023-05-09) abre um passo em 2023-05-09.
- **Arquivo:** só 5 linhas têm os dois passos (2022-05-27 e 2023-05-09).
- **Refeita:** 372 linhas do documento ganham o segundo passo, com o mesmo valor do primeiro.
- Disso vêm 7 linhas do arquivo com um passo a mais na timeline (valor e status iguais) e 360 linhas "tocadas" (história com dois estados) que o arquivo não tem.
- **Não é do PR 46.** O mesmo documento refeito com o código do master (passo 3b, `r2_3_115809_master.json`) dá exatamente a mesma diferença. O motor (`services/accounting_controls.py`) é igual no master e no PR.
- É uma diferença anterior, entre o arquivo da rodada4 e o motor de hoje, na forma da timeline de um documento com regra de correção de data posterior.

**Pelo pedido, paro aqui:** a versão desligada não devolve o arquivo em um documento.

## 4. Desligada contra ligada (medido, mas não vale como resultado enquanto o passo 3 não estiver resolvido)

A conta rodou no mesmo laço, com as regras de hoje (v8 mais as 47 curadas):

- **2 linhas mudam** (`linhas_que_mudam.csv`): as duas 3.11.02 do 162721 (004448, ITR 3T26), `cf9d18e1…` e `f5e4c1e1…`.
- As duas passam de `available` (0) para `accounting_reconciliation_divergence` (NA), pela equação `income_attribution`. É o esperado.
- Nenhuma das duas está nas tabelas de candidatas da rodada4.
- Nenhum outro documento, companhia, conta ou equação muda. O 115809 v2 é igual entre desligada e ligada.

## Arquivos

- `r2_resumo.json`: passos 1, 2 e 4, e a reprodução filtrada.
- `recibo_por_documento.json`: linhas por documento, a reprodução filtrada, a desligada de hoje contra o arquivo, e o que muda.
- `reproducao_sem_filtro.json` e `reproducao_sem_filtro_por_documento.json`: o passo 3b.
- `reproducao_sem_filtro_diferencas.parquet`: as 7 linhas do 115809 v2.
- `tocadas_fora_do_arquivo.parquet`: as 360 linhas do 115809 v2.
- `r2_3_115809_master.json`: o 115809 v2 com o código do master.
- `linhas_que_mudam.csv`.
- Scripts `scripts/r2_1_controles.py.txt`, `r2_2_reproducao.py.txt` e `r2_3_115809_master.py.txt`.
