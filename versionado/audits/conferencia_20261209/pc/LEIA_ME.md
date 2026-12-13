# Conferências no PC de 09/12/2026 (só leitura)

Três conferências pedidas no tópico em 09/12/2026, rodadas no PC em paralelo ao download do RAD. Nada foi mudado: nenhuma regra, nenhum
arquivo da rodada4, nenhum código do master. Um processo por vez, com POLARS_MAX_THREADS=2. Os zips da CVM e da B3 foram lidos com `python -I`.

- Código: clone do repositório público em `C:/motor_execucoes/conferencia_20261209`, master `22cfc030` (já com os PRs 17 e 18).
- Scripts: `scripts/` (salvos como `.py.txt`). As saídas grandes ficaram no PC, em `C:/motor_execucoes/conferencia_20261209/saida`:
  `ttm_candidatos.parquet`, `cotahist_vista.parquet` e `parte_c/classes_*`.

## Parte A: versão substituída nos trimestres aceitos (PR 18)

Entradas: `vivo_rodada4/insumos/documents_v16.parquet`, 20.935 documentos, a lista PIT que o preparo da rodada4 usou. Não é a mesma que
`data/audits/v16_20261028/documents_v16.parquet`, que tem 20.626. Contas: `current_candidate_accounts_v17.parquet` da rodada4. Regra:
`data/live/versao_substituida.json`.

| | só quando muda (regra confirmada) | qualquer versão |
|---|---|---|
| Documentos com versão posterior | 1.079 | 1.079 |
| Na trava | 401 | 1.079 |
| Só com versões posteriores iguais | 678 | 0 |
| Versão posterior sem data de entrega | 0 | 0 |

Na trilha (`pit/reintegrado/analytical_long.parquet`, 3.164.994 células), 289.557 células de TTM têm `accepted_quarters_candidate`. Foram
lidas em lotes, só as colunas necessárias. Uma célula é barrada quando um `component_documents` do candidato está na trava com a data de
entrega da versão seguinte até o corte da célula (`cutoff`, que é a `knowledge_date`).

Células com decisão `selected` barradas:

| | só quando muda | qualquer versão |
|---|---|---|
| Painel: células (com as `round7__`) | 731 | 1.240 |
| Painel: células sem as `round7__` | 569 | — |
| Painel: linhas (companhia, data) / companhias | 159 / 64 | 345 / 139 |
| Linhas da base (`vivo_rodada4_base/base_principal`): células | 483 | 785 |
| Linhas da base: linhas / companhias | 94 / 41 | 203 / 90 |

- A contagem por variável está em `parte_a/resumo_parte_a.json`. As variáveis `round7__*` repetem as variáveis base.
- Também caem as derivadas cujo componente é uma dessas células (fcf, ebitda, ebitda estimado, capex parcial). Com a regra "só quando muda",
  são 137 células em 85 linhas de 38 companhias; com "qualquer versão", 276 células (`parte_a/resumo_derivadas.json`).
- Em todas as decisões, 5.630 células têm um documento na trava (22.140 com "qualquer versão"). A maior parte, 4.869, é
  `existing_valid_route_preserved`: a rota do motor vale, e a soma é só alternativa.
- **Atenção:** os contratos da rodada4 não têm `dre_single_route`. A trilha é anterior à regra da rota única da DRE, que faz da soma a rota
  escolhida em mais células. Por isso a contagem de `selected` subestima o efeito depois dessa regra.

**014346 em 2024-09.** O documento 135157 (DFP 2023, versão 1, entregue em 26/03/2024) está na trava pela regra confirmada. A versão 2
(135467), entregue em 03/04/2024, muda números. Na trilha (`parte_a/caso_014346_2024_09.csv`):

- `ebit_ttm` é `selected` e fica barrado;
- `income_tax_ttm` é `existing_valid_route_preserved`. O valor da célula vem da rota Q (−175,3 mi), e a soma seria +217,4 mi;
- `profit_before_tax_ttm` também é `existing_valid_route_preserved`: a célula vale 603,0 mi e a soma, 810,3 mi.

Com a rota única da DRE, a soma passaria a valer nessas células. A trava as barra.

**Rotas do motor nas barradas.** O sum só é escolhido quando a rota da célula não tem valor:

- das 731 células, 694 não têm valor nem em R (reportado) nem em Q (soma de trimestres). Barrar a soma deixa essas células NA;
- 37 têm Q com valor e sem motivo, mas mesmo assim a seleção original não deu valor à célula;
- a trilha não tem rota A separada nessas células. Os 10 exemplos estão em `parte_a/exemplos_10_barradas.csv`, e as 30 maiores em
  `top30_selected_barradas_so_quando_muda.csv`.

## Parte B: ITR incoerente da 004448

**Fontes.** Para o ITR 2025 da 004448, as sete safras no disco: round3 (15/09), `safra_20261031`, safras 20261102, 20261104, 20261124 e
20261207, e os insumos da FF3 2.24. Para a contagem geral: 2011 a 2019 da `data/research/round3/raw`, e 2020 a 2026 da safra 20261207.

**004448, DRE consolidada, em R$ mil.** Em todas as sete safras e na lista PIT existe só a versão 1. As entregas são 15/05/2025 para o 1T
(147771), 15/08/2025 para o 2T (151454) e 14/11/2025 para o 3T (153398).

| LAIR (3.07) | valor |
|---|---|
| 1T25 (3 meses) | −1.107.123 |
| 2T25 isolado | −861.883 |
| 1T + 2T isolado | −1.969.006 |
| **6 meses do ITR 2T25** | **+1.937.029** |
| 9 meses do 3T25 − 3T isolado | −3.070.654 + 1.118.025 = −1.952.629 |

- O acumulado de 6 meses tem o sinal trocado e não bate com nenhuma das duas reconstruções. O lucro (3.11) segue o mesmo padrão: +1.937.473.
- O individual é coerente: 6 meses de −1.921.925 contra −1.921.924 pela soma.
- A receita consolidada do 1T25 (11.405) também destoa: no individual é 98, e os 6 meses somam 196 = 98 + 98.
- Não há reapresentação nos dados abertos que corrija. A lista PIT também não tem versão 2.
- A 004448 aparece ainda em 2026-06 e 2026-09: há 32 linhas dela na contagem geral.

**Contagem geral.** Considerei todas as companhias, ITR de 2011 a 2026, consolidado e individual, `ORDEM_EXERC` ÚLTIMO, a menor versão
presente e as contas 3.01, 3.05 e 3.11. Comparei o acumulado no ano com o acumulado do ITR anterior mais o trimestre isolado. 2T e 3T foram
separados pela duração da janela.

- Foram 98.243 comparações. Incoerentes, com diferença acima de 0,5% e de R$ 1 milhão: 2.706, em 1.245 documentos de 495 companhias.
- Dessas, 674 têm algum dos três valores zerado: a companhia não preencheu um dos campos.
- Sem zeros, sobram 2.032, em 1.016 documentos de 457 companhias:
  - 1.485 com os dois documentos na versão 1;
  - 5 com fator 1.000, de escala;
  - 1 com sinal trocado, a 004448 em 2T25.
- Listas: `parte_b/itr_incoerentes_todos.csv`, `itr_incoerentes_top50.csv` (com zeros) e `itr_incoerentes_top50_sem_zeros.csv`.
- Limite: os dados abertos guardam só a versão sobrevivente. "Primeira versão" aqui é a menor versão presente no zip, não necessariamente a
  versão 1 entregue.

## Parte C: liquidez da classe (PR 17) com a COTAHIST inteira

**Cotações.** `ler_cotahist` sobre os 17 zips de 2010 a 2026 deu 3.159.673 pregões. É o mesmo número do parquet já existente, e nenhum
pregão difere. Regra: `liquidez_classe_20261208`. `decididas` e `conferidas` foram passadas vazias. Na camada, o erro provado e a estrutura
tiram algumas linhas antes.

| | v15.3 (contemporânea) | FF3 2.24 bruta (contemporânea) |
|---|---|---|
| Linhas da tabela | 64.391 | 64.715 |
| Linhas com duas classes ou mais | 20.441 | 20.566 |
| Classes medidas / não medidas | 45.088 / 4.085 | 45.364 / 4.110 |
| Passa ao preço da mais líquida | 4.581 | 4.597 |
| Passa ao preço próprio | 29 | 31 |
| Janela sem cotação (2010-01 a 2010-11) | 243 | 243 |
| Linhas mudadas (companhias) | 3.127 (98) | 3.139 (98) |
| Mudadas com variação acima de 20% | 454 | 456 |
| Trava: altas > 20% / quedas > 50% | 72 / 106 | 71 / 107 |
| Trava: linhas (companhias) | 178 (37) | 178 (36) |
| Soma não fecha | 1 | 1 |

- A 2.24 bruta é `Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet`, a
  `--base-capitalizacao` do mês novo.
- A lista da trava, com classes, preços antes e depois, meses e variação, está em `parte_c/trava_*.csv`.
- Os números da trava valem para todos os meses da tabela, não só para as formações. O cartão citava "54 altas e 60 quedas, 23 companhias",
  que vinha de um extrato.

**Comparação com a L5.** A medição L5 usou a contemporânea da v17 nas formações da base viva. Com a v17, a classe que passa ao preço da mais
líquida é a mesma nas 392 classes das formações, com zero diferenças. Com a v15.3, também são as mesmas 392, e os meses contados batem em
todas as classes.

