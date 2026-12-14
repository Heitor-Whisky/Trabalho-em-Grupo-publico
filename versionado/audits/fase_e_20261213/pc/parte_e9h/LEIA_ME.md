# E9h: regras do zero do comparativo, bloco todo zerado (14/12/2026, só leitura)

A regra foi decidida pelo pesquisador em 14/12/2026, no cartão "Só o bloco todo zerado". O código está em `marketdata/live/zero_comparativo.py` e as constantes em `versionado/live/zero_comparativo.json`, as duas no PR 104, head 54ef9bd, que entrou aqui por merge. Nada foi gravado em `versionado/live`.

**A regra.** O bloco é uma demonstração, um escopo, uma moeda e uma janela da coluna comparativa de uma versão de um documento. Considere todas as linhas de valor do bloco, sem a DMPL por coluna e sem a 3.99. Se todas forem zero, e se a versão mais recente do documento do próprio período, entregue até o comparativo, trouxer valor diferente de zero em alguma das mesmas contas, cada linha zero do bloco ganha uma regra `MECHANICAL_ZERO_CONTRADICTED_` e vira NA com causa.

## Como rodei

`scripts/e9h_rodar.py` chama o gerador `versionado/audits/fase_e_20261213/e9h/e9h_regras_zero_comparativo.py`. Os dados vêm do projeto (`MARKETDATA_ROOT`): 205 arquivos `accounting_released`, com 33,8 milhões de linhas. A regra vem deste worktree, porque o projeto ainda não tem o PR 104. Duas adaptações foram necessárias para caber em 4 GB, e o resultado é o mesmo:

- **64 lotes de companhias em vez de 16.** Com 16, o pico foi de 4,34 GB.
- **Catálogo vivo pré-carregado.** O catálogo foi lido antes, em `scripts/e9h_catalogo_ids.py`: são 130.744 regras e 127.307 canonical_id. Carregado junto com as linhas, o pico passava de 4 GB. Com isso, o pico ficou em 3,85 GB.

Nenhuma coluna faltou nas linhas liberadas: o gerador confere as colunas, `filing_date` inclusive, e para se faltar alguma.

## (a) Resumo (`e9h_resumo.json`)

- **Escopo:** 94 blocos, 2.559 linhas zero, 40 documentos e 30 companhias.
- **Regras:** 1.750 regras novas. As outras 809 linhas já têm regra no catálogo, de controles anteriores.
- **Disponibilidade:** nenhuma linha está fora de `available`.
- **Blocos por demonstração:**

| demonstração | consolidado | individual |
|---|---|---|
| DRA | 16 | 20 |
| DRE | 12 | 12 |
| DFC_MI | 4 | 7 |
| DVA | 6 | 3 |
| BPA | 5 | 1 |
| BPP | 5 | 1 |
| DFC_MD | 1 | 1 |

- **Companhias com mais linhas:** 020540 (719), 022128 (382), 025640 (236), 021393 (228) e 021440 (165).
- **Regras propostas:** `e9h_regras_propostas.json`, no formato de `regras_curadas.json`. Uma linha por zero está em `e9h_linhas.csv`.

## (b, e) Cruzamento por documento com a E9g (`scripts/e9h_cruzar.py`)

Os blocos da E9g foram recalculados de `e9g_zeros_restated.parquet`, como no passo 5 da E9g. São 64 blocos todo zero desmentidos, em 34 documentos e 22 companhias; são os 251 zeros que o cartão mostrou. As 13 companhias citadas no cartão são as que têm células.

| | blocos | documentos |
|---|---|---|
| E9g | 64 | 34 |
| E9h | 94 | 40 |
| nos dois | 48 | 23 |
| só na E9g | 16 | |
| só na E9h | 46 | |

**Os 16 blocos que saem** (`cruzamento_so_e9g.csv`):

