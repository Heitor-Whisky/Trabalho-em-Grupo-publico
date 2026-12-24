# Tesouraria em escala trocada: as 199 linhas da FF3 2.25 (24/12/2026)

A base inteira para quando a tesouraria de um documento é mais ou menos mil vezes a do documento vizinho. Nesses casos, um dos dois costuma estar em milhares e ser lido em unidades. Sobre a rodada d91bc286 da FF3 2.25, o controle parava em 199 linhas mensais, de 66 documentos.

**Resultado: nos 66 documentos a quantidade está certa como está.** As entradas foram para `tesouraria_conferida`, em `versionado/live/capitalizacao/conferidos.json`.

## A prova

1. **A quantidade é a do documento.** O formulário foi baixado do RAD e lido no quadro da composição do capital (ITR e DFP) ou no da tesouraria (FRE), na escala que ele declara. Quatro documentos são IPE, já lidos com o trecho em `quantidades_curadas_2_25.csv`.
2. **A grandeza fecha com o balanço.** A conta "Ações em Tesouraria" dividida pela quantidade dá o custo por ação. Ele fica entre R$ 1,52 e R$ 60,98. Com mil vezes menos ações, passaria de R$ 1.500 por ação numa companhia que nunca passou de R$ 1,22, e assim nas outras.

Seis documentos trazem a posição de antes de um desdobramento, e a linha está certa já multiplicada: a Contax (1:4 em 18/01/2010, cinco FRE) e a Ultrapar (1:2 em 18/04/2019, o ITR do primeiro trimestre de 2019). As datas são as da série da B3.

Para a Oi, os dois IPE não têm balanço. O custo usa o balanço seguinte, com a mesma posição.

O custo da Oi (R$ 35 a 37) e o da B2W (R$ 61) ficam acima do preço da época, porque as ações entraram na tesouraria antes, a preços maiores. Isso não muda a grandeza.

Sobre a rodada definitiva (e8307ebf), o controle parou em mais dois documentos, lidos e certos: a 020990 (FRE 1451) e a 025500 (nota do ITR 109845). As entradas estão em `tesouraria_conferida_definitiva.json`, com a prova no motivo.

## O erro contrário, que o controle não vê

O controle só olha a tesouraria grande demais. A mesma conta (balanço dividido pela quantidade), feita em todas as linhas do ensaio, acha documentos em que a tesouraria está mil vezes **menor** que a verdadeira, como a Eletrobras PN no primeiro trimestre de 2023 (4 mil no lugar de 4 milhões) e a Oi de meados de 2019 ao começo de 2021 (30 mil no lugar de 30 milhões). O efeito no valor de mercado é pequeno, quase sempre abaixo de 2%. A lista de candidatos foi passada à frente da FF3, que corrige a leitura do documento.

## Arquivos

- `provas.csv`: uma linha por documento, com a quantidade da tabela e a do documento, a conta do balanço, o custo por ação e o sha256 do formulário.
- `tesouraria_conferida.json`: as entradas, como foram para `conferidos.json`.
- `gerar.py`: refaz os dois. O sha256 é o do formulário dentro do pacote (`.itr`, `.dfp`, `.fre` ou `.xml`), porque o pacote do RAD muda a cada download.