- Nas 3.094 formações (v15.3), 322 linhas mudam: 58 acima de 20%.
- A trava segura 12: 3 altas e 9 quedas.
- 58 + 12 = 70, as 70 formações acima de 20% da L5 (3 sobem e 67 descem).

## Parte D: de onde tirar o trimestre da versão vigente no corte

Pergunta: Heitor decidiu recuperar as células barradas pela trava da versão substituída com o trimestre da versão vigente no corte. De onde
vem esse trimestre? A medição usa as 731 células `selected` barradas pela regra só-quando-muda, na trilha
`vivo_rodada4/pit/reintegrado`. Foi só leitura. Scripts: `scripts/d_extrair.py.txt` e `scripts/d_medir.py.txt`.

**Estrutura.** A estrutura é a descrita no pedido. A seleção do motor é achada como em `_ttm_selection`. Em
`quarter_sum_route.calculation`, o operando i=0 é o trimestre da própria data e i=3 o mais antigo. O `window_end` confere em todos os
694 operandos que o têm.
- 53 células não têm seleção do motor: são variáveis derivadas `dda_*`.
- 7 células têm dois nós de seleção na mesma data; nelas foi usado o primeiro.
- O `origins` do operando é `canonical_id` em `current_candidate_accounts_v17`, um documento e um período por id. Ele não sai dos
  `origins` de `accounting_basis`, que são comparações de outros períodos.

**D1.** Há 1.169 trimestres substituídos nas 731 células.
- (a) 106 células: todos os trimestres substituídos têm operando com valor e sem reasons. Nenhum operando usa documento da trava.
  - Em 93 delas, todos os documentos do operando são a última versão entregue até o corte.
  - Nas outras 13, algum `origin` não está na tabela de contas.
- (b) 0 células.
- (c) 625 células, com 695 trimestres sem valor. Destes, 606 têm `accounting_basis_unproven_after_restatement`.
  - 602 trazem `continuity_not_applied: operand_period_restated`: o anual menos os nove meses, cujos nove meses vêm reapresentados no ITR
    do ano seguinte.
  - Em 603 desses trimestres os suboperandos têm valor. Em 559 deles, todos os documentos são vigentes no corte.

**D2.** A visão reapresentada tem uma única linha por chave, a do vintage `as_restated` mais recente. O `knowledge_date` dela é a data da
rodada (2026-11-24), por isso a prova de data usa `component_documents` e `result_available_from`. Dos 1.044 trimestres consultados, só 22
têm documentos vigentes no corte e disponibilidade até o corte. Por esse caminho saem só 3 células.

**Recuperação por camadas.** Cada trimestre substituído pega a primeira fonte disponível:
1. o operando do motor, limpo e com documentos vigentes;
2. a aritmética dos suboperandos, que o motor recusou por base contábil;
3. a linha reapresentada utilizável.

| Camada da célula (a pior dos trimestres) | Células | Linhas da base | Dif. rel. vs soma barrada: mediana / p90 / >5% / zero |
|---|---|---|---|
| 1 operando do motor | 93 | 52 | 0,5% / 63,5% / 31 / 43 |
| 2 suboperandos do motor | 523 | 354 | 11,1% / 146,8% / 325 / 14 |
| 3 reapresentada | 2 | 0 | 2,8% / 5,5% / 1 / 1 |
| sem fonte | 113 | | 51 sem seleção do motor, 62 com origem fora da tabela ou sem valor |

A camada 2 mistura o anual da versão vigente com nove meses reapresentados depois. É exatamente o que o motor recusa. Não é a mesma coisa
que "trimestre da versão vigente", e a diferença grande (mediana de 11%) vem disso. Os exemplos estão em `parte_d/exemplos_d3.json`; o
primeiro é o da 014346 em 2024-09, `ebit_ttm`.

## Parte E: trimestre da versão vigente no corte, na mesma base

Pergunta: para cada um dos 1.169 trimestres substituídos das 731 células barradas (os de `parte_d/d1_trimestres_substituidos.csv`), qual
é o trimestre quando se troca só a versão dos documentos pela versão vigente no corte da célula? Foi só leitura, na mesma base da rodada4
(`vivo_rodada4/insumos`, tabelas de contas v17 e `documents_v16`). Script: `scripts/e_medir.py.txt` (o perfil inicial está em
`scripts/e_perfil.py.txt`). Saídas em `parte_e/`.

**Regra.**
- Versão vigente: a última versão em `documents_v16` com `filing_date` até o corte da célula, como na parte D.
- Composição: o componente aceito é refeito, valor exato, a partir das suas próprias linhas (`canonical_components`), conta a conta
  (demonstração, código, consolidado): isolado, ou longo menos curto de mesmo início. O sinal de cada conta sai dessa reprodução. Sem
  reprodução exata, ou com duas composições que dariam valores diferentes, o trimestre fica sem fonte.
- E1 (4º trimestre, quando há DFP na data): anual da conta na DFP vigente menos os nove meses da mesma conta no ITR do 3º trimestre do
  mesmo exercício, coluna ÚLTIMO, na versão vigente. Nunca o comparativo do ITR do ano seguinte.
- E2 (1º a 3º): o isolado do ITR vigente quando a conta o traz (DRE); senão o acumulado vigente menos o acumulado do ITR anterior vigente
  (DFC, DVA). No 1º trimestre, o próprio acumulado.
- As linhas novas vêm da mesma tabela de contas da origem. As 84 origens que não estão em `current_candidate_accounts_v17` estão em
  `basic` ou `legacy` (mesmo esquema); nenhuma ficou fora das três.
- Desempates, todos iguais para todas as companhias:
  - Conta com valor original zero não revela o sinal; ela recebe o sinal da mesma conta e variável nos componentes de solução única
    (30 trimestres).
  - Nos `dda_*`, cujas origens trazem contas de conferência (DVA, DRE e DFC juntas), fica a composição com menos contas, de uma só
    demonstração, e a da rota quando ela a nomeia (DVA em `DVA_result_*`): 27 trimestres, 22 deles pela DVA.

**E1/E2 por trimestre.**

| | Trimestres | Com valor E |
|---|---|---|
| E1 (4º trimestre) | 643 | 635 |
| E2 (1º a 3º) | 526 | 523 |
| Total | 1.169 | 1.158 |

- Formas: 635 anual menos 9M; 394 isolados da DRE; 110 acumulado menos o anterior; 20 misturam as duas (DRE isolada e DFC acumulada).
- Os 1.158 usam só documentos entregues até o corte. Nenhum usa documento da trava.
- Em 216 trimestres o valor E é igual ao componente aceito: a versão nova repete os números das contas usadas.
- Em 9 trimestres o nome da conta mudou entre as versões, com o mesmo código.
- Em 359 trimestres a versão vigente tem lacuna de numeração abaixo dela em `documents_v16` (exemplo: o ITR 3T23 da 014346 é a versão 2 e
  não há versão 1). A regra usa a última versão conhecida. Uma lacuna abaixo da vigente não muda a escolha.
- O caso que pode mudar a escolha é a lacuna acima: falta um número entre a vigente escolhida e a próxima versão conhecida, entregue
  depois do corte. Ele aparece em 14 trimestres com valor, em 14 células, da 007811 (DFP 2011) e da 015539 (DFP 2016). Nesses casos, uma
  versão intermediária não coletada pode ter sido entregue antes do corte.

**Sem fonte: 11 trimestres.**
- 6: código da conta diferente entre a DFP e o ITR (rota semântica de capex da 015539 em 2018: 6.02.04 no ITR e 6.02.06 na DFP).
- 4: composição não reproduzida (`net_income_owners_quarter` da 008427, 016705, 020036 e 022365). O valor aceito não sai das linhas de
  origem com pesos ±1.
- 1: `dda_estimated_quarter` da 025135 no 3T22. O valor aceito sai de duas contas, cada uma sozinha: +DFC 6.01.01.02 ou −DVA 7.04.01.
  Nas versões vigentes as duas dão valores diferentes, e a rota não diz qual demonstração vale.
- Nenhum trimestre ficou sem fonte por conta ausente na versão vigente, por ITR do 3º trimestre ausente até o corte, por versão vigente
  sem linhas na tabela ou por origem fora das tabelas.

**E3/E4 por célula.**

| | Células |
|---|---|
| Barradas | 731 (483 na base) |
| Recuperáveis por E (todos os trimestres substituídos resolvidos) | 720 (479 na base) |
| Sem fonte | 11 (4 na base) |

Diferença relativa da soma E contra a soma barrada, nas 719 com soma barrada diferente de zero: mediana 6,0%, p90 124%, 380 acima de 5% e
125 iguais. O máximo (1.665 vezes) é de soma barrada perto de zero.

Contra a parte D:

| Camada D da célula | Células com E | Iguais | Dif. rel. mediana / p90 / >5% |
|---|---|---|---|
| 1 operando do motor | 90 | 80 | 0% / 0,05% / 1 |
| 2 suboperandos do motor | 520 | 312 | 0% / 77,5% / 114 |
| 3 reapresentada | 2 | 1 | o outro difere 3,6% |
| sem camada na D | 108 | | inclui as 53 `dda_*` sem seleção do motor |

