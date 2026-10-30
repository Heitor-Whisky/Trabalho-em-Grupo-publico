# Remoção do staging da v17 (30/10/2026)

Autorizada pelo pesquisador depois da entrega. Antes de remover, `remover_staging.py` refez o sha256 dos 493 arquivos de `copia_para_o_projeto.json`, no projeto e no staging, sem divergência, e recusou junções e links.

| Alvo | Arquivos | Tamanho |
|---|---|---|
| `C:/motor_execucoes/v17_20261030` | 4.797 | 26,31 GB |
| `C:/motor_execucoes/v17_piloto` | 172 | 0,46 GB |

`rad_versoes_20261024` não é alvo e continua lá. `removidos.csv` lista cada arquivo, e `resumo.json` traz os motivos. Ficam de fora da cópia o painel longo da regeneração, as etapas por companhia e as partições, como nas versões anteriores: refazê-los exige a rodada contábil.
