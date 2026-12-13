# Parte L2: "dois lados reapresentados: barrar se documento posterior traz linha diferente" (PR 24), conferida na trilha da rodada4

Conferência só de leitura, feita em 09/12/2026 no PC. Código: `claude/dois-lados-reapresentados-20261209` em 1160ee0 (head do branch), num
worktree destacado do clone do público (`C:/motor_execucoes/conferencia_20261209_n2l2/l2`). Insumos: as seis tabelas de contas e os documentos
de `C:/motor_execucoes/vivo_rodada4/insumos` (só leitura) e as 742 células e os 1.180 trimestres da F2 (`conferencia_20261209/saida/parte_f2`),
como nas partes J e L. Saída da trava e da releitura numa pasta de scratch fora do repositório
(`C:/motor_execucoes/conferencia_20261209_n2l2/saida/parte_l2`). Nada foi gravado em `vivo_rodada4`, em `data/live` nem no repositório público.
Sem download. Pico de memória: **2,1 GB** na trava (como na J) e 0,45 GB na releitura.

## 1. O mecanismo, em português simples

- O 4º trimestre é ano (DFP) menos nove meses (ITR 3T). O 2T e o 3T da DFC e da DVA são acumulado menos acumulado anterior.
- Quando a companhia reapresenta os **dois** documentos até o corte, a releitura usa as duas versões vigentes. Elas podem ter saído em
  datas diferentes, e a companhia pode ter mudado o critério entre uma e outra.
- A regra nova: o trimestre continua relido, **salvo** se um documento entregue depois da mais tardia das duas versões vigentes, e até o
  corte, traz para a mesma conta e janela um valor diferente do valor vigente de um dos lados. Aí ele fica barrado, com a causa
  `both_sides_restated_later_document_differs`.
- A chave é `block_both_sides_when_later_differs` em `data/live/versao_substituida.json`. Ela só vale com `reread_in_force`.

## 2. Resultado: igual à medição L (regra c2), célula a célula

**A trava.** Montada como na J1 (`flow_rows`, `superseded`, `in_force`, `proofs`, `guard`), com a chave ligada e desligada.

- `superseded`, `versions`, `rows`, `undated` e `proofs` são **idênticos** aos da trava da J (`guard_j.json`, PR 21).
- A única chave nova em `reread_in_force` é a marca `block_both_sides_when_later_differs: true`. Por isso a versão da trava muda
  (`...-a320af96e36d` contra `...-00d748186459`).
- **Tamanho: 11.801.838 bytes** (JSON compacto com `sort_keys`; 14,8 MB com `indent=1`). São 45 bytes a mais que a J (11.801.793). A trava
  com a chave desligada é igual à da J byte a byte, inclusive na versão.
- Tempo do preparo: 4,7 s.

**Os 1.180 trimestres.**

| | Chave ligada | Chave desligada | J (PR 21) |
|---|---|---|---|
| Relidos | 641 | 665 | 665 |
| `both_sides_restated_later_document_differs` | **24** | 0 | 0 |
| `unchanged_side_of_difference_without_later_row_at_cutoff` | 406 | 406 | 406 |
| `unchanged_side_of_difference_differs_in_later_document` | 107 | 107 | 107 |
| `calculation_node_unknown` | 2 | 2 | 2 |

- Os 24 barrados a mais são exatamente os 24 trimestres "lado subtraído difere" da L (item 3 da parte L).
- Os relidos têm o mesmo valor da J em todos (641 de 641).
- Com a chave desligada, os 1.180 trimestres são iguais à J.

**As 742 células.**

| | Chave ligada | Chave desligada | Medição L |
|---|---|---|---|
| Liberadas (na base) | **217 (146)** | **235 (164)** | c2: 217 (146); a: 235 (164) |
| Barradas (na base) | **525 (343)** | 507 (325) | c2: 525 (343); a: 507 (325) |
| Diferentes da L, célula a célula | **0** contra c2 | 0 contra a (= J) | |
| Liberadas com soma diferente da J | 0 | 0 | |

**As 18 barradas a mais** (`l2_celulas_barradas_pela_chave.csv`), todas na base e todas com a causa `both_sides_restated_later_document_differs`,
são as 18 da L (`l4_celulas_por_regra.csv`, liberadas em a e barradas em c2):

| Companhia | Mês | Células | Lado subtraído: vigente → linha posterior |
|---|---|---|---|
| 011312 | 2013-06 | 4 (dda_dva, dda_dfc_candidate, dda_income, dda_estimated) | 9M12: −1.303.808 → −1.300.803 mil (0,23%), ITR de 14/08/2013 |
| 011312 | 2013-09 | 8 (ebit, round7__ebit, profit_before_tax, income_tax, 4 de dda) | 4T12: diferenças de 0,04% a 0,33%, ITR de 13/11/2013 |
| 015423 | 2020-09 | 2 (ebit, round7__ebit) | 4T19: 2.239 → 2.257 mil (0,80%), ITR de 09/11/2020 |
| 020010 | 2013-03 | 2 (cfo, round7__cfo) | 2T12: 36.715 → 7.327 mil (−80%), ITR de 15/05/2013 |
| 021300 | 2013-03 | 2 (cfo, round7__cfo) | 2T12: 51.319 → 16.865 mil (−67%), ITR de 13/05/2013 |