- Há 6 células com camada D e sem E: 3 da camada 1 e 3 da camada 2. Todas são o capex da 015539, com código diferente entre a DFP e o ITR.
- Por trimestre, contra as camadas 1 e 2:
  - Camada 1: 391 iguais.
  - Camada 2: 340 iguais.
  - 204 diferem porque a D leu o trimestre num documento posterior (o comparativo do ITR do ano seguinte, que a E não usa): 21 na
    camada 1 e 183 na camada 2.
  - 49 têm sinal oposto, todos em `dda_dva_quarter` e capex: 20 na camada 1 e 29 na camada 2.
  - 4 têm sinal oposto e valor diferente: capex da 019615 (3) e da 022187 (1). A aritmética dos suboperandos da D tem só uma das duas
    contas de capex do componente aceito (6.02.02 na 019615, 6.02.01 na 022187), com o sinal do motor. A E soma as duas contas, como o
    componente aceito. Exemplo, 019615 no 3T11: D = −14.718.000, só a 6.02.02; E = 14.718.000 + 801.000 da 6.02.03 = 15.519.000.
- O operando do motor nessas variáveis usa o sinal contrário ao do componente aceito. Exemplo: 004030, `dda_dva` no 4T16, componente
  365.782.000 e operando −365.782.000. Por isso a soma da camada D dessas células mistura sinais. A E segue o sinal do componente aceito.
- Por célula, as 218 em que E e D diferem se explicam assim: 185 só por comparativo posterior (68 delas com outro trimestre igual), 21
  só por sinal oposto e 12 pelos dois motivos. Não sobrou nenhuma com os mesmos documentos e valor diferente sem uma dessas explicações.

**E5: exemplos** (`parte_e/exemplos_e.json`, com as linhas de cada documento).

1. **014346, 2024-09, `ebit_ttm`** (corte 2024-11-13). O 4T23 vem por E1, conta DRE 3.05 consolidada:
   - DFP 2023 v2 (135467, entregue em 2024-04-03, vigente): 1.076.689.000.
   - ITR 3T23 v2 (132797, entregue em 2023-11-24), nove meses: 742.276.000.
   - 4T23 = 1.076.689.000 − 742.276.000 = **334.413.000**.
   - O componente aceito era 1.411.102.000 (2.153.378.000 da DFP v1 − 742.276.000).
   - Soma: E dá 1.034.388.000; a barrada era 2.111.077.000. A camada 2 da D dava 491.216.000 para o 4T23 porque usava os nove meses
     reapresentados no ITR 3T24; com isso a soma D é 1.191.191.000.
2. **006505, 2019-06, `ebit_ttm`** (ITR, isolado da DRE). O ITR 1T19 v2 dá 228.000.000 e a v3, vigente no corte, dá 239.000.000. A soma
   E (156.000.000) é igual à da camada 1; a barrada era 145.000.000.
3. **002453, 2017-03, `cfo_ttm`** (DFC). Três trimestres substituídos:
   - 2T16 e 3T16: acumulado menos acumulado anterior, nas versões 3 e 2 dos ITR.
   - 4T16: DFP v1 menos os nove meses do ITR 3T16 v2.
   - A soma E (2.589.048.000) é igual à da camada 2; a barrada era 1.141.730.000.
4. **004030, 2017-03, `discontinued_profit_ttm`** (E difere da camada 1). No 2T16, o ITR 2T16 v3, vigente, traz 0. A camada 1 usou
   −135.000, lido no comparativo do ITR 2T17. A soma E dá −9.759.000, igual à barrada; a soma D dá −9.894.000.
5. **008427, 2022-09, `net_income_owners_ttm`** (sem fonte). O 4T21 aceito (−17.223.000) não sai das linhas de origem: a conta 3.11.01 dá
   0 na DFP v1 e −11.226.000 nos nove meses.

## Parte F: releitura na versão vigente (PR 21, `claude/versao-vigente-20261209`, 22a3bc18)

Código da branch num worktree separado (`C:/motor_execucoes/conf_f_pr21`). Entradas da rodada4, as mesmas da parte A. Scripts em
`scripts/f_*.py.txt`, saída em `parte_f/`.

**F1: guard** (`f_guard`, `resumo_f1.json`).
- `superseded()`: 1.079 documentos com versão posterior e 401 na trava, igual à parte A.
- `in_force()`:
  - 401 documentos em `versions` (348 com uma versão posterior, 49 com duas e 4 com três).
  - 7.290 linhas em `rows`, de 367 documentos. Os outros 34 têm, todos, linhas novas na versão posterior (conferido linha a linha), e a
    releitura não usa linha nova.
  - 418 linhas somem ou ficam indisponíveis em alguma versão posterior.
  - `undated` = 0.
- Tamanho do guard em JSON: 1.894.621 bytes, contra 21.900 sem a releitura (86 vezes mais).
  - Ele vai inteiro em cada contrato, nas duas vistas. Cada contrato da rodada4 tem cerca de 353 KB, então o guard multiplica o contrato
    por cerca de 6.
  - A nova validação percorre as 7.290 linhas a cada chamada de `accept_key`, sem memória: 1,8 ms por chamada. Com as 19.537 chaves da
    trilha PIT, são cerca de 35 s por passada e por vista.
  - Não pesa na memória, mas pesa no tamanho do contrato.

**F2: releitura dos 1.169 trimestres** (`f_extrair`, `f_reler`, `f2_trimestres.csv`).
- Os 1.169 trimestres são 763 linhas distintas da trilha. Todas foram achadas pela chave e conferidas pelo `lineage_sha256`.
- Todos os 1.169 têm documento na trava até o corte.
- Formas da raiz do `calculation_json` (contagem completa em `resumo_f2_f3.json`):
  - 258 `annual_minus_nine_months`.
  - 594 `mapped:*`, com chaves `codes, inputs, mapping_source, method, weights`, **sem `operand_status`**.
  - 59 `reported_checked_against_difference`, 78 `reported` e 25 seleções (`reported` com `rejected_derivation`).
  - 50 `DVA_result_DDA_primary_*`, 37 `estimated_*`, 15 `cash_ppe_plus_intangibles`, 13 `semantic:*`, 30 `compatible_*` e 10
    `reported_accepted_research_allowance`.
- **Como está no PR:**
  - 460 trimestres relidos com valor.
  - 709 com `NotReread`, todos por `calculation_node_unknown`. O nó que falha é sempre a própria raiz: um nó com `weights` e `inputs` e
    sem `operand_status`.
    - 594 `mapped:*`: 127 ebit, 120 LAIR, 95 IR, 90 cfo, 48 receita, 45 `dda_dva`, 37 operação descontinuada, 22 `dda_dfc` e 10 capex.
    - 50 `DVA_result_DDA_primary_*`, 31 `estimated_variant`, 15 `cash_ppe_plus_intangibles`, 13 `semantic:capex_*` e 6 `estimated_DDA`.
    - A contagem por nó está em `f2_trimestres.csv`, coluna `como_esta_no_que_falhou`, e os exemplos em `resumo_f2_f3.json`, em
      `NotReread_detalhe`.
  - Os testes do PR montam a raiz `annual_minus_nine_months` direto, nunca o invólucro `mapped:*` que o motor grava.
- **Variante desta conferência, que não está no PR** (`desembrulha`): um nó de um só operando, com `weights`, sem `operand_status`, é
  lido como peso × filho.
  - 1.073 relidos e 96 continuam falhando, todos sem `operand_status`:
    - 81 `DVA_result_DDA_primary_*`, com 4 a 6 operandos e pesos `[1, 0, …]`: na prática um só operando ativo;
    - 15 `cash_ppe_plus_intangibles`, com 2 operandos e pesos `[1, 1]`.
- **Folha fora da tabela do guard.**
  - O guard é montado só com `current_candidate_accounts_v17`, como no `update.py` da branch.
  - Os 84 trimestres de `net_income_owners_quarter` têm folha de documento da trava em `basic_candidate_accounts_v17`.
  - O `reread` trata essas folhas como "mesmo valor em todas as versões": devolve o valor antigo (84 de 84) e troca
    `component_documents` para a versão nova. É releitura falsa.
  - Prova (`f_tabelas`, `resumo_f2_guard_ampliado.json`): com `in_force()` rodado também nas tabelas basic e legacy e os `rows` unidos,
    66 desses 84 passam a dar o valor da E, 14 já davam (a linha não mudou) e 4 não têm E.
  - Os `canonical_id` são únicos dentro de cada tabela, mas se repetem entre elas: 537.093 entre current e basic, 1.612.904 entre
    current e legacy (a legacy inteira) e 421.658 entre basic e legacy. A basic tem 132 mil ids que não estão na current. Por isso os
    `rows` de cada tabela foram unidos pelo `canonical_id`, sem conflito.

**F3: contagens.**

| | como está | desembrulha | desembrulha + 3 tabelas |
|---|---|---|---|
| trimestres relidos com valor | 460 (84 falsos) | 1.073 (84 falsos) | 1.073 |
| relido = E | 390 | 1.000 | **1.066 (todos os que têm E)** |
| relido ≠ E | 66 (todos falsos) | 66 (todos falsos) | 0 |
| sem E | 4 | 7 | 7 |
| células com todos os trimestres relidos | 290 (193 na base) | 673 (446 na base) | 673 |
| das quais liberadas com valor velho | 45 (31 na base) | 45 (31 na base) | 0 |

