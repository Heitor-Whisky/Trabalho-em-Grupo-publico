# Staging da v12 (17/10/2026)

**Regra do projeto:** `C:\motor_execucoes` guarda só rodadas em curso. Terminada a rodada, os registros vão para o projeto, conferidos por sha256, e o staging é apagado com este registro.

Foram removidos em 17/10/2026 **6.044 arquivos, 28,4 GB** ([resumo.json](resumo.json), [removidos.csv](removidos.csv)). Depois da remoção, o disco C: ficou com 66 GB livres.

| Alvo | O que era | Onde ficou o registro |
|---|---|---|
| `v12_20261016` (23,4 GB) | Rodada contábil completa da v12: PIT, reapresentado e ICPC 09 das 428 companhias | O recorte guardado (4,0 GB) foi copiado com sha256 idêntico ([copia_para_o_projeto.json](../../audits/v12_20261016/copia_para_o_projeto.json)). O comparador ([comparacao_v12_v11_2.json](../../audits/v12_20261016/comparacao_v12_v11_2.json)) e o painel v12 ([manifest.json](../../exports/v12_20261017/manifest.json)) foram feitos a partir dessa cópia |
| `v12_piloto` (4,9 GB) | Piloto da fase 1: A0, A, B e B2, PIT e reapresentado, 26 companhias | [comparacao_piloto.json](../../audits/v12_20261016/piloto/comparacao_piloto.json) e [trilha.json](../../audits/v12_20261016/piloto/trilha.json) |
| `v12_piloto_novas` | Piloto das companhias novas da fase 2 | [piloto_novas](../../audits/v12_20261016/piloto_novas/) |
| `v12_codigo_base` | Cópia (git archive) do commit beaf48e, usada como código anterior do piloto | O commit continua no git |

**O que não foi copiado da rodada** (o mesmo recorte que a v11.2 guardou):
- o painel longo da regeneração;
- as etapas por companhia;
- as partições.

A regra `regeneracao` do comparador usou o painel longo da regeneração uma vez, para uma célula do reapresentado (BR_CVM_022136, 30/06/2016, `roic_proxy`). A causa ficou registrada em [diferencas_v12_v11_2_restated.csv](../../audits/v12_20261016/diferencas_v12_v11_2_restated.csv).

**Proteções** ([remover_staging.py](remover_staging.py)):
- alvos explícitos;
- só dentro de `C:\motor_execucoes`;
- recusa junções e links, sem seguir nenhum (antes da remoção, uma verificação a mais confirmou que não havia nenhum ponto de reanálise);
- confere que os registros citados existem no projeto.

A simulação ([resumo_simulacao.json](resumo_simulacao.json)) listou os mesmos 6.044 arquivos.
