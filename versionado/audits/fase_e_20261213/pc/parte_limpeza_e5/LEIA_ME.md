# Limpeza da fase E no PC: lista para autorizar

**Nada foi apagado.** Esta pasta só lista o que existe e propõe uma classe para cada item. A lista completa, com tamanho, data e motivo, está em `lista.csv`. Os tamanhos são de `du -sm`, em MiB.

## Como conferi (21/12/2026, por volta das 15:00 no horário do PC)

- **Trava e processos:** a `C:/motor_execucoes/pesado.lock` não existia e não havia nenhum processo Python rodando. Nenhuma rodada da FF3 estava usando as pastas no momento.
- **Junctions:**
  - Nenhuma das 25 pastas tem link ou junction até 3 níveis abaixo.
  - Também não há nenhum ponto de nova análise (reparse point) em `C:/motor_execucoes` nem no nível logo abaixo, então nenhuma junction aponta para elas de fora.
  - Não segui nenhuma.
- **`ff3_espelhos` (804 MiB):** guarda `raw_b3_cotahist`, `round3_raw`, `round3_raw_origens.json` e três logs de contagem da nuvem. Nenhum desses arquivos cita as pastas da lista.
- **Configs e espelhos:**
  - Procurei os nomes das pastas em todos os `.json`, `.csv`, `.sh`, `.py`, `.toml` e `.yaml` de `C:/motor_execucoes` e em `config/` do repositório.
    - Ficaram de fora as próprias pastas, os pacotes, `.git`, `fase_e_20261214` e `wt_fase_e2`.
    - O grep terminou com código 1 (nenhum achado), não 124 (tempo esgotado). A busca foi completa.
  - Nenhum `v2_25_pacote*.json`, `insumos_v2_25*.csv`, `ff3_espelhos` ou `ff3_documentos_extra_20261220` cita alguma delas.
  - Só os scripts da própria fase E as citam, em `fase_e_20261214` e `pc/parte_e5*`. São registros históricos, não entradas de rodada.
- **Worktrees:** os 10 worktrees estão em HEAD destacado do `C:/repositorios/fundamentos.git`, todos com `git status` limpo. Saem com `git worktree remove`, sem `--force`, e os commits continuam no repositório.
- **Downloads e fontes:**
  - Os 10 zip de `dfp_rad_e5t_20261220` têm o mesmo sha256 dos que estão em `ff3_documentos_extra_20261220/docs`.
  - Comparei `fontes_e5u_20261220/fontes` com a origem no OneDrive (`Trabalho Fama 3 Fatores/ff3_v2_25/fontes`).
    - A cópia tem os 23.889 arquivos da origem, todos com o mesmo tamanho, mais os mesmos 10 DFP, em `recuperacoes_e5u/docs`.
    - Na origem, 23.870 arquivos estão fixados e nenhum está só na nuvem. A cópia não existe para evitar download: existe porque as rodadas ficam em `C:/motor_execucoes`, já que o OneDrive trava arquivos.
    - Não comparei o conteúdo byte a byte.

## Resumo

| classe | itens | MiB | GiB |
|---|---|---|---|
| **pode apagar** | 11 pacotes + 8 worktrees | 8.531 | 8,3 |
| perguntar | 4 | 5.075 | 5,0 |
| manter | 2 | 916 | 0,9 |

**Pode apagar (8,3 GiB):**
- **Pacotes de provas encerradas:**
  - `_e5u2`
  - `_e5w` e `_e5w_controle`
  - `_e5y`, `_e5y_controle`, `_e5y2`, `_e5y2_controle` e `_e5y3`. Estavam guardados até o seu OK.
  - `_e5z2`, já superado pela E5z3, que publicou a comparação contra ele.
  - As duas parciais `_e5z2_parada_*`.
- **Worktrees limpos:**
  - `repo_e5u2_8f05` e `repo_e5w_7fe9`
  - `repo_e5y_238d`, `repo_e5y_c6a5` e `repo_e5y_eb78`
  - `repo_e5z2_4688`, `repo_e5z2_e815` e `repo_e5z2_f754`