- As 44 células cuja soma relida difere da soma E são todas desse grupo de 45. Na 45ª (007811, 2012-06, `net_income_owners_ttm`), as
  diferenças dos trimestres se anulam e a soma relida é igual à soma E.
- Soma relida contra a barrada, nas células com tudo relido:
  - Como está: mediana 3,0%, p90 100%, 122 acima de 5% e 84 iguais.
  - Desembrulha: mediana 4,6%, p90 116%, 332 acima de 5% e 150 iguais.
  - Os "iguais" incluem as 45 células da releitura falsa, em que o valor não muda.
- Os 7 relidos sem E (lista em `f2_trimestres.csv`):
  - 4 de `net_income_owners` (008427, 016705, 020036 e 022365), com o valor aceito repetido.
  - 015539 capex intangível 4T18 em três células: relido −2.148.915.000 contra +1.437.825.000 aceito. Muda o sinal e o valor, e a E não
    tinha fonte (código da conta difere entre DFP e ITR). Precisa ser lido no documento antes de entrar.

**F4: exemplo 014346, 2024-09, `ebit_ttm`.**
- O 4T23 tem raiz `mapped:ebit`. Como está no PR: `NotReread` (`calculation_node_unknown`), e a célula continua barrada.
- Desembrulhado: 334.413.000, lido de `DFP 2023 v2 (135467)` e `ITR 3T23 v2 (132797)`. Soma 1.034.388.000, igual à E.
- Os 66 casos em que o relido difere da E são todos as folhas da tabela basic.
  - Exemplo: 004030, 2017-03, `net_income_owners_ttm`. Relido = aceito, −12.427.000, com `rows_changed` vazio. A E dá −63.926.000: o 2T16
    vigente é 30.853.000 contra −57.237.000 aceito.

**F5: simulação de `accept_key`** (`f_simular`, `f5_simulacao.json`).
- Entrada exata do passo de reintegração: `pit/regeneracao/integration_partitions/<companhia>.parquet` e o contrato
  `dependency_contract_reintegracao_v17.json`. `group` e `part` foram montados como em `_contract_parts` da branch.
- Controle sem a trava: reproduz valor e decisão da trilha nas três células.
- Resultado:
  - **014346 `ebit_ttm`**: com o PR, `candidate_restricted`, barrada, com `not_reread_in_version_in_force` =
    `calculation_node_unknown`. A decisão `selected` esperada não acontece.
  - **002453 2017-03 `round7__ebit_ttm`**: `selected` com a marca `accepted_quarter_reread_in_version_in_force_at_cutoff`. Valor
    2.257.843.000, igual à E. Sem a releitura fica barrada.
  - **004030 2017-03 `net_income_owners_ttm`**: `selected` com a marca e o valor velho −12.427.000 (a E dá −63.926.000). É a releitura
    falsa da tabela basic, que chega à célula.

## Parte G: acumulado do ITR contraditado (PR 20, `claude/acumulado-contraditado-20261209`, fe286fa5)

Código da branch num worktree separado (`C:/motor_execucoes/conf_g_pr20`). Scripts em `scripts/g_*.py.txt`, saída em `parte_g/`.

- **O arquivo da regra não está no commit.** `data/live/acumulado_contraditado.json` não existe na branch: `data/` é ignorado pelo git
  e faltou `git add -f`.
  - `settings()` devolve `None` e a trava fica desligada.
  - Pela leitura do código, `test_the_rule_file_is_registered_and_a_malformed_one_is_refused` falha (`None["statements"]`). Não rodei a
    suíte.
  - Aqui usei as constantes que esse teste exige do arquivo (DRE, `factor` 1000, `mirror_tolerance` 0,05, `floor` R$ 1.000.000) e
    `factor_tolerance` 0,05, que é o valor do `RULE` do teste.

**G1: lista** (`g_lista`, `g1_lista_contraditados.csv`, `resumo_g1.json`).
- 6 linhas, 4 documentos e 4 companhias, todas consolidadas.
- Todas de sinal trocado. Nenhuma de outra escala na tabela da rodada4.
- Por conta: 3.07 (2), 3.08 (2), 3.09 (1) e 3.11 (1). Cinco são da versão 1 e uma da versão 2 (020036).
- O guard tem 1.065 bytes.

| documento | conta | acumulado | anterior + isolado |
|---|---|---|---|
| 004448 ITR 2T25 v1 | 3.07, 3.09, 3.11 | +1.937 mi | −1.969 mi |
| 008893 ITR 2T23 v1 | 3.08 | −248,6 mi | +241,8 mi |
| 010472 ITR 2T15 v1 | 3.07 | −11,6 mi | +11,3 mi |
| 020036 ITR 3T (mar/22) v2 | 3.08 | +126,4 mi | −126,4 mi |

- **Documentos da parte B.** O pedido fala em 6 documentos graves, mas lista 5. A parte B separou 6 linhas (5 de fator 1.000 e 1 de sinal
  trocado). Refeitas com a função `case()` do PR, ficam 4 linhas (`g1_parte_b_graves.csv`), e só a da 004448 entra.
  - 004448 2T25 con 3.11: **entra**.
  - 26590 2T23 ind, 14168 3T15 ind, 21520 3T16 ind e 27006 dez/22 con: **não entram, porque as companhias não estão na tabela de contas
    da rodada4** (zero linhas). Não é efeito da regra.
  - Pela regra, a 21520 3.11 também ficaria fora: a razão 0,000933 está a 6,7% de 1/1.000, acima da tolerância de 5%. A 27006 3.05 seria
    outra escala, com isolado igual a zero.
- **Casos novos** por a regra valer para todas as contas da DRE e todas as versões: 5 das 6 linhas. São 004448 3.07 e 3.09, 008893 3.08,
  010472 3.07 e 020036 3.08 v2.
- **Tabela basic.** O `update.py` do PR passa a `contradicted()` só a tabela current. Rodada sobre `basic_candidate_accounts_v17`, a
  regra acha mais 5 linhas, todas da conta 3.11.01, que é o lucro dos controladores (`g1_lista_contraditados_basic.csv`):
  - 004448 2T25, que é a mesma 3.11 da current;
  - 4 novas: 003077 3T22, 019739 2T24 e 024848 2T23 de sinal trocado, e 025453 2T26 de outra escala.
  - Essas linhas ficam fora da trava do PR. É o mesmo vão de tabela da parte F.
- **Sensibilidade.** `factor_tolerance` é a única constante que o teste não fixa. Contagem por tolerância, na current:

| `factor_tolerance` | `mirror_tolerance` | linhas | de outra escala |
|---|---|---|---|
| 0,05 | 0,05 | 6 | 0 |
| 0,20 | 0,05 | 7 | 1 |
| 0,45 | 0,05 | 8 | 2 |
| 0,05 | 0,20 | 14 | 0 |

  Na basic, com 0,05 e 0,05, são 5 linhas, uma delas de outra escala.

**G2: efeito na trilha** (`g_efeito`, `g2_celulas.csv`).
- PIT: das 7.722 células `*_ttm` das 4 companhias, 5 têm `accumulated_route` com origem na lista. Nenhuma tem valor que venha do
  acumulado: `_contradicted_accumulated` não retiraria nada. Todas têm o candidato da soma aceita sem bloqueio e estão no painel; 2 estão
  na base (010472 e 020036, sem a coluna).
- Reapresentado: 0 células.
- Variante com a lista da current unida à da basic (`g2_celulas_uniao.csv`): 9 células, 4 a mais, todas de `net_income_owners_ttm`.
  Nenhuma tem valor que venha do acumulado, e a 025453 2026-06 já está vazia.
- **004448, 2025-06.** O LAIR (−4.328.374.000) e o lucro (−4.327.487.000) **já são a soma** na rodada4. A rota do acumulado daria
  −422.337.000 e −421.450.000.
  - Os contratos da rodada4 não tinham `route_conflict_accumulated` nem `dre_single_route`.
  - Hipótese, não simulada: o efeito do PR apareceria numa rodada com a regra de conflito (`conflito_rotas_20261208`), se ela preferir
    o acumulado. Aí o PR seguraria os −4,33 bi.

**G3: qual número está errado** (`g_documento`, `g3_documento.json`).
- Critério, com tolerância de 1%: o acumulado implícito pelo ITR seguinte (acumulado seguinte − isolado seguinte). Sem ele, o comparativo
  do ITR do ano seguinte.
- 004448 2T25 (3.07, 3.09, 3.11): **o acumulado está errado.** No ITR 3T25, nove meses menos terceiro trimestre dá −1.952.629.000 para
  o semestre nas três contas (3.07: −3.070.654.000 + 1.118.025.000; 3.09 e 3.11: −3.070.432.000 + 1.117.803.000). O esperado é
  −1,969 bi (0,8% de diferença). O comparativo do ITR 2T26 copia o +1.937 mi errado.
- 020036 mar/22 3.08: **o acumulado está errado.** O comparativo do ITR mar/23 dá −126.403.000.
- 008893 2T23 3.08: **o isolado está errado, não o acumulado.**
  - O ITR 3T23 e o comparativo 2T24 confirmam o acumulado de −248.588.000.
  - O 1T23 (−7.383.000) é o mesmo no comparativo do ITR 1T24.
  - O isolado de +249.133.000 não fecha: o implícito seria −241.205.000.
  - A trava tira a rota certa e deixa a soma com o trimestre errado. O `income_tax_ttm` da rodada4 já é a soma (+216 mi), e o acumulado
    daria −274 mi. Este é o limite que o próprio PR declara.
