# Especificação do estudo accruals

Exemplo do kit de pesquisa. Escrita antes de estimar. A v17 não testou este indicador.

## Pergunta

A parte do lucro que não virou caixa prevê retorno futuro nas companhias abertas não financeiras do Brasil?

## Hipóteses e sinal esperado

A1 (MQO com efeito de data) e A2 (Fama-MacBeth): o coeficiente de `accruals_pct_winsor` é negativo. Companhias com mais accruals rendem menos, porque o mercado precifica o lucro sem separar a parte menos persistente (Sloan, 1996).

## Amostra e dependente

Amostra desde 2012, retorno futuro winsorizado, na base didática v17.

## Conjunto

O conjunto ampliado sem `cfo_assets_pct_winsor`: accruals é exatamente ROA menos FCO sobre ativo, então as três juntas seriam colineares. O conjunto continua com ROA, e o coeficiente lê a composição do lucro.

## Regra de leitura

Um coeficiente só é resultado se tiver, ao mesmo tempo: p ajustado de Benjamini-Hochberg abaixo de 5% na família, sinal e significância a 10% com a dependente bruta, e o sinal mantido nas robustezes (limites refeitos no conjunto e macrossetor × data). Não confirmar a hipótese é um resultado válido e fica registrado do mesmo jeito.
