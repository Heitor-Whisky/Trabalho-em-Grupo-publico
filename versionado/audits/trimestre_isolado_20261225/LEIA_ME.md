# Trimestre isolado que não é a diferença entre os acumulados

O ITR do segundo e do terceiro trimestre traz duas colunas na demonstração do resultado: a do ano até ali (o acumulado) e a do trimestre sozinho. O lucro do trimestre é, por definição, o acumulado menos o acumulado até o trimestre anterior.

Em `erros_de_conta_20261224` o lucro acumulado foi corrigido quando os outros quadros do mesmo documento repetem outro número. O trimestre isolado não tem esses quadros: o fluxo de caixa, a mutação do patrimônio e o valor adicionado só trazem o acumulado. Por isso ele ficou como publicado, mesmo quando repete o erro. O motor compara dois caminhos para os doze meses, o dos acumulados e o da soma dos trimestres. Com um certo e o outro errado, eles não batem, e a célula fica vazia. A leitura do motor de 25/12/2026 mostrou isso na Valid (03 e 06/2023) e na IGB (09/2021 e 06/2022).

## A regra

Igual para todas as companhias, nos documentos em que o lucro acumulado, ou o do trimestre anterior, foi corrigido:

1. O lucro certo do trimestre é o acumulado certo do documento menos o acumulado até o trimestre anterior, de documento já entregue, com as correções dele.
2. Só vale com uma segunda prova: a soma dos sócios do próprio trimestre, o mesmo trimestre em outra demonstração da companhia (outro documento, ou a individual do consolidado) ou o erro do trimestre igual ao do acumulado.
3. As contas 3.07 a 3.10 seguem a mesma diferença, se a conta fecha até o lucro. Se não fecha, ou se a do acumulado está vazia, ficam vazias, com causa.
4. O resultado operacional (3.05) segue a diferença só onde o do acumulado já foi corrigido. Nos outros casos fica como publicado (decisão de 25/12/2026).
5. A divisão entre os sócios fica, se já soma o lucro certo. Se a parte dos controladores é o lucro da individual do trimestre, ela fica, e só a dos minoritários muda. Nos outros casos a divisão vem da diferença, e fica vazia se a diferença não fecha ou se a individual a desmente.

A correção vale desde a entrega do próprio documento, que é quando as duas parcelas da conta já existiam. A outra demonstração só confirma, e pode ser posterior.

## O que entra

São 32 trimestres, em 32 documentos de 25 companhias, e 158 regras `ISOLATED_QUARTER_`. Exemplos, em R$ mil:

| Companhia, trimestre e documento | Publicado | Certo | O que confirma |
| --- | ---: | ---: | --- |
| Valid, 3T22 (121442) | 38.717 | 21.403 | soma dos sócios e o comparativo do 131855 |
| BR Malls, 3T23 (132432) | 76.130 | 36.963 | soma dos sócios e o comparativo do 143280 |
| BRF, 3T24 (152872) | 1.502.128 | 1.136.541 | soma dos sócios e o ITR 09/2024 |
| IGB, 3T21 (113393 e 123568) | −16.162 | −17.488 | a individual |
| Cobrasma, 3T22 (121881) | −525.773 | −534.637 | o comparativo do 132613 |
| Melhoramentos, 3T24 (153375) | 6.685 | −8.090 | soma dos sócios e o ITR 09/2024 |

`casos.csv` diz o trimestre e o documento do acumulado anterior; `linhas.csv` traz as linhas das tabelas que o motor lê; `anteriores.csv`, o acumulado anterior nos dados abertos, já com a regra curada dele, quando há; `confirmacoes.csv`, o mesmo trimestre em outra demonstração.

## O que fica de fora

- **Boa Safra, 3T22 no 132165:** a diferença dá 81.265 mil, e o ITR do próprio período traz 87.721. Nada confirma nenhum dos dois contra o publicado, 101.421. Fica como publicado, e a soma dos trimestres não bate com o acumulado.
- **Aliperti, 3T23 (132669):** o trimestre publicado é −4.465, e o comparativo do 143460 e a individual trazem −2.588 e −2.591. Faltam as linhas 3.07 a 3.10 das tabelas do motor; entra quando elas chegarem.
- **Trimestre todo em branco (Cobrasma 2T15 e 3T15, Tecblu 3T16):** é da correção da divisão do lucro, que trata o trimestre zerado.
- **Inepar 2T10 e 2T11 (11098), Bombril 2T16 (67900) e Sergen 3T12 (50959):** o acumulado do documento não foi corrigido, só o anterior, e nada confirma a diferença.
- **Diferença menor que 1%**, como na Wetzel (nove meses de 2021) e na Riosulense (ano de 2021 no comparativo da DFP 2022): fica como publicada, pelo mesmo corte de `erros_de_conta_20261224`.

## Como refazer

```
python versionado/audits/trimestre_isolado_20261225/gerar_regras.py
```

Sem argumento, confere que `regras_curadas.json` tem as regras que o script gera. Com `--gravar`, escreve. As outras regras curadas têm de estar no arquivo antes: a conta usa o acumulado já corrigido.
