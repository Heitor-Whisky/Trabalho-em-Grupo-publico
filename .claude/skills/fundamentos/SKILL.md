---
name: fundamentos
description: Responde perguntas sobre fundamentos de companhias abertas brasileiras (receita, EBIT, dívida, margens, ROE, liquidez, série, corte, triagem) com os dados deste projeto, citando data e documento. Use quando pedirem um indicador, uma comparação entre empresas ou a origem de um número.
---

# Consultar fundamentos

Use a camada de leitura, nunca o painel direto. Rode da raiz do projeto com `C:/Users/hcarr/anaconda3/envs/P314/python.exe`, `PYTHONUTF8=1` e `MKL_THREADING_LAYER=sequential`.

```bash
python -m marketdata consulta dicionario divida liquida ebitda
python -m marketdata consulta valor PETR4 revenue_ttm --referencia 2023-12-31
python -m marketdata consulta serie VALE3 revenue_ttm ebitda_margin --inicio 2020-01-01
python -m marketdata consulta corte roe_total_ttm "ebit_ttm / assets" --as-of 2024-06-30 --max-idade 200
python -m marketdata consulta ficha WEGE3
python -m marketdata consulta origem PETR4 2023-12-31 revenue_ttm
```

## Passos

1. **Ache a variável** em `consulta dicionario`. Leia `restriction_note` antes de usar.
2. **Decida a data.** A pergunta é sobre o que se sabia em uma data passada, para previsão ou backtest? Use `--as-of`. É sobre o valor de um período? Use `--referencia`.
3. **Calcule razões** por expressão (`"ebit_ttm / assets"`), com `pos()` em denominadores que podem ser negativos.
4. **Confira um número estranho** com `consulta origem`: documento, rota e `evidence_class`.

## Como responder

Toda resposta cita:

- o release (`v17`);
- a data de referência;
- `known_from`, se a pergunta for sobre o que se sabia;
- o documento, se o número for usado em texto.

Valor em reais vem em reais, não em milhares. Diga a unidade.

Se vier `None`, diga o motivo do campo `gap`, sem preencher com outro período. `allow_stale` só com pedido explícito, e dizendo a idade do dado.

## Armadilhas

- **Financeiras não estão na base.** Diga isso, sem aproximar.
- **Dados até 2026-06-30.** Não há nada depois, e a versão é a congelada da v17.
- **Colunas de mercado** são de uma classe por companhia: `provider_symbol` diz qual.
- **Nome e setor** são de hoje. Não filtre corte antigo por eles.
- **EBITDA** existe só onde a D&A foi validada: em 2024-03-31, 179 de 325 companhias. Nulo não é zero.
- **Retorno** é Adjusted Close, sem custos.
- **Colunas `_restated`** usam informação posterior e são recusadas com `as_of`.

Antes de afirmar algo sobre resultado de pesquisa, leia `docs/conhecimento/ACHADOS.md`: B/M e FCO/ativo são frágeis, e nenhum modelo supera a média fora da amostra.
