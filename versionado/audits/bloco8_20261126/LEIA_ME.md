# Bloco 8: mercado e base viva

O plano está em [PLANO_ATUALIZACAO.md](../../../docs/pesquisa/PLANO_ATUALIZACAO.md) e foi dividido em sub-etapas em 26/11/2026.

**Decisões do pesquisador (26/11/2026):**
- **Calendário:** agora a cadeia vai até a base viva com os sinais de 30/09/2026. Em janeiro de 2027 entram o retorno de 30/09 e os sinais de 31/12, com o ITR do 3T26.
- **Capitalização:** passa a ser construída neste repositório, pela regra do FF3 v2.23, com as correções curadas da v17.
- **Brisanet:** as janelas de `round20` valem em todas as datas.

## 8.0 Inventário e controle antes (26/11/2026)

### Inventário

[inventario.py](inventario.py) gera [inventario_mercado.json](inventario_mercado.json). Ele classifica os 53 insumos da formação e da base v17, com o produtor e o commit de origem de cada um:

| Classe | Insumos | O que o Bloco 8 faz |
|---|---|---|
| Renovável | 19 | Baixa em safra datada (8.2) |
| Derivado | 14 | Constrói das fontes por receita (8.1 e 8.3) |
| Curado | 11 | Mantém congelado, por chave |
| Entrega | 5 | Usa a saída do passo anterior da cadeia |
| Trilha | 3 | Refaz sobre o painel vivo (8.6) |
| Anterior | 1 | Lê para comparar |

Nenhum insumo está ausente. Os renováveis são 19 porque cada ZIP do FCA conta como um insumo.

A capitalização é o único insumo derivado que veio de fora do repositório. Ela é do projeto irmão FF3 v2.23 e foi congelada em 16/10/2026, no commit beaf48e3.

### Receitas restauradas

[restaurar_receitas.py](restaurar_receitas.py) devolve, byte a byte, cinco receitas que a limpeza 25ca24c4 tirou da árvore. A origem é o commit fc97ac4, e o recibo com o sha256 está em [receitas/restauradas.json](receitas/restauradas.json). São elas:
- o pedido e a consolidação do Yahoo da v12;
- a coleta de eventos da B3 da v12;
- os candidatos da v12;
- os volumes de liquidez da v11.

Elas servem de molde para a 8.1 e não são executadas.

### Controle antes

[controle_antes.py](controle_antes.py) refaz a formação e a base da v17 pelo código atual, com as configurações da v17. A única mudança são os caminhos, que ficam absolutos. A base lê a formação da v17, então cada comando é conferido isolado. O resultado está em [controle_antes.json](controle_antes.json): **aprovado**.

| Etapa | Tempo | Arquivos | Iguais | Diferentes, com causa conferida |
|---|---|---|---|---|
| Formação | 19 s | 10 | 7 | 3 |
| Base | 153 s | 70 | 67 | 3 |

A formação teve 61 datas, 18.629 linhas e 429 companhias. Cada diferença está numa lista fechada, e a conferência testa a propriedade exata que a causa explica:
- **`por_data.csv`:** o conjunto de linhas é o mesmo, só a ordem muda. O Bloco 1 (82235d72) fez esse arquivo sair ordenado.
- **`retornos_formacao.parquet`:** só mudam `entry_snapshot` e `exit_snapshot`, que guardam o caminho do arquivo de preço. Os dois insumos nomeados pela configuração aparecem com caminho absoluto, e cada valor aponta para o mesmo arquivo.
- **`manifest.json` da formação:** muda a identidade do código. O fecho de imports mudou no Bloco 1.
- **`colinearidade` (parquet e CSV):** o `vif` difere no último dígito em 26 de 84 valores, até 3,9e-16 em termos relativos. É um diagnóstico e não entra na amostra nem na estimação. O Bloco 1 tinha registrado os 70 arquivos iguais. A causa desse último dígito não foi investigada, e uma hipótese é a atualização de dependências de 07/11/2026.
- **`manifest.json` da base:** mudam a identidade do código, o sha da configuração (por causa dos caminhos absolutos) e o sha das saídas (por causa do `vif`).

Três arquivos da entrega v17 não saem do `prepare-estimation`, porque são da cadeia: `LEIA_ME_BASE_DIDATICA_V17.md`, `abrir_no_gretl.inp` e `calendario_gretl.csv`.

### Linhas só com sinal

A preparação já trata uma formação sem retorno observado. A linha fica em `observacoes_auditadas` com `horizon_state = horizon_not_matured`, porque o alvo passa da data de avaliação, e sai da amostra pelo filtro `instrument_or_return_unavailable` (`marketdata/services/preparation/frame.py`). Assim, as linhas de 30/09/2026 ficam lá só com os sinais, sem mudança de código.

O staging do controle está em `C:/motor_execucoes/bloco8_controle` e só será apagado com autorização.

## 8.1 Insumos derivados por emenda (26/11/2026)

[`marketdata/live/market.py`](../../../marketdata/live/market.py), fora do fecho de imports, constrói a extensão de cada insumo de mercado da formação pela regra da receita que o gerou. As funções de `services` são chamadas sem mudança: `total_return`, `cash_events` e `stock_events` (séries B3), `normalize_chart` (Yahoo), `CotahistParser` e `candidate_instrument_id`.

**Regra da emenda:** o arquivo congelado da v17 vem primeiro, sem mudança, e a extensão só traz pregões depois do último dele.
- **Nível do preço ajustado.** A série B3 é ancorada no último pregão de cada segmento, e o Yahoo reajusta o histórico a cada provento. Por isso uma série mais longa muda o nível de todo o passado, mas não as razões entre pregões. A extensão é posta no nível do congelado no último pregão comum, e a razão através da emenda é a da fonte nova.
- **Contexto da série B3.** `total_return` roda sobre os dois últimos pregões congelados mais os novos, para ter o fechamento anterior, o número de distribuição e o código. O último pregão congelado, recalculado com os novos à vista, é conferido contra o congelado. Uma diferença é listada (`splice_revisions`) e nunca gravada: um exemplo seria a marca de bonificação que a COTAHIST põe no pregão seguinte.
- **Linhagem.** O papel continua pelo último código e passa ao código do próprio símbolo a partir do primeiro pregão dele, a regra de `series_bars` e de `montar_volumes`. Caso real: TRAD3 > ECOM3, em 07/07/2026.
- **Discordância com o passado.** Um papel cuja fonte tem pregões entre o último congelado e o corte não é continuado e vai para a fila (`frozen_disagrees`): o arquivo congelado e a fonte discordam sobre o passado. Casos reais: GUAR3 > RIAA3, desde 05/02/2026, e ODPV3 > SAUD3, desde 05/05/2026, cada um com ISIN novo. As séries B3 da v17 pararam no código antigo, e a decisão é de curadoria (8.4 e 8.5).
- **Papel parado.** Um papel sem pregão há mais de um ano não é continuado, porque o código pode já ser de outro título. Papéis de pouca liquidez passam meses sem negócio: a MSPA4 ficou de 16/01 a julho de 2026.

