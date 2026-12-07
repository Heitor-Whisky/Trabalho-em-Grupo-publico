# FF3 2.24: safra com documentos e preços até 30/11/2026, e o mês novo da capitalização

Rodada de 07/12/2026 no PC do pesquisador. A versão 2.24 do FF3 (`Trabalho Fama 3 Fatores/ff3_v2_24`, fora deste repositório) é a cópia da 2.23 com os insumos cortados em 30/11/2026 e uma camada de dados própria. A contemporânea da 2.24 foi passada ao `python -m marketdata atualizar capitalizacao` como base do mês novo; nada foi registrado em `data/live`. A 2.23, a `ff3_v2` e as versões antigas só foram lidas.

Os parquets não estão aqui (ficam na pasta da 2.24 e em `C:/motor_execucoes/capitalizacao_mes_novo_fasa_20261207`); os sha256 estão em `manifest.json`.

## O que foi feito

1. **Insumos até 30/11/2026** (`registro_corte.json`, sha256 de cada arquivo de origem e destino): ITR/DFP da safra de 07/12/2026 cortados pela data de recebimento (saíram 6 versões do ITR 2026 entregues de 01 a 04/12), FRE de `C:/motor_execucoes/fre_capital_20261207` cortado (saíram 56 versões entregues de 01 a 04/12), COTAHIST 2026 até o pregão de 30/11/2026, eventos B3 de out/2026 restaurados do git mais a coleta de 07/12/2026 cortada em 30/11, insumos apagados na limpeza de 24/10/2026 restaurados do git (446/446 sha256 iguais ao manifest). Os insumos ficam em `ff3_v2_24/insumos_corte_20261130` (cópia byte a byte de `C:/motor_execucoes/ff3_v2_24_insumos_20261207`, 1.579 arquivos), porque a e00 inventaria os insumos pelo caminho relativo à pasta do Mestrado.
2. **Camada de dados própria** (`ff3_v2_24/camada_dados`, cópia de `ff3_v2/scripts`), com 31 desempates de ordem (decisão "Corrigir e fixar desempates").
3. **Linha UTF-8 do COTAHIST 2026 regravada em latin1** na cópia cortada (decisão "Regravar a linha em latin1").
4. **D52 aceita FRE como documento confirmador** (decisão "Qualquer documento, FRE incluso").
5. **e15 lê da 2.23 a coluna `disponibilidade_temporal`** no lugar de `disponibilidade_historica` (erro só de leitura do relatório, sem efeito em número).
6. `run_all.py` completo, pytest, conferências, mês novo.
7. **Grupamento da FASA pela B3** (decisão de 07/12/2026: eventos da B3 com razão exata entram pelo caminho normal): coletas complementares da B3, a linha do evento nos insumos cortados, a 2.24 de novo do zero e o mês novo refeito (seção própria abaixo). Nenhum código mudou.

Cada mudança de código, com antes, depois e motivo, e o diff exato contra a origem: `MUDANCAS_V2_24.md`.

## Tempos e resultado da rodada

| etapa | resultado | tempo |
|---|---|---|
| `run_all.py` do zero (e00 a e14b, 3 variantes, eT4, eT1, eT2, eA9, eB6, eE1, e10 a e14b) | 121 passos com código 0; o e15 saiu com código 1 (coluna da 2.22, ver item 5) | 11:41 a 12:16 (BRT), soma dos passos 1.997 s |
| `run_all.py e15_relatorio` (e15, eP1, e98, e99) | 4 passos com código 0 | 67 s |
| `pytest -q tests` da 2.24 | 33 passaram | 1 s |
| `marketdata atualizar capitalizacao mes_novo_20261207` | código 0 | 3 s |
| camada refeita 2 vezes com o evento da FASA | sha256 iguais nas 2; só a FASA muda | 13 s cada |
| `run_all.py` do zero com o evento da FASA | 125 passos com código 0, e15 incluído | 12:58 a 13:28 (BRT) |
| `pytest -q tests` da 2.24, depois dela | 33 passaram | 1 s |
| `marketdata atualizar capitalizacao mes_novo_fasa_20261207` | código 0 | 3 s |

