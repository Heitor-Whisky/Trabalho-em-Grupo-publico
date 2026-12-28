# Lucro dos controladores: Biomm, Springer e os ITR de setembro de 2026

Leitura de 28/12/2026, para a versão seguinte à Base 4.0. São 88 regras, em 43 documentos de 42 companhias. A Base 4.0 publicada não muda.

## O mecanismo

O lucro consolidado (conta 3.11) se divide em duas partes: a dos sócios da companhia, os controladores (3.11.01), e a dos sócios minoritários das controladas (3.11.02). A soma das partes tem de dar o total. Quando não dá, o motor guarda o total e deixa as duas partes vazias.

A demonstração individual ajuda a resolver: a companhia reconhece ali só a sua parcela do lucro das controladas. Por isso o lucro da individual costuma ser igual à parte dos controladores no consolidado.

## As regras

**Partes em zero (83 janelas, 41 companhias).** O documento traz o lucro total e zero nas duas partes. Se o lucro da individual é igual ao total, o lucro é todo dos controladores. A folga é de R$ 1 mil, e nenhuma quando o total é menor que R$ 1 milhão. É o critério 1 de [janelas fora do catálogo](../janelas_fora_do_catalogo_20261225/LEIA_ME.md), igual para todas as companhias, aplicado aos ITR de 09/2026 entregues de outubro a dezembro, que aquela leitura não cobria.

- 75 janelas, de 38 companhias, são da coluna do ano anterior (3T25 e nove meses de 2025). A 027650 escreve em unidades, e não em milhares: a escala de cada regra vem da linha.
- 8 janelas, de 4 companhias, são do próprio 3T26: 005207, 005312, 012572 e 012823. A 005312 está nos dois grupos.

**Minoritários da 012572 no 3T26 (162640).** A parte dos controladores se prova, mas a dos minoritários tem três valores no mesmo documento: zero na demonstração do resultado, −5 mil no resultado abrangente e 260 mil na mutação do patrimônio dos nove meses. A conta 3.11.02 fica vazia, com causa, no trimestre e nos nove meses.

**Biomm (019305), DFP 2024, versão 1 (145888).** A parte dos controladores saiu como −77.168 mil, que é o resultado abrangente: o prejuízo de −77.238 mais 70 de conversão de investida no exterior. O fluxo de caixa, a mutação do patrimônio e a individual trazem −77.238, e os minoritários são zero.

**Springer (010960), ITR 06/2017, versão 1 (68239).** O trimestre publicado traz −3.038 para os controladores e −88 para os minoritários, com total de −3.126. O certo é −2.930 e −196. A individual traz −2.930, e no balanço a parte dos minoritários cai de 461 em 03/2017 (65818) para 265 em 06/2017, os mesmos 196. A prova já existia em 15/08/2017, data da entrega.

## O que muda no painel

Contagem no painel da Base 4.0 de 26/12/2026 (lucro dos controladores vazio, com o total presente):

- **Partes em zero, coluna do ano anterior.** Só a visão reapresentada é afetada. Ficam preenchíveis o trimestre de 09/2025 das 38 companhias e, com ele, o de 12/2025 de 36, e os doze meses de 09/2025 (37) e de 09/2026 (36). Na visão da época, 35 das 38 já trazem no 3T25 o mesmo valor que a regra dá. As outras três (016993, 022675 e 025283) reapresentaram também o total.
- **Partes em zero, próprio 3T26.** O trimestre e os doze meses de 09/2026 das quatro companhias estão vazios nas duas visões.
- **Biomm, visão da época.** O 4T24 passa a −25.593 mil, e os doze meses, a −77.238 (12/2024), −71.891 (03/2025), −67.349 (06/2025) e −61.663 (09/2025).
- **Springer, visão da época.** O 2T17 passa a −2.930 mil.

São efeitos calculados sobre o painel. O ensaio do motor, abaixo, confirma os da Biomm e da Springer.

## A prova

[`provar.py`](provar.py) passa pelos controles do motor todas as linhas dos documentos, com e sem o lote. Nos 41 documentos de 2026 (25.062 linhas), mudam as 83 linhas corrigidas, as 2 que ficam vazias com causa e 164 que dependiam das primeiras: 83 totais perdem o aviso de que as partes não somavam, sem mudar de valor, e 81 zeros dos minoritários voltam a valer. Nada mais muda.