### Prova

[prova_extensao.py](prova_extensao.py) corta cada insumo da formação v17 em 30/06/2026 e o estende até 01/10/2026 com as fontes brutas que o geraram. O resultado está em [prova_extensao.json](prova_extensao.json): **aprovado**.

| Insumo | Fonte da extensão | Linhas de 01/07 a 01/10 | Resultado |
|---|---|---|---|
| Preços do Yahoo | as próprias capturas (`chart.json`) de cada símbolo | 23.760, 360 símbolos | iguais, sem tolerância |
| Volumes de liquidez | COTAHIST à vista da v11, BDI v2 | 19.212, 341 símbolos | iguais |
| Série B3 `serie_b3_20261002` (v15) | BDI v1, eventos de 02/10 e documentados da v15 | 15.058 | iguais; maior diferença real 6,3e-13 |
| Série B3 das recuperadas | BDI v1 e 58 com alerta, eventos das recuperadas (lidos do git) | 2.329 | iguais |
| Série B3 `serie_b3_v11` (v15) | BDI v1, eventos da v11 e documentados | 1.254 | iguais |
| Série B3 das sucessões (Azul) | BDI v1 e 58 com alerta, eventos das recuperadas | 66 | iguais |
| Série B3 `serie_b3_v12` (v15) | BDI v1, eventos da v12 e documentados | 373 | iguais |
| Preços suplementares | projeção das séries B3 estendidas | 207 | iguais |
| Candidatos | os da v14 + RUMO3 (a receita da v16) | 742 | iguais byte a byte |
| Configurações | as duas da v17, sem mudança | | iguais byte a byte |

- **Tolerância:** as colunas de número real têm tolerância de 1e-9, a mesma do LEIA_ME da v15, porque a soma dos proventos muda nos últimos bits com a ordem. As demais colunas são iguais.
- **Origens sem papel vivo:** as três origens restantes (Fictor, Smiles, v12.1) não têm papel vivo em 30/06 nem linha depois dele.
- **Nível:** no Yahoo, o fator de nível deu exatamente 1 nos 360 símbolos, porque a captura é a mesma. Nenhum fechamento difere no pregão da emenda.
- **Revisões:** nenhum último pregão congelado mudou ao ser recalculado com os pregões novos à vista.
- **Configuração em outra pasta:** a configuração da formação derivada para `C:/motor_execucoes`, com `formation_end` em 2026-09-30, aponta para os mesmos 19 arquivos. Ela também pode ser escrita com caminhos absolutos (`absolute_paths`).
- **Candidatos:** a prova reproduz o acréscimo da RUMO3 aos candidatos da v14, que é o mesmo formato dos papéis novos da 8.4. Não há candidato novo no trecho de 01/07 a 01/10.

Fora do escopo da 8.1: as janelas da Brisanet, os papéis novos e a safra de 03/11/2026. CDI e NEFIN são arquivos inteiros de cada safra, e a sobreposição deles é medida na 8.2.

## 8.2 Safras de mercado e sobreposição (26/11/2026)

### Safras

| Fonte | Comando | Pasta | Conteúdo |
|---|---|---|---|
| COTAHIST 2026 | `fontes b3` | `data/research/cotahist_b3_20261126` | ZIP de 26/11 (sha256 `7a05542e…`), à vista até 25/11/2026, 319.967 linhas |
| Eventos B3 | `fontes b3` | `data/research/eventos_b3_20261126` | 492 códigos das séries da v17, 1.049 consultas, 21.566 eventos em dinheiro e 756 em ações |
| Yahoo | `fontes yahoo` | `data/research/precos_yahoo_20261126` | 360 símbolos da v17, de 2010-01-01 a 25/11/2026; 359 observados, SHOW3.SA não existe mais |
| CDI | `fontes cdi` | `data/research/cdi_bcb_20261126` | até 25/11/2026 |
| NEFIN | `fontes nefin` | sem pasta nova | o arquivo publicado é o mesmo da v17 e ainda termina em 08/09/2026 |

- **Emissores:** 415 com o cadastro da B3 igual, 68 pelo nome do COTAHIST e 9 com emissor divergente, pela regra das coletas desde a v8. Três códigos são de duas companhias (AMBV, GETI e IMCH, antecessoras do D1), porque a série da sucessora carrega as barras da antecessora. O código vai para a companhia que negociou por último com ele, e no empate para o último `company_id`. Isso só pesa na conferência do emissor, porque os eventos de um código chegam a toda série que tem o código.
- **Linha defeituosa do COTAHIST:** a linha 1.957.539 (FR0T5L, mercado 017, 22/10/2026) tem 246 caracteres, por um "Â" em UTF-8 dentro do arquivo latin1. O leitor do fecho para em qualquer linha de detalhe fora de 245, antes de filtrar o mercado. `market.parse_cotahist_vista` passa as linhas de outros mercados em branco, com o número mantido, e registra as de tamanho errado no manifesto. Com o ZIP da v17, o leitor refaz o arquivo à vista de 2026 da v11, igual.
- **Correções no caminho:**
  - `sources/yahoo.py` montava a cobertura inferindo os tipos pelas 100 primeiras linhas, e um erro (`YFTzMissingError`) depois delas derrubava a coleta. O arquivo está fora do fecho e agora infere por todas as linhas.
  - O OneDrive recusou por alguns segundos a troca de nome da pasta `.parcial` do Yahoo, que tem 361 capturas. `_promote` tenta de novo.
  - A prévia da extensão precisou das barras de contexto do EQPA6, de 18/07/2025, porque o papel negocia pouco. `market.quotes_start` dá o início das cotações.

### Sobreposição até 01/10/2026

[sobreposicao.py](sobreposicao.py), resultado em [sobreposicao.json](sobreposicao.json).

