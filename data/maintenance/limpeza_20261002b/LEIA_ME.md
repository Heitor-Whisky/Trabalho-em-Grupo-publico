# Limpeza de 02/10/2026 (segunda do dia)

Aprovada pelo pesquisador depois da adoção da base didática v4 e do contrato por observação. Foram removidos **19,8 GB** em 11.914 arquivos, e o disco C: passou de 54 GB para 73 GB livres.

| Grupo | Tamanho | O que era | Por que pôde sair |
|---|---:|---|---|
| Linhagem duplicada da v10d | 5,2 GB | `v10d_20261001/{pit,restated}_completo/regeneracao/analytical_long.parquet` | Mesmo conteúdo de `integration_partitions`, que fica; nenhum script ou configuração o lia. |
| Etapas intermediárias da v10d | 5,1 GB | `regeneracao/basic`, `current` e `legacy` das duas rodadas | Só serviriam para refazer a integração do zero, e essa rodada as recalcula (numa pasta nova, porque o código mudou). |
| Linhagem do run v10b | 9,4 GB | `v10b_20260930/completo2/reintegrado/analytical_long.parquet` e `partitions` | Run superado pela v10d. |
| Temporários e Excel antigos | 0,1 GB | `PAINEL_FUNDAMENTOS_MESTRADO_v10b.xlsx` e `_v10c.xlsx` na raiz; rascunhos e temporários das sessões do Claude | Excel superados pelo v10d; os temporários eram de trabalho. |

**Como foi feito:** [executar_remocao.py](executar_remocao.py), com alvos explícitos.
- Antes, uma simulação (`--simular`) listou os mesmos 11.914 arquivos, sem erros.
- O script não segue junções nem links (nenhum foi encontrado), confere que cada caminho fica dentro do projeto ou dos temporários e recusa arquivos versionados no git.
- A lista por arquivo está em `removidos.parquet` e o resumo em `resumo_execucao.json`.
- Algumas pastas ficaram vazias porque o Windows negou o `rmdir` (atributo de ponto de reanálise do OneDrive). Elas não ocupam espaço.

## O que ficou

> Atualização: a [limpeza de 03/10/2026](../limpeza_20261003/LEIA_ME.md) removeu depois `integration_partitions` e a linhagem e as partições de `reintegrado` da v10d. Os efeitos de reprodução listados abaixo para a v10d não valem mais.

- **v10d:**
  - `integration_partitions`, que é a origem da reintegração;
  - `reintegrado`, com partições e linhagem consolidada, lido pela entrega e pela base v4;
  - lacunas, manifestos e configurações.
- **v10b:**
  - `completo2/lacunas_final`, base da trava PIT, lida também pela entrega da v10d;
  - os manifestos e o painel largo;
  - documentos, contas candidatas e controles, que são insumos vigentes.
- **v10c:** `icpc09_completo`, usado pela entrega da v10d.
- **Entregas e bases didáticas:** todas as pastas de `data/exports`, inclusive os painéis Parquet da v10b e da v10c, e o Excel v9 e v10d na raiz.

## Efeitos

**Continuam reproduzíveis:**
- a entrega da v10d (`entregar.py`);
- a base didática v4 (`preparar_metadados.py` e `prepare-estimation`);
- uma nova reintegração das duas rodadas, a partir de `integration_partitions`;
- os Excel da v10b e da v10c, com `python -m marketdata.exporting.documented data/exports/<pasta>/exportacao_documentada.json`.

**Deixam de rodar sem refazer o run v10b**, mas as saídas continuam guardadas:
- `entregar.py` da v10b e da v10c;
- a configuração da base didática v3 (`examples/prepare_didactic_panel_v3_on_v10b.json`);
- a comparação PIT v10d × v10b (`v10d_20261001/comparar.py`), cujo resultado está em `comparacao_pit_completo.csv`.

**Verificação:** os 771 testes passam. Os insumos listados acima existem.