**Perguntar (5,0 GiB):**
- **`fontes_e5u_20261220` (4,0 GiB):** pela lista de arquivos, tudo o que está nela existe também na origem do OneDrive ou em `ff3_documentos_extra_20261220`. Recomendo apagar. Antes estava marcada para manter.
- **`ff3_pacote_v2_25_e5u` e `repo_e5u_d853`:** são prova encerrada e worktree limpo. Também estavam marcados para manter.
- **De onde vem a ordem de manter:** ela veio numa nota do coordenador durante as provas seguintes, quando a E5u ainda servia de base de comparação. Os arquivos da parte_e5u não registram outro motivo, e hoje nenhuma config de rodada lê essas pastas.
- **`dfp_rad_e5t_20261220` (61 MiB):** é o download original. Os 10 zip estão iguais em `ff3_documentos_extra_20261220`; aqui sobra só o `indice.csv`. Recomendo manter, porque é pequeno e guarda a origem do download.

**Manter:**
- `ff3_pacote_v2_25_e5z3` e `repo_e5z3_1515`: são a prova do PR 129 mesclado.
- `ff3_documentos_extra_20261220`: é insumo declarado e está fora da lista.
- Os logs em `fase_e_20261213` (144 MiB) e `fase_e_20261214` (383 MiB) também ficam fora da lista.

## Pastas mais antigas, fora da lista da nota (perguntar)

São 22 pastas, com 10.163 MiB (9,9 GiB) no total:
- **Pacotes das provas E5i a E5p:** 10 pastas, 3.606 MiB, entre elas `_e5k_falha_1`. As pastas `_e5i_r3` e `_e5p` tinham ordem de manter.
- **Worktrees `repo_e5i` a `repo_e5p_2115`:** 9 worktrees, 4.920 MiB.
  - Todos têm a config da rodada não rastreada.
  - O `repo_e5i` tem também um `conferencia_coleta.json`.
  - O `repo_e5k_4cd9` tem o `e02` modificado.
  - Por isso, `git worktree remove` sem `--force` recusaria. Precisam de decisão à parte: guardar os arquivos soltos antes ou forçar.
- **Worktrees limpos `wt_e5d_codigo`, `wt_e5e_codigo` e `wt_e5f_codigo`:** 1.637 MiB.

A E5v não tem pacote próprio: só deixou logs, em `fase_e_20261214/e5v`.

## Como apagar, quando autorizado

- **Worktrees:** `git --git-dir=C:/repositorios/fundamentos.git worktree remove <caminho>`, sem `--force`. Se aparecer alguma mudança não commitada, paro e aviso.
- **Pacotes:** apago só se nenhum processo estiver rodando e a trava estiver livre.

## Limpeza feita em 21/12/2026, autorizada no cartão das 19:02 UTC

Heitor escolheu "Apagar as 8,3 GB e a cópia de 4 GB".

**O que saiu** (o registro está em `apagado.csv`, com caminho, bytes, número de arquivos, método e data):
- os 11 pacotes da classe "pode apagar";
- a `fontes_e5u_20261220`;
- os 8 worktrees, removidos com `git worktree remove` sem `--force`.

**O que conferi antes:**
- A trava estava ausente e nenhum Python rodava.
- Nenhum reparse point existia nas pastas, nem em `C:/motor_execucoes` ou no nível logo abaixo.
- Os 8 worktrees tinham `git status` limpo.

**Os 10 zip de `ff3_documentos_extra_20261220`** batem com o sha256 declarado em `config/ff3/insumos_v2_25.csv` antes e depois da limpeza, 10 de 10 nas duas vezes (`sha_extra_antes.txt` e `sha_extra_depois.txt`).

**Espaço:** o C: passou de 13 GiB livres para 25 GiB (26.863.730.688 bytes).

**Ficaram:**
- `ff3_pacote_v2_25_e5u` e `repo_e5u_d853`;
- `dfp_rad_e5t_20261220`;
- a E5z3 e o `repo_e5z3_1515`;
- `ff3_documentos_extra_20261220`;
- as provas E5i a E5p e os `wt_e5d/e/f_codigo`;
- tudo da FF3.

## Provas antigas E5i a E5p e wt_e5d/e/f: fase 1, salvar e conferir (21/12/2026; nada apagado)

