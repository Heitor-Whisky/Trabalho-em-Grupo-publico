# Indicadores

Gerado por `scripts/gerar_conhecimento.py`. A cobertura é o número de companhias com valor em 2024-12-31. Uso: [CONSULTA.md](../operacao/CONSULTA.md). Fórmulas no código: `marketdata/fundamentals/catalog.py`.


## Alavancagem

| Indicador | Fórmula | Definição | Unidade | Cobertura |
|---|---|---|---|---|
| `debt_assets` | `financial_debt_identified / pos(assets)` | Dívida financeira sobre ativo. Inclui o arrendamento que a companhia reporta dentro dos totais financeiros | razão | 319 |
| `debt_equity` | `financial_debt_identified / pos(equity_total)` | Dívida financeira sobre PL | razão | 279 |
| `equity_assets` | `equity_total / pos(assets)` | PL sobre ativo | razão | 319 |
| `lease_assets` | `lease_liabilities_identified / pos(assets)` | Passivo de arrendamento sobre ativo | razão | 309 |
| `net_debt_assets` | `net_debt_identified / pos(assets)` | Dívida líquida sobre ativo | razão | 312 |
| `net_debt_ebitda_approx` | `net_debt_identified / pos(ebit_ttm + dda_dva_ttm)` | Dívida líquida sobre EBITDA aproximado | vezes | 267 |
| `net_debt_equity` | `net_debt_identified / pos(equity_total)` | Dívida líquida sobre PL | razão | 272 |
| `short_debt_share` | `debt_short / pos(debt_short + debt_long)` | Parcela da dívida com vencimento em curto prazo | razão | 302 |

## Crescimento

| Indicador | Fórmula | Definição | Unidade | Cobertura |
|---|---|---|---|---|
| `assets_yoy` | `assets / pos(assets_prior_year_at_current_cutoff) - 1` | Crescimento do ativo em doze meses, com o saldo anterior conhecido no corte | razão | 321 |
| `equity_yoy` | `equity_total / pos(equity_total_prior_year_at_current_cutoff) - 1` | Crescimento do PL em doze meses, com o saldo anterior conhecido no corte | razão | 282 |

## DuPont

| Indicador | Fórmula | Definição | Unidade | Cobertura |
|---|---|---|---|---|
| `dupont_discontinued_effect` | `net_income_total_ttm / pos(profit_before_tax_ttm + income_tax_ttm)` | Efeito das operações descontinuadas: lucro líquido total sobre o lucro das operações continuadas. Vale 1 sem descontinuadas; com a carga tributária, a carga financeira, a margem EBIT, o giro e o multi | razão | 221 |
| `dupont_interest_burden` | `profit_before_tax_ttm / pos(ebit_ttm)` | Carga financeira: lucro antes dos tributos sobre EBIT | razão | 256 |
| `dupont_tax_burden` | `(profit_before_tax_ttm + income_tax_ttm) / pos(profit_before_tax_ttm)` | Carga tributária: lucro das operações continuadas sobre o lucro antes dos tributos, igual a 1 menos a taxa efetiva. Versão 2 (03/11/2026): a versão 1 dividia o lucro total, com as operações descontinu | razão | 222 |
| `equity_multiplier` | `assets_average / pos(equity_total_average)` | Multiplicador do PL: ativo médio sobre PL médio. Com net_margin_ttm e asset_turnover_ttm, decompõe roe_total_ttm | vezes | 274 |

## Estrutura

| Indicador | Fórmula | Definição | Unidade | Cobertura |
|---|---|---|---|---|
| `dda_revenue` | `dda_dva_ttm / pos(revenue_ttm)` | D&A da DVA sobre receita | razão | 312 |
| `effective_tax_rate` | `-income_tax_ttm / pos(profit_before_tax_ttm)` | Taxa efetiva: tributos sobre lucro antes dos tributos. income_tax_ttm é negativo quando é despesa | razão | 222 |

## Geração de caixa

| Indicador | Fórmula | Definição | Unidade | Cobertura |
|---|---|---|---|---|
| `accruals_assets` | `(net_income_total_ttm - cfo_ttm) / assets_average` | Accruals totais: lucro menos FCO, sobre ativo médio | razão | 319 |
| `capex_assets` | `capex_ttm / assets_average` | Capex sobre ativo médio | razão | 210 |
| `capex_revenue` | `capex_ttm / pos(revenue_ttm)` | Capex sobre receita | razão | 208 |
| `cash_conversion` | `cfo_ttm / pos(ebit_ttm + dda_dva_ttm)` | Conversão de caixa: FCO sobre EBITDA aproximado | razão | 273 |
| `cfo_debt` | `cfo_ttm / pos(financial_debt_identified)` | FCO sobre dívida financeira | razão | 302 |
| `cfo_margin` | `cfo_ttm / pos(revenue_ttm)` | FCO TTM sobre receita | razão | 313 |
| `fcf_assets` | `fcf_ttm / assets_average` | Fluxo de caixa após capex, sobre ativo médio | razão | 210 |
| `fcf_margin` | `fcf_ttm / pos(revenue_ttm)` | Fluxo de caixa após capex, sobre receita | razão | 208 |

## Liquidez