- **10 por linha não zero fora do dicionário.** A demonstração inteira tem contas não zero que o dicionário não usa, então o zero é de linha isolada e fica.
  - **023140**, 5 blocos (34321, 27279, 27305, 30393, 32196): o BPP individual de 2012-12 tem 2 Passivo Total = 91.878.000, 2.01.05 Outras Obrigações = 91.808.000 e Fornecedores = 70.000. Só o PL (2.03) é zero, contra R$ 100 na DFP 2012. Pela regra da demonstração inteira, essa linha fica como está: **a 023140 sai**.
  - **022136**, 2 blocos DVA; **025003**, 1 DVA; **016705**, 2 DFC_MI.
- **6 porque o próprio período foi entregue depois.** É a **003190**. O documento 41346 é o ITR 2T14 v3, entregue em 19/09/2014, com os blocos consolidados de 2T13 e 2013-12 zerados. O consolidado do próprio período só aparece nas versões reentregues em 21/11/2014 (ITR 2T13 v2, 42817; DFP 2013 v2, 42816). Antes disso, o próprio período não tinha consolidado nas linhas liberadas. Como a regra exige o próprio período entregue até o comparativo, **a 003190 sai**.
  - Mesmo assim, a visão reapresentada lê o zero de 41346: ela ordena por data de referência primeiro (`candidate_rank` em `knowledge_quarters.py`), e o 2T14 ganha do 2T13 reentregue depois.
  - Fica para decisão: se a entrega posterior do próprio período deve contar.
- **Nenhum sai** porque a versão mais recente do próprio período confirmou o zero ou por arredondamento.

**Os 46 blocos que entram a mais** (`cruzamento_so_e9h.csv`):

- **36 blocos DRA** (resultado abrangente): nenhuma conta do dicionário. As regras entram, mas nenhuma célula do painel usa essas linhas. Entre eles estão **020540** (20042, DRA consolidado de 2011-06) e **011207** (36118 e 36120, DRA individual).
- **10 por contas do dicionário não desmentidas.** A E9g olhou conta a conta, e nas contas do dicionário o próprio período também é zero ou não tem a conta. A demonstração inteira, porém, tem outra conta não zero no próprio período. Os casos:
  - **025640:** DVA e DRE de 114376, e DFC_MI de 103437, 108674, 111439 e 112292;
  - **027650**, DVA 148369;
  - **024783**, DFC_MI 98365;
  - **026441**, DFC_MI 121831.

**Companhias pedidas**

| companhia | blocos nos dois | só na E9g | só na E9h | resultado |
|---|---|---|---|---|
| 020540 | 14 | nenhum | 2 DRA | continua |
| 011207 | 2 | nenhum | 2 DRA | continua |
| 023140 | 0 | 5 | 0 | sai |
| 003190 | 0 | 6 | 0 | sai |

**Companhias fora da lista de 13 da E9g.** A E9h também pega companhias que não estavam ali:

- **por blocos com células:** 021393, 021440, 011762, 011975 e 019305;
- **por blocos sem célula:** DRA e outros.

A lista está em `e9h_resumo.json`, em `e9g.companhias_so_e9h`.

## (f) Só arredondamento (`blocos_so_arredondamento.csv`)

São 3 blocos e 69 linhas, todos da 025640, DFC_MI individual: 103437, 108674 v2 e 111439 v3. O desmentido é 6.03 = R$ 50 no próprio período, contra zero no comparativo em milhares, ou seja, menos de meia unidade da escala. Esses 3 blocos são da lista de 10 "contas do dicionário não desmentidas" acima.

## (c) Amostra de 10 blocos (`scripts/e9h_amostra.py`, `amostra_10_blocos.csv`)

Conferi cada bloco no arquivo do próprio documento, nos dados abertos da CVM (zip de ITR ou DFP), lido só como dado. A versão do bloco é a que o zip guarda nos 10 casos. Nos 10 blocos, **todas as linhas da coluna comparativa são zero no arquivo da CVM**, e o próprio período tem linhas não zero.

