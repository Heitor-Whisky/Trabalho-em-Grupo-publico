# Limpeza de 02/10/2026 (aprovada no ponto de verificação da v10d)

Removidas rodadas superadas, todas geradas pelo pipeline e reproduzíveis a partir das configurações versionadas:

| Pasta | Tamanho | Motivo |
|---|---:|---|
| data/audits/v10c_20261001/restated_completo | 19,0 GB | Variante reapresentada da v10c, substituída pela da v10d (data/audits/v10d_20261001/restated_completo). A entrega da v10c continua em data/exports/v10c_20261001. |
| data/audits/v10c_20261001/restated_piloto | 0,9 GB | Piloto da v10c. |
| data/audits/v10d_20261001/pit_piloto | 1,2 GB | Piloto da v10d (comparações em comparacao_pit_piloto.csv). |
| data/audits/v10d_20261001/restated_piloto | 1,5 GB | Piloto da v10d (comparações em comparacao_restated_piloto.csv). |

Preservados: data/audits/v10b_20260930/completo2 (base da trava PIT), data/audits/v10c_20261001/icpc09_completo (usado pela entrega da v10d) e todas as entregas.

Antes da exclusão: nenhum link simbólico ou junção nas pastas (o atributo de ponto de reanálise vinha do OneDrive); todos os caminhos dentro do projeto. Espaço livre: 40 GB → 62 GB.
