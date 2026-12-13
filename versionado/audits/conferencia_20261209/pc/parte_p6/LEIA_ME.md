# Parte P6: conferência do PR 45 (trava do acumulado depois das regras curadas)

Data: 10 e 11/12/2026, no PC.

- **Código:** `publico/master` c6e9c0c1, já com os PRs 43 e 44, contra o PR 45, branch `claude/trava-acumulado-restricao-20261211`, head 0482a14b. Os dois foram exportados à parte (`motor_p6m` e `motor_p6`).
- **Insumos:** os da rodada4: as seis tabelas de contas, as duas listas de documentos e os contratos de reintegração.
- **Regras:** o catálogo da v17 (130.697 regras, na raiz do repositório) mais o `data/live/regras_curadas.json` de cada pasta (47 regras), montados como em `vintage.release_catalog`.
- **Como rodou:** tudo pelo `conferir --teto 4`. Não gravei nada em `data/live` nem em `vivo_rodada4`, não baixei nada e não mexi no código do PR.

## 1. As duas travas (`travas/`, `master_resumo.json`, `pr_resumo.json`)

| trava | contradicted | first_quarter | versão |
|---|---:|---:|---|
| master | 11 | 156 | …-e9cd37c7c7d4 |
| PR 45 (`curated_rules_first`) | 11 | 71 | …-5822d7f7bf26 |
| PR 45 com a chave desligada | 11 | 156 | …-e9cd37c7c7d4, idêntica à do master |
| PR 45 com todas as regras aplicadas, também as de prova posterior | 9 | 71 | …-d5a30a3d322d |

Com a chave desligada, o PR dá exatamente a trava do master, então a chave é a única mudança.

## 2. As regras que a trava passa a ler (`pr_linhas_com_regra_curada.csv`)

- **Alcance:** 4.196 linhas da DRE de 76 companhias.
- **Aplicadas:** 4.154 linhas, ou seja, a prova é da data de entrega do documento ou anterior. Delas:
  - 1.874 ficam vazias: 825 por `restrict` e 1.049 por `mark_not_reported_window`;
  - 2.280 ficam corrigidas (`correct`, quase todas `V12-SCALE`, fator 1.000).
- **Mais de uma regra na mesma linha:** nenhuma.
- **Prova depois da entrega:** 42 linhas, que ficam como hoje.
  - 006815, DFP 2010 v2 (6725): 30 linhas de escala, com prova de 2013-11-26.
  - 020036, ITR mar/2022 v1 (114676) e v2 (115809): 8 linhas (2 `restrict` e 6 `correct`), com prova de 2023-05-09.
  - 023310, DFP 2022 (124171): 4 linhas, com prova de 2023-03-21 para uma entrega de 2023-03-14.
- **Se as de prova posterior fossem aplicadas, só a 020036 muda.** Saem 2 entradas de contradicted (`accumulated_wrong`, a 3.08 do 1T22 v1 e v2), porque as regras `V13-BRASILAGRO-115809-3.08` e `…-3.08-RAD114676` trocam o sinal da 3.08. Nenhum par do primeiro trimestre muda.
- **Regras de janela zero (D4/D11):** alcançam 283 linhas. Elas devem contar.
  - A política da v17 tem a chave `mechanical_zero_windows` (`ingest.CONTROL_RULES`, versão `mechanical-zero-windows-v17-20261030`).
  - Os controles da rodada4 as aplicam: 997 linhas de controle trazem `MECHANICAL_ZERO_WINDOW_` na treatment_timeline.
  - O PR conta essas regras sem ler a chave. Para a v17 dá no mesmo; ver o defeito (d).

**O PR contra os controles (`pr_contra_controles.csv`).** Para cada linha, comparei o valor que o PR dá com a entrada da treatment_timeline vigente na data de entrega. Os controles são os da rodada4 mais as 16 regras da P5c.

| comparação | linhas |
|---|---:|
| vazias nos dois | 1.874 |
| mesmo valor | 2.226 |
| regra do PR ausente nos controles | 0 |
| o PR dá valor e o controle deixa vazio | 25 |
| valor diferente | 29 |

As duas últimas linhas não vêm de regra curada (ver o defeito (e)):