Logs: `run_all.log`, `run_all_retomada_e15.log`, `pytest_v224.log`, `mes_novo.log`; da rodada com o evento da FASA, `run_all_fasa.log`, `pytest_v224_fasa.log`, `mes_novo_fasa.log`. O e10 (validações independentes) atendeu a todos os requisitos obrigatórios, H27 incluído. Tentativas anteriores, movidas sem apagar: `C:/motor_execucoes/ff3_v2_24_tentativa_eB2_20261207` (parou no eB2 pela linha UTF-8) e `C:/motor_execucoes/ff3_v2_24_rodada_antes_fre_20261207` (parou no e10, H27, antes da mudança da D52; é o "antes" da comparação da D52).

## Desempates de ordem e estabilidade da camada

O passo v2_06 da camada saía diferente a cada rodada com os mesmos insumos (cerca de 75 mil linhas diárias de tesouraria): o casamento por data (`join_asof`) da tesouraria supõe as posições em ordem de data e o `unique()` anterior as embaralhava, então uma posição podia ser corrigida por um evento posterior a ela (AALR3: tesouraria de 2017 a 2024 dividida por 1,288, a razão de um evento de 27/03/2025). As 31 trocas (`trocas_de_ordem.json`: arquivo, linha, antes, depois, motivo) são 15 no `v2_06_acoes.py`, 8 no `v2_07_montar.py`, 7 no `v2_05_eventos.py` e 1 no `v2_01_universo.py`. O padrão é `sort(pl.all())` seguido da ordenação original com `maintain_order=True` e `unique(..., maintain_order=True)`: o empate passa a ser resolvido pela ordem de todas as colunas; a regra não muda.

Rodadas da camada corrigida: 5 construções (3 em cópias de rascunho, 1 na pasta, 1 depois da mudança do caminho dos insumos), os 30 parquets com sha256 iguais nas 5 (`camada_sha256.txt`, conferido de novo contra a pasta no fim). Entre os dois `run_all` completos da 2.24 (antes e depois da mudança da D52, que não vale na contemporânea), todos os 156 parquets da contemporânea têm o mesmo conteúdo; 17 diferem só na ordem física das linhas, e o `capitalizacao_documental.parquet` da contemporânea é igual byte a byte.

## Camada corrigida contra a de outubro (`ff3_v2/dados`, até 01/10/2026)

Controle: a camada corrigida rodada sobre os insumos de outubro (cotações e CVM antigos, FRE V1 2010-2017 mais o FRE novo 2018+, que é o que existe, e sem eventos novos). "Sorteio" é outubro contra o controle (efeito dos desempates, com o FRE 2018+ e o cadastro, que não existem mais na forma de outubro); "documentos novos" é o controle contra a 2.24. Diferença relativa até 1e-9 conta como igual. Linhas diárias de `base_diaria` até 01/10/2026 e linhas de `mktcap_mensal` até 2026-09 (`efeitos_camada_outubro.json`):

| comparação | emitidas | tesouraria | circulação | fator de ajuste | mktcap total |
|---|---|---|---|---|---|
| outubro x controle (sorteio) | 176 linhas, 5 cias | 64.474 linhas, 121 cias | 68.329 linhas, 125 cias | 0 | 3.463 meses, 138 cias |
| controle x 2.24 (documentos e preços novos) | 62 linhas, 23 cias | 180 linhas, 84 cias | 216 linhas, 95 cias | 14.392 linhas, 4 cias (grupamentos novos, ajuste para trás) | 100 meses, 95 cias |
| outubro x 2.24 (total) | 238 linhas, 27 cias | 64.654 linhas, 166 cias | 68.544 linhas, 178 cias | 14.392 linhas, 4 cias | 3.563 meses, 191 cias |

## D52 com FRE: o que mudou contra a rodada anterior da 2.24

`classificacoes_que_mudaram_d52_fre.csv`, `capitalizacao_mensal_que_mudou_d52_fre.csv`, `resumo_d52_fre.json`. 4 classificações de documento na saída principal (3 na retrospectiva sem coleta ENET; 0 na contemporânea e na só documentadas, onde a D52 não vale):

- BR_CVM_019100 (Contax) ON, ITR 162726 (3T26): `sem_evento_no_intervalo` para `pre_evento_capa_defasada`, confirmado pelo FRE 162185 (8.013.000 = 26.710.356 x 0,3). É o caso que reprovava o H27.
- BR_CVM_025879 ON, ITR 147939 (1T25): passa a `pre_evento_capa_defasada`, confirmado pelo FRE 148114 (77.334.806); o ITR e o FRE 148114 deixam de ser descartados por inconsistência.
- BR_CVM_022055 ON, ITR 139652 (1T24): deixa de ser `pre_evento_capa_defasada`, porque o documento seguinte agora é o FRE 138004, que também traz a quantidade de antes do evento; o ITR segue descartado por inconsistência, antes e depois.

