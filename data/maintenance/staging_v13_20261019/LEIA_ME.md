# Remoção do staging da v13 (19/10/2026)

Removidas, a pedido do pesquisador, as pastas de execução da v13 em `C:/motor_execucoes`. Nenhuma tinha junção ou outro ponto de reanálise (conferido antes):

| Pasta | Tamanho | Conteúdo |
|---|---:|---|
| `v13_20261018` | 21,77 GB | Rodada completa (PIT, reapresentado, ICPC 09). O recorte que a entrega lê foi copiado para `data/audits/v13_20261018`, com 491 arquivos e sha256 idêntico ([copia_para_o_projeto.json](../../audits/v13_20261018/copia_para_o_projeto.json)). |
| `v13_piloto` | 3,13 GB | Piloto das 40 companhias. O comparador e as diferenças estão em `data/audits/v13_20261018/piloto`. |
| `v13_codigo_base` | 0,00 GB | Cópia do código de a721174 usada no piloto A0. Reproduzível por `git archive a721174 marketdata`. |

Ficam fora da cópia, como na v12: as partições por companhia da reintegração e o painel longo da regeneração. Uma nova rodada os refaz: `data/audits/v13_20261018/rodar_v13.sh`.
