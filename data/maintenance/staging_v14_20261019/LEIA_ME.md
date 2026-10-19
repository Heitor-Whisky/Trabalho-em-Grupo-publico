# Remoção do staging da v14 (19/10/2026)

Removidas, com autorização do pesquisador (disco cheio durante a cópia da v14.1), as pastas de execução abaixo em `C:/motor_execucoes`. Nenhuma tinha junção ou outro ponto de reanálise (conferido antes):

| Pasta | Tamanho | Conteúdo |
|---|---:|---|
| `v14_20261019` | 21,79 GB | Rodada completa da v14 (PIT, reapresentado, ICPC 09). O recorte que a entrega lê foi copiado para `data/audits/v14_20261019`, com 491 arquivos e sha256 idêntico ([copia_para_o_projeto.json](../../audits/v14_20261019/copia_para_o_projeto.json)). |
| `v14_piloto` | 1,65 GB | Piloto da v14. O comparador e as diferenças estão em `data/audits/v14_20261019/piloto`. |
| `v14_1_piloto` | 1,55 GB | Piloto da v14.1 (Sinqia). O comparador e as diferenças estão em `data/audits/v14_1_20261019/piloto`. |
| `v14_codigo_base`, `v14_1_codigo_base` | 0,00 GB | Cópias do código usadas no piloto A0. Reproduzíveis por `git archive 5aef424 marketdata` e `git archive b79662a marketdata`. |
| `v14_regressao_formacao_v13` | 0,03 GB | A formação v13 refeita com o código da v14 (conferência do nível flexível desligado): idêntica à v13, salvo o caminho dos insumos. |

Ficam fora da cópia, como na v13: as partições por companhia da reintegração e o painel longo da regeneração. Uma nova rodada os refaz: `data/audits/v14_20261019/rodar_v14.sh`.
