# R5b: de onde vêm as células sem marca e a subida da trava das lacunas (11/12/2026)

Esta parte só lê arquivos. Tudo rodou por `marketdata conferir --teto 4`, um de cada vez, e o maior pico foi de 0,5 GB. Não promovi nem apaguei nada.

## 1. Código que mudou entre a rodada4 e a rodada5

A assinatura de código das duas rodadas (`assinatura_compartilhada.json`, chave `codigo`) difere em 20 arquivos do motor; a lista está em `arquivos_do_motor_mudados.txt`.

- Arquivos novos:
  - `dre_route.py`
  - `profit_identity.py`
  - `vehicle_stock.py`
  - `version_in_force.py`
  - `concession_works.py`
- Arquivos alterados: `accepted_quarters.py` e os de derivação e exportação.

A rodada4 rodou em 06/12 às 12:38. Os commits de `accepted_quarters.py` depois dela são os das regras decididas em 08 e 09/12:
- c1a8f0cd: identidade do lucro;
- 2535a18e: conflito de rotas;
- 8a91971f: rota única da DRE;
- 91dc4a03 a 22a3bc18: versão substituída e releitura;
- fe286fa5 a 619b2e46: acumulado contraditado e 1º trimestre;
- 4b51bad9: DVA que desempata.

## 2. As células "sem marca" da R5 são, em quase tudo, do conflito de rotas

A R5 atribuía cada célula pelas chaves do `calculation_json`. O conflito de rotas (2535a18e, decisão de 08/12) não deixa chave própria no JSON. Ele deixa marca na rota: `calculation_route` e `formula` passam a ser `accumulated_route_preferred_over_disagreeing_quarter_sum`, e entra o aviso `accepted_vintages_alternative_differs_from_selected_TTM`.

A marca `difference_from_selected` existe desde 26/09 (93e86b41). Ela só aparece agora porque o candidato da soma dos trimestres passou de `selected` para `existing_valid_route_preserved`.

Exemplo completo em `exemplo_000094_20150930_ebit.txt`: 000094, 2015-09-30, round7__ebit_ttm.
- Na rodada4, o valor era a soma dos quatro trimestres aceitos: 23.025 mil. Essa soma lia o ITR 3T14 v1 (42354), o 1T15, o 2T15 e o 3T15.
- Na rodada5, o valor é o da rota do acumulado: 23.193 mil. Essa rota lê a DFP 2014 v2 (44783) e o ITR 3T15 (51617): anual anterior + acumulado atual − acumulado anterior.
- A diferença de 168 mil é o trimestre que a soma tirava do ITR 3T14 v1.

Com a rota e os avisos novos da rodada5 (`r5b_atribuir.py.txt`), a atribuição fica assim (`por_regra_final.csv`):

| Regra | PIT | Reapresentado |
|---|---:|---:|
| conflito de rotas | 6.933 | 9.982 |
| derivada do conflito | 75 | 116 |
| rota única da DRE | 2.921 | 3.023 |
| derivada da DRE | 1.460 | 1.480 |
| versão substituída | 1.120 | 0 |
| derivada da versão substituída | 1.910 | 0 |
| veículo | 1.502 | 1.759 |
| derivada do veículo | 606 | 735 |
| 1º trimestre, com derivada | 36 + 78 | 35 + 41 |
| acumulado contraditado, com derivada | 17 + 61 | 8 + 36 |
| DVA 162721, com derivada | 35 | 60 + 1 |
| **sem marca** | **580** | **555** |

- **As células sem marca que restam** (`sem_marca_por_rota.csv`): quase todas, 562 no PIT e 555 no reapresentado, são `cross_row_panel_ratio`, os yoy de painel. Elas leem a mesma variável numa data de 12 meses antes, e a fonte mudou noutra data, por isso a marca de derivada da mesma data não as pega. Outras 18, só no PIT, são TTM que saíram do valor mapeado e passaram à soma dos trimestres aceitos sem aviso de regra.
- **A rota única da DRE subiu** de 1.089 para 2.921 no PIT, porque a rota mudou para soma de quatro trimestres consecutivos ou aceitos com o aviso dela.

**O que o documento sustenta.** A amostra de 8 células do conflito, sorteada com semente fixa, está em `amostra_conflito_rotas.csv`. Em todas, o valor da rodada5 é o da rota do acumulado, e o da rodada4 é o da soma dos trimestres. A regra de 08/12 manda ficar com o acumulado quando as duas rotas discordam. A rota do acumulado lê números reportados pela própria companhia: o anual da DFP e os acumulados do ITR, com o comparativo do ano anterior. A soma lê trimestres derivados de documentos diferentes. Não reli os PDFs das 8 células. Essa prova, documento a documento, fica como próximo passo.

## 3. A trava das lacunas subiu porque as regras novas esvaziam células

Arquivos: `trava_novas_por_falha_causa_regra.csv`, `trava_linhas_novas.parquet` e `trava_linhas_sumidas.parquet`.

- A trava de `pit/lacunas_final` tem 3.052 linhas novas e 133 sumidas.
- 2.989 das linhas novas são células que mudaram na comparação e já têm regra.

Por regra:
- **Rota única da DRE, 936 linhas.** A causa é `route_disagreement`: quando as rotas da DRE não fecham numa rota comum, o TTM fica NA. A subida de route_disagreement, de 8 para 898, vem daqui, e não do conflito de rotas (11 linhas).
- **Versão substituída, 618 linhas, mais 415 derivadas.** A causa é `basis_operand_restated`: o trimestre de documento substituído até o corte não entra mais na soma.
- **Veículo, 422 linhas, mais as derivadas.** A causa é `vehicle_company_prior_year_stock`: o estoque do ano anterior da companhia veículo fica NA.
- **Sem marca, 340 linhas.** Quase todas são basis_operand_restated nos yoy de painel do item 2.

As falhas em si:
- `available_value_lost` subiu de 198 para 1.757;
- `became_internal_without_reclassification` subiu de 541 para 1.882.

Isso é o efeito esperado de regras que esvaziam células: o que não tem prova fica NA, com causa. Não é defeito do código.

**O que não conferi.** Se a publicação aceita essas linhas é decidido pelo `rule_check` de `atualizar publicar`. Ele exige que cada falha de lacuna case com uma regra registrada que cubra a variável. Não rodei a publicação, nem com `--so-montar`.

## Próximos passos

1. Rodar `atualizar publicar rodada5 --so-montar`, que monta a publicação na pasta da rodada sem copiar para data/live. Ele diz se a trava e as reescritas casam com as regras registradas. Isso precisa de OK.
2. Fazer a prova documental da amostra do conflito de rotas.