- 010472 2T15 3.07: **inconclusivo.** O ITR 3T15 dá −23.138.000 para o semestre, que não é nem o acumulado (−11,6 mi) nem o esperado
  (+11,3 mi).

## Parte F2: PR 21 corrigido (`claude/versao-vigente-20261209`, e1999dd5)

O mesmo worktree da parte F (`C:/motor_execucoes/conf_f_pr21`), agora em e1999dd5. As entradas são as da rodada4. Os scripts estão em
`scripts/f2_*.py.txt` e as saídas em `parte_f2/`. O guard (2 MB) e os parquets ficaram no PC, em `C:/motor_execucoes/conferencia_20261209/saida/parte_f2`.

**F2.1: guard com `flow_rows`** (`f2_guard`, `resumo_f2_1.json`, `f2_1_documentos_novos_na_trava.csv`)
- Montei o guard como faz o `update.py` da branch: `flow_rows` sobre as seis tabelas, na ordem basic, legacy e current, com os sufixos `""` e
  `_reapresentado`. Depois, `superseded`, `in_force` e `guard`.
- `flow_rows` não parou: nenhum `canonical_id` tem valor ou `quality_status` diferente entre as tabelas. Ele devolve 142.170 linhas.
  - Nos documentos com mais de uma versão, as tabelas reapresentadas têm as mesmas linhas das PIT (43.092 na basic, 76.414 na legacy e
    137.394 na current).
  - Nenhuma linha (mesma identidade de `in_force`) aparece com dois `canonical_id` na união.
- Tempo de `flow_rows`: 0,7 s. Pico do processo: 686 MB, lido logo depois dele; antes eram 134 MB.
- Documentos com versão posterior: 1.079. Na trava ficam 408, contra 401 só com a current (o controle reproduz os 401 da F1).
  - **Entram 8**, todos por mudança que só aparece na basic (e no seu reapresentado). O reapresentado não traz nenhum documento além dos
    das tabelas PIT. São eles: 004057 ITR 1T11 v1, 008192 DFP 2012 v1, 008192 ITR 2T13 v3, 012572 DFP 2025 v1, 020141 ITR 2T11 v1,
    020974 ITR 1T11 v3, 023035 DFP 2012 v1 e 025534 ITR 3T21 v1.
  - **Sai 1**: 008117 DFP 2013 v1. Na current, a v1 não tinha a linha 3.01 (o nome da conta era outro) e a v2 tinha, e por isso a
    assinatura mudava. Na basic, a v1 tem a 3.01 com o mesmo valor da v2. Só o nome mudou, não o número, então a saída é certa pela regra.
- `in_force`:
  - 408 documentos em `versions`;
  - **7.728 linhas em `rows`** (eram 7.290). As 7.290 antigas estão todas lá, com o mesmo conteúdo;
  - 376 documentos com linha em `rows`;
  - 423 linhas que somem em alguma versão posterior;
  - `undated` = 0.
- Tamanho do guard: **2.006.257 bytes** (F1: 1.894.621; sem a releitura: 22.278).

**F2.2: células barradas com esse guard** (`f2_celulas`, `resumo_f2_2.json`)
- Contagem refeita do zero sobre `ttm_candidatos.parquet`, como na parte A (decisão `selected`, candidato no topo).
- **742 células barradas** (eram 731; sem as `round7__`, 578):
  - 164 linhas (companhia, data) de 67 companhias;
  - na base, 489 células, 97 linhas e 43 companhias.
- Entram 11 células de 3 companhias (6 delas na base), e não sai nenhuma. As 11:
  - 008192 2013-09 `net_income_owners_ttm`;
  - 012572 2026-03 e 2026-06 (`ebit`, `round7__ebit`, `profit_before_tax` e `net_income_total`);
  - 025534 2022-03 e 2022-06 `net_income_owners_ttm`.
- **1.180 trimestres substituídos** (eram 1.169): os 11 novos, cada um com um documento novo da trava, e nenhum dos antigos sai.
- As 769 linhas trimestrais foram todas achadas na trilha e conferidas pelo `lineage_sha256`.
- Daqui em diante o conjunto é este: 742 células e 1.180 trimestres.

**F2.3: releitura com o `reread` da branch, sem adaptação** (`f2_reler`, `f2_3_trimestres.csv`, `f2_3_celulas.csv`, `resumo_f2_3.json`)
- **1.178 trimestres relidos com valor e 2 `NotReread`**, os dois por `calculation_node_unknown`. São 2 `capex_quarter` da 017450
  (3T13 e 4T13, célula 2014-03 `capex_ttm`). O nó é `no_intangible_capex_line_in_document_window_assumed_zero`, que fica embaixo de
  `cash_ppe_plus_intangibles`. Só existem esses 2 casos. Nos dois a E é igual ao valor aceito, então a célula fica barrada sem que nada
  mude.
- Contra a E: **1.156 relidos iguais à E, nenhum diferente e 22 sem E.** A E é montada do mesmo jeito (as linhas na versão vigente), então
  essa igualdade não prova que não há mistura de bases. Ver o complemento abaixo.
- **Releitura falsa** (valor igual ao aceito, documento trocado e E diferente): **zero**.
- Conferência que não depende da E: cada folha de documento da trava substituído até o corte, nos 1.178 relidos.
  - 1.694 folhas estão em `rows`. Outras 698 têm o mesmo valor na versão vigente, achadas direto nas seis tabelas pela identidade da linha.
  - Nenhuma folha fica fora das tabelas, fora das demonstrações ou sem par na vigente.
  - Os 84 trimestres de `net_income_owners` com folha na basic, que davam releitura falsa na parte F, agora batem com a E (os que
    têm E).
- Os 22 relidos sem E:
  - 14 repetem o valor aceito: 4 `net_income_owners` (008427, 016705, 020036 e 022365), 2 da 025534 e 8 da 012572. A linha mudada do
    documento é outra.
  - 008192 4T12 `net_income_owners`: 0 → 4.481.000. A conta 3.11.01 da DFP 2012 valia 0 na v1 e 4.481.000 na v2; ela está só na basic.
  - 025135 3T22 `dda_estimated`: 44.967.000 → 40.785.000. A DVA 7.04.01 do semestre muda de −87.606.000 (ITR 2T22 v2) para
    −91.788.000 (v4).
  - 015539 4T18 capex, em 6 trimestres de 6 células: **errado**, ver F2.4.
- Células com todos os trimestres relidos: **741 de 742** (488 de 489 na base). A que falta é a 017450 2014-03 `capex_ttm`.
  - Das 719 que têm soma E, a soma relida é igual em todas as 719.
  - Soma relida contra a barrada (740 com barrada ≠ 0): mediana 5,9%, p90 126%, 387 acima de 5% e 138 iguais.
  - As maiores diferenças estão em células cuja soma barrada é quase zero, como 019330 2013 (de +0,3 mi para +506,6 mi, igual à E).
- "Todos os trimestres relidos" quer dizer só isso: `accept_key` foi simulado em 7 células (F2.4), não nas 741.

**F2.3, complemento: mistura de bases** (`f2_sinal`, `resumo_f2_3_sinal.json`, `f2_3_diferencas_um_lado.csv`)
- O defeito do 015539 (F2.4) não aparece na E nem na conferência de folhas. A linha muda de conteúdo sem mudar de código nem de nome.
- **Exposição.** Contei os trimestres relidos por uma diferença de dois documentos (`annual_minus_nine_months`, em qualquer nível) em que
  todas as linhas mudadas estão de um lado só e o documento do outro lado não tem versão posterior até o corte.
  - São **462 trimestres em 462 células, 306 delas na base**.
  - O lado mudado é o anual em 340 diferenças e os nove meses em 125.
  - Nem todos estão errados: uma correção só do ano é legítima. Mas nesses casos nada no guard separa correção de reclassificação.
- **Sinal.**
  - 83 trimestres relidos têm sinal oposto ao aceito, todos iguais à E menos os 6 do 015539.
  - 43 células têm soma relida de sinal oposto à barrada (34 na base).
  - Em variável de sinal fixo, 8 células ficam negativas (4 na base): as 6 do 015539 e 024392 2024-06 e 2024-09 `dda_dva_ttm`
    (−333,8 mi e −222,3 mi).
- **024392 4T23 `dda_dva`: o mesmo mecanismo.**
  - A DFP 2023 v2 (137197) muda a DVA 7.04.01 do ano de −2.128.516 mil para −483.365 mil. O exercício anterior também muda, de
    −2.187.283 para −683.991.
  - O ITR 3T23 vigente no corte é a v1 (131946), com nove meses de −1.576.238. A v2 (143595), com −358.526, chegou depois do corte.
  - A releitura dá −1.092.873 mil, e a E repete esse valor.
  - Na mesma base: v1, 552.278 (o valor aceito); v2, 124.839, mas só com o ITR v2, que é posterior ao corte.
