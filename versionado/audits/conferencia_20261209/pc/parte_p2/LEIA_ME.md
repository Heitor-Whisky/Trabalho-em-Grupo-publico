# Parte P2: conferência do PR 35 (`claude/enxugar-trava-provas-20261210`, 7330511) contra o master 9e80466

Feita em 10/12/2026 no PC: um clone raso da branch (`p2/pr35`) e uma worktree do pai dela, que é o master 9e80466 (`p2/master`), com a trilha da
rodada4 (`C:/motor_execucoes/vivo_rodada4`) e as entradas das partes F2 e H. Cada passo rodou por `python -m marketdata conferir --esperar
--teto 4`, um de cada vez, com a coleta dos FREs rodando ao lado. Nada foi apagado e nada foi gravado em `data/live`. As travas (11,8 e 9,4 MB) e os
contratos ficaram no PC, em `C:/motor_execucoes/trava_provas_20261210/saida_p2/{master,pr35}`, e `scripts/p2_1_trava.py.txt` os refaz.

## O que o PR faz

`superseded.proofs` passa a guardar em cada lista só as entradas entregues **depois da primeira versão posterior de um documento da trava da
companhia**. As listas iguais ficam uma vez só; quem tem lista vazia divide uma única lista vazia. O motor (`version_in_force._proof` e
`_later_differs`) só usa entradas com `after < data <= corte`, e o `after` é sempre a data de uma versão posterior de um documento da companhia.
Por isso nenhuma entrada cortada poderia ser usada, e o resultado não pode mudar. A conferência mostra que não muda.

## (a) As travas

- **Iguais:** `superseded` (408), `rule_version`, `statements`, `only_when_changed`, `versions` (408), `rows` (7.728), `undated` (0),
  `block_both_sides_when_later_differs` e as chaves de `of` (37.850, na mesma ordem).
- **Diferente só:** `version`, que é o hash do conteúdo (`...-a320af96e36d` no master, `...-63ba73074f98` no PR).
- **Entrada a entrada:** nas 37.850 linhas de `of`, a lista do PR é exatamente a lista do master sem as entradas entregues até a primeira versão
  posterior da companhia, na mesma ordem. Não há nenhuma divergência.
  - 18.118 linhas ficam com a lista inteira;
  - 5.269 ficam com a lista vazia;
  - somando por linha, 35.791 entradas saem.
- **A premissa do recorte vale nas 144 companhias:** o menor `after` possível é igual à primeira versão posterior.

## (b) A releitura e a aplicação

**Trimestres.** Os 1.180 trimestres substituídos das 742 células são idênticos no master e no PR, coluna a coluna: valor relido, causa, origens,
documentos, linhas que mudaram e provas com `proven_by`, `filed` e `after`. Foram 641 relidos e estes barrados:
- 406 `without_later_row`;
- 107 `differs_in_later_document`;
- 24 `both_sides_restated_later_document_differs`;
- 2 `calculation_node_unknown`.

**A trilha `unchanged_side_proven`.** São 4 trimestres com prova, os mesmos 4 do H-igual, e cada `proven_by` e `filed` é igual nos dois.

**Células.** As 742 são idênticas: 217 liberadas (146 na base) e 525 barradas.

**Os números diferem do pedido (235 e 507).** Aqueles eram os da parte J, no PR 21. O master de hoje já tem a regra da parte L, "barrar se houver
linha diferente quando os dois lados mudam", e ela barra 18 células que a H liberava (24 trimestres). Nenhuma célula que a H barra é liberada aqui.

**De ponta a ponta.** Rodei `apply_contract` nas 4 companhias da J4 (015539, 024392, 014346 e 022187), com 32.450 linhas de trilha e 36.450 de
saída, usando o contrato da rodada4 mais a trava de cada árvore. As saídas têm as mesmas linhas e colunas, e `value_decimal` e `formula` são
idênticos. Duas colunas diferem só pela identidade da trava:
- `ttm_policy_sha256`: é o sha256 do contrato, e ele muda porque a trava muda;
- `calculation_json`: nos trimestres aceitos ele traz a versão da trava, além dos `calculation_json_sha256` aninhados, que são o sha256 de um
  texto que contém essa versão.

Depois de trocar a versão e tirar esses sha256 aninhados, os `calculation_json` ficam idênticos nas 4 companhias. Pico: 3,35 GB.

## (c) Tamanho e tempo

| | master 9e80466 | PR 35 | diferença |
|---|---:|---:|---:|
| trava, JSON compacto | 11.801.838 B | 9.353.290 B | −20,7% |
| trava, indent=1 | 14.826.259 B | 11.578.235 B | −21,9% |
| `proofs`, compacto | 9.795.524 B | 7.346.976 B | −25,0% |
| contrato de reintegração com a trava, compacto | 12.118.093 B | 9.669.545 B | −20,2% |
| contrato, indent=1 (como o update grava) | 16.252.883 B | 12.735.295 B | −21,6% |
| listas | 28.607 | 23.999 | −4.608 |
| entradas nas listas | 71.834 | 46.721 | −35,0% |
| listas vazias | 0 | 1 (usada por 5.269 linhas) | |
| linhas de `of` numa mesma lista (máx.) | 4 | 5.269 | |
| preparo inteiro, melhor de 3 (flow_rows + superseded + in_force + proofs + guard) | 4,62 s | 4,52 s | −0,10 s |
| só `proofs` | 3,31 s | 3,15 s | |
| pico do preparo | 2,66 GB | 2,59 GB | |
| ler o contrato / validar uma cópia nova | 58 / 93 ms | 49 / 82 ms | |
| `apply_contract` por linha (015539 / 024392 / 014346 / 022187) | 414 / 181 / 176 / 188 µs | 415 / 185 / 177 / 191 µs | ruído |

O contrato sem a trava tem 316.225 B compacto e 346.648 B com indent=1. A trava continua sendo quase todo o contrato: o PR tira 21%, não a ordem de
grandeza. **Nenhuma divergência; o PR pode ser mesclado** pelo que esta conferência cobre.

## Arquivos

- `resumo_p2_1_master.json`, `resumo_p2_1_pr35.json`: tamanhos, contagens e tempos do preparo.
- `resumo_p2_2.json`: as travas lado a lado e entrada a entrada.
- `resumo_p2_3_master.json`, `resumo_p2_3_pr35.json`: a releitura em cada árvore.
- `resumo_p2_4.json`: a releitura comparada, trimestre a trimestre e célula a célula.
- `resumo_p2_5_master.json`, `resumo_p2_5_pr35.json`, `resumo_p2_6.json`: de ponta a ponta.
- `p2_3_celulas.csv`: as 742 células, iguais nas duas árvores.
- Scripts: `scripts/p2_*.py.txt`.
