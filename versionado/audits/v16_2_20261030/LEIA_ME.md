# v16.2: painel contábil com mais 7 entradas estendidas aos fluxos e uma entrada nova (30/10/2026)

A v16.1 estendeu aos fluxos 12 das 21 entradas antigas de equivalência individual restritas à DRE
([v16_1_20261029](../v16_1_20261029/LEIA_ME.md)). As outras 9 ficaram para revisão porque o acumulado corrente difere entre os escopos. A
v16.2 fecha essa revisão com outro critério: se nenhum documento do ano comparativo publicou consolidado nas demonstrações de fluxo, o
comparativo consolidado não apresentado é o próprio individual. A diferença entre os escopos é do ano corrente e não alcança o
comparativo.

**Decisão do pesquisador (30/10/2026):** estender 7 das 9 entradas, criar a entrada do ITR 1T16 da Raia Drogasil, que não existia, e
refazer a rodada contábil inteira. A Fase 6 do plano v16 continua em espera.

Nada da v16.1 é editado: esta pasta tem a política nova, a rodada completa, o comparador contra a v16.1 e o release.

## As 8 entradas

| Companhia | Documento | Mudança | Janelas |
|---|---|---|---|
| Raia Drogasil (BR_CVM_005258) | 58482 (ITR 2T16) | estendida | 6M15 e 2T15 (DRA) |
| Raia Drogasil | 60212 (ITR 3T16) | estendida | 9M15 (DFC, DRA, DRE acumulada, DVA) e 3T15 (DRA) |
| Raia Drogasil | 55338 (ITR 1T16) | **nova** | 1T15 (DFC, DRA, DRE, DVA) |
| Locamerica (BR_CVM_022691) | 67276 (ITR 2T17) | estendida | 6M16 e 2T16 |
| Locamerica | 69260 (ITR 3T17) | estendida | 9M16 e 3T16 |
| Locamerica | 72888 (DFP 2017) | estendida | 2016 |
| Bemobi (BR_CVM_025500) | 102392 (DFP 2020) | estendida | 2019 |
| Boa Safra (BR_CVM_025704) | 124603 (DFP 2022) | estendida | 2021 |

As janelas exatas estão em `preparar_v16_2.json`. A política v16.1 fica em `restricted_windows_v16_1` e a origem em `extended_in` de
cada entrada de `scope_policy_v16_2.json`.

**Raia 55338:** a consolidação começa em 01/10/2015, com a aquisição da 4Bio, e os três ITR de 2015 são só individuais. O comparativo
consolidado do 1T15 vem zerado. Lido nos PDFs do RAD: 55338 p. 38 (nota 1), p. 39 (nota 2), p. 22 (release) e p. 18 (DFC consolidado do
1T15 zerado); 60212 p. 40 (nota 2) e p. 19. Os pacotes ficam em `escopo_raia/fontes/`, fora do git, com url e sha256 em
[escopo_raia/fontes.json](escopo_raia/fontes.json).

**Não estendidas (o NA fica como ausência justificada):**

- **TIM 123456 (DFP 2022):** os ITR de 2021 publicam os dois escopos e as subcontas do DFC diferem em até 1,1 bilhão (FiberCo), embora
  os totais 6.01 a 6.05 sejam iguais até o 9M21. O 4T21 não é conferível.
- **Sendas 99878 (DFP 2019):** não há documento de 2018 no acervo.

## Passos

| Passo | Script | Resultado |
|---|---|---|
| Medição | [medicao/medir_9.py](medicao/medir_9.py) | antes da decisão, piloto do PIT com as 9 entradas estendidas: só a Raia 60212 muda a base; a Raia 58482 (só DRA) não muda nada |
| Conferência documental | [conferir_ano_comparativo_v16_2.py](conferir_ano_comparativo_v16_2.py) | `conferencia_ano_comparativo_v16_2.json`: separa as 7 estendidas (ano comparativo só individual) das 2 que ficam |
| Política | [preparar_v16_2.py](preparar_v16_2.py) | `scope_policy_v16_2.json` (sha256 `546097ff8e85…`; a v16.1 é `102edf54d7a1…`) e as 8 configurações das rodadas em `configs/` |
| Piloto | [piloto_v16_2.py](piloto_v16_2.py), [rodar_piloto_v16_2.sh](rodar_piloto_v16_2.sh) | as 4 companhias em `C:/motor_execucoes/v16_2_piloto`: 104 células mudam (71 de NA para valor, 27 de valor, 6 só na situação), como na medição sem a TIM e a Sendas (`conferencia_piloto_v16_2.json`) |
| Rodada | [rodar_v16_2.sh](rodar_v16_2.sh), log `rodar_v16_2.log` | PIT, reapresentado e ICPC 09 em `C:/motor_execucoes/v16_2_20261030`, de 01:51 a 04:20, cada etapa na primeira tentativa |
| Cópia | [copiar_para_o_projeto.py](copiar_para_o_projeto.py) | 493 arquivos, todos conferidos por sha256 (`copia_para_o_projeto.json`) |
| Comparador | [comparar_v16_2_v16_1.py](comparar_v16_2_v16_1.py) | `comparacao_v16_2_v16_1.json` (abaixo) |
| Release | [painel/gerar_config_release_v16_2.py](painel/gerar_config_release_v16_2.py), [painel/release_panel_v16_2.json](painel/release_panel_v16_2.json) | `data/exports/v16_2_20261030`, na primeira tentativa |