Nenhum valor de capitalização mudou (emitidas, circulação e valor de mercado iguais em todas as saídas). Mudaram rótulos em 12 linhas-mês de 2 companhias: marcas de reconciliação de BR_CVM_019100 em 08 a 11/2026 e a âncora de BR_CVM_025879 em 05 e 06/2025 (DFP 146079 para FRE 148114, mesma quantidade), o que também tira essas duas linhas de "depende de evidência posterior" e muda a âncora de junho de 2025 na classificação da carteira (mesma carteira). Data de entrega: a D52 sempre usou o documento seguinte sem olhar quando ele foi entregue, por isso só vale nas execuções retrospectivas, a base fica em `BASES_EVIDENCIA_POSTERIOR` e o H29 confere que a contemporânea não a usa; a mudança só amplia o tipo do documento confirmador.

## Grupamento da FASA pela B3

A coleta de eventos da B3 de 07/12 (`data/research/eventos_b3_20261207`) monta a lista de códigos a partir da série de referência da formação v17 (`marketdata/live/market_sources.py`, linhas 33, 45-57 e 144-159). A FASA (BR_CVM_015423) foi consultada só pelo código antigo ATOM (suplemento vazio), e 7 códigos negociados em 2026 ficaram de fora: FICT e FASA (a própria FASA), EQMA, MRSA, PASS e OBTC (na amostra, com linha em 2026-10 e 11), RIOS e EGGY (sem linha em 2026-10 e 11). A correção da lista fica para um PR do coordenador; `market_sources.py` não mudou.

Coletas complementares de 07/12, com o coletor do projeto, em pastas novas, lidas com `python -I` (manifest e pedido copiados aqui: `coleta_b3_fasa_20261207_*.json`, `coleta_b3_faltantes_20261207_*.json`):
- `data/research/eventos_b3_fasa_20261207` (código FASA, 2 consultas): GRUPAMENTO, fator 0,02702702702 (1/37), aprovado em 20/10/2026, último dia com 19/11/2026, ISIN BRFASAACNOR6. O cadastro da B3 traz 1.185.465 ON, que é 43.862.205 / 37 exato. A razão pelo preço (0,22 em 19/11, 6,51 em 24/11, 1/29,6) erraria em cerca de 23%.
- `data/research/eventos_b3_faltantes_20261207` (os 7 códigos, 14 consultas): nenhum evento de ações; o suplemento de FICT veio vazio.

Entrada nos insumos, sem mudar código: a linha da FASA foi acrescentada a `ff3_v2_24/insumos_corte_20261130/eventos_b3_20261207_cortado/eventos_acoes.parquet` (755 para 756 linhas; sha256 `9c488b66…` para `03af5688…`), que a camada já lê (`camada_dados/scripts/comum.py`, `EVENTOS_B`). O arquivo anterior ficou em `C:/motor_execucoes/ff3_v2_24_insumos_20261207/eventos_b3_antes_complemento`; o `registro_corte.json` da pasta (copiado aqui como `registro_corte_eventos_b3.json`) registra as coletas, os sha256 e a linha. A quantidade atual da B3 da FASA continua sendo a do suplemento de 24/10 (43.862.205 ON); a camada já a marca como `defasagem_de_base_ignorada` em `conferencia_ancoras`.

