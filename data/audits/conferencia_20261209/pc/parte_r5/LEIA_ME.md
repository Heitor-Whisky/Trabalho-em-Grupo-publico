# R5: rodada inteira rodada5 e comparação com a rodada4 (11/12/2026)

Nada foi promovido: a rodada fica em `C:/motor_execucoes/vivo_rodada5`, fora de `data/live` e da base viva.

## Disco antes da rodada

- O C: estava com 35 GB livres, abaixo do piso de 52 GB da rodada inteira.
- Por pedido do pesquisador, marquei como "só online" (`attrib -P +U`, sem apagar nada) estas pastas do OneDrive:
  - imagens do EBITDA: `data/audits/ebitda_divulgado_calibracao_20261129/leitura`;
  - revisão de capital: `data/audits/capital_2011_2019_20261129/revisao`;
  - FF3 2.23, 2.24 e 2.25.
- O OneDrive só libera o espaço depois de subir cada arquivo. As duas pastas do projeto ainda não tinham subido, e o vigia (`vigia_envio.ps1.txt`, registro em `vigia_envio.log.txt`) acompanhou o envio a cada 10 min.
- Às 15:09 o C: chegou a 55,5 GB livres.

## Rodada

- **Código:** master do público, e1ca0abb. A pasta do projeto estava nesse commit; conferi por fetch.
- **Preparo, 15:10 a 15:23:**
  - comando: `atualizar preparar rodada5 --safra data/raw/safras/20261124 --a-partir rodada4 --quebras-receita --versoes-fora`, ou seja, as mesmas opções da rodada4;
  - recibo em `preparo_rodada5.json`;
  - 162721 refeito, de 142 para 144 linhas, com as regras DVA_CONTRADICTS; 162684 em dia;
  - trava_regras_curadas: 47 regras, com registro, política igual; o sha das regras aplicadas é 7bd3fb88…, o mesmo do preparo rodada4_1 desta manhã;
  - 345 documentos sumidos, que são as versões substituídas, iguais às do preparo anterior; 0 novos e 0 reversionados.
- **Execução, 15:23 a 18:25 (3h02):**
  - comando: `atualizar rodar rodada5 --destacado`, inteira, sem --a-partir;
  - código 0, com as 8 etapas concluídas na primeira tentativa (`log_rodada5.txt`, `job_rodada5.json`).
- **Memória:** a menor memória livre do PC foi 6,0 GB, às 17:45 (`memoria_rodada5.log.txt`).
- **Disco no fim:** 28,0 GB livres.

## Comparação com a rodada4 (`r5_comparar.py.txt`)

### Método

- O script compara as partições finais (`<lado>/reintegrado/partitions`, uma por companhia) célula a célula, pela chave companhia, data e variável. Conta como mudança qualquer diferença em `value_decimal` ou `status`.
- Rodou por `marketdata conferir`, com teto de 4 GB. O pico foi de 2,2 GB e a execução levou 286 s.
- As duas rodadas têm as mesmas 430 partições e o mesmo número de células: 3.164.994 no PIT e 3.437.802 no reapresentado.

### Como cada célula foi atribuída a uma regra

- A célula recebe a regra quando o `calculation_json` da rodada5 tem a chave própria daquela regra. Essas chaves não existiam na rodada4:
  - `accumulated_contradiction_guard`, com a seção `first_quarter` contada à parte como 1º trimestre;
  - `superseded_version_guard`;
  - `dre_single_route`;
  - `profit_identity_family`;
  - `route_conflict_accumulated`;
  - chaves do veículo;
  - `presentation_break_guard`, só quando é nova.
- **DVA:** a célula conta como DVA quando tem DVA_CONTRADICTS nos motivos ou no cálculo, ou o documento 162721 entre os componentes.
- **Derivada:** uma célula sem marca própria, numa data em que outra célula da mesma companhia tem regra, é contada como derivada dessa regra (yoy, margens, razões, round7__).
- **Sem marca:** o que sobra não tem nenhuma marca de regra nova.

### Células mudadas

| | PIT | Reapresentado |
|---|---:|---:|
| Total de células mudadas | 17.334 | 17.831 |
| Valor mudou | 9.752 | 12.106 |
| Valor virou NA | 4.694 | 3.000 |
| NA virou valor | 685 | 492 |
| Só o status mudou | 2.203 | 2.233 |

