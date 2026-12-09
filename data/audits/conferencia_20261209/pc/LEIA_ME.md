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
