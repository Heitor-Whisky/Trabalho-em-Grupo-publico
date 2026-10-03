# Limpeza de 03/10/2026 (b)

O pesquisador aprovou esta limpeza ao fim do [trabalho de desempenho do motor](../../audits/desempenho_20261003/LEIA_ME.md), commits `5a61b63` e `b8b53321`. Foram removidas as seis variantes de teste da amostra de 20 companhias: **1.680 arquivos, 28,3 GB**, sem erros e sem links ou junções.

| Grupo | Variantes | Tamanho |
|---|---|---:|
| Na pasta do projeto | `base`, `base_repeticao`, `novo1`, `novo1b`, `novo2` (em `data/audits/desempenho_20261003/`) | 25,9 GB |
| Fora do OneDrive | `novo2b` (em `C:\motor_execucoes\desempenho_20261003\`) | 2,4 GB |

## Por que pôde sair

Cada variante serviu para uma comparação, e todas já estavam concluídas. Os resultados ficam no projeto e no commit:
- as comparações célula a célula (`comparacao_*.json`);
- os tempos por etapa (`tempos_*.json`);
- a verificação das referências (`referencias_*.json`);
- os logs de execução (`execucao_*.log`);
- as configurações (`configs/`).

Refazer qualquer variante leva de 10 a 35 minutos, com `executar_amostra.sh` e os mesmos insumos congelados da v10f.

## O que ficou

`C:\motor_execucoes\desempenho_20261003\pit_completa` (8,9 GB), a rodada PIT completa de validação, que o pesquisador decidiu manter. Ela tem:
- valores idênticos à `pit_completo2` da v10f;
- trilha por referência.

Pode servir de base para a v10g ter um único formato de trilha. Os registros pequenos dela estão em `data/audits/desempenho_20261003/pit_completa_registros/`.

## Como foi feito

**Script:** [executar_remocao.py](executar_remocao.py), com as mesmas proteções da limpeza anterior:
- alvos explícitos;
- não segue junções nem links;
- só remove dentro do projeto ou de `C:\motor_execucoes`;
- recusa arquivos versionados no git.

**Simulação:** antes da remoção, `--simular` listou os mesmos 1.680 arquivos, sem erros.

**Registros:** a lista por arquivo está em `removidos.parquet` e o resumo em `resumo_execucao.json`.

`locais.json` ainda aponta `novo2b` para a pasta removida. Isso fica só como registro de onde a variante rodou.
