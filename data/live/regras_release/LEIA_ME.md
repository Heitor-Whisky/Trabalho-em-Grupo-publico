# Arquivos de regra da rodada 2 (30/11/2026)

Usados em `python -m marketdata atualizar publicar <rotulo> --regra <arquivo>` (ver `docs/operacao/ATUALIZACAO.md`, Release de regra). Os nomes são exatos desde 01/12/2026: a primeira montagem da rodada 3 mostrou que os padrões largos do EBITDA cobriam margens que só mudaram pela receita, e que a regra das quebras não cobria as consequências da receita (crescimento, giro, margens). Essas consequências ficam em `derivadas` e `colunas_derivadas`, presas à mudança da fonte. Uma regra não lista companhia.

- `ebitda_dfc_20261129.json`: D&A da DFC e EBITDA.
- `caixa_aplicacoes_20261130.json`: 5e, variáveis novas de caixa com aplicações.
- `quebras_receita_20261130.json`: 5a, receita TTM nas quebras de apresentação.

A retirada das duas versões com erro provado (5b, `data/live/versoes_fora.json`) não é regra: a publicação a reconhece pela lista e conta as células à parte.

## Rodada 4 (05/12/2026)

- `quebras_excecoes_20261205.json`: as cinco exceções da trava das quebras lidas nos documentos da 011207 e da 022012 (`data/live/quebras_excecoes.json`, versão `quebras_excecoes_20261205`; prova em `data/audits/receita_ttm_011207_022012_20261205/prova.md`). Variáveis, colunas e derivadas são as de `quebras_receita_20261130.json`; mudam o id, a data e a decisão. A publicação da rodada4 passa só esta regra (`data/audits/rodada4_20261205/LEIA_ME.md`): a 30/11 já está no painel anterior, e duas regras com os mesmos padrões dariam toda célula à primeira.
