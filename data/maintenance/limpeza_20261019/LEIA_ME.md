# Limpeza geral de 19/10/2026, depois da v14.1

**Pedido do pesquisador:** "execute uma remoção geral de arquivos obsoletos e desnecessários e organize todo o diretório do projeto, ajustando as referências se necessário".

**Grupos:** os quatro grupos propostos foram aprovados, e na raiz a opção "remover as planilhas superadas".

**Resultado:**
- **No projeto:** 20,0 GB em 1.142 arquivos ([resumo_execucao.json](resumo_execucao.json)) e mais 313 arquivos versionados (207 MB) por `git rm`, que continuam no histórico do git ([git_rm.txt](git_rm.txt), [git_rm.json](git_rm.json) com o sha256).
- **Fora do projeto:** o staging da v14.1, 12,2 GB.
- **Total:** o projeto passou de 40 para 22 GB, e o disco C: de 22 para 53 GB livres.

| Grupo | Tamanho | O que era | Por que pôde sair |
|---|---:|---|---|
| A. Painéis longos superados | 15,59 GB | `analytical_long.parquet` do PIT e do reapresentado das rodadas v11.2, v12, v13 e v14 (8 arquivos em `data/audits/<rodada>/{pit,restated}/reintegrado`) | A rodada vigente é a v14.1, que tem os seus. Os painéis entregues (`data/exports`), as configurações, os comparadores, as lacunas, os painéis largos e os demais arquivos de cada rodada ficam. Só scripts históricos dessas versões os liam (comparadores v13 × v12 e v14 × v13, metadados e marcas da v12 à v14, scripts de investigação); rodá-los de novo exige refazer a rodada |
| B. Intermediários e caches | 0,35 GB | Pastas `PAINEL_FUNDAMENTOS_MESTRADO_*_export` da raiz, `__pycache__`, `.pytest_cache`, `.ruff_cache` e `debug.log` | Regeneráveis. Os `.pyc` que estavam versionados por engano saíram por `git rm` |
| C. Staging da v14.1 | 12,2 GB | `C:/motor_execucoes/v14_1_20261019`, `v14_1_piloto` e `v14_1_codigo_base` | O recorte que a entrega lê foi copiado para `data/audits/v14_1_20261019`, com 488 arquivos e sha256 idêntico ([copia_para_o_projeto.json](../../audits/v14_1_20261019/copia_para_o_projeto.json)). Nenhuma pasta tinha junção ou ponto de reanálise (conferido antes) |
| D. Entregas anteriores à v12 | 3,88 GB | Em `data/exports`: bases didáticas v2 a v11.4, painéis v10a a v11.2 e os experimentos de setembro (`mestrado_20260916_200025`, `mestrado_didatico_20260926_final`, `painel_unificado_20260926`, `ttm_integrado_20260926`) | A cadeia vigente não as lê (conferido na configuração resolvida da v14.1 e do cenário conjunto). Os LEIA_ME versionados foram copiados para [docs/historico/entregas_removidas](../../../docs/historico/entregas_removidas), e os links dos documentos apontam para lá |
| Raiz. Planilhas superadas | 0,15 GB + versionadas | Excel do painel v11.2 a v14; planilhas de leitura v11.3 a v14 e os manifestos v3 a v14 (versionados) | Fica a v14.1 (`PAINEL_FUNDAMENTOS_MESTRADO_v14_1.xlsx`, o manifesto e `BASE_ESTUDO_MESTRADO_v14_1.xlsx`). Cada Excel de painel pode ser refeito com `python -m marketdata.exporting.documented data/exports/<pasta>/exportacao_documentada.json` enquanto a pasta existir. As planilhas de leitura estão no histórico do git |

## Execução

[executar_remocao.py](executar_remocao.py) segue o modelo das limpezas anteriores:
- alvos explícitos;
- não segue junções nem links;
- só remove dentro do projeto;
- recusa arquivos versionados (esses saíram por `git rm`);
- grava o sha256 de cada arquivo removido ([removidos.parquet](removidos.parquet)).

A simulação (`--simular`) listou os mesmos 1.142 arquivos.

**Arquivos que ficam:** antes e depois, o script conferiu o sha256 de 20 arquivos que ficam (painéis longos e largos da v14.1, lacunas, documentos, formação, bases v13, v14, v14.1 e cenário conjunto, Excel v14.1, `current.json`), todos intactos.

**Pastas que ficam:** a contagem de 10 pastas também foi conferida. Ela acusou uma diferença, mas a mudança foi um `.pyc` dentro de `revisao_v11_20261004/evidencias/E13_eventos_comparabilidade/__pycache__`, removido pelo grupo B. Os arquivos de evidência não mudaram.

**Restos não removidos:**
- A junção `data/exports/mestrado_20260916_200025/painel_corrigido_v2/node_modules` não foi seguida nem removida.
- Oito pastas de `data/exports` ficaram sem arquivos regulares, só com pontos de reanálise (essa junção e marcadores do OneDrive): `mestrado_20260916_200025`, `mestrado_didatico_20260926_final`, `mestrado_didatico_v2_20260927`, `painel_unificado_20260926`, `ttm_integrado_20260926`, `v10c_20261001`, `v10d_20261001` e `v10f_20261002`. Pela regra das junções, não foram mexidas.
- As demais pastas vazias foram apagadas.

**Arquivo sem cópia:** `data/exports/ttm_integrado_20260926/LEIA_ME_TTM.md` (8 KB, setembro) não era versionado e saiu com a pasta. Fica na lixeira do OneDrive por 30 dias.

## Referências ajustadas

- **Documentos vivos:** `COMECE_AQUI.md`, `ENTREGA_FINAL/ATUAL` e `HISTORICO`, `docs/pesquisa/*.md` e `data/exports/README.md`.
  - Os links para os LEIA_ME das entregas removidas apontam para a cópia em `docs/historico/entregas_removidas`.
  - Os links para dados removidos (planilhas, Parquet, CSV) viraram texto com a nota "removido na limpeza de 19/10/2026".
  - As linhas de `data/exports/README.md` das pastas removidas levam a mesma nota.
- **Catálogo** (`ENTREGA_FINAL/catalogo.json`):
  - `excel_previous` e `study_workbook_previous` dizem como refazer ou recuperar;
  - `latest_audit` passa à auditoria independente da v14 e `previous_audit` à da v12.3;
  - registro desta limpeza em `cleanup_records`.
- **Interface:** o exemplo de caminho de `ui/pages/5_exportacao.py` aponta para a rodada v14.1.
- Os LEIA_ME e os scripts históricos das pastas de auditoria não foram reescritos: são o registro de cada versão.

## Depois da remoção

- **Travas da v14.1:** a da base e a da formação foram refeitas nesta pasta ([travas](travas), [travas.log](travas.log)). Os resultados são iguais aos oficiais.
- **Testes:** a suíte completa passou, 1.032 testes ([testes.log](testes.log)).