A cadeia depois da rodada é [cadeia_v16_2.sh](cadeia_v16_2.sh) (log `cadeia_v16_2.log`), que passou inteira na primeira tentativa, de
04:20 a 06:05. A cadeia inteira para `scripts/rodar_entrega.py` é [cadeia_v16_2.json](../didatico_v16_2_20261030/cadeia_v16_2.json).

## Comparador v16.2 × v16.1

Uma só causa, lida das trilhas: `escopo_estendido_v16_2`.

| Rodada | Linhas | Células de variável | Companhias | Sem causa |
|---|---:|---:|---:|---:|
| PIT | 19.229 | 98 (71 de NA para valor, 27 de valor) | 4 | 0 |
| Reapresentado | 20.909 | 74 (todas de NA para valor) | 4 | 0 |
| ICPC 09 | 19.229 | 0 | 0 | 0 |

- Nenhuma observação entra ou sai. No ICPC 09 mudam só as duas colunas da política de escopo, em todas as linhas.
- **PIT por companhia:** Raia Drogasil 77 células, Locamerica 12, Boa Safra 5 e Bemobi 4.
- **Reapresentado por companhia:** Raia Drogasil 33, Boa Safra 33, Locamerica 6 e Bemobi 2.
- **As 27 células de valor (novidade em relação à v16.1):** são todas da Raia em 2016-03-31. A entrada nova troca a rota do TTM. O lucro
  total TTM, por exemplo, vai de 359.590 para 359.589 mil. A maior diferença em contas é de 2 mil (`income_tax_ttm`) e a maior relativa é
  de 0,002%: arredondamento entre rotas, sem efeito econômico.

## Release

`data/exports/v16_2_20261030`: 19.229 observações de 429 companhias, nenhuma linha ou companhia nova.

- **Chaves alteradas:** 248 linhas de 4 companhias (99 colunas) com a causa do comparador; as 2 colunas da política em todas as linhas.
- **Lacunas internas:** de 28.138 para 28.127, nenhuma nova nem sem mapeamento.
- **As 9 contagens por causa que sobem no portão** (`trava_vs_v16_1.csv`, classe `contagem_por_causa_explicada`) não são lacunas novas.
  São 35 lacunas alteradas, todas das 4 companhias: 11 saem e 24 trocam de causa. As 24 eram
  `documentary_restriction_reviewed`. Com a janela estendida, passam a `scope_transition_blocked` (22), `basis_context_unwaived` (1) e
  `ratio_undefined_nonpositive_denominator` (1).
- **Aba Como usar:** o release copia as orientações da entrega anterior, e 5 delas, sem data, vinham de versões antigas: citavam 277
  companhias e 14.106 observações, 337 selecionadas e arquivos que não acompanham mais a entrega. O passo
  [painel/corrigir_orientacoes_v16_2.py](painel/corrigir_orientacoes_v16_2.py), entre o release e o Excel, as reescreve com valores lidos
  do painel (antes e depois em `painel/corrigir_orientacoes_v16_2.json`). `orientacoes.json` não está no manifesto do release. Comparado
  por partes com o arquivo anterior, o Excel só muda na aba Como usar; as outras abas são idênticas byte a byte.
- O Excel `PAINEL_FUNDAMENTOS_MESTRADO_v16_2.xlsx` fica fora do git, refeito por
  `python -m marketdata.exporting.documented data/exports/v16_2_20261030/exportacao_documentada.json`.
