# Pedido D1b ao PC: a prova do desempate no commit final do PR 91 (13/12/2026)

Tópico "Programar o desempate pelo documento seguinte". Condição C1 da 2ª conferência da revisão independente: a D1 rodou em 8da9623, antes da chave `only_original_annual` (decisão do pesquisador de 13/12/2026, 20:31 UTC, "Só com anual da DFP original"). Só leitura, uma conferência leve; não rodar durante rodada pesada nem junto de outra conferência.

**Código:** branch `claude/project-thread-ey62gg` do repositório público (PR 91), no último commit (o worktree `C:/motor_execucoes/wt_desempate` da D1 serve: `git fetch` e `git checkout` do commit novo).

**Entradas e comando:** os mesmos da D1 (`PEDIDO_D1.md` desta pasta), com saída em `versionado/audits/desempate_documento_seguinte_20261213/pc/parte_d1b`.

**O que se espera** em `prova_m1b_resumo.json`:
- `trava.anuais_originais` preenchido (a lista dos anuais lidos na DFP da própria data);
- `soma_regra` = 49 (a medição Q1 da D1);
- `anual_refeito` (veredito `annual_restated`) de 431 para cima, porque o anual é conferido antes da outra perna;
- qualquer diferença do 49 listada em `prova_m1b_divergencias.csv` com a causa no `LEIA_ME.md`.

**Saída:** commit no branch `claude/desempate-prova-20261213` do público (o da D1) e push; não mexer no branch do PR.
