# Arquivos de regra da rodada 2 (30/11/2026)

Usados em `python -m marketdata atualizar publicar <rotulo> --regra <arquivo>` (ver `docs/operacao/ATUALIZACAO.md`, Release de regra). Rascunho escrito durante a rodada: os padrões de `variaveis` e `colunas` são acertados com `--so-montar`, que lista o que nenhuma regra cobre, antes da publicação. Uma regra não lista companhia.

- `ebitda_dfc_20261129.json`: D&A da DFC e EBITDA.
- `caixa_aplicacoes_20261130.json`: 5e, variáveis novas de caixa com aplicações.
- `quebras_receita_20261130.json`: 5a, receita TTM nas quebras de apresentação.

A retirada das duas versões com erro provado (5b, `data/live/versoes_fora.json`) muda só a Smart Fit; se `--so-montar` mostrar mudança fora das companhias com entrada nova, ela ganha arquivo próprio.
