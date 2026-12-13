# Plano de entrega v17: correções e melhorias da revisão geral da v16.2

## Contexto

A v16.2 (`2112a82`) não tem erro generalizado, mas duas revisões de 30/10/2026 acharam problemas que afetam o texto do mestrado e erros localizados que passaram por todas as travas:

- revisão geral: `data/audits/revisao_geral_v16_2_20261030/LEIA_ME.md` (ids R, D, T, P abaixo);
- auditoria independente: `data/audits/auditoria_independente_v16_2_20261030/RELATORIO_AUDITORIA_V16_2.md` (ids AI1 a AI4).

As duas pedem o mesmo fim: uma revisão versionada e depois **congelar a base**. A v17 é essa entrega única: painel, formação, base e estimação refeitos, com a especificação declarada antes de estimar. **Depois da v17 a base congela**, salvo erro novo comprovado.

**Decisões do pesquisador (30/10/2026):**
1. Mercado: ln(B/M) e um só tamanho (`ln_me`) como principal; a atual fica como robustez; a troca é declarada como posterior aos resultados.
2. Soma aceita com rotas divergentes (1.503 células): mantém, com marca, cenário e documentação corrigida. **A B5 é encerrada como não adotada.**
3. B/M com PL dos controladores (`2.03 − 2.03.09`) como principal; o PL total fica como robustez.
4. Recuperação contábil por critério único, caso a caso, com leitura do documento. Raia 2012 e Mater Dei entram se a evidência sustentar, com alerta.
5. Staging da v16.2 pode ser apagado.

**Adotado por padrão (objete na aprovação, se discordar):**
- Liquidez em dois níveis da v14 confirmada, com `liquidez_v13` como cenário.
- O texto impreciso da Locamerica no LEIA_ME selado da v16.2 **não é editado**: vira errata no histórico, e o `PENDENCIAS` é corrigido.
- Efeitos fixos continuam estimados, mas `ln_me` e `ln_assets` saem da leitura principal, marcados como mecânicos.
- `.git` continua no OneDrive; a mudança fica para depois da defesa.
- `git rm --cached` das `previsoes` de v14.1 a v15.3, com o sha conferido nos manifestos e sem reescrever histórico. Isso vai além da decisão da v15.5 ("parar de versionar daqui em diante") e muda o que um clone das entregas preservadas contém.

## Regras de execução

- **Uma rodada por vez.** Rodadas pesadas em `C:/motor_execucoes`, destacadas, com vigia de memória. Durante rodada só se escreve código fora de `marketdata/`; nada de teste ou comparador.
- **Todo código de `marketdata/services` e `analytics` entra antes da rodada contábil.** Ele compõe a identidade da execução, e o `code` do manifesto tem de bater com o commit da entrega. Depois disso, essas pastas ficam congeladas até o fim da entrega.
- Valor novo atrás de chave nova, desligada por padrão. Com a chave desligada, a saída é idêntica à v16.2 (teste).
- Entregas preservadas não são editadas.
- Commit e push ao fim de cada fase, depois da suíte e do CI verde.
- Scripts P314 com `MKL_THREADING_LAYER=sequential`.

## Fase 0. Arrumação (sem mudar dados)

1. Remover `C:/motor_execucoes/v16_2_20261030` e `v16_2_piloto` por script no formato de `staging_v12_20261017` (`git show 3ce1fb4:data/maintenance/staging_v12_20261017/`): simulação, depois remoção, recusando junções. Registro em `data/maintenance/staging_v16_2_20261030/`. Antes, conferir a cópia por sha256 contra `copia_para_o_projeto.json`. **Fica** `rad_versoes_20261024`.
2. Versionar a pasta da revisão geral, com `v17` nos índices de `versionado/audits/README.md`.
3. Corrigir o `PENDENCIAS` (Locamerica: `FY_prior`/`YTD_prior`, janelas ÚLTIMO) e encerrar a B5.
4. Criar `docs/pesquisa/PLANO_V17.md` com este plano.