O que mudou contra a rodada anterior da 2.24 (movida, sem apagar, para `C:/motor_execucoes/ff3_v2_24_rodada_antes_fasa_20261207`):
- Camada (`camada_sha256.txt`, agora a da rodada com o evento; refeita 2 vezes, sha256 iguais): 6 dos 30 parquets, todos só na FASA: o evento (data ex 23/11/2026) em `eventos` e `eventos_aplicados`, a quantidade de 23/11 em diante em `acoes_diarias` e `base_diaria`, as conferências de âncora e o mktcap de 2026-11 (R$ 6,82 mi).
- Capitalização (`capitalizacao_mensal_que_mudou_fasa_b3.csv`, `resumo_fasa_b3.json`): 1 linha em cada uma das 4 saídas, a mensal da FASA em 2026-11: 1.185.465 ações (1.185.464,9997, pela razão 0,02702702702), R$ 6.816.424 (antes R$ 252.207.679), `n_eventos_ON` 1. Nenhuma classificação de documento mudou (`classificacoes_que_mudaram_fasa_b3.csv` vazio). Linhas e colunas iguais (64.715 x 155).
- Retorno: o de novembro da FASA, antes nulo (`evento_acoes_comprovado_sem_razao`, falha de dado), passa a -46,4% (R$ 0,29 para R$ 5,75 / 37); a lista de marcas B/G sem razão (`marca_x_revisao`) cai de 5 para 4 dias.
- Por esse retorno, só em 2026-11: o retorno da carteira S/L (as linhas de `correcoes_capitalizacao_v224` de outubro dessa carteira mudam só em `ret_carteira`, 0,086199 para 0,085694), as carteiras mensais e os fatores (principal: SMB de 0,0084 para 0,0082 e HML de -0,0452 para -0,0449 ponderados por valor; SMB de -0,0896 para -0,0998 e HML de 0,0677 para 0,0829 com pesos iguais; sem filtro e série retrospectiva na mesma direção), e as tabelas que os repetem. Nenhum mês antes de 2026-11 mudou.
- e10: todos os requisitos obrigatórios atendidos (193 atendidos, 26 informativos, 3 sem casos testáveis); 14 contagens mudam em 1 (o evento novo).

## Conferência da contemporânea

`ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet`: 64.715 linhas (2.23: 64.391); 155 colunas, na mesma ordem da 2.23; 2026-10 com d = 30/10/2026 (281 linhas) e 2026-11 com d = 30/11/2026 (279 linhas); sha256 `b838dab897ee95d563b5e11b02f5dc62652035cf7b8ad896f619840979c20b97` (sha256 dos dados pelo marketdata: `dbbb6c9c7130815bb7330e2f541a4469567de0466c242dfc58ce933df2901f66`), com o evento da FASA. Antes dele: `6810f121…883a` (dados `b0e81532…`).

Árvore .py da 2.24 (sha256 de cada .py, ordenado pelo caminho relativo com "/", e o sha256 da lista "sha  caminho\n"): `scripts` e `camada_dados/scripts`, 71 arquivos, `41eddc7c10e09175f3c55f43136c57e323cfa476ae509968a5a1afdc4e6a74bc` (`sha256_py_scripts_e_camada.txt`); a pasta inteira, 259 arquivos (inclui `fontes` e os insumos restaurados), `75df75d7a64e8b69ee3504a45208ddbca11be2083f1447c24c6ffb270e1fbefc` (`sha256_py_arvore_toda.txt`).

## Mês novo (`mes_novo_fasa_20261207`, sem registrar nada)

Comando: `python -m marketdata atualizar capitalizacao mes_novo_fasa_20261207 --base-capitalizacao <contemporânea da 2.24> --anterior data/research/ff3_capitalizacao_unica_20261203/capitalizacao_documental_contemporanea.parquet --regras data/live/capitalizacao --mes-cobertura 2026-11 --fre-capital C:/motor_execucoes/fre_capital_20261207 --patrimonio rodada4_base --saida C:/motor_execucoes/capitalizacao_mes_novo_fasa_20261207`, no código de `aff15403`, sobre a contemporânea com o evento da FASA. Nenhuma trava parou a execução. Manifest da execução: `manifest_mes_novo.json`. A execução anterior (`C:/motor_execucoes/capitalizacao_mes_novo_20261207`, sem o evento) fica guardada: contra ela muda só a linha da FASA em 2026-11 (R$ 252.207.679 para R$ 6.816.424) e a linha dela no teste C; diferenças no passado, correções, casos para curadoria, cobertura e `log_marca.csv` são iguais byte a byte.

- Saída: 64.671 linhas, 64.111 congeladas (até 2026-09, último mês completo da vigente) e 560 novas (2026-10 e 2026-11). Parquet `c4b3405bc854a27b5162e794c1bfec42b422a96fdb71465516d2305b4c8b83d0` (dados `f1d74d0eee41c8ed5bef647db502f066d86d0fd58cc472e31a40d858ab84cc97`).
- **Diferenças no passado** (`diferencas_passado.csv`; nenhuma aplicada, conforme "Só quando a base for refeita"):
  - `valor_diferente`: 729 linhas, 88 companhias, de 2010-08 a 2026-09 (84 delas em 2026-07 a 09; 192 com um dos lados vazio; 4 em linhas com correção vigente). A base 2.24 difere da vigente pelas fontes conhecidas desta safra: desempates da camada, FRE com só a última versão na CVM, eventos e documentos novos. A causa não foi atribuída linha a linha.
  - `substituida_mes_incompleto`: 279 linhas de 2026-10 (a vigente tinha outubro incompleto, d = 01/10/2026).
  - `so_na_base_nova`: 44 linhas, 2 companhias (BR_CVM_016861 Casan, 2023-07 a 2026-09; BR_CVM_016306 Rossi, 2026-08 e 09).
  - `retirada_sem_linha_nova`: 1 linha, BR_CVM_025399 (Neogrid, registro cancelado) em 2026-10.
