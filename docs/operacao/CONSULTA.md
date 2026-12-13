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

- **Empresa:** aceita ticker, código CVM, CNPJ, palavras inteiras do nome ou `company_id`. Um ticker que mudou de dono exige data: `RUMO3` e `AMBV3` sem data dão erro de ambiguidade, de propósito. Não use a coluna `ticker` do painel: na v17 ela está vazia em 7.653 das 19.229 linhas, parada desde a v12, e nem é uma variável aqui. Ela sai do painel no próximo release vivo de painel (ver [PENDENCIAS_PROXIMA_VERSAO.md](../pesquisa/PENDENCIAS_PROXIMA_VERSAO.md), seção 0i), e a `v10d_ticker` sai junto da formação e da base. O símbolo de uma companhia numa data vem de `instruments.ticker_at(company_id, data)` ou de `resolve`, que datam cada símbolo pelo pregão.
- **Datas:** só `AAAA-MM-DD`, `date` ou `datetime`. Qualquer outra forma é erro, inclusive vazio e `NaT`, porque datas são comparadas como texto e abririam o filtro em silêncio.
- **`as_of`:** devolve só o que era conhecido na data. A guarda é uma lista de permitidos: passam células contábeis, rótulos do demonstrativo e colunas de mercado. Reapresentado, base única, comparações com reapresentação, retornos futuros, ICPC 09, lacunas e qualquer coluna não classificada são recusados (`colunas_v17.csv`). Um rótulo de célula, como `ebit_ttm__route_class`, só aparece quando a célula já é conhecida. A v17 guarda uma versão de cada célula: `as_of` esconde o que ainda não se sabia, mas não traz de volta um valor depois revisado.
- **Valor vazio:** `value` devolve `None` com o motivo em `gap`, inclusive `nao_conhecido_na_data`. Um valor antigo não é apresentado como atual; para aceitá-lo, use `allow_stale=True` e leia `reference_date`. `value`, `cross_section` e `company_sheet` leem o mesmo demonstrativo.
- **Corte:** sem `max_age_days`, entra o último demonstrativo de cada companhia, mesmo de quem parou de reportar há anos.
- **Rota:** `route` diz como a célula foi obtida, nas 18 variáveis com coluna de rota no painel. Nas demais, use `provenance` e leia `evidence_class`. `continuity_hypothesis` assume continuidade entre documentos sem ponte e às vezes dá valor sem sentido: a AES Elpa tem receita TTM de −5,68 bilhões em 2017-06-30, com reapresentado zero. Para pesquisa, confira a rota em valores extremos.
- **Instrumento:** colunas de mercado foram medidas em uma classe, que pode não ser a que você pediu: `value("PETR3", "mean_daily_volume", reference="2023-12-31")` traz a liquidez da PETR4, porque o painel mede uma classe por companhia. `provider_symbol` diz qual, também no retorno futuro, que a base mede na mesma classe. A coluna de mercado vale a partir de `selection_knowledge_date`, porque algumas janelas terminam anos depois do demonstrativo.
- **Nome e setor:** `current_name` e `current_sector` são de hoje, sem data. Não filtre um corte antigo por eles: uma companhia aparece como massa falida em 2012, e `sector` ignora mudanças de atividade. `company_sheet` com `as_of` omite a situação e limita os tickers à data. Cada símbolo é datado pelo primeiro e pelo último pregão no COTAHIST: em 2026-06-30, 258 das 290 companhias têm ticker, e as outras 32 não negociavam mais. A janela do candidato só limita um símbolo usado por duas companhias. Um símbolo negociado nos últimos 90 dias dos dados fica aberto, porque o fim do arquivo não prova saída. `resolve` aceita o símbolo atual em data anterior, como AMER3 em 2015, porque identifica a companhia; o ticker da resposta é o da data.
- **`known_from`:** vazio quando a v17 não tem a data: coluna reapresentada sem registro, base única, retorno futuro, ICPC 09 e diagnósticos. Vazio não quer dizer conhecido desde sempre. `basis="restated"` traz a data e os documentos da reapresentação. `document` só cita um documento que contém o número: o demonstrativo, nas células contábeis e nos rótulos, e os documentos da reapresentação, no reapresentado. Base única não cita documento, porque cada linha pode estar em uma base: consulte a coluna original ou a reapresentada. Mercado, retorno futuro, ICPC 09, comparação e diagnósticos também não citam, porque o número não está no demonstrativo. Até 03/11/2026, essas classes citavam o demonstrativo da linha.
- **Lacunas:** `gap` diz por que `value` veio vazio: `sem_demonstrativo` (sem `as_of`, o release não tem demonstrativo na data), `nao_conhecido_na_data` (nenhum demonstrativo conhecido na data, ou a célula veio depois), `sem_valor_na_data` (a célula é vazia), `operando_vazio` (falta um operando do indicador) ou `resultado_indefinido` (denominador zero, `pos` de valor não positivo, estouro). Sem `as_of`, a célula vazia traz a causa do painel quando ela existe. Sob `as_of`, o `gap` é diagnóstico: ele e as linhas de `series` podem indicar que uma célula veio depois, então não entram em estudo.
- **Restrições:** `search_dictionary` mostra `restriction_note`. Leia antes de usar: 116 variáveis têm aviso de "não usar", "usar só como sensibilidade", "nunca para prever retornos" ou "excluir".
- **Catálogo:** 30 indicadores por nome, em `marketdata/fundamentals/catalog.py`, e `search_dictionary` os encontra com a classe `indicador`. Rentabilidade, DuPont, alavancagem, liquidez, geração de caixa, crescimento e estrutura. `ebitda_approx_ttm` é EBIT mais D&A da DVA, e cobre 320 companhias contra 203 em 2024-12-31. `ebitda_ttm` usa a D&A da DRE. Onde os dois existem, são iguais em 11.602 das 11.606 linhas da v17; nas outras 4, as duas D&A diferem: R$ 1 mil em três, por arredondamento, e R$ 433 mil na BR_CVM_016306 em 2012-06-30. Use `ebitda_ttm` quando a abrangência provada da D&A importar. A carga tributária do DuPont está na versão 2, só com as operações continuadas, e `dupont_discontinued_effect` mede o efeito das descontinuadas: os seis fatores multiplicam para dar `roe_total_ttm`.
- **Múltiplos:** `multiples("2024-06-30")` traz P/L, P/VP e EV/EBITDA em um fim de trimestre desde 2011-06-30, com o valor de mercado da data e o demonstrativo conhecido nela. P/L e P/VP usam os números dos controladores, e o EV não soma não controladores. Base negativa dá nulo.
- **O que não existe aqui:** o painel não tem lucro bruto, circulante, estoques, recebíveis nem despesa financeira. Por isso não há margem bruta, liquidez corrente, capital de giro, prazos médios nem cobertura de juros. Dividend yield também não, porque o release não tem série de dividendos. `cash_short_debt` não substitui liquidez corrente.
- **FCO no catálogo:** vem do painel, antes da regra de três níveis da v17, que muda 32 linhas da base. Em estudo, use o kit, que lê o valor tratado.
- **Interface e Excel:** o grupo Consultar da interface tem a Ficha da companhia e a Triagem, com a mesma leitura. `consulta planilha WEGE3 --saida wege.xlsx` gera a série com razões em fórmula e a origem de cada número.
- **Pesquisa:** fixe o release. `Fundamentals("v17")` nunca muda; `Fundamentals("latest")` acompanha a atualização ([ATUALIZACAO.md](ATUALIZACAO.md)). Cada release viva tem uma versão Base X.Y: mesmo X é mesmo método, e `Fundamentals("3.0")` abre a release completa com esse número ([ATUALIZACAO.md](ATUALIZACAO.md)). Num release vivo, as linhas de companhias com documento novo ainda não passaram pela curadoria feita à mão: a fila está em `curadoria_pendente.parquet`, na pasta do release. Preços, tickers e sucessões continuam os da v17, e os múltiplos não existem num release vivo até a renovação do mercado. A linhagem de um release vivo não guarda `calculation_json`, então `provenance(..., full=True)` recusa a consulta nele: leia a pasta da rodada ou use a v17.

