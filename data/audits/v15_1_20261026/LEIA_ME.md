# v15.1: versões contábeis e painel

A v15.1 responde à [auditoria independente da v15](../auditoria_independente_v15_20261026/RELATORIO_AUDITORIA_V15.md). Esta pasta tem a escolha das versões, a rodada contábil, o comparador com a v15 e a configuração do release do painel. A v15 (`data/audits/v15_20261024`) não é editada: tudo aqui parte dos produtos dela. A comparação objetiva com a v15 está no [LEIA_ME da base v15.1](../../exports/mestrado_didatico_v15_1_20261026/LEIA_ME_BASE_DIDATICA_V15_1.md).

## Regra das versões

[marketdata/sources/cvm/version_selection.py](../../../marketdata/sources/cvm/version_selection.py), com teste em [tests/test_version_selection.py](../../../tests/test_version_selection.py):
- `superseded_before_first_formation` tira a versão substituída por uma posterior do mesmo documento entregue até a primeira formação depois da sua entrega. São 2.824 versões.
- `self_evident_quarter_errors` tira a versão cujo trimestre não fecha com o próprio acumulado, corrigida pela seguinte com o mesmo acumulado. É 1 versão, da Celesc (ITR 3T21 v1).

A versão revisada depois da sua primeira formação fica: é revisão legítima, e o valor segue a convenção do primeiro divulgado.

## Scripts

| Script | O que faz | Saídas |
|---|---|---|
| [preparar_v15_1.py](preparar_v15_1.py) | Aplica as duas regras aos produtos da v15. Escreve as contas candidatas, o inventário e as configurações da rodada (PIT e ICPC 09; o reapresentado é o da v15) | `versoes_fora_v15_1.csv`, `documents_v15_1.parquet`, `*_candidate_accounts_v15_1.parquet`, `*_config_v15_1.json`, `configs/`, `preparar_v15_1.json` |
| [rodar_v15_1.sh](rodar_v15_1.sh) | Regeneração, reintegração e lacunas do PIT; regeneração do ICPC 09; lacunas finais. Roda em `C:/motor_execucoes/v15_1_20261026` | `rodar_v15_1.log` |
| [copiar_para_o_projeto.py](copiar_para_o_projeto.py) | Cópia conferida da rodada para esta pasta | `pit/`, `icpc09/`, `copia_para_o_projeto.json` |
| [comparar_v15_1_v15.py](comparar_v15_1_v15.py) | Comparador célula a célula com a v15. A causa `versao_fora_v15_1` é lida na linhagem; a falta de causa faz o script falhar | `comparacao_v15_1_v15.json`, `diferencas_v15_1_v15_{pit,icpc09}.csv` |
| [escala/explicar_escala_v15_1.py](escala/explicar_escala_v15_1.py) | Explica a escala suspeita, herdando as explicações da v15 e, para as chaves que ela não lista, as da v12 | `escala/explicacao_escala_suspeita_v15_1.csv` |
| [painel/gerar_config_release_v15_1.py](painel/gerar_config_release_v15_1.py) | Configuração do release-panel v15.1, com as causas das células de metadados lidas nas trilhas, inclusive o crescimento de base única | `painel/release_panel_v15_1.json`, `painel/metadados_com_causa.csv` |
| [cadeia_v15_1.sh](cadeia_v15_1.sh) | Cadeia depois da rodada: cópia, comparador, release (tentativa, escala, configuração e definitivo), formação, variantes e base | `cadeia_v15_1.log` |
| [triagem_116_v15_1.py](triagem_116_v15_1.py) | As 116 formações da triagem da auditoria, uma a uma: classe de cada par e resultado conferido na v15.1 | `triagem_116_v15_1.{csv,json}`, `triagem_116_pares_v15_1.csv` |

A planilha do painel é gerada com `python -B -m marketdata.exporting.documented data/exports/v15_1_20261026/exportacao_documentada.json`, com o log em `excel_painel_v15_1.log`, fora da entrega. O resultado é `PAINEL_FUNDAMENTOS_MESTRADO_v15_1.xlsx` na raiz.