- **Correções do mês novo** (`correcoes_mes_novo.csv`, 4 linhas): BR_CVM_014664 (Schulz) 2026-10 e 11, `estrutural:classe_a_somar` (valor para valor); BR_CVM_021148 (Tenda) 2026-10 e 11, `estrutural:NA:pendente_triagem` (valor para vazio). Cada linha com documento e sha256.
- **Casos para curadoria** (`casos_para_curadoria.csv`, 16 linhas, 12 companhias): 3 `classe_pn_fora_do_conjunto_sem_regra` (BR_CVM_002437 10 e 11/2026; BR_CVM_004170 11/2026) e 13 `serie_diverge` (BR_CVM_009989, 016101, 019100, 020478, 023574, 024112, 025534, 025682, 027626, 027650). BR_CVM_019100 (Contax) aparece com o valor de mercado documental de R$ 6,9 e 8,1 milhões contra a série da camada em R$ 201 e 236 milhões (cerca de 29 vezes); a causa não foi examinada.
- **Cobertura** (`cobertura.json`): 2026-11 com 279 companhias contra 281 em 2026-10; somem BR_CVM_009989 (Refinaria de Manguinhos, registro suspenso) e BR_CVM_011312 (Oi).

## Limites

- Insumos apagados na limpeza de 24/10/2026 (E08, E19, censo 486, candidatos v11.1, decisões de retorno, eventos B3 de out/2026) foram restaurados do git do projeto; o cadastro de 04/10/2026, fora do git, foi substituído pelo retrato de 24/11/2026 (5 situações e o cancelamento de RDNI3 em 11/11 diferem); o cadastro da v1 (`ticker_na_v1`) saiu de `ff3_v2/dados/cadastro.parquet`.
- IPE: o mesmo da 2.23 (até 06/10/2026); comunicados de out-nov ficam de fora.
- Suplementos da B3 (quantidade atual): o retrato de 07/12/2026 não tem data para cortar.
- FRE: a CVM guarda só a última versão de cada FRE; as versões que a 2.23 leu e foram substituídas não existem mais (o caso do H27 vem daí: o FRE 159445 de 08/07/2026 que a 2.23 usava foi substituído).
- Removidos pelo corte: 6 documentos ITR 2026 e 56 versões de FRE 2026 entregues de 01 a 04/12/2026.
- **FASA (BR_CVM_015423):** resolvido pelo evento da B3 (seção "Grupamento da FASA pela B3"). Quando sair o documento da companhia com a quantidade nova, ele vira âncora e o evento, anterior a ela, deixa de valer.
- **Eventos da B3 de 2026 só foram conferidos para os códigos da série da v17 mais os 8 da coleta complementar**; a lista de códigos da coleta fica para o PR do coordenador.
- Demais limites herdados da 2.23 continuam como na 2.23.
- O `marketdata` usado no mês novo é o de `aff15403`; o parser do COTAHIST mudou desde a 2.23 e exige linhas de 245 caracteres, o que parou o eB2 na linha UTF-8 (regravada em latin1 só na cópia; o zip da B3 em `data/research/cotahist_b3_20261207` continua com sha256 `3a15b9bb…`).
- O pacote da 2.24 é `ff3_v3_11`, pasta nova (o eP1 espelha o pacote numa pasta própria e a e00 trata o `ff3_v3_10` como congelado).
- O texto fixo do `RELATORIO_V2_24.md` gerado pelo e15 ainda descreve as declarações D65-D70 da 2.23; as tabelas de transição comparam a 2.23 com a 2.24. O resumo da 2.24 é este arquivo.
- A e00 registra 1 caminho sem acesso: `data/exports/mestrado_didatico_v11_1_20261004`, apagado antes desta rodada (o mesmo na tentativa anterior); não é insumo de nenhum passo que rodou.
- Os insumos foram realocados para dentro da pasta da versão depois da primeira tentativa (e00); a camada refeita com o caminho novo saiu idêntica.