Heitor autorizou às 19:28 UTC: "Se puderem ser apagadas ou colocadas em backup sem comprometer nada, pode seguir". O coordenador pediu fazer em duas fases. Esta é a primeira; a segunda espera a confirmação dele.

**O que conferi:**
- **Trava e processos:** a trava estava ausente e não havia nenhum Python rodando.
- **Referências:** procurei os nomes das 22 pastas em todos os `.json`, `.csv`, `.sh`, `.py`, `.toml` e `.yaml` de `C:/motor_execucoes`. O grep terminou com código 0 e achou só dois arquivos: o mesmo resumo da limpeza C6, de 15/12, em duas cópias, `resumo_apagar2_passada1.json`. Ele cita o `wt_e5f_codigo` como lugar onde um teste lia outras pastas; nenhuma rodada lê o `wt_e5f_codigo`. Nenhuma config, insumo, espelho ou `documentos_extra` cita as pastas.
- **Junctions:** nenhuma aponta para elas; a conferência é a mesma da etapa anterior.
- **Worktrees:**
  - Os 9 `repo_e5i` a `repo_e5p_2115` são do `ff3_fonte_20261213/repo/.git`. Têm arquivos soltos, e guardei tudo em `salvos/`.
  - Os `wt_e5d/e/f_codigo` são do `fundamentos.git` e estão limpos.
  - Em todos, a pasta ignorada `logs/` está vazia.
- **Resultados publicados:** `pc/parte_e5d`, `e5e`, `e5f`, `e5i`, `e5j`, `e5k`, `e5l`, `e5m`, `e5o`, `e5o_conversoes` e `e5p` estão todos no git, com LEIA_ME e CSVs, e nenhum arquivo local fica fora do git.
  - A exceção é a `parte_e5n`: os 18 arquivos dela ficam só no disco, em `wt_fase_e2`, pela regra de não pôr essa pasta no git.
  - Isso não muda com a limpeza: o pacote `_e5n` sai, mas a `parte_e5n` local fica.

**Para a fase 2:**
- Os 10 pacotes saem com `rm`.
- Os `wt_e5d/e/f` saem com `git --git-dir=C:/repositorios/fundamentos.git worktree remove`, sem força.
- Os 9 `repo_e5*` saem com `git -C ff3_fonte_20261213/repo worktree remove`. Os que recusarem por causa dos arquivos já salvos saem com `--force`, e só esses.

## Provas antigas: fase 2, apagado em 21/12/2026

Autorização: a mensagem de Heitor das 19:28 UTC, com a confirmação do coordenador às 19:32 UTC. O registro está em `apagado_e5i_e5p.csv`: 22 itens, com 10.485.117.411 bytes (9,77 GiB).

**O que saiu:**
- **Os 10 pacotes, `_e5i` a `_e5p`:** saíram com `rm`, depois de eu conferir de novo que não havia link nem reparse point dentro deles.
- **`wt_e5d/e/f_codigo`:** saíram com `git worktree remove` no `fundamentos.git`, sem força.
- **Os 9 `repo_e5*`:** o `git worktree remove` no `ff3_fonte_20261213/repo` recusou todos sem `--force`. Antes de forçar cada um, conferi duas coisas:
  - o `git status` era idêntico ao `status.txt` salvo;
  - cada arquivo solto era igual, byte a byte, ao de `salvos/`, e o diff era igual ao `diff.patch`.

  Só depois disso usei `--force`.

**O que conferi depois:**
- Rodei `git worktree prune` nos dois repositórios. Nenhum branch ou commit foi apagado.
- Os 10 zip do `documentos_extra` continuam batendo com o sha256 declarado: 10 de 10 (`sha_extra_depois_e5i_e5p.txt`).

**Espaço:** o C: passou de 26 GiB livres para 36 GiB (37.874.991.104 bytes).

**O que ficou:**
- `ff3_v2_25`;
- `ff3_documentos_extra_20261220`;
- os pacotes da FF3, entre eles `_r3`, `_r27`, `_r28b`, `_r29` e `_r29x`;
- a `parte_e5n` local;
- `_e5u`, `repo_e5u_d853`, `dfp_rad_e5t_20261220`, a E5z3 e o `repo_e5z3_1515`.
