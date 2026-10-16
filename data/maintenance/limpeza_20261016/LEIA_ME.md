# Limpeza profunda de 16/10/2026, antes da v12

**Pedido do pesquisador:** "vamos fazer uma limpeza profunda dos arquivos antigos e obsoletos para nos preparar para a próxima rodada".

**Grupos:** os cinco propostos foram aprovados.

**Resultado:** **14,1 GB** em 19.111 arquivos, sem erros, sem links e sem pastas com acesso negado ([resumo_execucao.json](resumo_execucao.json)). O disco C: passou de 60 para 69 GB livres.

| Grupo | Tamanho | O que era | Por que pôde sair |
|---|---:|---|---|
| A. Partições da rodada v11.2 | 8,90 GB | Em `data/audits/v11_2_20261005`: partições da integração e da reintegração do PIT e do reapresentado | Os painéis longos e largos, as lacunas, os manifestos, as contas candidatas, os documentos e o ICPC 09 ficam, e são o que a entrega v11.2, as bases e o catálogo leem. A [rodada de conferência de 16/10](../../audits/desempenho_20261016/rodada_completa/conferencia_rodada.json) reproduziu as partições idênticas com o código atual. Refazer a reintegração ou as lacunas da v11.2 exige regenerar, cerca de 2,5 h |
| B. Rodadas superadas | 3,49 GB | O painel longo do PIT da v11 (`v11_20261004/pit/reintegrado/analytical_long.parquet`) e as partições reintegradas do PIT da v10g | Só eram lidos por scripts históricos, que não rodam mais sem eles: marcas das hipóteses e auditoria da v11.1, scripts 01, 03 e 08 do E07, entrega v11 e reprodução da entrega v11.2. As lacunas, os painéis largos e os manifestos ficam |
| C. Reproduções de 16/10 | 0,77 GB | Bases refeitas na medição de semente e na configuração por `extends`, e a entrega v11.2 refeita pelo `release-panel` | As comparações com as oficiais ficam em JSON nas pastas `semente`, `extends` e `release` de `data/audits/melhorias_20261016` |
| D. Excel antigos e caches | 0,24 GB | `PAINEL_FUNDAMENTOS_MESTRADO_v9`, `v10d`, `v10f`, `v10g` e `v11.xlsx` (fica o v11.2), as pastas `PAINEL_FUNDAMENTOS_MESTRADO_*_export`, as gerações vazias de `data/generations` (fica a ativa), os `__pycache__` e o `.pytest_cache` | Os painéis continuam em Parquet nas pastas das entregas. Cada Excel pode ser refeito com `python -m marketdata.exporting.documented data/exports/<pasta>/exportacao_documentada.json` |
| E. `.test_runs/round11_env` | 0,68 GB | Ambiente Python antigo, sem junções nesta data | O ambiente da pesquisa é o Anaconda P314 |

## Execução

[executar_remocao.py](executar_remocao.py) segue o modelo das limpezas de 05/10 e de 14/10:
- alvos explícitos;
- não segue junções nem links;
- só remove dentro do projeto;
- recusa arquivos versionados no git;
- grava o sha256 de cada arquivo removido ([removidos.parquet](removidos.parquet)).

A simulação (`--simular`) listou os mesmos 19.111 arquivos. Antes e depois, o script conferiu o sha256 de 19 arquivos que ficam e o número de arquivos de 8 pastas que ficam (`ficam_intactos = true`):
- **Arquivos:** os painéis longos e largos da v11.2, as lacunas, os documentos, as contas candidatas, os painéis de entrega, a base v11.4, o Excel v11.2, a planilha de leitura v11.4 e o `current.json`.
- **Pastas:** o ICPC 09 e as lacunas finais da v11.2, o resultado da formação v11.2, `research/round5` e `round3`, a geração ativa, a base v11.4 e as evidências da revisão v11.

## Depois da remoção

- **Testes:** 944 passam e 4 ficam pulados, as travas lentas ([testes.log](testes.log)).
- **Travas de regressão** (runner paralelo, [travas/resultado.json](travas/resultado.json), 338 s): as formações v5 a v11.1 e as bases v4 a v11.4 reproduzem as saídas oficiais, salvo a exceção conhecida da formação v11-a sem correções.

**Documentos atualizados:** `COMECE_AQUI.md`, `docs/operacao/ORGANIZACAO.md`, `docs/extrator/LEIA_ME.md` (comandos agora com o P314), `ENTREGA_FINAL/ATUAL`, `ENTREGA_FINAL/HISTORICO` e `ENTREGA_FINAL/INDICE`.

Os LEIA_ME de versões antigas e os geradores de relatórios das rodadas antigas (`scripts/*`) continuam citando o `round11_env` e os Excel retirados. São registros do que valia na época.
