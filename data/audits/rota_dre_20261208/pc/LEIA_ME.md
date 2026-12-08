# Conferência da rota única da DRE na rodada4 (PC, 08/12/2026)

Conferência só de leitura do módulo `marketdata/services/dre_route.py` na trilha da rodada4, antes de mesclar o PR 16. Foi feita duas
vezes: na primeira, no commit 8a91971f; na segunda, no commit 3e2ced2f. Os arquivos desta pasta são os da segunda. Os números da primeira
estão no fim deste texto e em `primeira_conferencia/`. Nenhum valor, regra, registro ou arquivo da rodada4 foi mudado. A suíte de testes
não rodou, nem rodada pesada.

- Trilha: `C:/motor_execucoes/vivo_rodada4/pit/reintegrado/analytical_long.parquet`.
- Base viva: `data/live/bases/viva_20261125_rodada4/base_principal.parquet` (sha256 fd98e7a6…).
- Medição comparada: branch `claude/medicoes-dre-liquidez-20261208`, variante `RQAS_estrita_vazia_livre`, conjuntos `dre` e
  `controladores_depois_dre`. A rota que a medição escolhe, refeita aqui, bate com a `rota_depois` dela nas 323 linhas que têm célula na
  medição.
- Documentos: dados abertos da CVM da safra local `data/raw/safras/20261207` (ITR e DFP, DRE consolidada).

O que mudou em 3e2ced2f:

- `profit_identity.current_route` devolve None para a fórmula `documented_value_across_presentation_break`. O valor provado por pessoa
  fica fixo e não doa documentos.
- A rota S não precisa de uma conta irmã já nela. A conta que muda para S leva os documentos dos próprios trimestres aceitos.

## Arquivos

- `resumo.json` e `celulas_efeito.csv`: saída de `../conferir_rota_dre.py`, sem mudança no script.
- `comparar_com_medicao.py`: refaz, linha a linha, o traçado da regra com as funções do módulo e o da medição. O traçado bate com o módulo
  nas 19.537 linhas. O script classifica cada diferença.
- `diferencas_classificadas.csv` e `comparacao_resumo.json`: as diferenças com a medição e os totais.
- `primeira_x_segunda.csv`: as células cujo efeito mudou entre a primeira e a segunda conferência.
- `causa3_e_trocas.json`: as contagens das linhas da receita da quebra de apresentação, a simulação da receita fixa e as trocas de rota.
- `olhar/`: scripts e saídas da conferência à mão, incluindo os documentos dos casos 004448 e 014346.

## Totais do módulo (3e2ced2f)

O script contou 0 linhas em `linhas_sem_todas_as_variaveis`. A trilha tem as nove variáveis em todas as 19.537 linhas, com ou sem valor.

| Grupo | Escopo | Viram NA | Mudam (material) | Mudam (arredondamento) | Ganham valor |
|---|---|---|---|---|---|
| Contas e descontinuado | painel | 61 | 354 | 172 | 165 |
| Contas e descontinuado | base | 36 | 140 | 98 | 0 |
| Lucro dos controladores | painel | 528 | 50 | 33 | 29 |
| Lucro dos controladores | base | 336 | 23 | 19 | 0 |
| Cópias round7__ | painel | 19 | 99 | 64 | 60 |
| Cópias round7__ | base | 12 | 38 | 33 | 0 |

Linhas sem rota comum: 11 no painel (7 companhias) e 6 na base (4 companhias). A medição tinha 8 e 4.

As causas de NA são duas: `dre_routes_without_common_route` (61 células) e `dre_follower_without_value_on_leader_route` (547).
`dre_account_without_valid_route` não aparece mais: as seis receitas que a caíam nela eram valores provados.

## Diferenças com a medição, por causa (3e2ced2f)