- **O que cada regra barraria:**
  - (a) não reler a diferença com um lado só mudado e o outro documento sem versão posterior: 462 trimestres;
  - (b) barrar a troca de sinal em fluxo de sinal fixo: pega as 8 células, mas não a mistura que não troca o sinal;
  - (c) conferir o total da seção: não medido;
  - uma variante de (a), barrar só quando o comparativo do ano anterior também muda na versão nova, pegaria o 024392, mas não o 015539,
    cujo ano anterior não muda.

**F2.4: `accept_key` simulado** (`f2_simular`, `f2_4_simulacao.json`). A entrada é a exata da reintegração, como na F5. O controle sem a
trava reproduz a trilha em todas as células.
- 014346 2024-09 `ebit_ttm`: `selected`, **1.034.388.000**. O 4T23 é relido de 1.411.102.000 para 334.413.000, com DFP 2023 v2 (135467)
  e ITR 3T23 v2 (132797).
- 004030 2017-03 `net_income_owners_ttm`: `selected`, **−63.926.000** (não −12.427.000).
  - 2T16: −57.237.000 → 30.853.000.
  - 3T16: −137.195.000 → −98.245.000.
  - 4T16: 96.375.000 → −82.164.000.
- 002453 2017-03 `round7__ebit_ttm`: `selected`, **2.257.843.000**.
- 008192 2013-09 `net_income_owners_ttm` (nova na trava): `selected`, 7.281.000. Sem a trava eram 2.800.000.
- **015539, capex de intangível do 4T18: a releitura dá um número errado.**
  - A simulação entrega `selected` com 4T18 = −2.148.915.000, contra +1.437.825.000 aceito. Nas células:
    - 2019-03 `capex_intangible_ttm`: −559.208.000;
    - 2019-09 `capex_intangible_ttm`: −2.146.783.000 (na base);
    - 2019-09 `capex_ttm`: −1.816.912.000 (na base).
  - O que dizem os documentos (DFC consolidada, R$ mil):
    - DFP 2018 v1 (80689, pacote RAD de 24/10, lido em memória com `f2_rad_80689`): 6.02.06 "Aquisição de intangível" = −3.587.854;
      6.02.04 imobilizado = −402.615; 6.02.05 "Concessão serviço público (Ativo financeiro)" = −152.616. A soma das linhas fecha com o
      total 6.02 (−4.372.826).
    - DFP 2018 v2 (82332, dados abertos): 6.02.06 "Aquisição de intangível" = **−1.114**. O exercício anterior (−2.984.641) e o
      imobilizado não mudam.
    - ITR 3T18 v1 (78227): 6.02.04 "Aquisição de intangível", nove meses = −2.150.029.
    - ITR 3T19 v2 (88731), coluna de 2018: intangível 9M18 = −874 e uma linha nova, 6.02.11 "Concessão serviço público (Ativo
      contratual)" = −2.215.760.
    - DFP 2019 (91020), coluna de 2018: intangível = −1.114 e ativo contratual = −3.739.356.
  - A v2 reclassificou a obra da concessão: ela saiu de "intangível" e foi para "ativo contratual" (CPC 47). O código e o nome da linha
    6.02.06 ficaram iguais, e o conteúdo mudou. A prova vem só de documentos que estão no PC: intangível mais ativo financeiro da v1
    (3.587.854 + 152.616 = 3.740.470) é igual a intangível mais ativo contratual na coluna de 2018 da DFP 2019 (1.114 + 3.739.356 =
    3.740.470). O total que a companhia investiu na concessão em 2018 não muda; só muda a linha onde ele aparece.
  - O ITR 3T18 vigente no corte não foi reapresentado. A releitura subtrai, então, um nove meses na base antiga de um anual na base nova:
    −1.114 − (−2.150.029) dá uma aquisição negativa. **O valor relido (−2.148.915.000) está errado.**
  - Na mesma base:
    - a antiga dá 4T18 = +1.437.825 mil, o valor aceito, com DFP v1 e ITR 3T18 v1;
    - a nova dá intangível = 1.114 − 874 = 240 mil, mais ativo contratual = 3.739.356 − 2.215.760 = 1.523.596 mil, só com documentos de 2019.
  - Qual dos dois vale depende de o ativo contratual da concessão contar como capex de intangível. Essa decisão é do pesquisador.
  - Os dados abertos da DFP e do ITR de 2018 não estão no PC, então não li a linha de ativo contratual da DFP 2018 v2. Ler essa linha
    exige baixar `dfp_cia_aberta_2018.zip` da CVM, o que não fiz.
  - Os controles de folha não pegam o caso: a linha existe na v2 com o mesmo nome. É preciso uma regra para a mistura de bases, igual para
    todas as companhias, por exemplo uma destas:
    - (a) não reler `annual_minus_nine_months` quando só um dos dois lados muda e o outro documento não foi reapresentado até o corte;
    - (b) barrar o trimestre relido que troca de sinal numa conta de fluxo de sinal fixo (aquisição, depreciação);
    - (c) exigir que o total da seção (6.02) da versão nova seja compatível com a soma das linhas lidas.

**F2.5: tempo de `validate_accepted_settings`** (`f2_tempo`, `resumo_f2_5.json`), com o contrato da reintegração mais o guard da F2.1.
- Primeira chamada: 1,5 ms. Com o mesmo objeto repetido: **0,17 ms**. Sem o guard são 0,14 ms, então a lista é conferida uma vez só.
  - O objeto é um só porque `_contract_parts` recebe um contrato já carregado (`_load_contract`, uma vez por chamada de `apply_contract`) e
    passa o mesmo `contract['accepted_quarters']` a todas as chaves.
- Em 19.537 chaves são 3,4 s, contra 30,3 s com a conferência a cada chamada (o comportamento de 22a3bc18, emulado limpando o cache).
- O cache tem uma posição só. Com um objeto novo a cada chamada, ou alternando dois contratos no mesmo processo, volta a 1,6 ms.

## Parte H: regra "só com prova do lado que não mudou"

A medição usa os mesmos 1.180 trimestres e as mesmas 742 células da F2, com o guard da F2.1 e as entradas da rodada4. Nada foi baixado.
- Scripts: `scripts/h_regra.py.txt` (H1 a H5), `scripts/h_trava.py.txt` (H6) e `scripts/h_controles.py.txt`. Os perfis da linhagem estão em
  `h_perfil*.py.txt`.
- Saídas: `parte_h/`. Pico de memória: 1,8 GB.

**Regra medida**, igual para todas as companhias.
- **Diferença de dois períodos:** um nó ativo da linhagem `annual_minus_nine_months`, `compatible_ytd_difference` ou
  `compatible_fiscal_ytd_difference`. Todos têm pesos [1, −1], e cada lado é uma folha `reported`.
- **Só conta o caminho ativo**, como em `_walk`: pesos diferentes de zero e as seleções `reported`/`selected`. Os 151
  `reported_checked_against_difference` [1, 0] contam como folha isolada.
- **Um lado muda** quando uma linha dele está nas linhas mudadas da releitura F2.3 e o seu valor na versão vigente no corte é diferente do
  aceito.
  - O `used` de `_row` também inclui a linha cuja versão vigente repete o valor aceito (a mudança vem numa versão posterior ao corte).
  - São 4 linhas, todas do 4T18 da 015423 (`cfo`, `round7__cfo`, `profit_before_tax` e `income_tax`, célula 2019-03). Elas não contam como
    mudadas: os 4 trimestres passam de "dois lados" para "um lado só, nove meses".
- **Prova:** uma linha da mesma companhia, demonstração, consolidado, janela (início e fim) e conta, em qualquer documento: outro documento
  ou versão posterior do próprio.
  - Ela tem de estar disponível e ter sido entregue **depois** da versão vigente do lado que mudou e **até o corte, inclusive**.
  - Vale a mais recente.
- **"Mesma conta" é a seção do código (os dois primeiros níveis, como 6.02) mais o nome normalizado, não o código.**
  - O código das subcontas da DFC muda de um documento para outro. Na 015539, a aquisição de intangível é a 6.02.04 no ITR 3T18 e a 6.02.06
    no ITR 3T19, e no ITR 3T19 a 6.02.04 passou a ser imobilizado. Pelo código, a prova seria a linha errada.
  - O nome tem de ser único no documento.
  - Em 2 nós a prova tem código diferente do lado que não mudou: os dois do 015539.

**Controles** (`resumo_h_controles.json`)
- Com a definição da F2 (`annual_minus_nine_months` em qualquer nível, um lado só, outro documento sem versão posterior até o corte), a
  contagem reproduz os **462** trimestres.
- O valor do lado que não mudou na linhagem (`operand_status`) é igual ao `analytic_value` da tabela nos 521 nós de um lado só. Nenhum
  valor foi reescrito por controle.

**H1: os 1.180 trimestres** (`h1_trimestres.csv`; os nós estão em `h1_nos.csv`)
- Quando um trimestre tem mais de uma classe, vale a primeira desta ordem: não relido > H-difere > H-sem-prova > dois lados > H-igual > não
  é diferença > nada muda.
- Só 7 trimestres têm dois nós, todos de capex, e nos 7 os dois nós têm a mesma classe.

| Classe | Trimestres |
|---|---|
| Não é diferença (folha relida direto: DRE isolada do ITR, `reported_checked`) | 302 |
| Nada muda (nenhuma linha usada muda) | 223 |
| Os dois lados mudam | 136 |
| Um lado só: **H-igual** | **4** |
| Um lado só: **H-difere** | **107** |
| Um lado só: **H-sem-prova** | **406** |
| Não relido (017450, F2.3) | 2 |