## Fase 1. Código e travas (sem mudar dados)

Cada item com teste. **Lock, com a trava-mestra como instrumento:**
- teste nulo: v16.2 reconstruída com as chaves desligadas contra a v16.2 entregue, zero células, dentro da tolerância da trava (1e-12 relativa, porque a formação tem ruído de regressão medido na fase 2 da v16);
- controle positivo: v16.2 contra v16.1 precisa achar exatamente as 174 células da base e as 98 do PIT, com as causas conhecidas.

**Motor e programa em `marketdata/services`, antes da rodada:**
- Detector mecânico de zerados por chave nova: janela consolidada zerada, individual não zero no mesmo documento e nenhum documento do período com consolidado; cobre fluxos e saldos (D4, D11). Molde: `curadoria()` e `_rule` em `versionado/audits/v16_20261028/preparar_v16.py`; usar prefixo novo em `prior_year_balance_zero_comparative_rules`.
- Validação na carga da política: entrada em versão posterior à observada (D12).
- `accept_key` com método do DFC em escopo excluído (`accepted_quarters.py:110`); literais mortos de `_hard_evidence`; tolerância por `analytical_scale` (`precision.py:34`).
- Marca de escala declarada errada e bloqueio perto de 1000× (D14).
- `market_signals.py`: leitura de `mktcap_serie_v2` para o portão; janela material estendida à classe irmã; preenchimento de lacuna na troca de classe; cenário de momento com segmentos compostos (D13).
- `formation_panel.py`/`return_crosscheck.py`: sucessão de liquidez entre emissores documentados; rótulos herdados de `concordante` refeitos; fila de janelas com barra de quebra B3; retorno até o último negócio como cenário.
- Código morto em `marketdata/services`: `accounting_controls.source_exponent`, `reintegrate_panel._write_bounded`, `return_crosscheck.vista_sessions`, depois de confirmar que não têm chamador.
- Programa: `rglob` em função única (P4); `export_documented` sem `_export` (P5); `research` com código de saída (P7); layout CVM (P8); `job_runner` com recusa por tarefa ativa ou RAM e vigia em `marketdata/` (P6); pequenos defeitos de download.

**Preparação e portões:**
- `estimation_preparation.py`: `inconsistent_flags` para a ponte do FCO; `formation_known_date` (máximo por formação) para o alvo winsorizado; período irregular com tolerância (D10).
- `research_gate.py`: `indicadores_recalculados` reaplicando `checks`; cobertura de `ln_assets`/`ln_me`; `complete_*`; excursão de quantidade e `|ln(me/mktcap)|>ln 2` (T7).
- `grid.py`/`models.py`: erro quando a marca falta (T8); limites pela função da preparação; ln(B/M) e variante de limites por conjunto; `same_sample.py` sem `mercado` fixo; **conjuntos de regressoras por modelo e mapeamento de conjunto para `complete_*`**, necessários para efeitos fixos sem tamanho nas mesmas linhas (`in_sample` hoje roda os três modelos com um só conjunto).
- `analyses.py`/`core.py`: Holm e BH, R² transversal, magnitude com desvio de dois sentidos, Clark-West padronizado, bootstrap por companhia, média só do passado.

**Trava-mestra da v17**, nova, sem herança em cadeia: sem `except SystemExit`; `schema`; recálculo de `_winsor` pelos limites; causa por célula; limite de magnitude em valor→valor; contagens de cenário com tolerância; rótulos reais; proibição de JSON antigo (T1 a T6, T10). Testes com caso que deve falhar.

## Fase 2. Curadoria com evidência (sem mudar dados)

Saída: `data/audits/v17_<data>/curadoria/` com um CSV por tema (caso, decisão, evidência, sha256, disponibilidade). **Downloads do RAD e IPE autorizados pela aprovação deste plano**, só para os casos listados.

