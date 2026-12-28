# Lucro dos controladores: Biomm, Springer e os ITR de setembro de 2026

Leitura de 28/12/2026, para a versão seguinte à Base 4.0. São 82 regras, em 41 documentos de 41 companhias. A Base 4.0 publicada não muda.

## O mecanismo

O lucro consolidado (conta 3.11) se divide em duas partes: a dos sócios da companhia, os controladores (3.11.01), e a dos sócios minoritários das controladas (3.11.02). A soma das partes tem de dar o total. Quando não dá, o motor guarda o total e deixa as duas partes vazias.

A demonstração individual ajuda a resolver: a companhia reconhece ali só a sua parcela do lucro das controladas. Por isso o lucro da individual costuma ser igual à parte dos controladores no consolidado.

## As regras

**Partes em zero (79 janelas, 39 companhias).** O documento traz o lucro total e zero nas duas partes. Se o lucro da individual é igual ao total, o lucro é todo dos controladores. A folga é de R$ 1 mil, e nenhuma quando o total é menor que R$ 1 milhão. É o critério 1 de [janelas fora do catálogo](../janelas_fora_do_catalogo_20261225/LEIA_ME.md), igual para todas as companhias, aplicado aos ITR de 09/2026 entregues de outubro a dezembro, que aquela leitura não cobria.

- 71 janelas, de 36 companhias, são da coluna do ano anterior (3T25 e nove meses de 2025).
- 8 janelas, de 4 companhias, são do próprio 3T26: 005207, 005312, 012572 e 012823. A 005312 está nos dois grupos.

**Biomm (019305), DFP 2024, versão 1 (145888).** A parte dos controladores saiu como −77.168 mil, que é o resultado abrangente: o prejuízo de −77.238 mais 70 de conversão de investida no exterior. O fluxo de caixa, a mutação do patrimônio e a individual trazem −77.238, e os minoritários são zero.

**Springer (010960), ITR 06/2017, versão 1 (68239).** O trimestre publicado traz −3.038 para os controladores e −88 para os minoritários, com total de −3.126. O certo é −2.930 e −196. A individual traz −2.930, e no balanço a parte dos minoritários cai de 461 em 03/2017 (65818) para 265 em 06/2017, os mesmos 196. A prova já existia em 15/08/2017, data da entrega.

## O que muda no painel

Contagem no painel da Base 4.0 de 26/12/2026 (lucro dos controladores vazio, com o total presente):

- **Partes em zero, coluna do ano anterior.** Só a visão reapresentada é afetada. Ficam preenchíveis o trimestre de 09/2025 das 36 companhias e, com ele, o de 12/2025 de 34, e os doze meses de 09/2025 (36) e de 09/2026 (34). Na visão da época, 33 das 36 já trazem no 3T25 o mesmo valor que a regra dá. As outras três (016993, 022675 e 025283) reapresentaram também o total.
- **Partes em zero, próprio 3T26.** O trimestre e os doze meses de 09/2026 das quatro companhias estão vazios nas duas visões.
- **Biomm, visão da época.** O 4T24 passa a −25.593 mil, e os doze meses, a −77.238 (12/2024), −71.891 (03/2025), −67.349 (06/2025) e −61.663 (09/2025).
- **Springer, visão da época.** O 2T17 passa a −2.930 mil.

São efeitos calculados sobre o painel, e não uma rodada do motor.

## A prova

[`provar.py`](provar.py) passa pelos controles do motor todas as linhas dos documentos, com e sem o lote. Nos 39 documentos de 2026 (24.086 linhas), mudam as 79 linhas corrigidas e 158 que dependiam delas: 79 totais perdem o aviso de que as partes não somavam, sem mudar de valor, e 79 zeros dos minoritários voltam a valer. Nada mais muda.

O 145888 e o 68239 são versões substituídas, e os arquivos anuais da CVM só trazem a última. Falta para eles o ensaio do motor no computador, antes de mesclar:

```
python scripts/provar_regras.py <saída> --companhias 019305 010960 002577 --regras WINDOW_READ_20261228_
```

## Quando entra

Depois da tag `base-4.0`. A tag precisa do mesmo `regras_curadas.json` que gerou o painel publicado.

## Fora do lote

- O ITR 06/2026 da 003549 (160578), entregue em agosto, também traz as partes em zero. O segundo trimestre e o semestre de 2025 aparecem com o mesmo prejuízo, de 170 mil, e o semestre de 2026 da individual vem em zero. O período das colunas é duvidoso, e a individual não serve de prova.
- Duas janelas do ano anterior não cumprem o critério e seguem vazias. São da 013439 (162368): o lucro da individual é de 20.275 mil no trimestre e 50.545 nos nove meses, e o total do consolidado, de 20.195 e 50.375.
- Em 94 janelas do próprio 3T26 as partes também vêm em zero, mas o motor já preenche o trimestre. Não precisam de regra.
- A busca de erros de conta (`marketdata/live/erros_de_conta.py`) não propõe esta classe na coluna do ano anterior, salvo na 005312. Falta ver a causa.

## Refazer

`python versionado/audits/lucro_proxima_versao_20261228/gerar_regras.py` confere o catálogo, e com `--gravar` o escreve. Os valores estão em [`linhas.csv`](linhas.csv).