| Fonte | Comparação | Resultado |
|---|---|---|
| COTAHIST 2026 | 267.107 linhas à vista da v11 | todas iguais; só o número da linha mudou (a B3 reordenou o arquivo), e a ordem dentro de papel e pregão é a mesma |
| Eventos em dinheiro | 19.760 eventos de 408 códigos | 1 valor revisto: JCP da PNVL com data-com 24/09/2026, de 0,04020549349 para 0,04022287873 (+0,04%) |
| Eventos em ações | 750 eventos de 211 códigos | 4 não são mais publicados: grupamentos da IFCM (11/2025), da RCSL ON e PN (05/2024) e da TCSA (06/2020). Os grupamentos aconteceram: os preços das séries da v17 mostram cada um |
| Yahoo, preço ajustado | 1.222.738 datas comuns de 359 símbolos | razão nova/v17 constante dentro de 1e-6 em 351; 7 até 4,3e-6 (ruído documentado do provedor e o JCP da PNVL); CPFE3 com 1,9% |
| Yahoo, janelas trimestrais | 19.430 razões entre pontas | 14 acima de 1e-6, 1 acima de 1e-5: CPFE3, de 31/03 a 30/06/2026 |
| Yahoo, datas | | EMAE3, EMAE4 e RAIZ4 perderam o histórico antes de 17/07/2026 (7.153 datas) |
| CDI | 4.207 datas | iguais |
| NEFIN | arquivo | o mesmo |

- **CPFE3:** o Yahoo mudou o dividendo de 30/04/2026 de 3,731536 para 2,820279. A B3 publica 3,731536204, o valor da v17. A revisão do Yahoo contradiz o documento da B3.
- **Base nova do Yahoo:** 54 símbolos têm razão constante diferente de 1, por proventos depois de 01/10. É só nova base, sem efeito nas razões.

### Trecho de 01/07 a 01/10 refeito com as fontes novas

O caminho da prova da 8.1, com as safras novas no lugar das fontes da v17:

- **Séries B3:** 4 das 5 origens iguais. Na `serie_b3_20261002`, 1 provento, 5 preços ajustados e 1 retorno diferem, todos da PNVL, com diferença máxima de 1,8e-5. É o JCP revisto.
- **Volumes e preços suplementares:** iguais.
- **Yahoo:** nas 23.496 linhas comuns, o ajustado difere no máximo 4e-6 (PNVL3), e o resto fica abaixo de 2,2e-7. Faltam 264 linhas: SHOW3, sem captura, e EMAE3, EMAE4 e RAIZ4, sem histórico na emenda de 30/06.
  - Nos cinco papéis grupados depois de 30/06 (ENJU3, RCSL3, RCSL4, SEQL3, TCSA3), abertura, máxima, mínima, fechamento e volume do trecho vêm na escala nova, porque o Yahoo reescala a série inteira a cada grupamento. O ajustado é posto no nível congelado; o `close` não.

### Prévia da extensão real (01/10 a 25/11/2026)

Nada foi gravado.

- **Yahoo:** 356 de 360 símbolos estendidos, 12.816 barras.
  - SHOW3 não tem captura.
  - OIBR3, OIBR4 e RPMG3 voltam do Yahoo com barras vazias em 01/10. Sem barra comum, o nível não emenda.
  - Os cinco grupamentos acima têm o `close` em outra escala.
- **Volumes:** 337 de 368 papéis vivos, 10.499 barras.
- **Séries B3:** nenhuma revisão do último pregão congelado.
  - `serie_b3_20261002`: 264 de 288 papéis estendidos, 8.259 barras, 30 quebras.
  - recuperadas: 44 de 51, 3 quebras.
  - `serie_b3_v11`: 19 de 21.
  - sucessões: 1 de 2.
  - `serie_b3_v12`: 7 de 7, 2 quebras.
  - RIAA3 e SAUD3 seguem fora (frozen_disagrees).

**Fila da 8.5:**
- as 35 quebras;
- o `close` dos cinco grupamentos;
- OIBR3, OIBR4, RPMG3, EMAE3, EMAE4, RAIZ4 e SHOW3 no Yahoo;
- RIAA3 e SAUD3.

### Decisão do pesquisador (26/11/2026): congelar e emendar

Os insumos da v17 até 01/10/2026 ficam como estão, e cada safra nova só estende depois do corte. Uma revisão que a safra traga para o passado vai para a lista de revisões e não é aplicada, seja ela confirmada pela B3 ou não. Nesta safra, a lista tem:
- o JCP da PNVL;
- os 4 grupamentos que a B3 não publica mais;
- o dividendo do CPFE3 no Yahoo;
- o histórico perdido de EMAE3, EMAE4 e RAIZ4.

A trava da 8.5 contra a v17 não ganha causa por revisão de fonte.

## 8.3 Capitalização (26/11/2026)

### Dimensão e decisões do pesquisador

A capitalização da v17 vem do FF3 v2.23 (projeto "Trabalho Fama 3 Fatores"), com as correções da v12.3, v12.4, v15, v15.3 e v17. A cadeia do FF3 tem cerca de 2.700 linhas:
- leitura dos documentos de ações (`e02`);
- capitalização com o motor de quantidades por classe (`e04`, `motor_quantidades`);
- sucessões;
- a variante contemporânea.

Ela lê também o FRE e recuperações curadas de 14 versões. A estimativa de 1 a 2 dias do plano não valia. O [diagnóstico](diagnostico_capitalizacao.py) ([saída](diagnostico_capitalizacao.txt)) mostrou duas coisas:
- **Setembro já existe.** O arquivo congelado vai até 2026-10. Setembro tem 279 companhias com valor, e todas as âncoras foram entregues até 30/09.
- **Sem a curadoria da v17.** A curadoria só corrigiu meses de formação até 2026-06, e uma falha persistente do FF3 chega a setembro sem correção.
- **Regra simples:** nos últimos 24 meses, 79% das linhas (5.747 de 7.284) saíram de um único documento, sem projeção, estimativa nem classes PN extras.

Decisões do pesquisador (26/11/2026):
1. **Agora:** o arquivo congelado da v17 vale para os sinais de 30/09, com a curadoria da v17 estendida a 2026-09 pelo mesmo critério.
2. **Janeiro de 2027:** a capitalização nova sai do próprio FF3 v2.23, rodado sobre as safras novas e emendado. Isso substitui a decisão anterior de construir a capitalização neste repositório.
3. **Prova:** a reprodução da v17 vale nos últimos 12 meses (2025-10 a 2026-09), não desde 2010, porque o passado fica congelado.

### Curadoria de 2026-09

[triagem_setembro.py](curadoria_capitalizacao/triagem_setembro.py) tria as linhas de 2026-09 por três critérios:
- a porta da v17, |ln(valor / série de mercado)| > ln 2;
- as regras persistentes da v17;
- o salto de quantidade desde junho.

Cada linha triada é posta ao lado da composição do capital do último ITR ou DFP entregue até 30/09, na safra da CVM de 24/11.

[decisoes_setembro.csv](curadoria_capitalizacao/decisoes_setembro.csv) traz as decisões das 28 companhias triadas:

