# Staging da v16.2 (30/10/2026)

**Regra do projeto:** `C:\motor_execucoes` guarda só rodadas em curso. Terminada a rodada, os registros vão para o projeto, conferidos por sha256, e o staging é apagado com este registro. A remoção foi autorizada pelo pesquisador em 30/10/2026.

Foram removidos **4.838 arquivos, 26,11 GB** ([resumo.json](resumo.json), [removidos.csv](removidos.csv)). Depois da remoção, o disco C: ficou com 82,2 GB livres.

| Alvo | O que era | Onde ficou o registro |
|---|---|---|
| `v16_2_20261030` (26,02 GB) | Rodada contábil completa da v16.2: PIT, reapresentado e ICPC 09 das 429 companhias | O recorte guardado foi copiado com sha256 idêntico ([copia_para_o_projeto.json](../../audits/v16_2_20261030/copia_para_o_projeto.json)); comparador e release foram feitos a partir da cópia |
| `v16_2_piloto` (0,09 GB) | Piloto do PIT das 4 companhias da v16.2 | [conferencia_piloto_v16_2.json](../../audits/v16_2_20261030/conferencia_piloto_v16_2.json) |

`rad_versoes_20261024` não é alvo e continua no staging.

**O que não foi copiado da rodada** (o mesmo recorte das versões anteriores):
- o painel longo da regeneração;
- as etapas por companhia;
- as partições.

**Proteções** ([remover_staging.py](remover_staging.py)):
- alvos explícitos;
- só dentro de `C:\motor_execucoes`;
- recusa junções e links, sem seguir nenhum; nenhum ponto de reanálise foi encontrado;
- confere que os registros citados existem no projeto;
- **refaz o sha256 dos 493 arquivos do registro da cópia, no projeto e no staging**, e para se algum divergir.

A primeira simulação parou nessa conferência, por um erro do próprio script: 9 logs ficam em `rodada/`, não na raiz. Os 9 tinham sha256 idêntico nas duas pontas. Corrigido o destino, a simulação ([resumo_simulacao.json](resumo_simulacao.json)) listou os mesmos 4.838 arquivos.
