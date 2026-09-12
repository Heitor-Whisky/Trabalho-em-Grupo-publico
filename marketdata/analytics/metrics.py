"""Financial metrics and valuation ratios calculation."""

import logging
from typing import Optional
import polars as pl

logger = logging.getLogger(__name__)


def calculate_financial_ratios(df_fundamentals: pl.DataFrame) -> pl.DataFrame:
    """Calculate key financial ratios, margins and return metrics over fundamentals dataframe."""
    if df_fundamentals.is_empty():
        return df_fundamentals

    df = df_fundamentals

    # Helper function to divide safely
    def safe_div(num_col: str, den_col: str, alias_name: str) -> pl.Expr:
        if num_col in df.columns and den_col in df.columns:
            return (
                pl.when((pl.col(den_col).is_not_null()) & (pl.col(den_col) != 0))
                .then(pl.col(num_col) / pl.col(den_col))
                .otherwise(None)
                .alias(alias_name)
            )
        return pl.lit(None, dtype=pl.Float64).alias(alias_name)

    # 1. Margins
    df = df.with_columns([
        safe_div("gross_profit", "revenue", "gross_margin"),
        safe_div("ebit", "revenue", "ebit_margin"),
        safe_div("net_income", "revenue", "net_margin"),
    ])

    # 2. Returns (ROE, ROA, ROIC)
    df = df.with_columns([
        safe_div("net_income", "equity", "roe"),
        safe_div("net_income", "total_assets", "roa"),
    ])

    # ROIC = NOPAT / Invested Capital = EBIT * (1 - 0.34) / Invested Capital
    if "ebit" in df.columns and "invested_capital" in df.columns:
        df = df.with_columns([
            pl.when((pl.col("invested_capital").is_not_null()) & (pl.col("invested_capital") > 0))
            .then((pl.col("ebit") * (1.0 - 0.34)) / pl.col("invested_capital"))
            .otherwise(None)
            .alias("roic")
        ])
    else:
        df = df.with_columns(pl.lit(None, dtype=pl.Float64).alias("roic"))

    # 3. Leverage (Net Debt / Equity, Debt / Equity)
    df = df.with_columns([
        safe_div("gross_debt", "equity", "debt_to_equity"),
        safe_div("net_debt", "equity", "net_debt_to_equity"),
    ])

    # 4. Growth (YoY Revenue Growth)
    if "revenue" in df.columns and "company_id" in df.columns:
        df = df.with_columns([
            pl.col("revenue").shift(1).over(["company_id", "period_type"]).alias("prev_revenue")
        ]).with_columns([
            safe_div("revenue", "prev_revenue", "revenue_growth_factor")
        ]).with_columns([
            (pl.col("revenue_growth_factor") - 1.0).alias("revenue_growth")
        ]).drop(["prev_revenue", "revenue_growth_factor"])

    return df
