# E9g: zero do comparativo sem confirmação do próprio período (só leitura)

Pedido: dizer onde, no motor, o zero da coluna comparativa entra no painel; contar quantas células da rodada5 (PIT e reapresentada) a regra
"NA sem confirmação própria" (cartão de 14/12/2026) pega além de 020540 2010-12 e 023140 2012-12; e dizer se já existe controle documental parecido.
Nada foi aplicado. Trilha lida: `C:/motor_execucoes/vivo_rodada5` (insumos e `*/reintegrado/analytical_long.parquet`).

## 1. Por onde o zero entra

- **Visão reapresentada.** `restated_observations` (`marketdata/services/quarterly_research.py`) fica, para cada conta, escopo e janela, com a
  linha mais recente conhecida no corte. A coluna PENÚLTIMO do documento seguinte substitui a coluna ÚLTIMO do próprio período. Na 020540,
  o PL consolidado de 2010-12 vem da DFP 2011 (doc 14734, PENÚLTIMO, 2.03 = 0 e ativo 1 = 0), e não da DFP 2010 (doc 5130, ÚLTIMO, 882,6 mi).
  A célula sai como `reported`, valor 0, sem regra (`applied_rule_ids` vazio). Na 023140, o PL individual de 2012-12 vem da DFP 2013 (doc 34321,
  2.03 = 0) no lugar da DFP 2012 (doc 26415, R$ 100). O ITR 3T11 da 020540 (doc 12778) já trazia o comparativo zerado.
- **Visão PIT.** As células do próprio período leem o documento do período, então o zero entra pelos componentes do ano anterior lidos no
  documento corrente: `*_prior_year_at_current_cutoff` (médias de estoque, TTM do ano anterior), `*_yoy`, `*_same_doc_prior_year`. Exemplo:
  `assets_average` da 020540 2011-12 recebe `assets_prior_year_at_current_cutoff = 0` e sai NA.
- O passo 1 (`e9g_1_amostra.py`) tem a linhagem dessas células.

## 2. Controles que já existem

| controle | o que faz | por que não pegou a E9b |
|---|---|---|
| `MECHANICAL_ZERO_COMPARATIVE_*` (v16, 12.683 linhas em `account_controls_reviewed_v12`) e `REVIEWED_COMPARATIVE_*` (1.575) | `mark_not_reported_window`: a linha vira `documented_window_not_reported` (NA) | a varredura da v16 (`varrer_comparativos_zerados_v16.py`) só olhou blocos da **DRE** consolidada zerada com a receita individual do mesmo documento não zerada, nas companhias da seleção round19. Balanço zerado e o caso só individual (023140) ficaram de fora |
| `MECHANICAL_ZERO_WINDOW_*` (v17, 997 linhas, `zero_consolidated_windows` em `accounting_controls.py`) | mesmo efeito, para janelas consolidadas zeradas sem consolidado não zero em outro documento | a 020540 tem consolidado não zero em 2010-12 na própria DFP 2010, então a janela não conta como "nunca publicada" |
| `prior_year_balance_zero_comparative_rules` (v16; config: os três prefixos acima) e `prior_year_balance_after_scope_transition = individual_hypothesis` (v14) | estoque do ano anterior nas médias: usa o individual quando o consolidado falta ou é placeholder marcado | vale só para médias, não para a célula de estoque do período |
| `same_document_growth.zero_comparative_from_prior_document` (v15) | troca o zero comparativo pelo valor do documento anterior | só no crescimento do mesmo documento |

Nenhum deles compara o zero com o documento do **próprio período**, que é a regra do cartão.

## 3. Quantas células

Passo 2 (`e9g_2_zeros.py`): todo zero de coluna comparativa nos insumos (basic, current e legacy; sem DMPL por coluna e sem 3.99), classificado
pelo documento do próprio período (mesma companhia, data de referência igual ao fim da janela, mesma conta, demonstração, escopo e janela, qualquer versão):

| visão | zeros comparativos | confirmados | desmentidos (próprio ≠ 0) | sem próprio |
|---|---|---|---|---|
| PIT | 313.636 | 283.122 | 3.653 | 26.861 |
| reapresentada | 353.869 | 317.963 | 4.292 | 31.614 |

