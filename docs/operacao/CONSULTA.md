# Consultar os fundamentos

A forma direta de ler o painel, em Python ou no terminal. Nada é baixado. Nenhuma rodada é necessária.

```python
import polars as pl
from marketdata.fundamentals import Fundamentals

f = Fundamentals()                                              # a v17, âncora da pesquisa
f.value("PETR4", "roe_total_ttm", as_of="2024-06-30")           # um valor, como era conhecido na data
f.series("VALE3", ["revenue_ttm", "ebitda_margin"], start="2018-01-01").to_pandas()
f.cross_section(["roe_total_ttm", "net_debt_ebitda"], as_of="2024-06-30", max_age_days=200)
f.company_sheet("WEGE3")                                        # identidade, cobertura e indicadores
f.provenance("PETR4", "2023-12-31", "revenue_ttm")              # documento e rota da célula
f.search_dictionary("divida liquida ebitda")                    # achar o nome da variável
```

No terminal, com os mesmos nomes:

```powershell
python -m marketdata consulta valor PETR4 roe_total_ttm --as-of 2024-06-30
python -m marketdata consulta serie VALE3 revenue_ttm ebitda_margin --inicio 2020-01-01
python -m marketdata consulta corte roe_total_ttm "ebit_ttm / assets" --as-of 2024-06-30 --max-idade 200 --saida corte.csv
python -m marketdata consulta ficha WEGE3
python -m marketdata consulta origem PETR4 2023-12-31 revenue_ttm
python -m marketdata consulta dicionario divida liquida ebitda
```

## Regras que evitam erro

- **Empresa:** aceita ticker, código CVM, CNPJ, nome ou `company_id`. Um ticker que mudou de dono exige data: `RUMO3` e `AMBV3` sem data dão erro de ambiguidade, de propósito. Não use a coluna `ticker` do painel, que está vazia em 7.653 linhas.
- **`as_of`:** devolve só o que era conhecido na data, sem look-ahead. Colunas reapresentadas, de base única ou de retorno futuro são recusadas com `as_of`. A v17 guarda uma versão de cada célula: `as_of` esconde o que ainda não se sabia, mas não traz de volta um valor depois revisado.
- **Valor vazio:** `value` devolve `None` com o motivo em `gap`. Um valor antigo não é apresentado como atual; para aceitá-lo, use `allow_stale=True` e leia `reference_date`.
- **Corte:** sem `max_age_days`, entra o último demonstrativo de cada companhia, mesmo de quem parou de reportar há anos.
- **Pesquisa:** fixe o release. `Fundamentals("v17")` nunca muda; `Fundamentals("latest")` acompanha a atualização.

## Indicador sem rodada

Qualquer razão entre colunas do painel vale direto na consulta, sem refazer nada:

```python
f.series("WEGE3", ["ebit_ttm / assets"])
f.define("divida_sobre_ebit", "net_debt_identified / pos(ebit_ttm)", "Dívida líquida sobre EBIT positivo", "vezes")
f.cross_section(["divida_sobre_ebit"], reference="2023-12-31")
```

Só aritmética passa: colunas, números, `+ - * /`, parênteses e `pos(x)`, que anula valor não positivo. Use `pos` em denominador de múltiplo: dívida sobre EBITDA negativo não tem sentido, e o painel deixa essas células nulas. O indicador é conhecido na data do operando mais recente, lacuna se propaga, e primeiro divulgado não se mistura com reapresentado. O catálogo permanente fica em `marketdata/fundamentals/derived.py`, e mudar uma definição publicada exige subir a versão.

## Garantia

`data/audits/instrumento_20261031/conferir_leitura.py` compara a leitura com o painel v17: 4.396.449 células, nenhuma diferença, e nenhuma linha com informação futura nas datas testadas. Razões recalculadas batem com as colunas do painel em todas as células com valor nos dois lados.

`marketdata.MarketData` continua servindo cotações da geração local, mas não serve para fundamentos: lê uma geração antiga, de 2020 a 2023.