## Indicador sem rodada

Qualquer razão entre colunas do painel vale direto na consulta, sem refazer nada:

```python
f.series("WEGE3", ["ebit_ttm / assets"])
f.define("divida_sobre_ebit", "net_debt_identified / pos(ebit_ttm)", "Dívida líquida sobre EBIT positivo", "vezes")
f.cross_section(["divida_sobre_ebit"], reference="2023-12-31")
```

Só aritmética passa: colunas, números, `+ - * /`, parênteses e `pos(x)`, que anula valor não positivo. Use `pos` em denominador de múltiplo: dívida sobre EBITDA negativo não tem sentido, e o painel deixa essas células nulas. Só colunas numéricas da mesma base entram: primeiro divulgado, reapresentado e base única nunca se misturam, e colunas de mercado ficam de fora. O indicador é conhecido na data do operando mais recente, e lacuna se propaga. O catálogo permanente fica em `marketdata/fundamentals/catalog.py`, e mudar uma definição publicada exige subir a versão. A versão, a expressão e a unidade de cada indicador publicado ficam em `marketdata/resources/catalogo_publicado.json`, e o catálogo recusa ser importado se divergir dele: expressão nova com a mesma versão, versão ou nome novos sem registro, ou nome publicado que sumiu. Registrar a versão nova nesse arquivo é o ato de publicá-la. O texto da definição pode ser corrigido sem versão nova.