| Decisão | Companhias |
|---|---|
| corrigir, `classe_pn_fora_da_soma` | Schulz: 0,681 bi → 1,590 bi, pela composição do ITR 2T26 (ID 160644, entregue em 13/08). O valor novo é igual à série |
| manter, documento confere | 9 |
| manter, evento da B3 projetado pelo FF3 | 4: João Fortes, Toky, Orizon, Azevedo & Travassos Energia. O ITR de junho está na escala antiga, e a série da AZTE não tem o grupamento |
| manter, documento novo até a data | 3: Light e Paranapanema (aumentos da recuperação judicial), OceanPact (cisão). A série usa a quantidade antiga |
| manter, série divergente | 2 (Suzano, Azul): o FF3 é igual ao ITR |
| manter, como na v17 | MEAL3 (`serie_errada`), Contax, Gafisa e Infracommerce (`nao_examinado`); a regra de direitos econômicos da v12.3 já está em 2026-09 |
| manter, `nao_examinado` | RPMG (o último ITR é o 2T25), Revee, **Tenda** |
| sem valor | 1 |

**Tenda:** o ITR 2T26 e o FRE de 10/09 dizem 57.430.152 ações, contra 122.578.152 em junho. Não há evento na B3, e o preço não saltou. A série dá 2,1 vezes. Ficou `nao_examinado` até as notas do ITR 2T26, do RAD, serem lidas. **Resolvido na 8.5:** `campo_do_formulario_errado`, R$ 3,31 bi (seção 8.5).

[data/research/ff3_capitalizacao_bloco8_20261126/corrigir.py](../../research/ff3_capitalizacao_bloco8_20261126/corrigir.py) grava a capitalização do Bloco 8: a da v17 com a linha da Schulz em 2026-09. As travas são as do `corrigir.py` da v17, e as linhas até 2026-06 são as da v17.

## 8.4 Símbolos da leitura e release `bloco8_1` (26/11/2026)

### Pasta de mercado

[data/research/simbolos_bloco8_20261126/montar.py](../../research/simbolos_bloco8_20261126/montar.py) monta os símbolos da leitura numa pasta com `mercado.json` (caminho e sha256 de cada arquivo, `marketdata/live/symbols.py`):

- **Instrumentos** (`candidatos_bloco8.csv`): os candidatos da formação v17 com duas mudanças, pela decisão da Brisanet:
  - a 026085 fica com a série BRIT3>BRST3 só até 04/12/2024, o último pregão do BRIT3, com o mesmo `instrument_id`;
  - a 027693 ganha o BRST3 desde 05/12/2024, sobre a mesma série BRST3.B3, pela regra D1 (sem herdar o histórico).

  A formação viva (8.5) lê estes candidatos. O `load_candidates` da formação os carrega.
- **Janelas** (`janelas_ticker_bloco8.csv`): as de `round20` (BRIT3 da 026085 e BRST3 da 027693) e as duas errata da v17, ATMP3 da Atma (24/03/2020 a 04/06/2025, BDI 07 e 08) e CYRE4 da Cyrela (desde 02/01/2026). A formação não lê janelas, então nenhuma linha dela muda por elas.
- **Datas dos símbolos** (`tickers_b3_bloco8.csv`): 710 símbolos, todos com pregão, no COTAHIST até 25/11/2026 (v11 até 2025 e a safra de 26/11 em 2026). São feitas por último, porque um símbolo sem pregão não ganha intervalo.
- **Sucessões:** as da formação v17, sem mudança.

**Mudança na leitura** (`marketdata/fundamentals/instruments.py`): um símbolo de duas companhias cujos pregões caem todos fora da janela da fonte não ganha intervalo. Sem isso, a 026085 ficaria com um intervalo vazio do BRST3 (de 05/12/2024 a 04/12/2024), que `tickers_until` listaria. A v17 e o `bloco7_1` têm zero intervalos assim, então a leitura deles não muda.

### Comparação com a leitura do `bloco7_1`

[simbolos/comparar_simbolos.py](simbolos/comparar_simbolos.py) compara os intervalos de símbolo do `bloco7_1` com os do mesmo painel sobre a pasta nova. De 1.335, passam a 1.339. Toda mudança cai numa causa da lista fechada ([intervalos_mudados.csv](simbolos/intervalos_mudados.csv)):

| Causa | Intervalos | O quê |
|---|---|---|
| brisanet | 4 | BRIT3 da 026085 fecha em 04/12/2024; o BRST3 sai da 026085 e entra na 027693 |
| atma_atmp3 | 1 | ATMP3 de 24/03/2020 a 04/06/2025 |
| cyrela_cyre4 | 1 | CYRE4 desde 02/01/2026 |
| censura | 12 | CRPG3, MSPA3, NGRD3, OIBR3, OIBR4 e RPMG3 fecham no último pregão: o fim dos dados passou de 01/10 para 25/11/2026, e eles não negociam há mais de 90 dias |
| retomada | 14 | CASN3, CASN4, CEDO3, EQPA6, MAPT4, RSID3 e SHUL3 voltaram a negociar depois de 01/10/2026 (o SHUL3 pela primeira vez desde 2022) e reabrem do primeiro ao último pregão |

A primeira versão da comparação tinha só a censura e reprovou nos 14 da retomada. Cada um foi conferido nos pregões da safra antes de virar causa.

Em 30/09/2026, nenhuma das 294 companhias de 30/06 perde o ticker. Três ganham: Casan (016861), Rossi (016306) e a 027693.

As consultas de parada passam nas bordas:
- BRIT3 em 04/12/2024 é da 026085; BRST3 em 05/12/2024 e em 30/06/2025 é da 027693.
- A 026085 não tem ticker em 31/03/2025, e `tickers_until` dela é só o BRIT3.
- A Atma tem o ATMP3 em 24/03/2020 e em 04/06/2025, e só o CTAX3 em 05/06/2025.
- A Cyrela tem CYRE3 e CYRE4 em 30/06/2026, e só o CYRE3 em 31/12/2025.

**Fica de fora, sem bloquear:** a tabela de companhias, que vem com o painel, ainda lista o BRST3 na 026085. O BRST3 sem data, ou com data anterior a 05/12/2024, continua ambíguo entre as duas Brisanet, e a resposta pede o `company_id` ou a data.

### Release `bloco8_1`

`python -m marketdata atualizar mercado bloco8_1 --mercado data/research/simbolos_bloco8_20261126 --anterior bloco7_1` (`release.with_market`) publicou o release em 26/11/2026, que passou a ser o `latest`:
- **Arquivos:** 47 dos 49 do `bloco7_1` são iguais byte a byte, conferidos contra o sha256 do `release.json` dele antes e depois da cópia. Os outros dois são os relatórios das conferências, refeitos.
- **Símbolos:** os da pasta de mercado. O `release.json` diz de onde vem o painel (`painel_de`) e o mercado (`mercado_de`).
- **Guia:** a frase sobre o mercado, que diz que tickers e preços são os da v17, foi copiada sem edição. A correção está em `orientacao_do_mercado`, no `release.json`.

