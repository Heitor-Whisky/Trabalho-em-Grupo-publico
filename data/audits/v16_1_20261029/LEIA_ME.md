# v16.1: painel contábil com 12 entradas de equivalência estendidas aos fluxos (29/10/2026)

A v16 anulou, pelo bloco mecânico dos comparativos zerados da primeira consolidação (regras `MECHANICAL_ZERO_COMPARATIVE_*` do catálogo
v7), comparativos consolidados zerados que o motor lia como zero real. Onde não havia entrada na política de escopo, o valor que usava o
zero virou NA. Em 12 documentos havia uma entrada antiga de equivalência individual (`operand_level_individual_equivalent`), mas restrita
à DRE: o mesmo documento é a primeira consolidação e o acumulado corrente é igual nos dois escopos, então o individual do comparativo
serve também para os fluxos.

**Decisão do pesquisador (29/10/2026):** manter o bloco mecânico e estender essas 12 entradas às demonstrações de fluxo (DFC_MI, DVA,
DRA) das mesmas janelas. Os saldos (BPA, BPP) continuam com a correção 7 da v16. As outras 9 entradas antigas restritas à DRE ficam
como estão, porque nelas o acumulado corrente difere entre os escopos (lista no
[PENDENCIAS](../../../docs/pesquisa/PENDENCIAS_PROXIMA_VERSAO.md)).

Nada da v16 é editado: esta pasta tem a política nova, a rodada completa, o comparador contra a v16 e o release.

## Os 12 documentos

| Companhia | Documentos | Janelas do comparativo estendidas |
|---|---|---|
| Unipar (BR_CVM_011592) | 64774 (DFP 2016 v4) | 2015 |
| Sabesp (BR_CVM_014443) | 136948 (ITR 1T24), 140663 (ITR 2T24 v2) | 1T23; 6M23 e 2T23 |
| EMAE (BR_CVM_016993) | 10847 (ITR 2T11), 12724 (ITR 3T11) | 6M10; 9M10 |
| Priner (BR_CVM_024236) | 68951 (DFP 2016) | 2015 |
| TIM S.A. (BR_CVM_024929) | 100058 (DFP 2020), 125935 (ITR 1T23) | 2019; 1T22 |
| Petz (BR_CVM_025089) | 109529 (ITR 3T21), 113174 (DFP 2021 v2) | 9M20 e 3T20; 2020 |
| Méliuz (BR_CVM_025232) | 98612 (ITR 3T20), 102488 (DFP 2020) | 9M19 e 3T19; 2019 |

As janelas exatas, por documento e demonstração, estão em `preparar_v16_1.json` (`entradas_estendidas`); a base de cada equivalência
(documento anterior só individual, data da primeira controlada) está no campo `basis` de cada entrada em `scope_policy_v16_1.json`.

## Passos

| Passo | Script | Resultado |
|---|---|---|
| Política | [preparar_v16_1.py](preparar_v16_1.py) | `scope_policy_v16_1.json` (sha256 `102edf54d7a1…`; a v16 é `96f80e08800b…`): cada uma das 12 entradas ganha `restricted_windows_v16` (o valor antigo), `extended_in` e `extension_basis`; as janelas vêm dos blocos zerados da varredura da v16, filtrados aos fluxos. Gera as 8 configurações das rodadas em `configs/` |
| Piloto | [piloto_v16_1.py](piloto_v16_1.py), [rodar_piloto_v16_1.sh](rodar_piloto_v16_1.sh) | as 7 companhias em `C:/motor_execucoes/v16_1_piloto`: 46.350 células, 101 mudam (100 de NA para valor, 1 só na situação); Sabesp `cfo_ttm` 1T24 = 5.856.466 e 2T24 = 6.511.369 mil, como previsto (`conferencia_piloto_v16_1.json`) |
| Rodada | [rodar_v16_1.sh](rodar_v16_1.sh), log `rodar_v16_1.log` | PIT, reapresentado e ICPC 09 em `C:/motor_execucoes/v16_1_20261029`, de 11:50 a 14:52, cada etapa na primeira tentativa |
| Cópia | [copiar_para_o_projeto.py](copiar_para_o_projeto.py) | 493 arquivos, todos conferidos por sha256 (`copia_para_o_projeto.json`) |
| Comparador | [comparar_v16_1_v16.py](comparar_v16_1_v16.py) | `comparacao_v16_1_v16.json` (abaixo) |
| Release | [painel/gerar_config_release_v16_1.py](painel/gerar_config_release_v16_1.py), [painel/release_panel_v16_1.json](painel/release_panel_v16_1.json) | `data/exports/v16_1_20261029`, na primeira tentativa |

A cadeia depois da rodada é [cadeia_v16_1.sh](cadeia_v16_1.sh) (log `cadeia_v16_1.log`, com as tentativas anteriores em
`cadeia_v16_1.tentativa*.log`), e a cadeia inteira para `scripts/rodar_entrega.py` é
[cadeia_v16_1.json](../didatico_v16_1_20261029/cadeia_v16_1.json).

## Comparador v16.1 × v16

Uma só causa, lida das trilhas: `escopo_estendido_v16_1`, quando um dos 12 documentos está entre os componentes, o documento da
observação ou as hipóteses da célula, em A ou em B.

| Rodada | Linhas | Células de variável | Companhias | Sem causa |
|---|---:|---:|---:|---:|
| PIT | 19.229 | 100 (todas de NA para valor) | 7 | 0 |
| Reapresentado | 20.909 | 192 (todas de NA para valor; 2 derivadas) | 7 | 0 |
| ICPC 09 | 19.229 | 0 | 0 | 0 |

- Nenhuma observação entra ou sai. No ICPC 09 mudam só as duas colunas da política de escopo (`scope_policy_version` e
  `scope_policy_sha256`), em todas as linhas.
- **PIT por companhia:** Sabesp 37 células, TIM 26, EMAE 16, Petz 8, Méliuz 8, Priner 4, Unipar 1. As variáveis são as do fluxo de
  caixa operacional (TTM, crescimento, mesmo documento do ano anterior, FCO/ativo) e as que dependem dele (capex TTM, dívida líquida
  sobre EBITDA estimado).
- **Primeira tentativa do comparador (falhou com 1 célula sem causa):** Unipar, `cfo_ttm_prior_year_at_current_cutoff` de 2016-12-31,
  de NA para 290.697 mil. O valor vem do DFP 2016 v4 (64774), entregue depois do corte e admitido pela hipótese
  `operand_surviving_version_filed_after_cutoff`; o documento fica só em `hypotheses_json`, não nos componentes. O comparador passou a
  ler também as hipóteses (log da primeira tentativa em `cadeia_v16_1.tentativa1.log`).

## Release

`data/exports/v16_1_20261029`: 19.229 observações de 429 companhias, nenhuma linha ou companhia nova.

- **Chaves alteradas:** 284 linhas de 7 companhias (58 colunas) com a causa do comparador; as 2 colunas da política em todas as linhas.
- **Lacunas internas:** de 28.145 para 28.138, nenhuma nova nem sem mapeamento. O portão registra 5 lacunas que passam a internas e 4
  contagens por causa que sobem, todas em companhias com mudança documentada (classes `companhia_nova_ou_com_mudanca_documentada` e
  `contagem_por_causa_explicada`).
- O Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16_1.xlsx` fica fora do git, refeito por
  `python -m marketdata.exporting.documented data/exports/v16_1_20261029/exportacao_documentada.json`.
