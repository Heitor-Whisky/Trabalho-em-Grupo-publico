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
