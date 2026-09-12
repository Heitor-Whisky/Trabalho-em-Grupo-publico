"""Public Python API for querying Brazilian market data (B3 equities and CVM financials)."""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import duckdb
import pandas as pd
import polars as pl

from marketdata.analytics.metrics import calculate_financial_ratios
from marketdata.analytics.point_in_time import query_as_reported, query_latest_restated
from marketdata.config import AppConfig, load_config
from marketdata.database.duckdb import DatabaseManager
from marketdata.utils.identifiers import clean_ticker

logger = logging.getLogger(__name__)


class QueryResult:
    """Wrapper around query result providing multiple export formats."""

    def __init__(self, df: pl.DataFrame):
        self._df = df

    @property
    def data(self) -> pl.DataFrame:
        """Access underlying Polars DataFrame."""
        return self._df

    def to_polars(self) -> pl.DataFrame:
        """Export to Polars DataFrame."""
        return self._df

    def to_pandas(self) -> pd.DataFrame:
        """Export to Pandas DataFrame."""
        return self._df.to_pandas()

    def to_csv(self, path: Union[str, Path]) -> None:
        """Export to CSV file."""
        self._df.write_csv(str(path))

    def to_excel(self, path: Union[str, Path]) -> None:
        """Export to Excel .xlsx file."""
        self._df.write_excel(str(path))

    def to_parquet(self, path: Union[str, Path]) -> None:
        """Export to Parquet file."""
        self._df.write_parquet(str(path))

    def __len__(self) -> int:
        return len(self._df)

    def __repr__(self) -> str:
        return repr(self._df)

    def head(self, n: int = 5) -> pl.DataFrame:
        return self._df.head(n)

    def tail(self, n: int = 5) -> pl.DataFrame:
        return self._df.tail(n)