- Os outros trimestres barrados pela regra (015423 em 2019-03, 024821 em 2024-03 e 025135 em 2023-03) estão em células já barradas por outro
  trimestre. Os 24 lados estão em `l2_trimestres_causa_nova_lados.csv`.
- **022187 em 2020-09, `income_tax_ttm`: liberada com 142.285.000** (barrada: −36.647.000), como na J e na L.
- **Chave desligada: volta a 235 (164)**, igual à J.

## 3. Divergências e pontos frágeis

**Nenhuma divergência** contra a medição L, contra a J ou contra o esperado do extrato. A sonda passou por todos os 278 lados dos 136
trimestres de dois lados:

- nenhum lado tem mais de uma lista de prova: as linhas equivalentes de cada lado caem sempre na mesma lista;
- nenhuma última linha empata em data;
- nenhuma última linha é ambígua (`None`);
- nenhum candidato está fora de `of`;
- 254 lados passam e 24 barram, todos do lado subtraído. O lado principal nunca tem linha posterior até o corte, como na L.

Pontos do código que esta amostra **não exercita** e que podem se afastar do texto da regra:

1. **Lado com várias linhas equivalentes em listas diferentes.** `_later_differs` percorre cada lista e barra se **qualquer** uma traz valor
   diferente. O docstring diz que, com linha ambígua, o trimestre vale. Se duas listas do mesmo lado discordarem entre si, o código barra.
   Não acontece aqui (0 lados com mais de uma lista), mas o texto e o código não dizem a mesma coisa. Vale escolher e escrever: barra, ou
   trata como ambíguo e vale.
2. **Comparação exata, sem tolerância.** A comparação é `valor != vigente`. O lado da 024821 (2024-03, `dda_dfc_candidate`) barra por 2 mil
   (399.074 → 399.072 mil), abaixo da tolerância de 4.000 da linhagem. Não muda célula (a célula já estava barrada por outra causa), mas uma
   diferença de arredondamento pode barrar um trimestre. Opções iguais para todas: comparar com a tolerância da linhagem, ou manter exato.
   Na L, essa célula também contou como "difere".
3. **Empate de data na lista:** vale a primeira entrada com a maior data (`max`). As listas já guardam, na mesma data, só o documento de
   maior versão, então não deve acontecer. Aqui, 0 casos.

## 4. O que recomendo antes do merge

- **A regra faz o que a decisão diz.** Reproduz a L (c2) e a J com a chave desligada, sem divergência e sem custo de tamanho (45 bytes).
  O contrato com a marca valida, e `apply_contract` esvazia de ponta a ponta as 18 células (item 6).
- Ajustar o docstring de `_later_differs` e do módulo para o caso de listas discordantes (ponto 1), ou o código para tratá-lo como ambíguo.
  Escolha do pesquisador, regra igual para todas.
- Decidir se a comparação usa a tolerância da linhagem (ponto 2). Hoje não muda nenhuma célula.

## 5. Arquivos

Em `parte_l2/`:

- `LEIA_ME.md`;
- `resumo_l2_1.json`: a trava, ligada e desligada, contra a J;
- `resumo_l2.json`: trimestres, células, as 18, a sonda e o caso 022187;
- `l2_celulas_barradas_pela_chave.csv`: as 18;
- `l2_trimestres_causa_nova_lados.csv`: os 24 trimestres barrados, com lista, data, valor posterior e valor vigente de cada lado.

Em `scripts/`: `l2_1_trava.py.txt` (cwd = worktree em 1160ee0) e `l2_2_reler.py.txt`.

No PC, em `C:/motor_execucoes/conferencia_20261209_n2l2/saida/parte_l2/`: `guard_l2_ligada.json` e `guard_l2_desligada.json` (11,8 MB cada),
`l2_trimestres_{ligada,desligada}.csv`, `l2_celulas_{ligada,desligada}.csv` e `l2_sonda_lados.json`.

## 6. Complemento: validação do contrato e ponta a ponta

Script `l2_3_ponta_a_ponta.py.txt`; saída `resumo_l2_3.json` e `l2_3_ponta_a_ponta.csv`.

- **Validação.** O contrato de reintegração da rodada4 com a trava do PR passa por `validate_accepted_settings`, a mudança do PR em
  `accepted_quarters.py`, com a chave ligada e com ela desligada. A marca com valor que não é verdadeiro ou falso (`"sim"`) é recusada.
- **Ponta a ponta.** Rodei `apply_contract` com a chave ligada e desligada nas partições de 011312, 015423, 020010, 021300 e 022187
  (`pit/regeneracao`).
  - **As 18 células ficam sem valor com a chave ligada e com valor com ela desligada.** As 18 são as do item 2.
  - Outras 55 células ficam sem valor. São as derivadas delas: ebitda, margens, dívida líquida/ebitda, nopat, roic, `cfo_assets_ttm` e as
    variações anuais (`*_yoy_panel`), inclusive no ano seguinte.
  - **022187 2020-09 `income_tax_ttm`: 142.285.000 nas duas**, com a fórmula `sum_four_accepted_observation_quarters`.
- Pico de memória: 2,5 GB.