| Causa | Células | Linhas | Células na base |
|---|---|---|---|
| 1. Rota sem membro pulada por falta de documento | 3 | 1 | 3 |
| 2. Conta já na rota mantém o valor publicado | 0 | 0 | 0 |
| 3. Receita no acumulado da quebra de apresentação não volta para a soma dos trimestres | 628 | 151 | 298 |
| 4. Valor provado por pessoa fica fixo | 11 | 11 | 8 |
| 5. Rota que não fecha a identidade do lucro | 6 | 1 | 0 |
| 6. Cópias round7__ | 242 | 217 | 83 |
| 7. Outra | 1 | 1 | 0 |

- Causa 1: só 026077 em 2024-09 (Q pulada, a linha vai para A, mudança de arredondamento).
- Causa 4: as 11 receitas provadas. O módulo as mantém. A medição as apagava (6) ou as trocava pelo candidato Q (5).
- Causa 5: 011207 em 2011-09, como antes.
- Causa 7: 027707 em 2023-12. O lucro total é NA, então os controladores também ficam NA.

## Confirmações pedidas (`olhar/confirmar2.txt`)

- As seis receitas provadas ficam como estão, com os documentos da prova:
  - 011207 em 2013-09;
  - 022012 em 2013-09 e 2018-09;
  - 024392 em 2024-03, 2024-06 e 2024-09.
- 022179 em 2014-09:
  - a linha vai para Q, com o descontinuado como doador, e nenhum valor muda;
  - EBIT, LAIR, IR e lucro ficam com `evidence_class = continuity_hypothesis` e com os documentos do descontinuado (DFP 2013 e ITR de
    2014). Não herdam a evidência de pessoa nem os documentos 35486/42296 da prova.
- 024392 de 2025-03 a 2026-06: a receita provada fica, sem mudança. Os controladores ficam NA em 2024-06, 2026-03 e 2026-06, porque não
  têm candidato na rota do lucro total.
- 014311 em 2019-06: a linha deixa de ser NA e vai para S, sem mudar nenhum valor. Cada conta leva os documentos dos próprios trimestres
  aceitos (DFP 2018 e ITR de 2018-09, 2019-03 e 2019-06), com `evidence_class = accepted_vintages_continuity_hypothesis`.
- Em toda a trilha, 2.416 células vão para S, e todas têm componentes dos trimestres aceitos. Nenhuma célula passa a ter evidência de
  pessoa sem ter antes.

## O que mudou entre a primeira e a segunda conferência

Em valor, mudaram 21 células, todas "viram NA" na primeira e "sem mudança" na segunda (`primeira_x_segunda.csv`):

- 12 células são as seis receitas provadas e as cópias round7__ delas;
- 9 células são as da 014311 em 2019-06.

Nenhuma outra célula mudou de valor ou de tipo. Os metadados também mudaram, sem mudar valor:

- na 022179 em 2014-09, as contas não herdam mais a prova da receita;
- as contas que vão para S levam os documentos dos próprios trimestres.

## Os dois casos grandes, no documento (`olhar/dre_004448.txt`, `dre_014346.txt`, `aceitos.txt`)

### 004448 em 2025-06: LAIR e lucro em S ou Q (−4,33 bi) ou em A (−0,42 bi)

DRE consolidada, em milhares de reais.

| Conta | ITR 2025-06, 6 meses de 2025 | 6 meses de 2024 | Anual 2024 (DFP) | 1º tri de 2025 (ITR 2025-03) | 2º tri de 2025 (ITR 2025-06) | 9 meses de 2025 (ITR 2025-09) | 3º tri de 2025 |
|---|---|---|---|---|---|---|---|
| LAIR (3.07) | **+1.937.029** | −1.746.318 | −4.105.684 | −1.107.123 | −861.883 | −3.070.654 | −1.118.025 |
| Receita (3.01) | 196 | 202 | 398 | **11.405** | 98 | 292 | 96 |
| EBIT (3.05) | −15.950 | −17.568 | −37.812 | **+2.132** | −6.784 | +610 | +260 |

