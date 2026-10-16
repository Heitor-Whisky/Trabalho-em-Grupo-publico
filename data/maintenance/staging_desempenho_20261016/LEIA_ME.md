# Staging da revisão de desempenho e qualidade (16/10/2026)

**Regra do projeto:** `C:\motor_execucoes` guarda só rodadas em curso. Terminada a rodada, os registros vão para o projeto, conferidos por sha256, e o staging é apagado com este registro.

Removidos em 16/10/2026: **8.388 arquivos, 27,8 GB** ([resumo.json](resumo.json), [removidos.csv](removidos.csv)).

| Alvo | O que era | Onde ficou o registro |
|---|---|---|
| `desempenho_20261016` (26,6 GB) | Rodada completa de conferência do motor (PIT, reapresentado e ICPC 09) | [conferencia_rodada.json](../../audits/desempenho_20261016/rodada_completa/conferencia_rodada.json): idêntica à v11.2 oficial, que fica em `data/audits/v11_2_20261005`. Logs, pontos de controle e manifestos em [registros](../../audits/desempenho_20261016/rodada_completa/registros/copia.json) |
| `piloto_desempenho` | Piloto do motor, 5 companhias | [piloto](../../audits/desempenho_20261016/piloto/) |
| `semente_0`, `semente_12345` | Pilotos da medição de semente da fase 4, usados hoje como referência do código anterior | [comparacao_pilotos.json](../../audits/melhorias_20261016/semente/comparacao_pilotos.json) e [comparacao_pit.json](../../audits/desempenho_20261016/piloto/comparacao_pit.json) |
| `perfil_base_c0` (e o `.json`) | Base v11.3.1 de teste, conferida idêntica à oficial | [LEIA_ME do desempenho](../../audits/desempenho_20261016/LEIA_ME.md) |
| `qualidade_teste` | Saída de teste do portão de qualidade | [qualidade_20261016](../../audits/qualidade_20261016/LEIA_ME.md) |
| `medir_reintegracao_antes`, `medir_reintegracao_depois` | Partições da medição da reintegração | [medicoes](../../audits/desempenho_20261016/medicoes/), com o sha256 de cada uma |
| `travas_fase_a1.log`, `travas_final.log` | Logs das travas | Copiados em `travas_fase_a1/` e `travas_final/` |
| `codigo_anterior` | Worktree do commit 1ae48a0, usado na medição controlada | [motor_antes.json](../../audits/desempenho_20261016/medicoes/motor_antes.json) |

**Proteções** ([remover_staging.py](remover_staging.py)):
- alvos explícitos;
- só dentro de `C:\motor_execucoes`;
- recusa junções e links, sem seguir nenhum;
- confere que os registros citados existem antes de remover.

A simulação ([resumo_simulacao.json](resumo_simulacao.json)) listou os mesmos arquivos.

**Falha no passo final:** o `git worktree remove` apagou a pasta do worktree, mas falhou ao apagar `.git/worktrees/codigo_anterior` (bloqueio do OneDrive). Os metadados foram removidos à mão e o `git worktree prune` confirmou. Como o script parou antes de gravar, o resumo e a lista vêm da simulação imediatamente anterior. O script foi corrigido para tolerar essa falha do git.
