"""The permanent catalog of indicators: ratios over panel columns, computed at query time. Names are unique against the panel, and a changed definition must raise the version (derived.register).

Only what the panel can support. It has no gross profit, current assets and liabilities, inventories, receivables or financial expense, so current ratio, working capital and interest coverage are absent
on purpose: a proxy would pass for the real indicator. A denominator that can be negative goes through pos(), because a ratio over a negative base means nothing.

The approximate EBITDA is ebit_ttm + dda_dva_ttm. It equals ebitda_ttm on every company that has both, and covers 320 companies against 203 at 2024-12-31: ebitda_ttm stays null where the D&A coverage
was not proven. Use ebitda_ttm when the strict scope matters.

Multiples need a market value, which the panel does not have: they live in reader.Fundamentals.multiples, at the formation dates of the base.
"""
from marketdata.fundamentals.derived import Indicator, register

EBITDA = "(ebit_ttm + dda_dva_ttm)"
ENTRIES = {
    "Rentabilidade": [
        ("roe_owners_ttm", "net_income_owners_ttm / pos(equity_controlling_average)", "ROE dos controladores: lucro atribuível sobre PL médio dos controladores", "razão"),
        ("ebit_assets_ttm", "ebit_ttm / assets_average", "Retorno operacional: EBIT TTM sobre ativo médio", "razão"),
        ("ebitda_approx_ttm", f"{EBITDA}", "EBITDA aproximado: EBIT TTM mais D&A da DVA. Igual a ebitda_ttm onde os dois existem, com cobertura maior", "R$"),
        ("ebitda_approx_margin", f"{EBITDA} / pos(revenue_ttm)", "Margem de EBITDA aproximado sobre receita", "razão"),
    ],
    "DuPont": [
        ("dupont_tax_burden", "net_income_total_ttm / pos(profit_before_tax_ttm)", "Carga tributária: lucro líquido sobre lucro antes dos tributos", "razão"),
        ("dupont_interest_burden", "profit_before_tax_ttm / pos(ebit_ttm)", "Carga financeira: lucro antes dos tributos sobre EBIT", "razão"),
        ("equity_multiplier", "assets_average / pos(equity_total_average)", "Multiplicador do PL: ativo médio sobre PL médio. Com net_margin_ttm e asset_turnover_ttm, decompõe roe_total_ttm", "vezes"),
    ],
    "Alavancagem": [
        ("debt_assets", "financial_debt_identified / pos(assets)", "Dívida financeira sobre ativo. Inclui o arrendamento que a companhia reporta dentro dos totais financeiros", "razão"),
        ("debt_equity", "financial_debt_identified / pos(equity_total)", "Dívida financeira sobre PL", "razão"),
        ("net_debt_assets", "net_debt_identified / pos(assets)", "Dívida líquida sobre ativo", "razão"),
        ("net_debt_equity", "net_debt_identified / pos(equity_total)", "Dívida líquida sobre PL", "razão"),
        ("net_debt_ebitda_approx", f"net_debt_identified / pos{EBITDA}", "Dívida líquida sobre EBITDA aproximado", "vezes"),
        ("equity_assets", "equity_total / pos(assets)", "PL sobre ativo", "razão"),
        ("short_debt_share", "debt_short / pos(debt_short + debt_long)", "Parcela da dívida com vencimento em curto prazo", "razão"),
        ("lease_assets", "lease_liabilities_identified / pos(assets)", "Passivo de arrendamento sobre ativo", "razão"),
    ],
    "Liquidez": [
        ("cash_assets", "cash / pos(assets)", "Caixa e equivalentes sobre ativo", "razão"),
        ("cash_short_debt", "cash / pos(debt_short)", "Caixa sobre dívida de curto prazo. Não é liquidez corrente: o painel não tem circulante", "vezes"),
    ],
    "Geração de caixa": [
        ("cfo_margin", "cfo_ttm / pos(revenue_ttm)", "FCO TTM sobre receita", "razão"),
        ("cash_conversion", f"cfo_ttm / pos{EBITDA}", "Conversão de caixa: FCO sobre EBITDA aproximado", "razão"),
        ("accruals_assets", "(net_income_total_ttm - cfo_ttm) / assets_average", "Accruals totais: lucro menos FCO, sobre ativo médio", "razão"),
        ("capex_revenue", "capex_ttm / pos(revenue_ttm)", "Capex sobre receita", "razão"),
        ("capex_assets", "capex_ttm / assets_average", "Capex sobre ativo médio", "razão"),
        ("fcf_margin", "fcf_ttm / pos(revenue_ttm)", "Fluxo de caixa após capex, sobre receita", "razão"),
        ("fcf_assets", "fcf_ttm / assets_average", "Fluxo de caixa após capex, sobre ativo médio", "razão"),
        ("cfo_debt", "cfo_ttm / pos(financial_debt_identified)", "FCO sobre dívida financeira", "razão"),
    ],
    "Crescimento": [
        ("assets_yoy", "assets / pos(assets_prior_year_at_current_cutoff) - 1", "Crescimento do ativo em doze meses, com o saldo anterior conhecido no corte", "razão"),
        ("equity_yoy", "equity_total / pos(equity_total_prior_year_at_current_cutoff) - 1", "Crescimento do PL em doze meses, com o saldo anterior conhecido no corte", "razão"),
    ],
    "Estrutura": [
        ("effective_tax_rate", "-income_tax_ttm / pos(profit_before_tax_ttm)", "Taxa efetiva: tributos sobre lucro antes dos tributos. income_tax_ttm é negativo quando é despesa", "razão"),
        ("dda_revenue", "dda_dva_ttm / pos(revenue_ttm)", "D&A da DVA sobre receita", "razão"),
    ],
}

for group, rows in ENTRIES.items():
    for name, expression, definition, unit in rows:
        register(Indicator(name, expression, definition, unit, group=group))
