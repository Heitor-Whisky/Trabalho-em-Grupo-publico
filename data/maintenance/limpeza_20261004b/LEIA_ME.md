# Limpeza de 04/10/2026 (b): o que deixou de ser necessário depois da base v9 e do painel v10g

Pedido do pesquisador: "faça limpeza do que não é mais necessário". A remoção principal tirou **36,8 GB** (34,2 GiB) em 1.819 arquivos. Somando as saídas da trava refeita depois (0,9 GB) e o rascunho da sessão (0,66 GB), saíram 38,3 GB. O disco C: ficou com 114,5 GiB livres.

| Grupo | Arquivos | Tamanho | O que era | Por que pôde sair |
|---|---:|---:|---|---|
| A. Rodadas v10f | 1.110 | 34,75 GB | `v10f_20261002/{pit_completo2,restated_completo2}`: `reintegrado/analytical_long.parquet`, `reintegrado/partitions` e `regeneracao/integration_partitions` | As 277 estão na v10g com os mesmos valores, conferidos antes (ver Efeitos). A v10f deixou de ser a entrega vigente. |
| B. Pastas vazias de `.test_runs` | 0 | 0 | 12 esqueletos de pastas sem nenhum arquivo, sobras da limpeza de 01/10 | Não tinham conteúdo. |
| C. Exportador do Excel | 4 | 0,13 GB | `PAINEL_FUNDAMENTOS_MESTRADO_{v10c,v10g,v10a,v6,v7,v8,v9}_export` na raiz | Pastas de trabalho que o exportador recria a cada exportação. Nada as lê. |
| D. Saídas das travas | 642 | 1,78 GB | `didatico_v9_20261003/travas/saida_*` (9), `didatico_v8_20261002/travas/saida_*` (7) e `didatico_v5_20261002/trava_v4/saida` | Saídas temporárias, que o próprio script declara apagáveis. Os resultados ficam em `resultado.json`. |
| E. Caches | 63 | 0,10 GB | `anos/` da COTAHIST em `round14/cotahist`, `cotahist_b3_recuperadas_20261003` e `cotahist_b3_20261002`, e os `__pycache__` de `data/` | São refeitos a partir das ZIPs e do código. Os leitores usam `cotacoes.parquet`, que fica. |

## Como foi feito

**Verificação de leitores.** Antes de remover, um agente por grupo candidato (cinco: v10f, `.test_runs`, exportador, travas e caches) procurou leitores de cada alvo no repositório: código, configurações, scripts, testes, documentos e manifestos. Um sexto agente, crítico, conferiu os cinco relatórios e procurou o que eles não acharam. Resultado:
- nenhum leitor da entrega v10g, da base v9, das travas ou dos testes;
- os efeitos estão listados abaixo.

Os scripts dessa verificação estão em [verificacao/](verificacao/), copiados da pasta de rascunhos antes que ela fosse esvaziada:
- `grupo_c_verif.py`: os dois `tables.json` eram iguais ao payload refeito por `build_payload` (v10g `486b0ca5…`, v10c `44db8f6c…`), e as cópias de `documented.mjs` eram iguais ao `HEAD` (`67944d23…`);
- `critico/`: buscas de leitores e de hashes em manifestos;
- `grupoA/`: inventário da v10f antes da remoção.

**Execução** ([executar_remocao.py](executar_remocao.py)). O script usa alvos explícitos e as proteções das limpezas anteriores:
- não segue junções nem links (nenhum foi encontrado);
- só remove dentro do projeto ou dos temporários do Claude;
- recusa arquivos versionados no git;
- registra as pastas que negam acesso, em vez de pulá-las em silêncio (nenhuma negou).

**Conferências.**
- **Simulação:** `--simular` listou os mesmos arquivos, sem erros.
- **Arquivos que ficam:** o script conferiu o sha256 de 10 deles antes e depois (`ficam_intactos = true` em [resumo_execucao.json](resumo_execucao.json)). Entre eles:
  - `pit_completo2/lacunas_final/celulas.parquet`, base da trava de lacunas da v10g;
  - os manifestos das rodadas v10f;
  - `metadados_v10f.parquet`;
  - os três `cotacoes.parquet`.

**Registros:**
- [removidos.parquet](removidos.parquet): grupo, caminho, bytes e sha256 de cada arquivo;
- `erros.csv`: vazio;
- `execucao.log`;
- [travas_manifestos/](travas_manifestos/): os `manifest.json` e `summary.json` de cada `saida_*`, guardados antes de apagar. Eram a única identidade dessas rodadas (código dos commits 76d65e6, d5a459a e cf23ae8).