Conferências sobre o release:

| Conferência | `bloco7_1` | `bloco8_1` |
|---|---|---|
| Leitura: células iguais ao painel | 4.447.535, 0 diferenças | 4.447.535, 0 diferenças |
| Símbolos negociados conferidos contra `tickers_at` | 20.367, 0 fora | 20.375, 0 fora |
| Omissões conhecidas (errata ATMP3 e CYRE4) | 24 datas | 0 |
| Companhias de 30/06/2026 com ticker nessa data | 260 de 294 | 263 de 294 |
| Catálogo: maior diferença relativa em 8.362 pares | — | 2,1e-16 |

`comparar_simbolos.py --release C:/motor_execucoes/vivo_bloco8_1/publicacao/release` deu as mesmas mudanças da tabela acima, e as consultas de parada passaram. A v17 continua respondendo como antes: o BRST3 em 2025 é da 026085, e a Atma fica sem ticker em 2023.

**Herança:** `atualizar publicar` herda os símbolos do release anterior (`previous_release` → `mercado`), e não os da v17. Sem essa mudança, o próximo release contábil sobre o `bloco8_1` voltaria aos símbolos da v17.

**Staging:** `C:/motor_execucoes/vivo_bloco8_1`, cerca de 0,5 GB, só é apagado com autorização.

## 8.5 Formação viva até 30/09/2026 (26/11/2026)

### Insumos emendados

[data/research/mercado_vivo_bloco8_20261126/montar.py](../../research/mercado_vivo_bloco8_20261126/montar.py) estende os insumos de mercado da formação v17 de 02/10 a 25/11/2026, com as safras de 26/11. O arquivo da v17 vem primeiro, sem mudança.

| Insumo | Papéis estendidos | Barras novas |
|---|---|---|
| Preços do Yahoo | 356 de 360 | 12.816 |
| Volumes de liquidez | 337 de 368 vivos | 10.499 |
| Série B3 `serie_b3_20261002` | 264 de 288 | 8.259 |
| Série B3 das recuperadas | 44 de 51 | 1.244 |
| Série B3 `v11`, sucessões e `v12` | 19 de 21, 1 de 2, 7 de 7 | 924 |

As outras três origens das séries B3 não têm papel vivo e ficam como estão.
- **CDI:** o da safra `cdi_bcb_20261126`, igual ao da v17 até 01/10.
- **NEFIN:** não mudou e termina em 08/09/2026.
- **`fontes.csv` da formação:** continua o da v12, porque tem uma linha por símbolo. A captura certa de uma ponta depois de 01/10 está em `fontes_extensao.csv`.
- **Arquivos:** os parquet não vão para o git. Saem de `montar.py` sobre as safras, com o sha256 em `manifest.json`.

### Duas rodadas

[formacao/configurar.py](formacao/configurar.py) deriva as duas configurações de `formacao_v17.json` com `formation_end` = 30/09/2026, em `C:/motor_execucoes/bloco8_formacao_2`. Cada rodada levou 18 segundos e deu 62 datas, 18.936 linhas e 430 companhias.
- **A:** os insumos de mercado da v17, que vão até 01/10 e bastam para os sinais de 30/09. Entram as causas decididas: o painel do `bloco8_1`, a capitalização da 8.3 (com a Tenda e a Brisanet, abaixo) e as camadas curadas de [formacao_viva_bloco8_20261126](../../research/formacao_viva_bloco8_20261126/montar.py).
- **B:** a A com os insumos emendados e o CDI novo. É a formação viva.

A primeira rodada, antes das decisões abaixo, ficou em `C:/motor_execucoes/bloco8_formacao`, com a variante C da Brisanet.

[formacao/comparar.py](formacao/comparar.py) faz a trava em [comparacao.json](formacao/comparacao.json): **aprovada**.

**A contra a v17, nas formações até 30/06/2026, por chave.** As 18.629 linhas da v17 estão todas lá, e só a 027693 traz linhas novas (8). Cada célula diferente cai numa causa conferida:

| Causa | Células | O quê |
|---|---|---|
| brisanet | 224 no painel, 103 nos retornos, 52 nos candidatos, 32 na seleção | regra D1 e janelas de `round20`, abaixo |
| painel_bloco7_1 | 1.819 no painel, 1.358 nas demonstrações anteriores | colunas reapresentadas e metadados de lacuna da mesma companhia em `mudancas_vs_v17` do Bloco 7. Nenhum valor PIT |
| camada_curada | 11.124 nos retornos | `snapshot` e `chart_sha256` citam os preços suplementares e as correções de retorno da camada curada no lugar dos da v17; caminho e sha256 conferidos nos dois pares de arquivos |

Em `por_data.csv`, as contagens mudam em no máximo 1, só nas datas da Brisanet. Em `correcoes_retorno.csv`, a única linha nova é a da 027693.

A causa `painel_bloco7_1` não estava na lista aprovada no plano, que supunha o painel da v17. Ela não muda nenhum valor PIT, mas muda colunas reapresentadas que a base pode ler (8.6).

**B contra A, em todas as formações.** Os sinais são iguais. As diferenças:
- **fim dos dados:** `yahoo_last_bar`, `occurrence_end` e 36 pregões novos no calendário, de 02/10 a 25/11;
- **procedência:** 10.252 células de `snapshot` e `chart_sha256` de preço B3, que citam o arquivo de preços suplementares emendado;
- **janela futura:** a entrada da janela que começa depois de 30/09, na Atma e na 008753, rola para o primeiro pregão com negócio, que só a safra nova tem.

**Linhas de 30/09/2026:** 299, das quais 224 com instrumento. Nenhuma tem retorno: 224 ficam com `window_not_complete_in_calendar` e 75 com `no_instrument`.
- **Fatores:** os betas e o momentum usam meses até agosto ("months ending in m-1"), então o NEFIN até 08/09 cobre os sinais.
- **Companhias de 30/06 sem instrumento em 30/09:** quatro, todas pela regra. A Bombril não tem linha, porque o último demonstrativo conhecido tinha mais de 200 dias. SHOW3, AVLL3 e NGRD3 ficaram abaixo de 95% de presença.

### Decisões do pesquisador e documentos do RAD (26/11/2026)

**Brisanet pela regra D1.** A Brisanet Participações (026085) foi incorporada pela Brisanet Serviços (027693). Em 05/12/2024, cada ação BRIT3 virou uma ação BRST3, de 1 para 1 (3,06 e 3,06). A série BRST3.B3 da v17 emendava as duas.