Os 517 trimestres de um lado só têm 521 nós. Por lado que mudou, em nós:

| Lado que mudou | H-igual | H-difere | H-sem-prova |
|---|---|---|---|
| Anual (DFP nova − nove meses) | 4 | 100 | 242 |
| Nove meses (ITR 3T novo) | 0 | 0 | 142 |
| Acumulado (ITR k novo − ITR k−1) | 0 | 8 | 8 |
| Anterior (ITR k−1 novo) | 0 | 0 | 17 |

- **De onde vem a prova** (112 nós):
  - 111 vêm da coluna PENÚLTIMO de um ITR do ano seguinte: 103 do 3T, 4 do 2T e 4 do 1T.
  - 1 vem de uma versão posterior do próprio documento (014826, ITR 3T15 v2, coluna ÚLTIMO).
  - Nenhuma prova vem de DFP.
  - Por isso a prova da janela anual (lado dos nove meses mudado) só poderia vir da DFP do ano seguinte, e a da janela de um acumulado
    (lado anterior mudado) só do ITR do ano seguinte. Em nenhum dos 159 casos esse documento foi entregue até o corte.
- **Sem prova, por data** (409 nós):
  - 372: a linha posterior existe nas tabelas, mas foi entregue depois do corte.
  - 37: a linha foi entregue **no mesmo dia** da versão nova do lado que mudou. Se valesse "no mesmo dia ou depois", 27 desses passariam a
    H-difere e 10 a H-igual.
    - Padrão: a versão nova da DFP do ano anterior entregue junto com o ITR 3T. Exemplos: 014826, DFP 2019 v3, em 2020-10-28; 021490, DFP
      2011 v2, em 2012-11-13. Os 4 da 015423 também estão aqui.
  - Nenhum nó fica sem linha posterior.
- **H-difere não é arredondamento.**
  - Nenhum dos 108 nós fica dentro da tolerância de 4.000 da linhagem.
  - A diferença relativa do lado tem mediana de 24%; 14 nós ficam abaixo de 1%.

**H2: células**

| | Células | Na base |
|---|---|---|
| Barradas na F2 | 742 | 489 |
| Liberadas pela regra H (os trimestres fora do teste, isto é, não é diferença, nada muda e dois lados, liberados como na F2) | **235** | **164** |
| Liberadas só com H-igual ou nada muda | 125 | 85 |
| Barradas pela regra H | **507** | **325** |

- Das 741 células que a F2 relia por inteiro, **506 voltam a ficar barradas**. A 507ª é a 017450.
- Motivos das barradas: sem prova, 181; sem prova e folha isolada, 133; difere, 63; difere e folha isolada, 37. As outras combinações estão
  em `resumo_h.json` (`H2.motivo_das_barradas`).
- **Das 43 células que trocavam de sinal na F2, fica liberada 1:** 022187 2020-09 `income_tax_ttm`, na base.
  - Ali os dois lados mudam: DFP 2019 v3 e ITR 3T19 v2.
  - O 4T19 vai de −14,3 mi para +164,7 mi.
  - As duas da 015423 (`cfo_ttm` e `round7__cfo_ttm` 2019-03), que pareciam de dois lados, ficam barradas depois da correção das 4 linhas.
- **Das 8 de sinal fixo que ficavam negativas, nenhuma fica liberada:**
  - 015539, as seis: sem prova em 2019-03 e 2019-06, difere em 2019-09;
  - 024392 2024-06: sem prova;
  - 024392 2024-09: difere.

**H3: casos-âncora** (`resumo_h.json`, `H3`)

- **015539, capex de intangível do 4T18. Barrado nas 6 células.**
  - Mudou o lado anual: DFP 2018 v2 (82332), entregue em 2019-04-23.
  - Lado que não mudou: nove meses do ITR 3T18 v1 (78227), 6.02.04 "Aquisição de intangível", −2.150.029 mil.
  - Células 2019-03 (corte 2019-04-24) e 2019-06 (corte 2019-07-24): sem prova.
  - Células 2019-09 (corte 2019-10-21): **difere**. O ITR 3T19 v2 (88731), entregue no dia do corte, traz o 9M18 de "Aquisição de
    intangível" na **6.02.06: −874 mil**.
  - Em H', o 4T18 dá:
    - `capex_intangible`: **240 mil** (1.114 − 874, o valor da F2.4 "na base nova" só com intangível);
    - `capex`: 78,5 mi.
  - O ativo contratual (6.02.11) não entra, porque H' só troca a linha do lado que não mudou.

- **024392, `dda_dva` do 4T23. Barrado.**
  - Mudou o lado anual: DFP 2023 v2 (137197), entregue em 2024-05-13.
  - Lado que não mudou: ITR 3T23 v1 (131946), DVA 7.04.01 dos nove meses, −1.576.238 mil.
  - Células 2024-03 e 2024-06: sem prova.
  - Célula 2024-09 (corte 2024-11-12): **difere**. O ITR 3T24 v1 (142969), entregue em 2024-11-12, traz −358.526 mil.
  - Em H', o 4T23 dá 124.839 mil (o "v2" da F2.3), e a soma de 2024-09 fica em 995,4 mi. A barrada era 1.422,8 mi e a relida, −222,3 mi.

- **014346, `ebit` do 4T23, célula 2024-09 (corte 2024-11-13). Barrado, H-difere: confirmado.**
  - **Mudou o lado anual**: DFP 2023 v1 → v2 (135467), entregue em 2024-04-03.
  - Lado que não mudou: ITR 3T23 **v2** (132797), nove meses, conta 3.05, 742.276 mil. Foi entregue em 2023-11-24, **antes** da DFP v2.
  - Prova: ITR 3T24 v1 (143159), entregue em 2024-11-13, o dia do corte. O 9M23 dele é **585.473 mil**, diferente.
  - Em H', o 4T23 dá 491.216 mil (igual à camada 2 da D), e a soma fica em 1.191.191 mil. A relida era 1.034.388 mil.
  - O mesmo vale para o `round7__ebit_ttm`.

- **004030, `net_income_owners` do 2T16: o trimestre vale**, porque é a DRE isolada do ITR 2T16 v3 (não é diferença).
  - **A célula 2017-03 fica barrada mesmo assim**, pelo 4T16. Nele mudou o lado dos nove meses: ITR 3T16 v2, entregue em 2017-10-30.
  - A DFP 2016 v1 não tem prova até o corte (2017-12-26).
  - A célula 2017-06 fica barrada pelo mesmo motivo.

- **002453, `round7__ebit_ttm` 2017-03. Barrada.**
  - 2T16 e 3T16 valem: são isolados da DRE.
  - 4T16: mudou o lado dos nove meses (ITR 3T16 v2, entregue em 2017-04-29), e a DFP 2016 v1 não tem prova até o corte (2017-05-15).
  - A F2.4 simulava essa célula como `selected`, com 2.257.843.000. Pela regra H, ela não sai.

**H4: variante H'.** Em H-difere, o trimestre fica relido + peso do caminho × peso do lado × (linha posterior − lado que não mudou). Assim os
dois lados ficam na apresentação nova. H-sem-prova continua barrado.
- **Voltam 104 células (65 na base)**: as que tinham, entre os barrados, só H-difere. Com H', o total liberado é 339 (229 na base).
- Diferença contra a soma barrada nessas 104: mediana 10,9%, p90 290%, 70 acima de 5% e nenhuma igual.
- Trocam de sinal 7 (5 na base):

| Célula | Barrada | H' | Prova |
|---|---|---|---|
| 006815 2015-09 `net_income_total` e `net_income_owners` | 4,9 mi | −20,7 mi | ITR 3T15 (52608): 9M14 = −47.591 mil, contra −47.663 |
| 015369 2021-09 `income_tax` (fora da base) | 3,1 mi | −3,6 mi | ITR 3T21 v2 (110099): 9M20 = 56.207 mil, contra 31.088 |
| 019330 2013-09 `profit_before_tax` | −37,5 mi | 491,0 mi | ITR 3T13 (32441): 9M12 = −27.181 mil, contra −5.023 |
| 019330 2013-09 `net_income_total` | −6,9 mi | 513,2 mi | ITR 3T13 (32441): 9M12 = −12.943 mil, contra 828 |
| 020907 2013-09 `cfo` e `round7__cfo` | −1,4 mi | 50,8 mi | ITR 3T13 (32618): 9M12 = −2.273 mil, contra 43.434 |

- A lista inteira, com a soma relida e a H', está em `resumo_h.json` (`H4.lista`).

**H5: células liberadas pela regra H (235; 164 na base)**
- Diferença contra a soma barrada (234 com barrada ≠ 0): mediana 0%, p90 44,5%, máximo 4,9 vezes, 71 acima de 5% e 123 iguais.
- Na base: mediana 0%, p90 36,9%, 50 acima de 5% e 87 iguais.
- Troca de sinal **1**: 022187 2020-09 `income_tax`, na base. Os documentos são a DFP 2019 v3 (96590) e o ITR 3T19 v2 (98011).
  - É de dois lados mudados, que a regra H não testa. Para barrá-la seria preciso outra regra, por exemplo exigir prova dos dois lados.