- nas 25, o controle esvazia por `accounting_reconciliation_divergence`;
- nas 29, todas 3.11.01 da 003549 e da 023426, o controle aplica `owners_total_without_nci` e põe o resultado dos controladores igual ao total.

## 3. Diferença das travas (`diferenca_das_travas.csv`)

| first_quarter, master → PR | pares |
|---|---:|
| saem | 86 (62 `first_quarter_wrong`, 22 `next_document_wrong`, 2 `inconclusive`) |
| entra | 1 (010960, 1T20 × 2T20, sem veredito) |
| perdem o veredito | 4 (004448, 1T26 × 2T26: 3 `first_quarter_wrong` e 1 `inconclusive` → sem veredito) |

- **contradicted:** nada muda.
- **Os 86 que saem são todos artefato de escala.** Em todos eles, uma linha do par tem regra `V12-SCALE` (×1.000) que os controles já aplicam.
  - São 9 companhias: 020125 (13), 023426 (13), 022608 (12), 026247 (12), 019771 (11), 025399 (11), 022519 (11) e 011215 (3).
  - Com o valor corrigido, o primeiro trimestre não contradiz o ITR seguinte.
- **O que entra.** A correção de escala do 1T20 da 010960 (`V17-SCALE-94368`: −3.880 → −3.880.000) cria um par novo, que o ITR seguinte não desempata.
- **A 004448 é o caso esperado.** O 1T26 perde o veredito do 162721.

## 4. Células

Apliquei o contrato de reintegração da rodada4 com a trava do master e com a do PR. Usei todas as partições de integração da rodada4 e, para a 004448, também as da P5c com as 16 regras (`regen_p5c/<visão>_com`). Arquivos: `celulas_master_contra_pr_pit.csv` e `celulas_master_contra_pr_restated.csv`.

| visão | partições | células que mudam | companhias | NA → valor | valor → NA | valor muda | NA com outra razão |
|---|---|---:|---|---:|---:|---:|---:|
| PIT | todas as 430 | 590 | 10 | 394 | 3 | 39 | 154 |
| restated | 428 de 430 | 128 | 4 | 75 | 7 | 4 | 42 |

**As duas partições restated que faltam** são as da 015539 e da 021067. Sozinhas, passam de 4 GB no `apply_contract`. As 42 entradas delas na trava são idênticas no master e no PR, e no PIT, onde rodaram, nada mudou. Fora as 10 companhias da trava, nenhuma célula muda.

**004448 com as 16 regras (partições da P5c), comparada com a parte P5c:**

- No PIT nada muda. As 62 células da P5c ficam como estão.
- No restated mudam 2 células, ambas do 1T26:

  | célula | master (implícito) | PR 45 (como entregue) |
  |---|---:|---:|
  | `net_income_total_quarter` | −1.403.367 mil | +1.403.811 mil |
  | `profit_before_tax_quarter` | −1.403.589 mil | +1.403.589 mil |

  O par perdeu o desempate, e pela regra de 09/12 a célula trimestral sem veredito fica como entregue. **O número que volta tem o sinal que a DVA do 1T26 desmente.** É a decisão pendente, ver abaixo.

**004448 com os controles de hoje, sem as 16 regras (partições da rodada4):** a trava do PR libera as células TTM de 2026-09-30, que leem o 162721 desmentido:

| célula | valor liberado |
|---|---:|
| EBIT TTM | 35,0 mi |
| EBITDA estimado TTM | 37,8 mi |
| margem EBIT | 116,7 |
| dívida/EBITDA estimada | 883 |

Isso só acontece se a trava for refeita antes de os controles do 162721 serem refeitos (ver o defeito (a)).

**Outras companhias.**
- Ganham valor as células TTM de receita, EBIT e resultado dos trimestres depois do 1T corrigido. Exemplos: 019771, resultado TTM de 2019-06 = −200,8 mi; 020125, receita TTM de 2021-06 = 1.783 mi; 025399, resultado TTM de 2021-06 = 23,1 mi.
- Esses valores usam a escala corrigida pelos controles. Antes, o master os barrava por uma contradição que só existia na escala errada.
- 023426, 2023-09: o resultado TTM vai de 174,017 mi para 174,006 mi. Antes valia o implícito do 1T; agora vale o entregue.
- 010960, 2020-06: o EBIT TTM (−22,2 mi) fica NA, por causa do par novo sem veredito.