**Pastas vazias.** Algumas pastas esvaziadas continuam existindo, com 0 arquivos: o Windows negou o `rmdir` pela marca de nuvem do OneDrive, como em 03/10. Exemplos: `reintegrado/partitions`, `regeneracao/integration_partitions`, `trava_v4/saida` e cinco pastas `*_export`. Não ocupam espaço.

## O que ficou

- **v10f** (`data/audits/v10f_20261002`):
  - lacunas (`lacunas/`, `lacunas_final/`);
  - `analytical_wide.parquet`, `manifest.json` e `checkpoints.json` do reintegrado;
  - os arquivos de topo da regeneração (configurações, manifestos, painel largo, mudanças das receitas);
  - `icpc09_completo2` inteira;
  - todos os insumos da raiz (`documents_v10f.parquet`, `*_candidate_accounts_v10f.parquet`, `*_config_v10f.json`, `run_*_completo2.json`), que `preparar_v10g.py` confere pelo sha256 e `preparar_amostra.py` usa como gerador das configurações;
  - `data/exports/v10f_20261002` inteira.
- **`.test_runs/round11_env`.** Fica, pela regra escrita em `COMECE_AQUI.md` e em `docs/operacao/ORGANIZACAO.md` ("Não apague"). A verificação mostrou que ele não é mais o ambiente do projeto:
  - o ambiente é o P314, segundo `catalogo.json`, `.vscode` e `README`;
  - o pandas e o plotly do `round11_env` já não atendem ao `pyproject.toml`.

  Removê-lo (cerca de 0,65 GB) depende de decisão do pesquisador. Antes, seria preciso:
  - editar essas duas regras;
  - trocar o interpretador em `docs/extrator/LEIA_ME.md`, `docs/INCOME_ATTRIBUTION_CONTROLS.md`, `docs/pesquisa/consistencia_das_series.md`, `docs/pesquisa/heranca_de_escopo.md` e `data/exports/ttm_integrado_20260926/LEIA_ME_TTM.md`;
  - guardar o `pyvenv.cfg` e o `pip freeze`.
- **Pastas que negam acesso.** São 208 pastas de topo em `.test_runs`, 4 subpastas de `round11_installed_pkg` e 17 pastas temporárias de pytest em `data/audits`, como `correcao_fundamentos_B_20260918/test_tmp_*` e `consistencia_mestrado_20260926/pytest_*`.
  - **Origem:** foram criadas entre 12 e 27/09 pelos usuários do sandbox do Codex e negam até a listagem ao usuário `hcarr`.
  - **Tamanho:** desconhecido.
  - **Como remover:** exige um shell elevado e a troca de ACL (`takeown`/`icacls`). Antes de apagar, é preciso listar o conteúdo e procurar junções: em 01/10 havia junções nessas mesmas ferramentas.

## Efeitos

**Continuam reproduzíveis:**
- a entrega v10g e o Excel v10g;
- a base v9 inteira;
- as travas de regressão (ver Verificação) e os testes;
- o Excel v10f, pela configuração documentada (`exportacao_documentada.json` só lê a pasta da entrega);
- a base v8, a partir do `metadados_v10f.parquet` guardado (pule `didatico_v8_20261002/preparar_metadados.py`);
- as comparações ICPC 09 contra a v10f.

**Deixam de rodar** (as saídas continuam guardadas, e cada script falha antes de gravar):
- **Pela remoção do grupo A:**
  - a entrega v10f, `data/exports/v10f_20261002/entregar.py`. Ele não foi editado: a entrega v10g o importa e registra o seu sha256;
  - `didatico_v8_20261002/preparar_metadados.py`;
  - `v10f_20261002/comparar.py`, `executar.sh`, `reintegrar_e_lacunas.sh`, `reintegrar_*_completo2.json` e `lacunas_*_completo2*.json`: uma nova reintegração ou novas lacunas da v10f exigem refazer as rodadas numa pasta nova;
  - a parte 2 de `teste_integracao/reintegracao_limitada.py`;
  - `desempenho_20261003/comparar_amostra.py` contra a v10f, nas rodadas PIT e reapresentada;
  - `v10g_20261003/comparar_filtrado.py` com o lado reapresentado da v10f. Ele passou a falhar com mensagem quando não há partições num dos lados; antes, compararia zero linhas e diria "idêntica".