Passo 3 (`e9g_3_celulas.py`, 45 min): células do painel longo cujo `canonical_components` usa um zero não confirmado. Passos 4 e 5: classificação.

| visão | células atingidas | desmentido | sem próprio: conta ausente no documento do período | sem próprio: sem documento do período (2009, antes do 1º documento) |
|---|---|---|---|---|
| PIT | 22.944 (429 cias) | 2.481 (178 cias) | 3.917 | 16.546 |
| reapresentada | 63.196 (430 cias) | 13.788 (268 cias) | 11.747 | 37.661 |

- Os desmentidos da reapresentada incluem as 4 células da E9b (as únicas de PL da 020540 e 023140) e mais **13.655** fora delas. Dessas, 6.560
  têm valor numérico; as outras já são NA por outro motivo.
- **Atenção, a regra literal pega bem mais que 4 células, e boa parte é reapresentação legítima.** Dos 4.292 zeros desmentidos da reapresentada,
  4.041 são **linha isolada**: o bloco do documento comparativo tem outras linhas não zero. O caso típico é 1.01.02 ou 2.01.04 em 2018–2020,
  conta que mudou de código ou foi reclassificada no comparativo reapresentado. Ali o zero é a reapresentação, e devolver o valor do próprio
  período desfaria a reapresentação.
- Só **251** são **bloco todo zero** (todas as linhas candidatas do bloco são zero), o padrão da E9b: 34 documentos e 22 companhias. Células:
  reapresentada **1.354** (13 cias; 020540 338, 003190 211, 011207 145, 013854 102, 024929 98, 004774 89, 020184 86, 011215 68, 022128 62,
  001686 54, 027626 46, 027570 29, 023140 26), 431 com valor numérico, 190 já marcadas por um controle existente. PIT **261** (11 cias),
  42 com valor, as 42 já marcadas.
- Ressalva do "bloco todo zero": o bloco são as linhas **candidatas** (contas do dicionário), não a demonstração inteira. Na 023140 o BPP
  candidato individual é só 2.03, então o bloco é zero por construção.
- "Sem documento do período" são sobretudo janelas de 2009 e 2010 (comparativos anteriores ao primeiro documento da companhia nos insumos). A
  regra literal deixaria NA o ano anterior de toda companhia na sua primeira DFP/ITR.
- "Controle existente marcou" é procurado no `calculation_json` da célula (hipóteses `prior_year_balance_individual_scope`,
  `documented_window_not_reported`, `MECHANICAL_ZERO_WINDOW_` e outras; ver o passo 3).

Leitura para a decisão: o recorte que corresponde ao cartão é o **bloco todo zero desmentido pelo próprio período**, 1.354 células na
reapresentada e 261 na PIT, e não os 63 mil da regra literal. As linhas isoladas e os "sem documento" pedem uma decisão à parte.

## Arquivos

- `scripts/e9g_1_amostra.py` … `e9g_5_blocos.py`; uso `python <script> <trilha> <saida>`, via `python -m marketdata conferir --esperar --teto 4`.
- Pico 3,37 GB no passo 5 e 2,67 GB no passo 3 (teto 4 GB).
- O passo 3 rodou com a primeira versão do passo 2, que não casava as chaves de balanço (`start_date` nulo) e deixava todo zero de balanço
  "sem próprio". O conjunto de células dele contém o correto, e os passos 4 e 5 reclassificam cada zero pelo passo 2 corrigido (`nulls_equal=True`).
- Aqui: `e9g_zeros.json`, `e9g_celulas.json`, `e9g_resumo.json`, `e9g_blocos.json`, `e9g_bloco_todo_zero_{pit,restated}.csv`.
- Fora do git (grandes), em `C:/motor_execucoes/fase_e_20261213/e9g`: `e9g_zeros_*.parquet` (uma linha por zero), `e9g_celulas_*.parquet`,
  `e9g_desmentidos_*.csv`, `e9g_amostra.parquet`.