## 5. Defeitos e riscos do código

- **(a) A trava e os controles podem andar separados.** `curated()` lê as regras direto do `regras_curadas.json`. Mas os controles de um documento que já estava na rodada anterior só mudam na preparação completa, ou com o PR 46.
  - Uma atualização incremental com o PR 45 e sem o PR 46 faz a trava ler o 162721 como vazio enquanto os controles ainda dão o valor. O resultado é o da tabela acima: TTM de 2026-09 liberado com os números desmentidos.
  - Duas formas, iguais para todas: a trava lê as regras que os controles de fato aplicaram (`applied_rule_ids` da treatment_timeline na data de entrega); ou o PR 45 só entra junto com o PR 46.
- **(b) Sem o catálogo da v17, o resultado muda.** `update._curated_rules` usa só as regras vivas quando o catálogo não está na pasta. É o caso de um clone do público: `documentary_control_rules_v8.json` não está no git.
  - Os 86 pares de escala dependem das regras do catálogo. Então a trava de um clone sem catálogo é outra, e nada avisa.
  - Sugestão: parar quando o catálogo faltar, ou gravar no recibo qual catálogo foi lido e o sha256 dele.
- **(c) Linha sem valor quebra.** `Decimal(str(r["analytic_value"]))` falha com `InvalidOperation` se uma regra alcançar linha com `analytic_value` nulo. Há 8 linhas assim na DRE das candidatas; nenhuma regra as alcança hoje.
  - Os controles, nesse caso, e também quando o `raw_quality_status` não é `available`, dão `correction_precondition_conflict` e deixam a linha vazia. O PR não confere nenhum dos dois.
- **(d) A política de janela zero não é lida.** `curated()` conta as regras `MECHANICAL_ZERO_WINDOW_` sem ler `mechanical_zero_windows`. Para a v17 dá no mesmo, mas numa política sem a chave a trava as leria e os controles não.
- **(e) A trava não lê tudo o que os controles fazem.** Ela não vê:
  - o esvaziamento por equação: 25 das linhas alcançadas e qualquer outra linha de DRE com `accounting_reconciliation_divergence`;
  - a troca de `owners_total_without_nci`: 29 linhas.

  Então "lê as linhas como os controles as deixam" só vale para as regras curadas. A docstring e a decisão gravada deviam dizer isso, ou a trava devia ler a timeline dos controles. Esta segunda forma resolveria também os defeitos (a), (c) e (d).
- **Tipos.** `document_id` como texto, `filing_version` vindo da lista de documentos, `equity_column` nulo, datas cortadas em 10 caracteres: todas as 4.154 regras aplicadas pelo PR estão nos `applied_rule_ids` dos controles na entrega, e 4.100 dão o mesmo resultado. Não achei defeito de tipo.

## Decisão pendente (para o pesquisador)

O 1T26 da 004448 no restated. Com o PR 45, o par perde o desempate do 162721, e a célula trimestral volta a +1.403,8 mi, como entregue. A DVA do próprio 1T26 dá −1.403,4 mi. Opções, como regras iguais para todas:

1. **Fica como está:** a regra de 09/12 manda deixar como entregue a célula sem veredito. Volta o número desmentido.
2. **Vazia com causa:** a célula do primeiro trimestre de um par que ficou sem documento que desempate fica vazia.
3. **A DVA desempata:** a DVA do próprio primeiro trimestre desempata quando o ITR seguinte não pode. Isso exige uma leitura nova da DVA na trava.

## Arquivos

- `travas/`: as quatro travas montadas.
- `master_resumo.json` e `pr_resumo.json`: as contagens.
- `pr_linhas_com_regra_curada.csv`: a saída de `accumulated.curated`.
- `pr_contra_controles.csv` e `pr_contra_controles_resumo.json`: o PR contra os controles.
- `diferenca_das_travas.csv`: as entradas que mudam, com as regras de cada linha do par.
- `celulas_master_contra_pr_pit.csv`, `celulas_master_contra_pr_restated.csv` e `celulas_resumo_pit.json`, mais `lotes_restated/`: o restated rodou em lotes porque a passada única passou de 4 GB.
- Scripts: `../scripts/p6_1_trava.py.txt`, `p6_2_diferenca.py.txt`, `p6_3_controles.py.txt` e `p6_4_celulas.py.txt`.