| Indicador | Fórmula | Definição | Unidade | Cobertura |
|---|---|---|---|---|
| `cash_assets` | `cash / pos(assets)` | Caixa e equivalentes sobre ativo | razão | 319 |
| `cash_short_debt` | `cash / pos(debt_short)` | Caixa sobre dívida de curto prazo. Não é liquidez corrente: o painel não tem circulante | vezes | 295 |

## Rentabilidade

| Indicador | Fórmula | Definição | Unidade | Cobertura |
|---|---|---|---|---|
| `ebit_assets_ttm` | `ebit_ttm / assets_average` | Retorno operacional: EBIT TTM sobre ativo médio | razão | 319 |
| `ebitda_approx_margin` | `(ebit_ttm + dda_dva_ttm) / pos(revenue_ttm)` | Margem de EBITDA aproximado sobre receita | razão | 312 |
| `ebitda_approx_ttm` | `(ebit_ttm + dda_dva_ttm)` | EBITDA aproximado: EBIT TTM mais D&A da DVA, com cobertura maior que ebitda_ttm, que usa a D&A da DRE. Onde os dois existem, diferem só quando as duas D&A diferem | R$ | 320 |
| `roe_owners_ttm` | `net_income_owners_ttm / pos(equity_controlling_average)` | ROE dos controladores: lucro atribuível sobre PL médio dos controladores | razão | 235 |

## Variáveis principais do painel

| Variável | Definição | Unidade | Cobertura |
|---|---|---|---|
| `revenue_ttm` | Receita de Venda de Bens e/ou Serviços na janela solicitada. Priorizar total reportado para os doze meses exatos; alternativamente somar quatro trimestres compatíveis ou  | reais (R$) | 321 |
| `ebit_ttm` | Resultado Antes do Resultado Financeiro e dos Tributos na janela solicitada. Priorizar total reportado para os doze meses exatos; alternativamente somar quatro trimestres | reais (R$) | 321 |
| `ebitda_ttm` | ebit_ttm + dda_income_ttm. DVA/DFC são candidatos separados, não parcelas a somar entre si. D&A sem abrangência sustentada mantém o EBITDA nulo. | reais (R$) | 203 |
| `net_income_total_ttm` | Lucro/prejuízo consolidado total, inclusive não controladores na janela solicitada. Priorizar total reportado para os doze meses exatos; alternativamente somar quatro tri | reais (R$) | 321 |
| `cfo_ttm` | Caixa Líquido Atividades Operacionais na janela solicitada. Priorizar total reportado para os doze meses exatos; alternativamente somar quatro trimestres compatíveis ou a | reais (R$) | 321 |
| `assets` | Valor reportado de Ativo total. | reais (R$) | 321 |
| `equity_total` | Valor reportado de Patrimônio líquido consolidado total. | reais (R$) | 321 |
| `net_debt_identified` | Totais financeiros identificados − caixa e equivalentes elegíveis. | reais (R$) | 314 |
| `ebit_margin_ttm` | EBIT dos últimos doze meses ÷ receita líquida positiva dos mesmos doze meses. | razão adimensional (base 1) | 313 |
| `ebitda_margin` | EBITDA calculado dos últimos doze meses ÷ receita líquida positiva dos mesmos doze meses. | razão adimensional (base 1) | 195 |
| `net_margin_ttm` | Lucro líquido consolidado total dos últimos doze meses ÷ receita líquida positiva dos mesmos doze meses. | razão adimensional (base 1) | 313 |
| `roe_total_ttm` | Lucro total TTM ÷ [(PL total atual + PL total 12 meses antes, conhecido no corte) ÷ 2]. Sem fallback para saldo final. | razão adimensional (base 1) | 274 |
| `roa_ttm` | Lucro total TTM ÷ [(ativo atual + ativo 12 meses antes, conhecido no corte) ÷ 2]. Sem fallback para saldo final. | razão adimensional (base 1) | 319 |
| `asset_turnover_ttm` | Receita líquida TTM ÷ ativo total médio dos extremos separados por 12 meses. | vezes | 319 |
| `net_debt_ebitda` | Alias explícito de dívida financeira identificada menos disponibilidades elegíveis, dividido por EBITDA TTM positivo. Não alterna com variantes de arrendamentos. | vezes | 166 |

Notas (`PANEL_NOTES` em `catalog.py`; números, faixas e limites em [ACHADOS.md](ACHADOS.md)):

- `ebitda_ttm`: Contra o EBITDA divulgado sem ajuste (calibração de 06/12/2026, pesos W1), coincide dentro de 1% em cerca de 92% do peso, com erro mediano zero; o ebitda_estimated_ttm, em 70% a 76%. Só 8 dos 62 valores divulgados provam a definição da CVM: os outros são "EBITDA" sem qualificador. Contra o ajustado, a diferença absoluta mediana vai de 9,5% a 20,4%.

## Múltiplos

`multiples(data)` traz, em um fim de trimestre desde 2011-06-30: P/L (`market_value / pos(net_income_owners_ttm)`), P/VP (`market_value / pos(equity_controlling)`) e EV/EBITDA (`(market_value + net_debt_identified) / pos(ebitda_approx_ttm)`).

## O que não existe aqui

O painel não tem lucro bruto, ativo e passivo circulantes, estoques, recebíveis, despesa financeira nem dividendos. Por isso não há margem bruta, liquidez corrente, capital de giro, prazos médios, cobertura de juros nem dividend yield.
