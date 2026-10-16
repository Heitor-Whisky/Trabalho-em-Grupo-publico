# Limpeza de 05/10/2026: o que ficou defasado depois da base v11.1

Pedido do pesquisador: "execute nova rodada de limpeza de arquivos defasados e obsoletos". Os grupos A, B e C foram aprovados um a um; o D (`.test_runs/round11_env`) ficou. A remoção tirou **11,6 GB** (10,8 GiB) em 2.272 arquivos, sem erros. O disco C: passou de 56 para 67 GB livres.

| Grupo | Arquivos | Tamanho | O que era | Por que pôde sair |
|---|---:|---:|---|---|
| A. Rodadas v10g | 1.007 | 10,98 GB | `v10g_20261003/pit`: `reintegrado/analytical_long.parquet` e `regeneracao/integration_partitions`. `v10g_20261003/restated`: `reintegrado/analytical_long.parquet`, `reintegrado/partitions` e `regeneracao/integration_partitions` | O painel v10g é o da base v9, duas versões atrás. A entrega v10g, o seu Excel e a base v9 ficam completos, e as 335 companhias estão no painel v11. É o mesmo corte feito na v10f em 04/10. |
| B. Exportador e caches | 341 | 0,09 GB | `PAINEL_FUNDAMENTOS_MESTRADO_v11_export` e esqueletos `*_export` na raiz; `__pycache__` do projeto (código, testes, `ui/`, `data/`); `.pytest_cache` | Pastas de trabalho que o exportador recria a cada exportação e caches do Python e do pytest. |
| C. Rascunho da sessão | 924 | 0,53 GB | Pasta temporária desta sessão do Claude: formações de teste, pickles do índice IPE, PDFs e tabelas de conferência dos coletores e verificadores | Temporários. Os 122 scripts `.py` e notas `.md` foram copiados antes para [rascunho_scripts/](rascunho_scripts), entre eles os scripts dos verificadores do E01, E03b, E04, E17b, E17c e E19. |

## Verificação de leitores (antes de propor)

Busca nos arquivos de texto do projeto inteiro (código, configurações, scripts, testes, manifestos e documentos), inclusive em `data/`, que o `.gitignore` esconde das ferramentas de busca:
- **A:**
  - a entrega do painel v11 (`data/exports/v11_20261004/entregar.py`) e as lacunas da v11 só leem `v10g/pit/lacunas_final`, que fica;
  - `referencias_v9.json` registra só manifestos e configurações pequenas, que ficam;
  - as auditorias independentes leem as rodadas da **v11**, que ficam inteiras;
  - os scripts 01 e 03 do E07 da revisão v11 leem `v10g/pit/reintegrado/partitions`: essa pasta **ficou**, para eles continuarem reproduzíveis.
- **Ficaram de fora da proposta, depois da busca:**
  - as pastas `workspace/` das coletas do Yahoo: guardam os snapshots que as bases v5 a v11.1 citam em `source_entry_snapshot`, como proveniência dos retornos;
  - as pastas `tmp/` dos temas de evidência: são etapas que `decidir.py` e `diagnosticar.py` leem.
- **Também ficam:**
  - as rodadas da v11 (painel vigente);
  - as ZIPs da COTAHIST (`round3/raw`) e as tabelas canônicas da CVM (`round5`);
  - as entregas antigas;
  - a pasta da auditoria independente da v11.1 (`auditoria_independente_v11_1_20261005`), de outra sessão ativa;
  - o `.git`, que é só histórico empacotado (11,3 GiB, sem lixo).

## Execução

[executar_remocao.py](executar_remocao.py) segue o modelo de [limpeza_20261004b](../limpeza_20261004b/executar_remocao.py), com alvos explícitos e as mesmas proteções:
- não segue junções nem links (nenhum foi encontrado);
- só remove dentro do projeto ou dos temporários do Claude;
- recusa arquivos versionados no git;
- registra as pastas que negam acesso (nenhuma negou).

A simulação (`--simular`) listou os mesmos 2.272 arquivos, sem erros.

**Arquivos e pastas que ficam:** o script conferiu antes e depois o sha256 de 13 arquivos e o número de arquivos de 4 pastas (`ficam_intactos = true` em [resumo_execucao.json](resumo_execucao.json)):
- `v10g/pit/lacunas_final/celulas.parquet`, manifestos, configurações e painel largo da v10g;
- `documents_v10g.parquet` e `metadados_v10g.parquet`;
- os painéis v10g e v11;
- o painel longo da v11 e `metadados_v11.parquet`;
- as pastas `v10g/pit/reintegrado/partitions` (335 arquivos), `v10g/icpc09` e as rodadas PIT e reapresentada da v11.

**Registros:**
- [removidos.parquet](removidos.parquet): grupo, caminho, bytes e sha256 de cada arquivo;
- `erros.csv`, vazio;
- `execucao.log`.

**Pastas vazias:** algumas pastas esvaziadas podem continuar existindo, com 0 arquivos, porque o OneDrive nega o `rmdir`. Não ocupam espaço.

## Depois da remoção

- **Testes:** a suíte passa por inteiro, com 883 testes ([testes.log](testes.log)).
- **Travas de regressão** ([rodar_travas_pos_limpeza.py](rodar_travas_pos_limpeza.py), saídas em [travas/](travas)): o mesmo `rodar_travas.py` da revisão v11.1, gravando aqui para não sobrescrever o registro oficial. O [resultado.json](travas/resultado.json) é idêntico, tabela a tabela, ao [registro oficial da v11.1](../../audits/revisao_v11_1_20261004/travas/resultado.json):
- as formações v5 a v9, v11-a e v11 e as bases v4 a v9, v11-a e v11 reproduzem as saídas oficiais;
- a única exceção é a já conhecida: a formação intermediária v11-a sem correções, cuja saída oficial é anterior à entrada da Fictor nos insumos ([conferência](../../audits/revisao_v11_1_20261004/travas/conferencia_v11a_sem_correcoes.json)).

Nenhuma saída dependia do que foi removido.

## Efeitos

**Continuam reproduzíveis:**
- a entrega v11 e as bases v4 a v11.1;
- a entrega v10g e o Excel v10g, como arquivos;
- os scripts do E07;
- as auditorias independentes.

**Deixam de rodar** (as saídas continuam guardadas; cada script falha antes de gravar):
- a entrega v10g, `data/exports/v10g_20261003/entregar.py`, que lê o painel longo da v10g;
- `data/audits/didatico_v9_20261003/preparar_metadados.py`. O `metadados_v10g.parquet` que ele gerou fica, e a base v9 e o marco v11-a leem esse arquivo;
- as comparações das rodadas v10g contra a v10f (`data/audits/v10g_20261003/comparar_filtrado.py`); os resultados ficam em `comparacao_filtrada_*.json`.

Para refazer qualquer um deles, é preciso rodar de novo as rodadas PIT e reapresentada da v10g (`desempenho_20261003/configs/run_*_v10g.json`).

## Pendências que continuam com o pesquisador

- **`.test_runs/round11_env`** (0,68 GB): é obsoleto, mas está protegido por regra escrita em `COMECE_AQUI.md` e `docs/operacao/ORGANIZACAO.md`. Ver [limpeza_20261004b](../limpeza_20261004b/LEIA_ME.md).
- **Pastas criadas pelo sandbox do Codex que negam listagem:** 230 pastas em `.test_runs` e `data/audits`. Remover exige um shell elevado e `takeown`/`icacls`.