- **A** (anual anterior + acumulado atual − acumulado anterior) dá, para o LAIR, −4.105.684 + 1.937.029 + 1.746.318 = −422.337. Esse é
  o valor do módulo.
- **Q e S** (soma dos trimestres) dão −1.039.200 − 1.320.168 − 1.107.123 − 861.883 = −4.328.374.
- O LAIR de seis meses do ITR de 2025-06 (+1.937.029) não fecha com o próprio documento:
  - o 1º trimestre mais o 2º dão −1.969.006;
  - os nove meses do ITR de 2025-09 menos o 3º trimestre dão −1.952.629.
- Com qualquer um desses dois valores no lugar do +1.937.029, a rota A dá cerca de −4,3 bi, como Q e S. A DFP de 2025 traz LAIR anual
  de −4.344.258.
- **Conclusão para o LAIR e o lucro:** Q e S batem com os documentos. A usa um acumulado de seis meses que contradiz o próprio ITR
  (provavelmente o sinal). O módulo, ao levar a linha para A por causa da receita da quebra, troca −4,33 bi por −0,42 bi.
- **Receita:** quem destoa é o 1º trimestre de 2025 (11.405 contra cerca de 100 nos outros). Por isso a regra da quebra tirou Q dela, e
  A (398 + 196 − 202 = 392) é coerente com os outros trimestres.
- **EBIT:** o 1º trimestre de 2025 (+2.132) também não fecha com os seis meses (−15.950 + 6.784 = −9.166). A (−36.194) bate com os
  acumulados; Q e S (−24.897) usam o 1º trimestre destoante.
- **Resumo:** nenhuma rota única serve para a linha inteira. A acerta receita e EBIT; Q e S acertam LAIR e lucro. A regra da rota única
  escolhe uma rota só e erra numa das duas metades.

### 014346 em 2024-09: IR em Q ou A (−175,3 mi) ou em S (+217,4 mi)

- **Q** = IR do 4º tri de 2023 (anual −79.406 menos nove meses −139.258 = +59.852) − 78.003 − 83.233 − 73.916 = −175.300.
- **A** = −79.406 − 235.152 + 139.258 = −175.300.
- Q e A usam a DFP de 2023 versão 2 (documento 135467, entregue em 2024-04-03), a que está nos dados abertos.
- **S** soma o 4º tri de 2023 aceito no próprio corte: IR de +452.550 mil, lucro de +532.813 mil e LAIR de +70.201 mil, tirados da DFP de
  2023 **versão 1** (documento 135157, entregue em 2024-03-26). A versão 2 substituiu a versão 1 oito dias depois, sete meses antes do
  corte da observação (2024-11-13).
- Na versão 2, o 4º tri de 2023 tem IR de +59.852, lucro de −67.198 e LAIR de −137.112 mil.
- **Conclusão:** no corte de 2024-09, o documento vigente é a versão 2, e Q e A (IR −175,3 mi, lucro 565 mi) batem com ela. S usa uma
  versão substituída. Isso contraria a decisão de 08/12 de que o documento reapresentado vale pela versão 1 só até a reapresentação.
- O módulo leva a linha para S porque o EBIT só tem candidato em S. Com isso o IR troca de sinal e o lucro dobra (565 mi para 1,165 bi).
- A versão 1 não está na coleta local do RAD (`C:/motor_execucoes/itr_dfp_versao1_rad_20261208`); os valores dela vêm da trilha.

## As 151 linhas da causa 3: receita no acumulado da quebra (`causa3_e_trocas.json`)

As 151 linhas são todas de receita com a fórmula `accumulated_route_across_presentation_break`. A trilha tem 161 linhas com essa receita;
as outras 10 não diferem da medição.

