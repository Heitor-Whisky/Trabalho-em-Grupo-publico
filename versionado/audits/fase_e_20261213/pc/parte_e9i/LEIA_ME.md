# E9i: o próprio período entregue depois do comparativo também desmente o zero

Conferência de 14/12/2026. Ela segue o cartão do pesquisador de 09:33 UTC, "Sim, desde a entrega". Rodei o código do commit 23ff9ec do PR 104, com `zero_comparativo.contradicted` na versão nova. A comparação é com a E9h (commit 1decf527, `parte_e9h`). Só li dados; nada foi gravado em `versionado/live` e nada foi apagado.

## O mecanismo, em português simples

Até a E9h, o zero do comparativo só virava NA quando o documento do próprio período com valor já tinha sido entregue até a data do comparativo. Agora conta também o documento do próprio período entregue depois.

Nesse caso a regra vale a partir da entrega do mais recente dos dois documentos (`data_regra`, que é o `evidence_available_date` da regra). Antes dessa data nada muda. Em cada data vale a versão mais recente do próprio período entregue até ela, e a primeira data em que essa versão traz valor numa conta do bloco é a data da regra.

## Como rodei

Do mesmo jeito que na E9h:
- os mesmos insumos: 205 arquivos `accounting_released` e 33,8 milhões de linhas;
- os mesmos 64 lotes de companhias e o mesmo catálogo vivo pré-carregado;
- o `MARKETDATA_CONFIG` do projeto, com a raiz do projeto como pasta de trabalho;
- o wrapper `parte_e9h/scripts/e9h_rodar.py`, com o worktree no 23ff9ec destacado.

Pico de 3,81 GB, 165 s, código 0. Nenhuma rodada pesada estava em curso.

## Comparação com a E9h

| | E9h | E9i |
|---|---|---|
| blocos | 94 | **106** |
| linhas zero | 2.559 | **2.993** |
| regras novas | 1.750 | **2.184** |
| documentos | 40 | 44 |
| companhias | 30 | 33 |
| só arredondamento | 3 blocos, 69 linhas | igual |

- Os 94 blocos da E9h continuam, com a mesma prova (documento e versão do próprio período) e a mesma data nas 1.750 regras.
- Nenhum bloco sai.
- Entram 12 blocos, com 434 linhas e 434 regras. Em todos os 12, a `data_regra` é posterior à entrega do comparativo, porque o próprio período chegou depois:

| companhia | comparativo (entrega) | próprio período | data_regra | blocos | linhas |
|---|---|---|---|---|---|
| 003190 Rede Energia | ITR 41346 v3 (2014-09-19) | 42817 v2, DFC_MI, DRA ×2, DRE ×2, DVA | 2014-11-21 | 6 | 231 |
| 003190 Rede Energia | ITR 41346 v3 (2014-09-19) | 42816 v2, BPA e BPP | 2014-11-21 | 2 | 187 |
| 008427 | DFP 10064 v1 (2011-07-08) | 31760 v3, DRA individual | 2013-10-09 | 1 | 3 |
| 008427 | DFP 15936 v3 (2012-04-03) | 31760 v3, DRA consolidado | 2013-10-09 | 1 | 5 |
| 022551 | DFP 15740 v2 (2012-03-30) | 26050 v2, DRA individual e consolidado | 2013-04-11 | 2 | 8 |

A lista completa está em `blocos_so_e9i.csv`.

**003190:**
- Os 6 blocos de fluxo que saíam na E9h entram agora, com `data_regra` 2014-11-21 (entrega das versões 2 do ITR 2T14 consolidado, 42816/42817).
- Também entram os 2 blocos do balanço (BPA e BPP consolidados de 2013-12-31) do mesmo documento 41346.
- Do 19/09/2014 ao 20/11/2014 nada muda.

## Falsos NA depois da data da regra

A regra curada não tem fim. Se uma versão do próprio período entregue depois da `data_regra` voltasse a ter zero em todas as contas do bloco, o NA de dali em diante seria falso. Para medir isso, olhei em cada um dos 106 blocos os estados do próprio período posteriores à `data_regra`: em cada entrega, a versão mais recente entregue até ela, como no gerador.

**Não há nenhum caso.**
- Em nenhum dos 106 blocos existe versão do próprio período entregue depois da `data_regra`.
- 85 blocos têm uma versão só do próprio período, 17 têm duas e 4 têm três. Todas foram entregues até a `data_regra`.

O script é `scripts/e9i_reversao.py` e a saída é `reversao.json`. O controle precisa ser refeito quando chegarem versões novas.

## Amostra: 3 blocos novos contra o zip da CVM

| bloco | zip | comparativo no zip | próprio período no zip |
|---|---|---|---|
| 003190 41346 v3 DRE consolidado, 2013-01..06 | itr_cia_aberta_2014 | v3, 70 linhas, 0 não zero | 42817 v2: 38 linhas, 31 não zero (3.01 = 49,0 mi) |
| 003190 41346 v3 DRE consolidado, 2013-04..06 | itr_cia_aberta_2014 | v3, 70 linhas, 0 não zero | 42817 v2: 38 linhas, 29 não zero (3.01 = 25,4 mi) |
| 008427 10064 v1 DRA individual, 2010 | dfp_cia_aberta_2011 | v1, 3 linhas, 0 não zero | 31760 v3: 3 linhas, 2 não zero (4.01 = −48,8 mi) |
| 022551 15740 v2 DRA consolidado, 2010 | dfp_cia_aberta_2011 | v2, 5 linhas, 0 não zero | 26050 v2: 5 linhas, 3 não zero (4.01 = 14,4 mi) |

Nos três blocos (quatro janelas):
- o zip guarda a mesma versão do comparativo e do próprio período que o gerador usou;
- a coluna comparativa está toda zerada;
- o próprio período tem valor.

O resultado está em `amostra_3_blocos.csv`.

## Arquivos

| arquivo | o que é |
|---|---|
| `e9h_linhas.csv`, `e9h_regras_propostas.json`, `e9h_resumo.json` | A saída do gerador, com os nomes da E9h. O csv agora tem a coluna `data_regra`. |
| `comparacao_e9h.json`, `blocos_so_e9i.csv` | A comparação com a E9h. |
| `reversao.json`, `reversao_casos.csv` | Os falsos NA posteriores: nenhum. |
| `amostra_3_blocos.csv` | A amostra no zip da CVM. |
| `scripts/` | `e9i_comparar.py <dir_e9h> <dir_e9i> <saida>`, `e9i_reversao.py <worktree> <dir_e9i> <saida>` e `e9i_amostra.py <parte_e9/scripts> <dir_e9i> <saida>`, todos pelo `python -m marketdata conferir --esperar --teto 4`. |