Nas cinco sucessões D1 da v17 (TIM, AES Tietê, Omega, CESP e Smiles), a série da antecessora para no último pregão dela. O retorno do trimestre da troca fica NA, e o retorno até o último pregão vai na coluna `return_to_last_trade`. A sucessora herda o histórico de liquidez do papel antigo, por uma linha de `sucessoes_liquidez_v17.csv`, e é selecionada na primeira formação depois da troca, com os meses da antecessora nos betas.

A [variante C](formacao/variante_brisanet_d1.py) mediu isso, e o pesquisador escolheu a regra D1. [formacao_viva_bloco8_20261126/montar.py](../../research/formacao_viva_bloco8_20261126/montar.py) a aplica:
- **Candidatos:** a 026085 lê BRIT3.B3, que são as barras de BRST3.B3 até 04/12/2024. Elas estão nos preços suplementares e nos volumes, nas versões congelada e emendada.
- **Sucessão:** uma linha nova de sucessão de liquidez, BRIT3.B3 → BRST3.B3, em 05/12/2024.

| Linha | Antes | Agora |
|---|---|---|
| 026085, 30/09/2024 | retorno −18,4%, atravessando a troca | NA (`adjusted_close_missing_at_endpoint`); +0,33% até 04/12/2024 em `return_to_last_trade` |
| 027693, 31/12/2024 | sem instrumento | selecionada, retorno +9,9%, beta com 40 meses da antecessora; valor de mercado NA (abaixo) |
| 027693, 30/09/2025 | retorno NA (quebra da série) | +21,98%, correção documental (abaixo) |
| 027693, 30/09/2026 | selecionada, sem beta | selecionada, beta com 56 meses |

**Capitalização da 027693 em 2024-12.** O FF3 lê 1.368.739.142 ações do ITR 3T24, anterior à incorporação. Depois dela, a companhia tem 438.007.537 ações. A série de mercado repete a quantidade antiga, então a porta da v17 não pega o caso. Nenhum documento da safra entregue até 31/12/2024 dá a quantidade nova, então o valor fica NA, com causa, em [decisoes_brisanet.csv](curadoria_capitalizacao/decisoes_brisanet.csv).

**Downloads autorizados.** [documentos_rad_bloco8_20261126/baixar.py](../../research/documentos_rad_bloco8_20261126/baixar.py) baixou quatro arquivos, com sha256 em `fontes.json`, lidos com `python -I`:
- da Brisanet, o aviso aos acionistas e o relatório de proventos de 16/12/2025;
- da Tenda, as duas versões do ITR de 30/06/2026.

O PDF de notas da Tenda veio com 8 MiB exatos e sem `%%EOF`, provavelmente truncado pelo RAD, mas as 104 páginas abrem.

**JCP da Brisanet de 22/12/2025.** O aviso dá R$ 0,041095183 bruto por ação ON. O último dia "com" é 19/12/2025, e a negociação "ex" começa em 22/12/2025. A consulta da B3 não o registra, e a série congelada quebra nessa data. Pela regra de congelar e emendar, a série não muda. Em vez disso, entra uma correção documental na camada de correções de retorno, o tipo `documental` da v17:
- **entrada:** R$ 2,78 em 01/10/2025;
- **saída:** R$ 3,35 em 02/01/2026, mais o JCP, sem reinvestimento;
- **retorno:** +21,98%.

Os três meses da janela corrigida saem da regressão do beta, pela regra de restrição da v12.2.

**Tenda: `campo_do_formulario_errado`, como a PRIO3 na v17.** A nota 17.3(d) do ITR 2T26 v2 (ID 160192, entregue em 05/08/2026) diz: "Em 14 de maio de 2026 a companhia comprou 65.148 (sessenta e cinco mil, cento e quarenta e oito) ações". O campo Composição do Capital está em milhares e traz 65.148, ou seja, 65,1 milhões. O FRE de 10/09 repete a conta errada: 122.578.152 − 65.148.000 = 57.430.152. O balanço confirma a escala certa:
- as ações em tesouraria valem R$ 1,943 milhão, contra R$ 34,4 milhões para 1.396 mil ações no DFP 2025;
- o lucro por ação usa 122.578 mil ações.

A quantidade fica em 122.513.004 ações; a R$ 27,01, são R$ 3,31 bilhões, perto da série (R$ 3,32 bilhões).

A capitalização da 8.3 foi regravada pelo mesmo [corrigir.py](../../research/ff3_capitalizacao_bloco8_20261126/corrigir.py), com as decisões da Tenda e da Brisanet. Contra a gravação anterior (16915c59), mudam só essas duas linhas.

### Fila de curadoria do mercado

[formacao/fila.py](formacao/fila.py) grava [fila_mercado.csv](formacao/fila_mercado.csv), com 86 itens, dos quais quatro já resolvidos: a regra D1, o valor de 2024-12 e o JCP da Brisanet, e a Tenda.

Pesam nos sinais de 30/09 só as quatro companhias sem instrumento, todas pela regra.

Pesam no retorno de 30/09, que entra em janeiro:
- 35 quebras de segmento em outubro e novembro, quase todas por provento sem registro na consulta da B3;
- 32 papéis vivos em 01/10 sem pregão depois;
- no Yahoo, os grupamentos de cinco papéis em outra escala, OIBR3, OIBR4 e RPMG3 sem barra comum, e o SHOW3 sem captura.

Fora disso, RIAA3 e SAUD3 trocaram de código antes do corte. Só a série de referência B3 deles para; o instrumento da formação é o do Yahoo, que segue.

O momentum de −99,4% do SEQL3 em 30/09 foi conferido: é a queda real da Sequoia, de 11,10 (ajustado pelo grupamento de dezembro de 2025) a 0,07.

**Staging:** `C:/motor_execucoes/bloco8_formacao` (primeira rodada, A, B e C) e `C:/motor_execucoes/bloco8_formacao_2` (rodadas finais). Só são apagados com autorização.

## 8.6 Base viva (26/11/2026)

### Camadas da trilha generalizadas

`marketdata/live/base.py` traz para funções as camadas da v17 que dependem da trilha contábil. Na v17 elas eram scripts que carregavam os das versões anteriores e trocavam constantes, de `didatico_v17_20261030` até `didatico_v14_20261019`:
- **Linhagem** (`lineage`): as linhas da trilha das variáveis que as regressoras da configuração leem (`lineage_variables`).
- **Revisões conhecidas** (`known_revisions`): a regra da v15.2.
- **Rotas de TTM divergentes** (`ttm_conflicts`): o predicado da revisão geral da v16.2.
- **Regra B3** (`scope_equivalence`): o teste da v15.
- **Marcas por linha** (`row_flags`):
  - as regras são refeitas em toda linha da formação;
  - as tabelas curadas (a fixa da v12.4, os logs de capitalização e os níveis do FCO) marcam só as chaves que listam;
  - as contagens fixas da v17 (513 alertas, 39, 77 e 1.503 células) viram relatório: cada chave curada sem linha é listada, nunca descartada em silêncio.