### Por regra principal

| Regra | PIT | Reapresentado |
|---|---:|---:|
| rota única da DRE | 1.089 | 2.219 |
| derivada da rota única da DRE | 1.427 | 1.473 |
| versão substituída | 1.120 | 0 |
| derivada da versão substituída | 1.910 | 0 |
| veículo (estoque do ano anterior) | 1.502 | 1.759 |
| derivada do veículo | 606 | 735 |
| 1º trimestre | 36 | 35 |
| derivada do 1º trimestre | 78 | 41 |
| acumulado contraditado | 17 | 7 |
| derivada do acumulado contraditado | 61 | 36 |
| DVA (162721) | 35 | 60 |
| derivada do DVA | 0 | 1 |
| identidade do lucro | 0 | 0 |
| conflito de rotas | 0 | 0 |
| sem marca | 9.453 | 11.465 |

Observações sobre a tabela:
- Identidade do lucro e conflito de rotas aparecem com 0 células porque a rota única da DRE substitui as duas regras, conforme a docstring de `update.py`.
- No reapresentado, nenhuma célula tem a marca da versão substituída. A trava só age no PIT, que é onde a versão em vigor na data importa.

### Células sem marca

- Ficam concentradas nos TTM e nos seus yoy: ebit_ttm, revenue_ttm_yoy_panel, profit_before_tax_ttm, net_income_total_ttm, discontinued_profit_ttm e income_tax_ttm.
- Nas que mudaram de valor, a diferença relativa mediana é de 5,7%, e o percentil 90 é de 89%.
- A marca nova mais comum entre elas é `difference_from_selected`. Ela aparece na seleção de rota dos trimestres aceitos, com a decisão `existing_valid_route_preserved`. Isso indica uma mudança na seleção de rota entre o código da rodada4 (06/12) e o master e1ca0abb sem marca de regra própria.
- Não atribuí essas células a regra nenhuma: ficam como "sem marca", a explicar. As companhias com mais células sem marca são 009083, 006815, 015458, 009040, 019658, 004448, 004774 e 011398, com 574 a 355 células cada.

### Companhias e variáveis

- As listas completas estão em `por_companhia.csv` e `por_variavel.csv`.
- As companhias com mais células mudadas no PIT são 016705 (370, veículo), 020184 (324, veículo), 009040 (307), 015423 (303), 004448 (293) e 019658 (287).

### 004448 em 2026-09-30 (`caso_004448_20260930.csv`)

- 68 células mudam: as variáveis trimestrais e TTM da ITR do 3T26 (162721) ficam NA nos dois lados.
- Atribuição: DVA_CONTRADICTS (162721) nas trimestrais e nas derivadas; 1º trimestre nos TTM de EBIT, lucro antes do IR e lucro líquido total.
- Exemplos:
  - ebit_quarter: era 96 mil, virou NA;
  - profit_before_tax_ttm: era −3,646 bi, virou NA;
  - net_income_total_ttm: era −3,645 bi, virou NA;
  - ebitda_margin_estimated: era 128,0, virou NA.

### Trava das lacunas (`pit/lacunas_final/trava.parquet`)

- No total, a trava passou de 6.315 para 9.234 linhas: 3.052 só na rodada5 e 133 só na rodada4.
- Por falha (`trava_lacunas_por_falha.csv`):
  - key_universe_changed: 5.544 nas duas;
  - became_internal_without_reclassification: de 541 para 1.882;
  - available_value_lost: de 198 para 1.757;
  - internal_count_increased_for_cause: de 32 para 51.
- Por causa primária (`trava_lacunas_por_causa.csv`):
  - basis_operand_restated: de 484 para 1.979;
  - route_disagreement: de 8 para 898;
  - vehicle_company_prior_year_stock: de 0 para 555.
- O reapresentado não grava trava.
- A conferência da trava pelas regras é feita na publicação (`atualizar publicar`), que não rodei.

## O que não está aqui

Giro, liquidez e units não aparecem nesta comparação: são etapas da base (capitalização) e não da rodada contábil.

Nada foi publicado. Também não apaguei nada, e a vivo_rodada4 segue intacta.