**H6: o que a trava precisaria gravar** (`resumo_h6.json`)
- O preparo não conhece os cortes. Para cada linha que pode ser o lado que não mudou, ele teria de gravar a lista datada das linhas
  posteriores da mesma conta (seção e nome) e janela: `canonical_id -> [[data de entrega, valor, canonical_id], ...]`.
- O motor filtra na hora: depois da versão vigente do lado que mudou e até o corte.
- O preparo tem de aplicar a regra de "mesma conta" (seção e nome, nome único no documento).

| Conjunto | Linhas do lado que não mudou | Linhas posteriores | Documentos | JSON compacto |
|---|---|---|---|---|
| Mínimo: as linhas destes 521 nós (o que as 742 células usam) | 209 | 376 | 64 | 49.772 bytes |
| Intermediário: linhas ÚLTIMO dos documentos parceiros (mesma companhia e exercício de um dos 408 documentos da trava), só nas contas que mudam no guard | 18.496 | 35.031 | 1.191 | 4.548.031 bytes |
| Geral: todas as linhas de fluxo ÚLTIMO dos documentos parceiros | 47.396 | 85.180 | 1.289 | 11.135.534 bytes |

- As 209 linhas do mínimo estão nos dois conjuntos maiores.
- O guard da F2.1 tem 2.006.257 bytes. Com o intermediário, ficaria com cerca de 6,5 MB.
- O mínimo exige que o preparo receba a trilha, isto é, as linhagens dos trimestres aceitos.

**Escolhas que a definição deixou abertas**, que tomei e que mudam os números:
1. "Mesma conta" = seção do código mais nome, e não o código.
2. "Depois" é estrito: os 37 nós do mesmo dia ficam sem prova.
3. Os trimestres fora do teste (não é diferença, nada muda, dois lados) ficam liberados. Daí a distância entre 235 e 125.

## Parte I: o ITR seguinte desempata o acumulado contraditado (PR 20, `claude/acumulado-contraditado-20261209`, e67009f)

O relatório completo está em `parte_i/LEIA_ME.md`, e os scripts em `scripts/i*.py.txt`.

- **Lista.** São 10 linhas, como esperado. Nenhum veredito do ITR seguinte contraria o documento.
  - A 004448 dá `accumulated_wrong` e a 008893 dá `quarter_alone_wrong`. A 010472 e a 025453 dão `inconclusive`.
  - A 020036 e a 003077 são do 3º trimestre do exercício e não têm ITR seguinte, então ficam barradas para sempre. Nas duas, o comparativo
    do ano seguinte prova que o acumulado está errado.
- **Custo.** A trava tem 3.255 bytes e acrescenta 3.948 bytes ao contrato gravado com `indent=1` (3.292 em JSON compacto). O passo 1 leva 1,7 s e chega a 1,1 GB.
- **Efeito no PIT, com o contrato da rodada4.**
  - O controle reproduz a trilha: 0 diferenças.
  - 23 células TTM ficam marcadas e 14 valores saem: 6 certos, 5 errados e 3 sem prova.
  - Nenhuma célula é preenchida pela rota do acumulado confirmada.
- **Defeitos.**
  1. **D1:** o mesmo número errado aparece como comparativo do ano seguinte, com outro canonical_id, e a trava não o pega. Na visão
     reapresentada a trava não muda nenhum valor. No PIT, com as regras do branch, a 004448 em 2026-06 fica com −9,50 bi.
  2. **D2:** quando a rota do acumulado é limpa e só a soma lê a linha barrada, a célula fica vazia. São 4 células, e com a rota da DRE mudam
     mais 44 linhas TTM, das quais 34 perdem o valor.
  3. **D3:** no 3º trimestre do exercício, a contradição nunca é desempatada.
  4. **D4:** fora da regra, o 1T26 da 004448 está com o sinal trocado.

## Parte I2: reconferência do PR 20 depois da correção de D1 e D2 (e0a065e)

O relatório completo está em `parte_i2/LEIA_ME.md`, e os scripts em `scripts/i2_*.py.txt`.

- **D1 corrigido.** As 17 linhas repetidas que a trava passou a levar são exatamente os 17 gêmeos da parte I. Nenhuma linha entra sem dever.
  - A 004448 em 2026-06 deixa de receber −9,5 bi. Fica com a soma, −2.806.451, que também está errada (D4).
  - Na reapresentada, a 004448 em 2025-06 volta ao valor certo, −4.327.487.
- **D2 corrigido só em parte.** A 020036 em 2022-09 e 2022-12 é preenchida pela rota nova, com o valor certo. A 008893 (2023-09 e 2024-03, e
  2023-06 na reapresentada) continua vazia.
  - Causa: `_hard_evidence` acha, dentro da soma barrada, a derivação rejeitada do trimestre, e isso vira o alerta
    `existing_ttm_scope_or_conflict_requires_resolution`, que o ramo novo exige ausente.
  - Das 44 linhas da cascata da DRE, 14 ainda perdem valor (6 não nulas) no PIT. Na reapresentada, que agora a trava alcança, a 008893
    perde 24 TTM (12 não nulas) que estavam certas com as regras do branch.
- **Linha refeita.** Três vereditos `accumulated_wrong`, todos de acordo com o documento: 020036 em 09/05/2023, 003077 em 14/11/2023 e 019739
  em 11/08/2025. Nenhum vira o veredito do ITR seguinte.
  - No PIT, `true` e `false` dão os mesmos valores. Na reapresentada, `false` derruba 3 valores certos da 003077 pela rota da DRE.
- **Custo.** O preparo leva 2,2 s, com pico de 1,15 GB. A trava tem 5.119 bytes (6.245 a mais no contrato com `indent=1`).

## Parte J: conferência do PR 21, "só com prova do lado que não mudou" (1c605f8)

O relatório completo está em `parte_j/LEIA_ME.md`, e os scripts em `scripts/j*.py.txt`.

- **O motor reproduz a medição H sem nenhuma divergência.**
  - Trimestres: 4 H-igual, 107 H-difere e 406 H-sem-prova, um a um.
  - Células: 235 liberadas (164 na base) e 507 barradas, célula a célula.
  - As 112 provas são as mesmas da H em data, valor e documento.
  - Nenhuma célula liberada usa trimestre que a regra H barra.
  - A comparação de células é recomposta a partir do `reread`, como na H. De ponta a ponta (`apply_contract`) conferi as 63 células das 4
    companhias dos casos-âncora, e todas batem.
- **Os quatro casos-âncora dão o esperado.** 015539 e 024392 ficam barradas, 014346 fica barrada por diferir, e 022187 é liberada com 142.285 mil.
- **Custo.**
  - A trava vai de 2,0 MB para 11,8 MB, e o contrato com `indent=1` passa de 2,96 MB para 16,25 MB.
  - `of` tem 37.850 linhas, em 28.607 listas.
  - O preparo leva 4,2 s, com pico de 2,1 GB.
  - Na execução, o custo por linha sobe no máximo 7%.

## Parte I3: checagem final do PR 20 (138b270)

O relatório completo está em `parte_i3/LEIA_ME.md`, e os scripts em `scripts/i3_*.py.txt`.

- **D2' resolvido.** A 008893 recebe pela rota do acumulado −274.311 (reapresentada 2023-06), −260.120 (2023-09) e −276.408 (2024-03), nas duas
  visões, e os valores batem com o documento. O PIT 2023-06 fica vazio pela regra.
- **A cascata da DRE não perde mais nada.** As 44 células da parte I (PIT) e as 24 TTM da 008893 (reapresentada) ficam iguais ao C.
- **Regressão.** As outras seis companhias dão o mesmo resultado da I2. Só a 010472, na reapresentada, muda: o LAIR de 2015-09 e 2016-03 é
  preenchido pela rota do acumulado (−64.335 e −184.764, iguais ao C) com veredito `inconclusive`. Nenhum é provado errado, mas os dois entram sem prova;
  isso fica como decisão de regra.
- **A→Bt, células marcadas.** No PIT são 10 retiradas (6 certas, 1 errada, 3 sem prova) e 4 trocadas, todas de errado para certo, que são as 4
  preenchidas pela rota do acumulado. Na reapresentada são 1 retirada (sem prova) e 5 trocadas (3 de errado para certo, 2 sem prova), que são as 5
  preenchidas.
- **Controles.** O A bate com a trilha, A e C não mudam entre os commits, e o e0a065e refeito reproduz a I2 linha a linha. O pico de memória foi de
  2,6 GB.

## Parte O: as linhas que a trava da liquidez ainda segura (master 3d3fce3)

O relatório completo está em `parte_o/LEIA_ME.md`, e os scripts em `scripts/o_*.py.txt`. Feito no PC em 09/12/2026, só leitura.

- Com o motor atual a trava segura 136 linhas de 30 companhias (56 altas e 80 quedas na 2.24 bruta; 56 e 77 na v15.3).
- 20 linhas o documento desmente (quantidade errada), 59 têm a mesma base por ação provada (proposta em `parte_o/proposta_liquidez_conferida_o.json`)
  e 57 continuam sem prova; 54 documentos do RAD resolveriam a maior parte delas.
- Com as 59, a trava fica com 41 altas e 34 quedas na v15.3 (41 e 36 na 2.24 bruta). Pico de memória: 1,36 GB.