## Garantia

`versionado/audits/instrumento_20261031/conferir_leitura.py`, rodado de novo a cada mudança da leitura:

- **Fidelidade:** 4.377.260 células contra o painel v17, nenhuma diferença.
- **Look-ahead:** 411.094 células devolvidas com `as_of`, em 56 datas e 24 variáveis, conferidas contra a data de entrega dos documentos de cada célula e `result_available_from`, lidos direto da linhagem. Nenhum vazamento, nenhuma célula sem data. O oráculo não usa a tabela da leitura, e as datas testadas também saem dele, não dela: uma linha que a tabela perdesse ganharia uma data e apareceria como vazamento. A última data de conhecimento do painel entra sempre, então as linhas novas de um release vivo também são testadas. O oráculo segue a mesma regra da tabela: pega linha perdida ou filtro errado, não um erro da regra.
- **Controle negativo:** a conferência roda duas vezes com uma guarda desligada de cada vez e tem de reprovar nas duas. As datas cobrem as 433 células que uma data pode expor antes de serem conhecidas, e o controle vê cada uma delas. Sem a guarda da célula, são 584 reprovações em 51 datas; sem a do demonstrativo, 415.176 em 55. Sem isso, o zero acima não provaria nada, e a primeira versão desta conferência era assim: testava o filtro contra ele mesmo.
- **Catálogo:** `conferir_catalogo.py` testa os indicadores por identidades que não dependem das fórmulas: DuPont contra `roe_total_ttm`, EBITDA aproximado contra `ebitda_ttm`, P/VP contra o `bm` da base que o release publica, além de um recálculo à mão em 6 companhias. O EBITDA aproximado também é conferido em todas as linhas do painel: as 4 diferenças são exatamente a diferença entre as duas D&A. O crescimento do ativo não tem identidade independente da fórmula; ele é conferido contra o ativo publicado um ano antes, nas 301 companhias em que o saldo anterior é esse mesmo número.
- **Razões:** recalculadas, batem com as colunas do painel em todas as células com valor nos dois lados. Qualquer diferença reprova a conferência.
- **Tickers:** 20.074 símbolos negociados nos fins de trimestre, lidos direto do COTAHIST, estão em `tickers_at`, e nenhum símbolo aposentado aparece ao lado do sucessor. O dono de cada símbolo vem das janelas da leitura e também do FCA (valores mobiliários por CNPJ), que não depende delas. Foi o FCA que achou as duas omissões da v17, registradas na errata e mostradas à parte: o ATMP3 da Atma (2020 a 2025) e o CYRE4 da Cyrela (desde janeiro de 2026).

O alcance é esse: o oráculo cobre `cross_section` nessas datas e variáveis, não todas as colunas. O dicionário diz que `cutoff` e `selection_knowledge_date` são iguais a `knowledge_date`, o que é falso em 687 linhas; ele fica como está porque é selado.

`marketdata.MarketData` continua servindo cotações da geração local, mas não serve para fundamentos: lê uma geração antiga, de 2020 a 2023.