**Controle ([base/controle_camadas.py](base/controle_camadas.py), [controle_camadas.json](base/controle_camadas.json)).** Sobre as entradas da v17, cada função dá a saída da v17 byte a byte:
- metadados: 288.435 linhas;
- revisões conhecidas: 1.673;
- catálogo B3: 576 linhas, e o teste, 503;
- as 1.503 células de TTM da trilha v16.2;
- `marcas_v17.csv`: 18.629 linhas × 41 colunas.

**Os sucessores** da marca `sucessao_v17` são as companhias com antecessora de outro emissor nas sucessões de liquidez da formação, que eram exatamente as cinco da v17. Com as sucessões da formação viva, a 027693 entra pela mesma regra.

### Camadas vivas

[data/research/base_viva_bloco8_20261126/montar.py](../../research/base_viva_bloco8_20261126/montar.py) roda as mesmas funções sobre a trilha do `bloco8_1`, os documentos do release, a formação viva B e as sucessões da formação viva.

**Trilha:** a linhagem lê o arquivo publicado do release. As rotas de TTM e a regra B3 precisam do `calculation_json`, que o release não publica, e por isso leem a trilha completa da rodada (`C:/motor_execucoes/vivo_bloco7_1`). As duas são iguais nas 3.106.383 células das colunas comuns, conferidas pelo script. **A pasta `vivo_bloco7_1` não pode ser apagada enquanto a base viva for refeita a partir dela.**

**Marcas novas:**
- `capitalizacao_viva_corrigida`: o log da curadoria viva da capitalização, com Schulz e Tenda em 2026-09 e a 027693 em 2024-12;
- `curadoria_pendente`: as chaves que as camadas curadas da v17 não examinaram, ou seja, ausentes da formação v17. São 307 linhas: as 299 de 30/09/2026 e as 8 da 027693.

**Configuração ([base/configurar.py](base/configurar.py)):** a da v17, com:
- a regra D1 da Brisanet na base: `maturity_predecessors` com 027693 ← 026085, e o cenário `sem_sucessao_v17` com os 6 sucessores;
- o cenário novo `sem_curadoria_pendente`;
- o universo e a referência de `round20`.

### Três rodadas e a trava

Cada rodada isola uma classe de causa, como na formação. Cada uma leva cerca de 2 min 40 s.

| Rodada | O que muda | Amostra principal |
|---|---|---|
| 1 | formação A (mercado da v17) e linhagem viva | 11.771 obs., 353 companhias (em `C:/motor_execucoes/bloco8_base_2`) |
| 2 | mais documentos, marcas e regra B3 vivos, e a regra D1 na configuração | igual |
| 3 | formação B (mercado emendado) e datas do corte (`market_coverage_end` 2026-11-25) | igual |

A v17 tem 11.768 observações e 352 companhias. **A linhagem entra já na rodada 1:** a preparação recusa um valor do painel sem linhagem igual, e a da v17 não tem a 027693 (`Panel/metadata mismatch: roa_ttm`, 7 linhas).

**[base/trava.py](base/trava.py)** roda a trava-mestra em três passos. Todos passam em esquema, linhas, células, recálculo da winsorização, limites, histórico, dicionário e cenários ([trava.json](base/trava.json)).

**1. v17 → rodada 1:**
- **Linhas:** entram 6 linhas da 027693 (2025-03 a 2026-06) e saem 3 da 026085 (2024-09, 2024-12 e 2025-03), todas da Brisanet.
- **Células:** 76 da Brisanet, 9.440 de proveniência (caminho e sha do arquivo de cada ponta), 1.897 limites recalculados e 20 de histórico.
- **Causas lidas da formação:** a diferença da formação A para a v17, que a 8.5 aprovou, no painel e nos retornos até 30/06, em quatro classes: Brisanet, painel do Bloco 7, proveniência e ruído de regressão.
  - O ruído é a formação não reprodutível bit a bit, desde a v16, fase 2: 8.695 células de `ret_ff3_3m` nos últimos dígitos, nenhuma além da tolerância na base.
- **Nenhum valor contábil da base muda:** a causa do painel do Bloco 7 não alcança nenhuma célula.
- **Exceção nominal de limite:** o limite inferior do `beta_capm` em 31/12/2025 vai de 0,0137 a 0,0158. A data ganha a linha da 027693, 226 → 227 betas, e o quantil de 1% anda numa cauda esparsa perto de zero.

**2. rodada 1 → 2:** nenhuma linha muda.
- **Crescimento da receita:** 60 células nas 9 linhas da 027693, cujo período de crescimento só se calcula com os documentos do release vivo. A função da preparação roda com os dois arquivos de documentos.
- **Marcas:** 6 células.
- **Recálculos:** 111 limites e 12 de histórico.
- **Colunas e cenário:** as duas colunas novas e o cenário novo foram declarados. A regra B3 viva não muda nenhuma célula.

**3. rodada 2 → 3:** só a diferença da formação B para a A, que a 8.5 aprovou: 17.998 células de proveniência e de fim dos dados. Nenhuma linha e nenhum sinal mudam.

**`observacoes_auditadas`, linhas até 30/06/2026.** É o arquivo que o release publica como `formation_rows`: os múltiplos o leem em qualquer data, e o kit o usa como população da winsorização. A trava-mestra só cobre `base_principal`, por isso `audited_rows` o compara com o da v17 célula a célula.
- Só existem num lado 8 linhas, todas da 027693.
- Fora da Brisanet, cada uma das 38.468 células alteradas é uma célula da formação já classificada:
  - 25.525 de emenda (fim dos dados: `yahoo_last_bar` e `occurrence_end`);
  - 11.124 de proveniência;
  - 1.819 do painel do Bloco 7, nas colunas reapresentadas e de lacuna, que a amostra não lê.
- Nenhuma fica sem causa.

**Camadas vivas contra as da v17, nas chaves da v17:**
- marcas e linhagem idênticas célula a célula;
- as 101 revisões conhecidas novas estão em linhas de 30/09 ou da Brisanet;
- as 10 entradas novas do catálogo B3 têm referência 2026-09-30, o ITR do 3T26;
- das 4.620 linhas novas de linhagem, 90 são de outras companhias da v17 (011223, 011312, 012190 e 016306), com demonstrações entregues depois da v17, que nenhuma formação até 30/06 conhece.