- **Pela remoção do grupo D:** o modo `--so-comparar` das travas, até uma nova rodada completa.
- **Pela remoção do grupo E:**
  - os scripts da verificação independente da round14 (`round14/verificacao_independente/`) leem `cotahist/anos/`;
  - refazer os caches com `reavaliar_60.py` ou `extrair.py` regrava saídas versionadas, inclusive `universo_v9.parquet`, que a configuração v9 lê: confira com `git diff`.

**Trilha de cálculo.** A trilha `calculation_json` embutida das 277 companhias na PIT e na reapresentada da v10f deixou de existir. A v10g tem as mesmas células, com os mesmos valores e a trilha por referência (`desempenho_20261003/referencias_v10g.json`, todas resolvidas). As provas de que a v10g reproduz a v10f ficam só em registro:
- **Reapresentada:** `v10g_20261003/comparacao_filtrada_restated.json` e `desempenho_20261003/comparacao_v10f_v10g_restated.json`.
- **PIT:** dois saltos, `comparacao_pit_completa_v10g.json` e `comparacao_v10f_pit_completa.json`.

**Efeitos anteriores, registrados aqui:**
- **Limpeza de 04/10/2026 (a):** `verificar_referencias.py v10g` não tem mais `regeneracao/current/companies` para conferir as receitas substituídas na integração.
- **Antes desta limpeza:** o modo `base` de `desempenho_20261003/executar_amostra.sh` já dependia de `scratchpad/motor_base`, removido por `remover_worktree.py`.
- **Travas v6 e v7:** `didatico_v6_20261002/travas` e `didatico_v7_20261002/travas` já estavam sem `saida_*`, sem registro de remoção.

## Verificação depois da remoção

- **Testes:** suíte completa com o P314 e `MKL_THREADING_LAYER=sequential`: 857 passaram, nenhum falhou ([testes.log](testes.log)).
- **Travas da v9, modo completo:** formações v5 a v8 e bases v4 a v8 idênticas às saídas oficiais (`todas_identicas = true`; [log](../../audits/didatico_v9_20261003/travas/rodar_travas_20261004.log)), e `resultado.json` igual byte a byte. Esta rodada usou o código final da v9. A de 03/10 tinha rodado antes dos commits 56b5aac e 7a519ab, um ponto que ficou fechado aqui.
- **Saídas da trava:** os `saida_*` que ela gerou (326 arquivos, 0,89 GB) foram apagados com o mesmo script, em registro próprio:
  - [removidos_pos_travas.parquet](removidos_pos_travas.parquet);
  - `resumo_execucao_pos_travas.json`;
  - `travas_manifestos_pos_travas/`, com a identidade da rodada de 04/10.

## Mais efeitos e registros

**Copiados do rascunho para o projeto antes da limpeza:**
- `round14/verificacao_independente/`;
- `revisao_v9_20261003/retornos/verificacao_independente_scripts/`;
- `desempenho_20261003/teste_estresse_onedrive/`;
- esta pasta, `verificacao/`.

**Documentos atualizados:**
- `data/audits/README.md`;
- `v10g_20261003/LEIA_ME.md` e `desempenho_20261003/LEIA_ME.md`;
- `limpeza_20261003/LEIA_ME.md`, com um aviso de atualização;
- `round14/LEIA_ME.md`;
- os dois LEIA_MEs da COTAHIST;
- `revisao_v9_20261003/LEIA_ME.md`;
- `didatico_v9_20261003/LEIA_ME.md`, com a segunda rodada da trava;
- `docs/operacao/DEPENDENCIAS_P314.md`, que já citava evidências apagadas em 01/10;
- `ENTREGA_FINAL/catalogo.json` e `data/maintenance/README.md`.

**Ainda sem nota de remoção** (os efeitos estão descritos acima):
- `data/audits/v10f_20261002/LEIA_ME.md`, seção 5;
- `data/exports/v10f_20261002/LEIA_ME_V10F.md`, seção de reprodução;
- `data/exports/mestrado_didatico_v8_20261002/LEIA_ME_BASE_DIDATICA_V8.md`, passo `preparar_metadados.py`.

## Rascunho da sessão (último passo)

A pasta de rascunhos da sessão do Claude (`%TEMP%\claude\...\02401a8a-...\scratchpad`) foi esvaziada por último, depois que os agentes de verificação terminaram e que os scripts citados acima foram copiados. Saíram 969 arquivos (0,66 GB): cópias de trabalho, tabelas intermediárias e scripts de inspeção da v9 e da v10g. A pasta continua existindo, vazia. Registro: [removidos_rascunho.parquet](removidos_rascunho.parquet) e `resumo_execucao_rascunho.json`. As pastas de outras sessões e `tasks/` não foram tocadas.