class MarketData:
    """High-level Python API for B3 and CVM historical data exploration."""

    def __init__(self, config_path: Optional[Union[str, Path]] = None):
        cfg_p = Path(config_path) if config_path else None
        self.config = load_config(cfg_p)
        self.db = DatabaseManager(self.config)

    def query(self, sql: str) -> QueryResult:
        """Execute arbitrary SQL query against DuckDB catalog."""
        df = self.db.query(sql)
        return QueryResult(df)

    def company(self, identifier: str) -> Dict[str, Any]:
        """Look up company information by Ticker, CVM code, or CNPJ."""
        ident = clean_ticker(identifier)
        sql = f"""
        SELECT *
        FROM v_company_securities
        WHERE ticker = '{ident}'
           OR cd_cvm = '{ident}'
           OR REPLACE(REPLACE(REPLACE(REPLACE(cnpj, '.', ''), '/', ''), '-', ''), ' ', '') = '{ident}'
        LIMIT 1;
        """
        df = self.db.query(sql)
        if df.is_empty():
            return {}
        return df.to_dicts()[0]

    def prices(
        self,
        ticker: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        market_type: str = "010",
    ) -> QueryResult:
        """Retrieve daily quotation series for a given ticker, preserving close_raw."""
        t = clean_ticker(ticker)
        filters = [f"ticker = '{t}'"]
        if market_type:
            filters.append(f"market_type_code = '{market_type}'")
        if start:
            filters.append(f"date >= '{start}'")
        if end:
            filters.append(f"date <= '{end}'")

        where_clause = " AND ".join(filters)
        sql = f"""
        SELECT date, ticker, open, high, low, average, close_raw, volume, trades_count, quantity, quote_factor, isin, source
        FROM prices_daily
        WHERE {where_clause}
        ORDER BY date;
        """
        return self.query(sql)

    def income_statement(
        self,
        ticker: str,
        frequency: str = "annual",
        as_of_date: Optional[str] = None,
    ) -> QueryResult:
        """Retrieve Income Statement (DRE) for a company."""
        t = clean_ticker(ticker)
        freq_filter = "ANNUAL" if frequency.lower() == "annual" else "QUARTERLY"

        if as_of_date:
            # Point-in-time as_reported
            df_as = query_as_reported(self.db.get_connection(), as_of_date=as_of_date, ticker=t)
            df_filtered = df_as.filter(
                (pl.col("statement_type") == "DRE") & (pl.col("period_type") == freq_filter)
            )
            return QueryResult(df_filtered)

        sql = f"""
        SELECT lf.reference_date, lf.fiscal_year, lf.quarter, lf.period_type,
               lf.account_code, lf.account_name, lf.value, lf.value_normalized,
               lf.scale, lf.filing_version, lf.filing_date, lf.source
        FROM v_latest_financials lf
        JOIN securities s ON lf.company_id = s.company_id
        WHERE s.ticker = '{t}'
          AND lf.statement_type = 'DRE'
          AND lf.period_type = '{freq_filter}'
          AND lf.consolidated = TRUE
        ORDER BY lf.reference_date, lf.account_code;
        """
        return self.query(sql)

    def balance_sheet(
        self,
        ticker: str,
        as_of_date: Optional[str] = None,
    ) -> QueryResult:
        """Retrieve Balance Sheet (BPA and BPP) for a company."""
        t = clean_ticker(ticker)

        if as_of_date:
            df_as = query_as_reported(self.db.get_connection(), as_of_date=as_of_date, ticker=t)
            df_filtered = df_as.filter(pl.col("statement_type").is_in(["BPA", "BPP"]))
            return QueryResult(df_filtered)

        sql = f"""
        SELECT lf.reference_date, lf.fiscal_year, lf.quarter, lf.statement_type,
               lf.account_code, lf.account_name, lf.value, lf.value_normalized,
               lf.scale, lf.filing_version, lf.filing_date, lf.source
        FROM v_latest_financials lf
        JOIN securities s ON lf.company_id = s.company_id
        WHERE s.ticker = '{t}'
          AND lf.statement_type IN ('BPA', 'BPP')
          AND lf.consolidated = TRUE
        ORDER BY lf.reference_date, lf.account_code;
        """
        return self.query(sql)

    def cash_flow(
        self,
        ticker: str,
        method: str = "indirect",
    ) -> QueryResult:
        """Retrieve Cash Flow Statement (DFC)."""
        t = clean_ticker(ticker)
        stmt_target = "DFC_MI" if method.lower() == "indirect" else "DFC_MD"

        sql = f"""
        SELECT lf.reference_date, lf.fiscal_year, lf.quarter, lf.period_type,
               lf.account_code, lf.account_name, lf.value, lf.value_normalized,
               lf.scale, lf.filing_version, lf.filing_date, lf.source
        FROM v_latest_financials lf
        JOIN securities s ON lf.company_id = s.company_id
        WHERE s.ticker = '{t}'
          AND lf.statement_type = '{stmt_target}'
          AND lf.consolidated = TRUE
        ORDER BY lf.reference_date, lf.account_code;
        """
        return self.query(sql)

    def fundamentals(
        self,
        ticker: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        period_type: Optional[str] = None,
    ) -> QueryResult:
        """Retrieve standardized fundamentals and financial metrics."""
        t = clean_ticker(ticker)
        filters = [f"ticker = '{t}'"]
        if start:
            filters.append(f"reference_date >= '{start}'")
        if end:
            filters.append(f"reference_date <= '{end}'")
        if period_type:
            filters.append(f"period_type = '{period_type.upper()}'")

        where_clause = " AND ".join(filters)
        sql = f"""
        SELECT *
        FROM fundamentals
        WHERE {where_clause}
        ORDER BY reference_date;
        """
        res = self.query(sql)
        df_calc = calculate_financial_ratios(res.to_polars())
        return QueryResult(df_calc)

    def metric(
        self,
        tickers: List[str],
        metric: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
    ) -> QueryResult:
        """Retrieve a specific metric time-series across multiple tickers."""
        clean_tickers = [f"'{clean_ticker(t)}'" for t in tickers]
        t_in = ", ".join(clean_tickers)
        filters = [f"ticker IN ({t_in})"]
        if start:
            filters.append(f"reference_date >= '{start}'")
        if end:
            filters.append(f"reference_date <= '{end}'")

        where_clause = " AND ".join(filters)
        sql = f"""
        SELECT *
        FROM fundamentals
        WHERE {where_clause}
        ORDER BY reference_date, ticker;
        """
        res = self.query(sql)
        df_calc = calculate_financial_ratios(res.to_polars())

        target_col = metric.lower()
        if target_col not in df_calc.columns:
            # Check if case-insensitive match exists
            matched = [c for c in df_calc.columns if c.lower() == target_col]
            if matched:
                target_col = matched[0]
            else:
                logger.warning("Metric '%s' not found in fundamentals columns: %s", metric, df_calc.columns)
                return QueryResult(df_calc)

        cols = ["ticker", "reference_date", "period_type", target_col]
        return QueryResult(df_calc.select([c for c in cols if c in df_calc.columns]))

    def screen(self, filters: Dict[str, str]) -> QueryResult:
        """Screen latest fundamentals using criteria (e.g. {'roic': '>0.15', 'net_debt': '<0'})."""
        sql = "SELECT * FROM v_annual_fundamentals;"
        res = self.query(sql)
        df = calculate_financial_ratios(res.to_polars())

        if df.is_empty():
            return QueryResult(df)

        # Get latest per company
        latest_df = df.sort("reference_date", descending=True).unique(subset=["company_id"], keep="first")

        # Apply simple filters
        for metric, condition in filters.items():
            col = metric.lower()
            if col not in latest_df.columns:
                continue

            cond_str = condition.strip()
            if cond_str.startswith(">="):
                val = float(cond_str[2:])
                latest_df = latest_df.filter(pl.col(col) >= val)
            elif cond_str.startswith("<="):
                val = float(cond_str[2:])
                latest_df = latest_df.filter(pl.col(col) <= val)
            elif cond_str.startswith(">"):
                val = float(cond_str[1:])
                latest_df = latest_df.filter(pl.col(col) > val)
            elif cond_str.startswith("<"):
                val = float(cond_str[1:])
                latest_df = latest_df.filter(pl.col(col) < val)
            elif cond_str.startswith("==") or cond_str.startswith("="):
                val_str = cond_str.lstrip("=")
                try:
                    val = float(val_str)
                    latest_df = latest_df.filter(pl.col(col) == val)
                except ValueError:
                    latest_df = latest_df.filter(pl.col(col) == val_str)

        return QueryResult(latest_df)

    def close(self) -> None:
        """Close internal DuckDB connection."""
        self.db.close()
