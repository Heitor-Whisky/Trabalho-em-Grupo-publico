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
    df = df.with_columns(
        [
            safe_div("gross_profit", "revenue", "gross_margin"),
            safe_div("ebit", "revenue", "ebit_margin"),
            safe_div("net_income", "revenue", "net_margin"),
        ]
    )

    # 2. Returns (ROE, ROA, ROIC)
    df = df.with_columns(
        [
            safe_div("net_income", "equity", "roe"),
            safe_div("net_income", "total_assets", "roa"),
        ]
    )

    # ROIC = NOPAT / Invested Capital = EBIT * (1 - 0.34) / Invested Capital
    if "ebit" in df.columns and "invested_capital" in df.columns:
        df = df.with_columns(
            [
                pl.when(
                    (pl.col("invested_capital").is_not_null())
                    & (pl.col("invested_capital") > 0)
                )
                .then(
                    (
                        pl.col("ebit")
                        * (
                            1.0
                            - (
                                pl.col("assumed_tax_rate")
                                if "assumed_tax_rate" in df.columns
                                else pl.lit(0.34)
                            )
                        )
                    )
                    / pl.col("invested_capital")
                )
                .otherwise(None)
                .alias("roic")
            ]
        )
    else:
        df = df.with_columns(pl.lit(None, dtype=pl.Float64).alias("roic"))

    # 3. Leverage (Net Debt / Equity, Debt / Equity)
    df = df.with_columns(
        [
            safe_div("gross_debt", "equity", "debt_to_equity"),
            safe_div("net_debt", "equity", "net_debt_to_equity"),
        ]
    )

    # Same fiscal quarter and immediately previous year, never previous observation.
    if all(
        c in df.columns
        for c in ["revenue", "company_id", "fiscal_year", "quarter", "period_type"]
    ):
        keys = ["company_id", "period_type", "quarter", "fiscal_year"]
        if "consolidated" in df.columns:
            keys.append("consolidated")
        previous = (
            df.select(keys + ["revenue"])
            .with_columns((pl.col("fiscal_year") + 1).alias("fiscal_year"))
            .rename({"revenue": "prev_revenue"})
            .unique(keys)
        )
        df = (
            df.join(previous, on=keys, how="left")
            .with_columns(
                pl.when(
                    pl.col("prev_revenue").is_not_null() & (pl.col("prev_revenue") != 0)
                )
                .then(
                    (pl.col("revenue") - pl.col("prev_revenue"))
                    / pl.col("prev_revenue").abs()
                )
                .otherwise(None)
                .alias("revenue_growth")
            )
            .drop("prev_revenue")
        )
    # Return ratios are annual only; quarterly flows are not annualized implicitly.
    if "period_type" in df.columns:
        df = df.with_columns(
            [
                pl.when(pl.col("period_type") == "ANNUAL")
                .then(pl.col(c))
                .otherwise(None)
                .alias(c)
                for c in ["roe", "roa", "roic"]
            ]
        )
    if "financial_profile" in df.columns:
        df = df.with_columns(
            pl.when(pl.col("financial_profile") == "financial_institution")
            .then(None)
            .otherwise(pl.col("roic"))
            .alias("roic")
        )
    return df
