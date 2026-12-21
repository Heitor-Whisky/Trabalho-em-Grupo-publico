# Arquivos soltos dos worktrees das provas E5i a E5p

Guardei o que não estava no git, antes de remover os worktrees `ff3_fonte_20261213/repo_e5i*` a `repo_e5p_*`. Os 9 worktrees são do repositório `ff3_fonte_20261213/repo/.git`, não do `fundamentos.git`.

Cada pasta tem:
- **`HEAD.txt`:** o commit do worktree.
- **`status.txt`:** o `git status --porcelain --untracked-files=all`.
- **Os arquivos não rastreados**, no mesmo caminho relativo:
  - `config/ff3/v2_25_pacote_pc_<prova>.json`: a config da rodada de cada prova. Só traz caminhos e chaves de regra.
  - `repo_e5i/versionado/insumos/ff3/rad_conferencia/conferencia_coleta.json`: o resumo da conferência da coleta RAD, com 1.263 bytes.
- **`repo_e5k_4cd9/diff.patch`:** a única mudança rastreada não commitada, uma linha do `e02`, em `_tesouraria_fre_para_leitura`. A janela das emitidas passa de comparação de datas para `0 <= (data_ref - ref).days <= janela_emitidas`. Era um teste local da E5k.

**O que ficou de fora:**
- As pastas ignoradas `logs/`, que estavam vazias (0 KB) em todos.
- `__pycache__`.

**Credenciais:** procurei `sk-`, `api_key`, `token`, `senha`, `password`, `secret`, `bearer` e `authorization` e não achei nada.
