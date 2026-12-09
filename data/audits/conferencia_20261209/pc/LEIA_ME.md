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