| | Módulo | Receita da quebra fixa (simulação em memória) |
|---|---|---|
| Linhas inteiras no acumulado | 149 | 0 |
| Linhas NA sem rota comum | 2 | 0 |
| Rota escolhida | A em 149 | Q em 94; sem mudança em 57 (56 já em Q, 1 em S) |
| Mudanças materiais: EBIT | 87 | 0 |
| LAIR | 77 | 0 |
| IR | 57 | 0 |
| Lucro | 70 | 0 |
| Descontinuado | 9 | 0 |
| Controladores | 37 | 0 |
| Viram NA | 2 por conta (11 nos controladores) | 8 nos controladores |
| Lucro: variação (mediana / q90 / máximo, em % do valor anterior) | 22,0% / 127,4% / 714,7% (93 células) | sem variação |
| EBIT: variação (mediana / q90 / máximo) | 15,1% / 113,9% / 2.022,2% (114 células) | sem variação |

Na simulação, a receita da quebra fica fixa no acumulado (`current_route` devolve None para ela) e as outras contas escolhem a rota comum
entre si. As contas que mudam de rota (para Q em 94 linhas) só mudam no arredondamento, porque quase todas já estavam em Q. Nas 161 linhas
com a receita da quebra, o resultado é o mesmo: 0 mudanças materiais e 0 linhas NA, contra 154 linhas em A e 7 NA no módulo.

## Trocas de rota sem mudança de valor

O módulo troca a rota (fórmula e documentos) de pelo menos uma conta em 1.732 linhas do painel. Em 5.120 das 5.892 células trocadas, o
valor fica o mesmo:

- 2.287 das 2.416 trocas para S;
- 2.213 das 2.251 trocas para Q;
- 620 das 1.225 trocas para A.

Essas células não aparecem em `celulas_efeito.csv`, que só registra mudança de valor.

## Avaliação

- **As duas correções de 3e2ced2f fazem o que prometem.** Os valores provados ficam, a 022179 não herda a prova e a 014311 vai para S
  com os próprios documentos.
- **Nenhum erro de código** apareceu nas linhas conferidas.
- **Os dois casos do passo 3 mostram limites da regra, não do código.**
  - Na 004448, nenhuma rota serve para a linha inteira.
  - Na 014346, a rota S usa uma DFP já reapresentada no corte. Esse é um ponto da construção dos trimestres aceitos, anterior à rota
    única.
- **A escolha que pesa é a da causa 3.**
  - Levar a linha para o acumulado por causa da receita da quebra muda materialmente EBIT, LAIR, IR e lucro em 70 a 87 linhas, com
    mediana de 15% a 22%.
  - Tratar essa receita como fixa não muda nada material.

## Primeira conferência (8a91971f), para registro

- **Totais do módulo:**
  - contas e descontinuado: 73 NA, 354 mudanças materiais, 172 de arredondamento e 165 ganhos de valor no painel; 41, 140, 98 e 0 na
    base;
  - controladores: 529 NA no painel e 336 na base;
  - round7__: 27 NA no painel e 17 na base;
  - 12 linhas sem rota comum no painel (8 companhias) e 6 na base (4 companhias).
- **Diferenças com a medição, por causa (células / linhas):** 1: 10/2; 2: 5/5; 3: 628/151; 4: 0/0; 5: 6/1; 6: 250/224; 7: 1/1.
- **Defeito encontrado e corrigido em 3e2ced2f:** a célula de valor provado por pessoa era lida como rota Q. Por isso:
  - seis receitas provadas viravam NA;
  - na 022179 em 2014-09, as outras contas herdavam a evidência de pessoa e os documentos da prova.
- **Segundo ponto, também mudado em 3e2ced2f:** a 014311 em 2019-06 ficava NA porque a rota S, sem conta nela, era pulada.

## Depois desta conferência

Os arquivos acima medem o commit 3e2ced2f. Depois dele, o módulo passou a deixar à parte, marcada, a célula que a regra da quebra de
apresentação ou a do conflito de rotas pôs no acumulado: ela fica no acumulado e não restringe a rota das outras contas. É a alternativa
simulada em `causa3_e_trocas.json` (nenhuma das 151 linhas fica NA e nenhum valor muda). Uma terceira conferência, nesse commit, confirma o
efeito na trilha.
