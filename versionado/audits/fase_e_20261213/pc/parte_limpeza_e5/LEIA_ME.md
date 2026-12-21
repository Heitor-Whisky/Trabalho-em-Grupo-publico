# Limpeza da fase E no PC: lista para autorizar

**Nada foi apagado.** Esta pasta só lista o que existe e propõe uma classe para cada item. A lista completa, com tamanho, data e motivo, está em `lista.csv`. Os tamanhos são de `du -sm`, em MiB.

## Como conferi (21/12/2026, por volta das 15:00 no horário do PC)

- **Trava e processos:** a `C:/motor_execucoes/pesado.lock` não existia e não havia nenhum processo Python rodando. Nenhuma rodada da FF3 estava usando as pastas no momento.
- **Junctions:** nenhuma das 25 pastas tem link ou junction até 3 níveis abaixo. Não segui nenhum.
- **Configs e espelhos:**
  - Procurei os nomes das pastas em todos os `.json`, `.csv`, `.sh`, `.py`, `.toml` e `.yaml` de `C:/motor_execucoes`, fora as próprias pastas, e em `config/` do repositório.
  - Nenhum `v2_25_pacote*.json`, `insumos_v2_25*.csv`, `ff3_espelhos` ou `ff3_documentos_extra_20261220` cita alguma delas.
  - Só os scripts da própria fase E as citam, em `fase_e_20261214` e `pc/parte_e5*`. São registros históricos, não entradas de rodada.
- **Worktrees:** os 10 worktrees estão em HEAD destacado do `C:/repositorios/fundamentos.git`, todos com `git status` limpo. Saem com `git worktree remove`, sem `--force`, e os commits continuam no repositório.
- **Downloads e fontes:**
  - Os 10 zip de `dfp_rad_e5t_20261220` têm o mesmo sha256 dos que estão em `ff3_documentos_extra_20261220/docs`.
  - Comparei `fontes_e5u_20261220/fontes` com a origem no OneDrive (`Trabalho Fama 3 Fatores/ff3_v2_25/fontes`) pela lista de arquivos. A cópia tem os 23.889 arquivos da origem, mais os mesmos 10 DFP, em `recuperacoes_e5u/docs`. Não comparei o conteúdo, para não forçar o download dos 4 GB do OneDrive.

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
- **`dfp_rad_e5t_20261220` (61 MiB):** é o download original. Os 10 zip estão iguais em `ff3_documentos_extra_20261220`; aqui sobra só o `indice.csv`. Recomendo manter, porque é pequeno e guarda a origem do download.

**Manter:**
- `ff3_pacote_v2_25_e5z3` e `repo_e5z3_1515`: são a prova do PR 129 mesclado.
- `ff3_documentos_extra_20261220`: é insumo declarado e está fora da lista.
- Os logs em `fase_e_20261213` (144 MiB) e `fase_e_20261214` (383 MiB) também ficam fora da lista.

## Como apagar, quando autorizado

- **Worktrees:** `git --git-dir=C:/repositorios/fundamentos.git worktree remove <caminho>`, sem `--force`. Se aparecer alguma mudança não commitada, paro e aviso.
- **Pacotes:** apago só se nenhum processo estiver rodando e a trava estiver livre.