| Tema | Trabalho | Regra de aceite |
|---|---|---|
| Valor de mercado (D1) | 5 companhias com `classe_pn_fora_do_conjunto`, incluindo Schulz e 004863; Altona, GMAT3, RDNI3, PRIO3, DOTZ3, JFEN3, NEXP3; triar as 415 linhas acima de 2× | Quantidade ou classe provada no FRE/ITR; testar se GMAT3 e PRIO3 leram ações em circulação |
| Sucessões (D3) | TIMS3, AESB3, SRNA3, AURE3; SMLS3 só se compatível com a v11.3 | Relação de troca em documento, no molde `sucessao_rumo3_rail3.json` |
| Escopo (D5, D6, D12) | 21 linhas com FCO nulo, Locamerica 1T18, Raia 2012, Mater Dei, 4 entradas | Consolidado inexistente no período, por documento; distinguir `documented_consolidated_absence` de equivalência; `basis` para janela ÚLTIMO |
| Zerados (D4, D11) | Lista do detector; ativo zero em 021393, 027570, 027650 | Extinção real fica; modelo zerado sai |
| Retornos (D8) | GSHP3, CTSA3, 29 barras fortes, marcas PDGR3/LUPA3/RCSL4/VIVR3 | Razão documentada ou suspensão |
| Reclassificação do FCO (D2) | 66 linhas da triagem; definir tolerância da ponte | Fonte CVM para os casos altos; tolerância fixada antes de estimar |
| Comparabilidade (AI2) | Raia 4Bio; Raia 2012; Mater Dei; quebras de apresentação do FCO | Alertas no formato de `alertas_comparabilidade_v16.csv` |
| Pendências sem rastro | Celesc, GPA 2020, Eletropaulo 2018-06, Smiles, direitos no preço mínimo | Fechar ou registrar no `PENDENCIAS` |

**Regra de saída:** caso sem evidência suficiente fica NA, como ausência justificada, com o motivo registrado. Nenhum tema segura a entrega.

**Ponto de parada:** apresento a lista final do que muda, por tema e com contagem de linhas, antes da rodada.

## Fase 3. Painel contábil v17

Molde: `versionado/audits/v16_2_20261030/` (derivar por substituição **conferida**).

1. Política de escopo v17 e catálogo de controles v8; correções de escala de Springer e IGB.
2. Conta nova: entrada em `basic_dictionary_v15.json`, regra para ausência da conta (ausente não vira zero), `RESTATED_VARS` e `dictionary_supplement`. **As contas candidatas vêm do dicionário (`quarterly_research.py:205-220`), então `2.03.09` exige nova extração sobre os cerca de 205 pacotes da CVM** (`preparar_v16.py:432-445`). É um passo pesado: tempo e memória são medidos antes num piloto, com vigia, e o resultado entra no ponto de parada da Fase 2.
3. Piloto de PIT nas companhias afetadas, com gate contra a medição.
4. Rodada completa (cerca de 2,5 h, mais a extração), cópia conferida, comparador por companhia com lista fechada de causas, release com as orientações corrigidas herdadas, Excel do painel.

## Fase 4. Formação v17

1. Capitalização v17 em `data/research/ff3_capitalizacao_v17_<data>/`, por `corrigir.py` no molde da v15 (dicionário `EVIDENCE`), gravando `me_documental`.
2. Sucessões em `signal_previous_selection_predecessors`, `sucessoes_liquidez` e `SUCCESSORS`; `maturity_predecessors` alinhado.
3. Correções de retorno.
4. Variantes de limiar e trava com causas novas (`capitalizacao`, `sucessao`, `retorno`).

## Fase 5. Base v17

- Configuração achatada a partir da v16.2. `bm` com PL dos controladores; `ln_bm` com `log_ratio` em `estimation_preparation.py` e `research_gate.py`; `ln_assets` fora do mercado principal.
- `cfo_assets_pct` com a ponte do FCO. Marcas novas: `cfo_ponte_divergente`, `ttm_rotas_divergentes` e as de capitalização, na camada de `montar_marcas_*`.
- Alertas de comparabilidade v17.
- Cenários: novos por marca; `bm_pl_total`; `bm_nivel_dois_tamanhos`; retirar `sem_mills`, `sem_escala_suspeita`, `sem_datas_alem_do_painel`; rever `continuidade_sem_ponte`.
- Gretl (AI4): novo ponto de partida do `.inp`; amostra principal ativa ao abrir; fatores até 08/09/2026.
- Trava-mestra e portão com `require`.

