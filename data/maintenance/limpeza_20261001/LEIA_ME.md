# Limpeza geral de 01/10/2026

O pesquisador aprovou a remoção de quatro categorias de arquivos obsoletos ou superados, depois da entrega da v10b e da adoção da base didática v3 sobre a v10b. Foram removidos cerca de **86 GB**, e o disco C: passou de 21 GB para 106 GB livres.

## O que foi preservado

- **Fecho de dependências** das entregas atuais e da próxima etapa, listado em [manter.txt](manter.txt), com 213 itens e gerado por [fecho_dependencias.py](fecho_dependencias.py):
  - o run v10b (os 60 insumos que o próprio `regenerate` verifica);
  - a entrega e o Excel v10b;
  - a base didática v3 oficial;
  - o painel v9 usado como base das colunas não contábeis;
  - os brutos da CVM e da B3, o canônico e o liberado do round5, `documents.parquet` e o round12 (DFP 2010).
- **Arquivos versionados no git:** todos.
- **Pastas preservadas:**
  - `data/analysis`, com resultados de regressão no Gretl;
  - `data/work`;
  - `data/maintenance`;
  - a geração ativa do extrator (`data/current.json`);
  - `.test_runs/round11_env`.
- **Excel na raiz:** v9 e v10b.

## O que foi removido

Ver [plano_remocao.csv](plano_remocao.csv), por pasta, e [removidos.parquet](removidos.parquet), por arquivo, este último só da segunda execução.

| Categoria | Tamanho aproximado | Conteúdo |
|---|---:|---|
| Auditorias | ~65 GB | Runs, partições e intermediários de `data/audits`. Inclui o run completo da v10a e as partições de etapa da v10b. |
| Exportações | ~17 GB | Linhagem da v9, entrega de 16/09, bases didáticas anteriores, painel unificado e pasta da v10a. |
| Pesquisa | ~3,5 GB | Rounds 4 e 7–11 e intermediários dos rounds 3, 5 e 6. |
| Raiz e extrator | ~2,8 GB | Excel v1, v3–v8 e v10a, pastas `*_export`, `.test_runs` (exceto `round11_env`) e 7 gerações antigas do extrator. |

## Incidente

A primeira execução seguiu uma junção do Windows que existia em pastas de exportação antigas (`node_modules` apontando para o runtime do aplicativo Codex). Com isso, ela apagou **um arquivo fora do projeto**: `C:\Users\hcarr\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules\.modules.yaml`, um metadado de instalação do pnpm.

Ela parou nesse ponto, depois de remover ~26 GB do projeto sem registrar a lista. A segunda execução ([executar_remocao.py](executar_remocao.py)):
- não segue junções nem links;
- confere que cada caminho está dentro do projeto antes de apagar;
- remove junções só como link (o destino foi verificado intacto).

Uma junção ficou com acesso negado: `data/exports/mestrado_20260916_200025/painel_corrigido_v2/node_modules`. O arquivo externo não tinha cópia. O runtime do Codex o recria numa reinstalação ou atualização.

## Efeitos verificados

- **Insumos e fecho:** os 60 insumos do run v10b e os 213 itens do fecho existem.
- **Testes:** dois testes dependiam de `data/research/round10/indicator_dictionary_v1.json`, que foi removido. Passaram a usar `tests/fixtures/indicator_dictionary_round10_current.json`, cópia do dicionário round10 corrente da flexibilização. Os 754 testes passam.
- **Configurações históricas:** as de bases didáticas anteriores e alguns scripts de rodadas antigas apontam para insumos removidos. Estão marcadas como históricas em `examples/README.md`.