| bloco | linhas do bloco (todas zero) | próprio período | linhas não zero no próprio período |
|---|---|---|---|
| 020540 14734 BPP con 2010 | 109 | 5130 | 33 |
| 020540 12778 BPA con 2010 | 63 | 5130 | 22 |
| 011207 36118 DRE ind 2T12 | 23 | 26034 | 14 |
| 021393 124728 BPA con 2021 | 51 | 113868 v2 | 28 |
| 022128 7932 BPP con 2010 | 103 | 6662 v4 | 18 |
| 024929 119130 DFC_MI con 1S21 | 49 | 106682 | 44 |
| 011762 49704 v2 DRE con 2T14 | 25 | 40368 | 17 |
| 003549 121187 DFC_MI ind 9M21 | 10 | 109902 | 6 (6.01 = −128) |
| 025640 103437 DFC_MI ind 1T20 | 13 | 99268 | 4 (arredondamento) |
| 027650 148369 v2 DVA ind 2023 | 39 | 144671 v2 | 6 |

Em todos, o padrão é o de coluna não preenchida. Duas ressalvas:

- **003549** e **025640** são valores miúdos: −128 e R$ 50.
- O PDF do RAD não foi aberto. A conferência é contra o arquivo da CVM da mesma versão, que é a fonte das linhas liberadas.

## (g) Efeito nas células

Não rodei o motor. Pela regra do projeto há uma rodada pesada por vez, e a `versao1_prova` estava rodando (`pesado.lock`). A leitura do código e um caso análogo medido respondem a pergunta.

**O que o código faz.** Em `KnowledgeQuarterEngine.evaluate_reported` (`marketdata/analytics/knowledge_quarters.py`), os candidatos são primeiro reduzidos ao de maior posição, pela ordem de `candidate_rank`:

- na reapresentada, `(reference_date, filing_date)`;
- na PIT, `(filing_date, reference_date)`.

Só depois as linhas `documented_window_not_reported` são tiradas. Se não sobra nenhuma, a célula fica **NA com causa `documented_window_not_reported`**, e o comentário do código diz que ela não seleciona um documento mais antigo.

**020540 2010-12, reapresentada.** As linhas da DFP 2011 (14734) têm a maior data de referência. Com a regra, elas saem, e o PL e o ativo de 2010-12 ficam **NA**. Eles **não voltam** aos R$ 882,6 milhões da DFP 2010. As médias e os TTM que usam essas linhas ficam NA.

**Caso análogo medido na E9g.** Na reapresentada da rodada5, 754 células já usam linhas marcadas por controles anteriores. Dessas, 642 são NA. As outras 112 têm valor por outra rota, por exemplo um TTM montado com outras janelas.

**003190.** Nenhuma regra nova, então nada muda.

**Caminho para medir de verdade.** Exige rodada pesada; para fazer quando não houver outra:

1. somar `e9h_regras_propostas.json` ao catálogo de um preparo pequeno;
2. regenerar a visão reapresentada só das companhias 020540 e 003190, pelo motor de `quarterly_research`, com `latest_known` e o corte da rodada5;
3. comparar o `analytical_long` dessas companhias com o da rodada5.

**Se o pesquisador quiser que a célula volte ao valor do próprio período em vez de ficar NA,** isso não é uma regra curada. É uma mudança no motor: tirar as linhas marcadas antes de escolher o candidato de maior posição, ou ter uma ação nova. Afetaria também as 997 janelas da v17.

## Arquivos

- `scripts/e9h_rodar.py`, `e9h_catalogo_ids.py`, `e9h_cruzar.py` (rodar duas vezes) e `e9h_amostra.py`. Todos passam pelo `python -m marketdata conferir --esperar --teto 4`.
- Saídas aqui: `e9h_resumo.json`, `e9h_linhas.csv`, `e9h_regras_propostas.json`, `cruzamento*.csv`, `cruzamento.json`, `blocos_so_arredondamento.csv` e `amostra_10_blocos.csv`.
- Ficam fora do git, em `C:/motor_execucoes/fase_e_20261214/e9h`: `catalogo_ids.json` (8,6 MB) e `e9g_blocos_todo_zero.parquet`.
