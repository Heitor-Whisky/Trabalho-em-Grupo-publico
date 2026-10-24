# Preços históricos ajustados e exportação

Ajuste das cotações da geração local por eventos corporativos cadastrados e exportação pela interface.

## Modalidades

- `raw_unadjusted`: campos originais do COTAHIST.
- `split_adjusted`: desdobramentos, grupamentos e bonificações documentados.
- `cash_adjusted`: os eventos acima mais dividendos e JCP **brutos**, em reais por ação anterior ao evento.

Os campos `open`, `high`, `low`, `close_raw`, `quantity` e `volume` permanecem originais no resultado da API/exportação. As colunas `open_adjusted`, `high_adjusted`, `low_adjusted` e `close_adjusted` são expressas em R$/ação. `adjustment_factor` é o multiplicador do preço original, incluindo a conversão pelo `quote_factor` do COTAHIST. Quantidade ajustada aplica apenas o fator de ações. Volume financeiro não é recalculado.

O gráfico utiliza a base escolhida; os arquivos exportados preservam ambas. A agregação semanal/mensal ocorre **depois** dos ajustes diários. Para barras agregadas, `adjustment_factor` representa o fator do último pregão da barra; ele não deve ser aplicado ao OHLC bruto da barra inteira. Retornos usam o fechamento da modalidade selecionada e não atravessam identidades de securities distintas.

## Cálculo

Um evento afeta somente pregões **anteriores** à data-ex e eventos posteriores à data-base não são aplicados. O fator de um evento em ações é `1/r`, sendo `r = ações novas / ações antigas` (exemplo: 1,1 para bonificação de 10%; 0,1 para grupamento de dez para uma). Proventos na mesma data-ex são somados: `D = soma dos valores brutos por ação antiga`. Com fechamento anterior por ação `P`, o fator combinado é `(1 - D/P) / r`. Os fatores são acumulados retroativamente.

Isto é uma série de preço ex-teórico ajustada por proventos brutos. **Não é um índice de riqueza com reinvestimento**, retorno líquido de impostos ou uma série point-in-time certificada. A fórmula de proventos não implementa regras fiscais de investidores específicos. Revisões posteriores dos eventos não são filtradas por data de conhecimento; a data-base limita a eficácia dos eventos, não substitui esse histórico de conhecimento.

Rejeitamos eventos sem fonte, valores não finitos, fatores não positivos, duplicidades ambíguas, proventos maiores ou iguais ao preço, múltiplos eventos em ações na mesma data sem fator reconciliado, subscrições/reorganizações sem metodologia, moedas diferentes de reais e cotação anterior ausente ou muito distante. Se a data com direito (`record_date`) for informada, seu fechamento deve existir. Sem ela, aceita-se a última observação até sete dias corridos antes da data-ex; essa checagem conservadora não certifica calendário completo.

## Cobertura e fontes

`adjustment_coverage=registered_events_only` significa **cobertura parcial**: cálculo apenas pelos eventos registrados. `no_registered_events` resulta em preços/fatores/quantidades ajustados nulos; não significa ausência comprovada de eventos. A GUI avisa quais ativos ficaram sem ajuste. A lista de eventos pode ser consultada na exportação. `adjustment_sources` preserva os componentes e referências documentais usados. O manifesto da geração registra hashes das entradas e saídas.

O cadastro atual (`data/raw/b3/corporate_actions/corporate_actions.csv`) contém exclusivamente os três componentes da distribuição PETR4 com data-ex **22/08/2023**, anunciada em 03/08/2023: dividendo 0,209176 e JCP 0,365476 pagos em 21/11; dividendo 0,574652 pago em 15/12. Total bruto 1,149304. Não representa todos os eventos de PETR4 em 2023 e não cobre os outros tickers.

Fonte primária: [comunicado oficial Petrobras](https://agencia.petrobras.com.br/w/petrobras-aprova-remuneracao-aos-acionistas). Contexto de eventos em ações: [B3 — desdobramentos](https://borainvestir.b3.com.br/glossario/desdobramento-de-acoes/).

Exemplo com esse cadastro: o fechamento original de PETR4 no COTAHIST em 21/08/2023 é 31,30; com `D = 1,149304` e `r = 1`, o fator é `1 - 1,149304/31,30 = 0,9632810223642172` e o ajustado, 30,150696. Em 22/08, data-ex, o original (30,61) e o ajustado coincidem.

## Uso e ampliação do cadastro

```python
from marketdata import MarketData
md = MarketData()
result = md.prices('PETR4', start='2023-08-21', end='2023-08-22',
                   price_basis='cash_adjusted', adjustment_anchor='2023-08-22')
```

Na API a data-base padrão é `end`, ou a última observação carregada quando `end` não é fornecido. Na exportação é a data final escolhida. Para comparar extrações com cortes diferentes, fixe a mesma `adjustment_anchor` na API.

O pipeline já ingere `data/raw/b3/corporate_actions/corporate_actions.csv`. Acrescente eventos reconciliados nesse CSV (UTF-8, separador vírgula, decimal ponto), preservando as linhas existentes; publique com `python -m marketdata rebuild-local --sample-only` para manter o escopo atual de cotações. Não edite Parquets de uma geração ativa. Campos:

| Campo | Conteúdo |
|---|---|
| security_id | Identidade exata das cotações, preferencialmente ISIN; não basta associar por ticker |
| ticker, company_id, isin | Identificação/documentação da security |
| event_type | SPLIT, REVERSE_SPLIT, BONUS, DIVIDEND ou JCP |
| ex_date | Primeiro pregão sem direito, YYYY-MM-DD |
| announcement_date, record_date, payment_date | Datas oficiais, quando conhecidas |
| adjustment_factor | Total de ações novas / antigas; para eventos em ações |
| cash_value | Valor bruto em BRL por ação antiga; para distribuições em dinheiro |
| source, source_reference | Identificação e URL/documento primário |

O pipeline não baixa eventos automaticamente. Cadastros incompletos continuam claramente identificados como parciais.

## Exportação

Na página **Exportação de dados**, o fluxo é: conteúdo → empresas/período → formato → gerar → prévia/download. “Regime contábil” distingue consolidado e individual, enquanto “Contas que entrarão no arquivo” escolhe DRE, ativos, passivos/patrimônio ou DFC. O filtro de regime aplica-se às contas detalhadas; indicadores mantêm a preferência consolidada da camada analítica, explicitada na tela.

Excel contém uma aba por tabela. CSV brasileiro usa ponto e vírgula/vírgula decimal/BOM; internacional usa vírgula/ponto decimal. Para múltiplas tabelas, CSV e Parquet são empacotados em ZIP, sem concatenar estruturas incompatíveis. Prévia limitada a 25 registros por tabela; download completo segundo os filtros. Mudanças nos filtros invalidam a apresentação do arquivo anterior.