**Brisanet na amostra.** A 027693 entra em `base_principal` em 31/03/2025, embora a formação a selecione desde 31/12/2024. Em 31/12/2024 ela sai por `missing_or_invalid_feature`: o primeiro ITR dela (3T24) não tem TTM, e o ROA fica NA. A sucessão herda a história de mercado, não a contábil. A 026085 sai em 30/09/2024 pelo retorno NA da regra D1, e em 31/12/2024 e 31/03/2025 sem papel listado.

**Linhas de 30/09/2026:** são 299, todas em `observacoes_auditadas` com `horizon_state = horizon_not_matured`, e nenhuma em `base_principal`.
- **Com sinal:** ROA em 298, ln(ME) em 266, B/M em 234, momento em 217 e beta em 219.
- **Exclusão principal:**
  - 224 por `instrument_or_return_unavailable` (o retorno, que vence em 30/12);
  - 44 por liquidez;
  - 30 sem candidato listado;
  - 1 fora do período confiável.

### Defeito achado e corrigido: o cenário de deslistagem contava janelas que ainda não venceram

**Mecanismo.** `services/quality_flags.py::delisting_rows` toma a primeira janela sem retorno depois da última linha da amostra principal de cada companhia. Nela, a demonstração e o papel passam nos filtros, e o retorno falta por preço numa ponta. A regra não olha o horizonte.

Na base viva, a janela de 30/09/2026 de cada companhia com instrumento cumpre tudo isso só porque o retorno ainda não venceu. Assim, `deslistagem_menos_30` e `deslistagem_menos_100` passam de 11.823 para 12.051 observações: 224 janelas de 30/09, que não são deslistagens, entram com −30% e −100% em `cenarios_linhas_adicionais`.

Na v17 nenhuma janela estava sem vencer, e o cenário estava certo.

**Correção proposta.** Descartar em `delisting_rows` a janela com `horizon_state = horizon_not_matured`. As candidatas vêm em ordem de data, então descartar depois da escolha equivale a descartar antes. Na v17 nada muda.

O arquivo está dentro do fecho de imports da preparação.

**Decisão do pesquisador (26/11/2026): corrigir a regra.** Uma janela cujo horizonte ainda não venceu nunca é deslistagem, para todas as companhias (`quality_flags.delisting_rows`).
- **Controle ([base/controle_deslistagem.py](base/controle_deslistagem.py), [controle_deslistagem.json](base/controle_deslistagem.json)):** a base v17 refeita com o código corrigido é igual à v17. Só diferem as causas fechadas da 8.0: o VIF no último dígito e o manifesto. `sensibilidade` e `cenarios_linhas_adicionais` saem idênticos.
- **As três rodadas foram refeitas** em `C:/motor_execucoes/bloco8_base_2`. A trava passa nos três passos sem exceção para os cenários.
- **A deslistagem dá 11.827 observações:** as 11.823 da v17, mais as 3 a mais da amostra principal, mais uma janela nova, a da 026085 em 30/09/2024. O papel da holding parou de negociar em 04/12/2024, dentro da janela, então a regra a trata como fim de negociação, como faria com qualquer companhia.
- **Teste:** `tests/test_live_base.py`.

### Conferências da base viva

- **`quality-gate --exigir`:** passa sem falha, com os mesmos alertas da v17: excursão de quantidade 12 (igual), capitalização de referência 360 divergentes (igual) e fontes de retorno 2.093 contra 2.095. O `escala_suspeita` da v17 é a checagem do painel, que aqui não roda.
- **Kit:** `conferir_kit.py --base ... --release bloco8_1 --so-colunas` ([conferencia_kit_viva.json](base/conferencia_kit_viva.json)). A coluna refeita pelo kit é a da base (ROA até 1,8e-12, FCO/ativo até 2,8e-14, PL/ativo igual), sem linha sem par. A família oficial é a da v17 e não vale para outra amostra.
- **Estudo de exemplo** (`examples/estudo_accruals` sobre a base viva, em `data/estudos/accruals_viva_2`, que lê `data/live/bases/viva_20261125`): a mesma leitura da v17.
  - A1: −0,0835, p_bh 0,033, "resultado"; na v17, −0,0834, p_bh 0,034.
  - A2: −0,0567, "sensível: bh, bruta"; na v17, −0,0565.
  - n = 11.516, contra 11.513.
- **Release com a base:** a base foi copiada para `data/live/bases/viva_20261125` ([base/copiar.py](base/copiar.py)). O `bloco8_2` é o `bloco8_1` byte a byte mais `formation_rows` = `observacoes_auditadas` da base viva (`python -m marketdata atualizar base bloco8_2 --base data/live/bases/viva_20261125`).
  - Montado em staging (`--so-montar`), passa nas conferências da leitura e do catálogo.
  - Os múltiplos de 30/09/2026 dão Tenda R$ 3,31 bi, Schulz R$ 1,59 bi e BRST3 R$ 1,26 bi.
  - **Registrado em 26/11/2026**, depois da correção da deslistagem, como `latest` do catálogo vivo. A base copiada é a da rodada 3 corrigida. Por ser a única cópia e não ter release registrado, a cópia anterior, com o defeito, foi substituída.

**Kit, gabarito padrão:** a primeira execução padrão de `conferir_kit.py` nesta etapa apagou o conteúdo de `data/estudos/reproducao_v17/resultado/analises` e `grade` (saídas do próprio script, não versionadas, de 07/11). O `rmtree` parou nas pastas vazias: o OneDrive marca as pastas como somente leitura (marca de nuvem `0x9000e01a`, não junction), e o Windows recusa `rmdir` de pasta somente leitura. O passo das colunas foi conferido igual ao versionado (`--so-colunas`); o passo da família não foi refeito.

**Staging:** em 26/11/2026, com autorização, foram apagadas `bloco8_controle`, `vivo_bloco8_1` e `bloco8_formacao` (0,8 GB, sem ponto de reparse). Ficam, e só são apagados com autorização:
- **sustentam a base viva:**
  - `vivo_bloco7_1`, a trilha;
  - `bloco8_formacao_2`, a formação A e a B, que só existem lá; a `config_used.json` da base e a `trava.py` apontam para ela;
  - `bloco8_base_2`, as rodadas corrigidas, que a trava lê;
- **apagadas com autorização em 26/11/2026** (1,2 GB, sem ponto de reparse): `bloco8_base` (as rodadas antes da correção), `bloco8_controle_deslistagem` (o controle; o resultado está em `controle_deslistagem.json`) e `vivo_bloco8_2` (a montagem do release já registrado).
