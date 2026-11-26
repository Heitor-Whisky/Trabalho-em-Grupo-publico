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