O 145888 e o 68239 são versões substituídas, e os arquivos anuais da CVM só trazem a última. Para eles, o ensaio do motor (`scripts/provar_regras.py`) rodou na nuvem em 28/12/2026, com as tabelas da v17: a prova das regras foi aprovada, e mudam oito células, todas na visão da época, sem perder nenhuma. A 014460, de controle, não muda. Valores em R$ mil:

| Companhia | Célula do lucro dos controladores | Antes | Depois |
| --- | --- | --- | --- |
| 019305 | 4T24 | vazia | −25.593 |
| 019305 | doze meses de 12/2024 | vazia | −77.238 |
| 019305 | doze meses de 03/2025 | vazia | −71.891 |
| 019305 | doze meses de 06/2025 | vazia | −67.349 |
| 019305 | doze meses de 09/2025 | vazia | −61.663 |
| 010960 | 2T17 | −3.038 | −2.930 |
| 010960 | doze meses de 06/2017 | −13.683 | −13.575 |
| 010960 | doze meses de 09/2017 | −26.528 | −26.420 |

O ensaio usa as configurações da v17. No painel da Base 4.0, os doze meses da Springer em 06/2017 já saem −13.575, pela rota do acumulado, e os de 09/2017 estão vazios.

## Quando entra

Depois da tag `base-4.0`. A tag precisa do mesmo `regras_curadas.json` que gerou o painel publicado.

## Fora do lote

- O ITR 06/2026 da 003549 (160578), entregue em agosto, também traz as partes em zero. O segundo trimestre e o semestre de 2025 aparecem com o mesmo prejuízo, de 170 mil, e o semestre de 2026 da individual vem em zero. O período das colunas é duvidoso, e a individual não serve de prova.
- Duas janelas do ano anterior não cumprem o critério e seguem vazias. São da 013439 (162368): o lucro da individual é de 20.275 mil no trimestre e 50.545 nos nove meses, e o total do consolidado, de 20.195 e 50.375.
- Em 94 janelas do próprio 3T26 as partes também vêm em zero, mas o motor já preenche o trimestre. Não precisam de regra.
- A 023426 (162077) e a 003549 (162378) também cumprem o critério no 3T25, mas o defeito delas é outro. A 023426 escreve em milhares e declara unidades (51.278, contra 51.278.000 na visão da época). Na 003549 as colunas se contradizem.
- Springer, 3T17, versão 1 (70161): a visão da época traz −11.872 mil de total e −11.751 dos controladores, os números que o catálogo já corrigiu na versão 2 (72804) para −11.585 e −11.464. Falta ler a versão 1.

## A busca agora vê esta classe

A busca de erros de conta (`marketdata/live/erros_de_conta.py`) pulava de propósito as partes em zero sem minoritários no balanço, porque o motor já as preenche. Isso só vale quando o documento traz o balanço do último dia da janela, com os minoritários em zero. O ITR não traz esse dia na coluna do ano anterior, e o motor deixa a parte vazia. A DFP traz, e ali não falta regra.

O critério novo, `partes_em_zero`, propõe a regra quando falta esse balanço. Pede só leitura em três casos: o documento traz minoritários no patrimônio, a mutação dá outro lucro total, ou o documento está em unidades e o lucro é menor que R$ 1 milhão, com risco de escala errada. Sem este lote no catálogo, a busca encontra as 83 janelas de partes em zero: 71 pelo critério novo, 2 da 005312 por outro critério e 10 para leitura.

Com o lote, sobram 20 janelas ([lista](partes_em_zero_fora_do_lote.csv)), sem regra escrita:

- 3 propostas: 004693 (150638 e 153021) e 019100 (143278).
- 17 para leitura: 13 da 003549 e 2 da 023426, pela escala, uma da 015458 (132696), em que a mutação traz 37.801 mil e a demonstração do resultado, 23.518, e uma da 027707 (147027), em que há minoritários.

## Refazer

`python versionado/audits/lucro_proxima_versao_20261228/gerar_regras.py` confere o catálogo, e com `--gravar` o escreve. Os valores estão em [`linhas.csv`](linhas.csv).
