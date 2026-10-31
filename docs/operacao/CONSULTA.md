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

- **Empresa:** aceita ticker, código CVM, CNPJ, palavras inteiras do nome ou `company_id`. Um ticker que mudou de dono exige data: `RUMO3` e `AMBV3` sem data dão erro de ambiguidade, de propósito. Não use a coluna `ticker` do painel, que está vazia em 7.653 linhas e nem é uma variável aqui.
- **Datas:** só `AAAA-MM-DD`, `date` ou `datetime`. Qualquer outra forma é erro, inclusive vazio e `NaT`, porque datas são comparadas como texto e abririam o filtro em silêncio.
- **`as_of`:** devolve só o que era conhecido na data. A guarda é uma lista de permitidos: passam células contábeis, rótulos do demonstrativo e colunas de mercado. Reapresentado, base única, comparações com reapresentação, retornos futuros, ICPC 09, lacunas e qualquer coluna não classificada são recusados (`colunas_v17.csv`). Um rótulo de célula, como `ebit_ttm__route_class`, só aparece quando a célula já é conhecida. A v17 guarda uma versão de cada célula: `as_of` esconde o que ainda não se sabia, mas não traz de volta um valor depois revisado.
- **Valor vazio:** `value` devolve `None` com o motivo em `gap`, inclusive `nao_conhecido_na_data`. Um valor antigo não é apresentado como atual; para aceitá-lo, use `allow_stale=True` e leia `reference_date`. `value`, `cross_section` e `company_sheet` leem o mesmo demonstrativo.
- **Corte:** sem `max_age_days`, entra o último demonstrativo de cada companhia, mesmo de quem parou de reportar há anos.
- **Rota:** `route` diz como a célula foi obtida, nas 18 variáveis com coluna de rota no painel. Nas demais, use `provenance` e leia `evidence_class`. `continuity_hypothesis` assume continuidade entre documentos sem ponte e às vezes dá valor sem sentido: a AES Elpa tem receita TTM de −5,68 bilhões em 2017-06-30, com reapresentado zero. Para pesquisa, confira a rota em valores extremos.
- **Instrumento:** colunas de mercado foram medidas em uma classe, que pode não ser a que você pediu: `value("PETR3", "mean_daily_volume", reference="2023-12-31")` traz a liquidez da PETR4, porque o painel mede uma classe por companhia. `provider_symbol` diz qual. A coluna de mercado vale a partir de `selection_knowledge_date`, porque algumas janelas terminam anos depois do demonstrativo.
- **Nome e setor:** `current_name` e `current_sector` são de hoje, sem data. Não filtre um corte antigo por eles: uma companhia aparece como massa falida em 2012, e `sector` ignora mudanças de atividade. `company_sheet` com `as_of` omite a situação e limita os tickers à data. Cada símbolo é datado pelo primeiro e pelo último pregão no COTAHIST: em 2026-06-30, 257 das 290 companhias têm ticker, e as outras 33 tinham demonstrativo sem negociar naquela data. `resolve` aceita o símbolo atual em data anterior, como AMER3 em 2015, porque identifica a companhia; o ticker da resposta é o da data.
- **`known_from`:** vazio quando a v17 não tem a data: coluna reapresentada sem registro, retorno futuro, ICPC 09 e diagnósticos. Vazio não quer dizer conhecido desde sempre. `basis="restated"` traz a data e os documentos da reapresentação.
- **Restrições:** `search_dictionary` mostra `restriction_note`. Leia antes de usar: 116 variáveis têm aviso de "não usar" ou "usar só como sensibilidade".
- **Pesquisa:** fixe o release. `Fundamentals("v17")` nunca muda; `Fundamentals("latest")` acompanha a atualização.

## Indicador sem rodada

Qualquer razão entre colunas do painel vale direto na consulta, sem refazer nada:

```python
f.series("WEGE3", ["ebit_ttm / assets"])
f.define("divida_sobre_ebit", "net_debt_identified / pos(ebit_ttm)", "Dívida líquida sobre EBIT positivo", "vezes")
f.cross_section(["divida_sobre_ebit"], reference="2023-12-31")
```

Só aritmética passa: colunas, números, `+ - * /`, parênteses e `pos(x)`, que anula valor não positivo. Use `pos` em denominador de múltiplo: dívida sobre EBITDA negativo não tem sentido, e o painel deixa essas células nulas. Só colunas numéricas da mesma base entram: primeiro divulgado, reapresentado e base única nunca se misturam, e colunas de mercado ficam de fora. O indicador é conhecido na data do operando mais recente, e lacuna se propaga. O catálogo permanente fica em `marketdata/fundamentals/derived.py`, e mudar uma definição publicada exige subir a versão.

## Garantia

`data/audits/instrumento_20261031/conferir_leitura.py`, rodado de novo a cada mudança da leitura:

- **Fidelidade:** 4.377.260 células contra o painel v17, nenhuma diferença.
- **Look-ahead:** 59.550 células devolvidas com `as_of`, em 10 datas e 18 variáveis, conferidas contra a data de entrega dos documentos de cada célula, um oráculo que a leitura não usa. Nenhum vazamento.
- **Controle negativo:** a conferência roda duas vezes com uma guarda desligada de cada vez, a do demonstrativo e a da célula, e tem de reprovar nas duas. Sem isso, o zero acima não provaria nada, e a primeira versão desta conferência era assim: testava o filtro contra ele mesmo.
- **Razões:** recalculadas, batem com as colunas do painel em todas as células com valor nos dois lados.

O alcance é esse: o oráculo cobre `cross_section` nessas datas e variáveis, não todas as colunas. O dicionário diz que `cutoff` e `selection_knowledge_date` são iguais a `knowledge_date`, o que é falso em 687 linhas; ele fica como está porque é selado.

`marketdata.MarketData` continua servindo cotações da geração local, mas não serve para fundamentos: lê uma geração antiga, de 2020 a 2023.