## Fase 6. Estimação v17

1. **Antes de estimar**, commit de `docs/pesquisa/ESPECIFICACAO_V17.md`: família curta de hipóteses, modelos, amostra, tolerâncias, tratamento dos efeitos fixos e o registro de que as 26 datas fora da amostra não são teste virgem.
2. `examples/estimate_v17.json`:
   - dependente bruta ao lado da winsorizada;
   - Holm e BH na família;
   - limites por conjunto como variante;
   - média só do passado e efeitos fixos sem tamanho;
   - marcas de TTM na grade;
   - long-short bruto;
   - treino respeitando `formation_known_date` (AI1).
3. **Decomposição:** estimar também a especificação antiga sobre a base v17, separando efeito dos dados e efeito da especificação.

## Fase 7. Programa e documentação

- Interface: Tarefas com `estimate` (P1); Resultados em `desde_2012`, `t_duplo` e tabela principal, com chave nova no catálogo (P2); aviso na Exportação (P3).
- CI: Python fixo, cache, `pip check`, `ruff`, filtros de caminho (P12).
- Testes de integração de `deliver` e `execute`.
- Código morto fora de `marketdata/services|analytics` removido (`parser_legacy`, `utils/encoding.py`); `build_round5_report.py` movido. **Esta fase não toca `marketdata/services` nem `analytics`.**
- Referência da CLI gerada do `argparse`; `GIT_VERSIONAMENTO.md` alinhado; roteiro "como fazer uma versão".
- Retenção: `git rm --cached` das `previsoes` antigas, como adotado acima; remover as 5 pastas `PAINEL_*_export/` (430 MB).
- `scripts/nova_versao.py`, para copiar configurações e cadeia com conferência (P10). Só o gerador; a generalização das travas já vem da trava-mestra.

## Fase 8. Entrega e congelamento

1. LEIA_MEs, `cadeia_v17.json`, catálogo `current_v17`, guias, errata da Locamerica no histórico.
2. Planilha com data e contagens calculadas, sem literal, e teste que procura data e versão no texto (T9).
3. Selo duas vezes, suíte, `verificar_clone`, commit, push, CI.
4. Pergunto antes de apagar o staging da v17.
5. Marcar a base como congelada no `PENDENCIAS`.

## Verificação

- **Lock de neutralidade (Fase 1):** chaves desligadas reproduzem a v16.2.
- **Comparador (Fase 3):** nenhuma célula sem causa da lista fechada.
- **Trava-mestra (Fases 4 e 5):** toda célula alterada tem causa por célula; casos sabidos conferidos: Schulz, Altona, Magalu, Casas Bahia, Armac, GSHP3, Locamerica.
- **Reprodução independente:** `v1_` a `v4_` da revisão reexecutados na v17; controle `t_duplo` de novo.
- **Testes de falha:** cada fraqueza T1 a T8 com teste que quebraria antes da correção.
- **Ponta a ponta:** `python scripts/rodar_entrega.py .../cadeia_v17.json --listar`, suíte, CI e interface aberta em Tarefas e Resultados.
- **Critério de saída:** ROA, momento e B/M lidos só pela família pré-declarada; nenhuma especificação escolhida por significância depois da Fase 6.

## Fora desta entrega

- Fase 6 do plano v16 (NEFIN novo e ITR 3T26): depende de calendário.
- Reescrita do histórico do git e `.git` fora do OneDrive.
- Divisão de `estimation_preparation.py`.
- Formação reproduzível byte a byte.
- D15 (preço de classe fina) só como marca e limitação, sem regra nova de preço.
