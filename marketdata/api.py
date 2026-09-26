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
        self._df.to_pandas().to_excel(path, index=False, engine="openpyxl")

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
    """Read-only query API. All displays use the same period selection engine."""

    def __init__(self, config_path=None, config=None):
        self.config = config or load_config(Path(config_path) if config_path else None)
        self.db = DatabaseManager(self.config)

    def query(self, sql, parameters=None):
        return QueryResult(self.db.query(sql, parameters))

    def company(self, identifier):
        ident = str(identifier).strip().upper()
        digits = "".join(filter(str.isdigit, ident))
        df = self.query(
            "SELECT * FROM v_company_securities WHERE ticker=? OR company_id=? OR cd_cvm=? OR cnpj=? ORDER BY company_id,ticker",
            [ident, ident, digits.zfill(6), digits.zfill(14)],
        ).data
        if df.is_empty():
            return {}
        if df["company_id"].n_unique() > 1:
            raise ValueError("Ambiguous company identifier; use company_id")
        return df.to_dicts()[0]

    def prices(self, ticker, start=None, end=None, market_type="010",
               price_basis="raw_unadjusted", adjustment_anchor=None):
        from datetime import date
        from marketdata.analytics.price_adjustments import BASES, adjust_prices

        if price_basis not in BASES:
            raise ValueError("Base de preço inválida")
        if price_basis != "raw_unadjusted":
            anchor = adjustment_anchor or end
            if anchor:
                date.fromisoformat(str(anchor))
            if end and anchor and str(anchor) < str(end):
                raise ValueError("Data-base do ajuste anterior ao final solicitado")
            # Fetch history before start as cash adjustments need the cum-right close.
            raw = self.prices(ticker, end=anchor, market_type=market_type).data
            if raw.is_empty():
                return QueryResult(raw)
            ids = raw["security_id"].drop_nulls().unique().to_list()
            events = self.query("SELECT * FROM corporate_actions WHERE security_id IN ("
                                + ",".join("?" for _ in ids) + ")", ids).data if ids else pl.DataFrame()
            adjusted = adjust_prices(raw, events, price_basis, str(anchor) if anchor else None)
            for value, op in [(start, ">="), (end, "<=")]:
                if value:
                    date.fromisoformat(str(value))
                    adjusted = adjusted.filter(pl.col("date") >= str(value) if op == ">="
                                               else pl.col("date") <= str(value))
            if start and end and str(start) > str(end):
                raise ValueError("Start date must precede end date")
            return QueryResult(adjusted)

        filters = ["ticker=?"]
        params = [clean_ticker(ticker)]
        if market_type:
            filters.append("market_type_code=?")
            params.append(market_type)
        for value, op in [(start, ">="), (end, "<=")]:
            if value:
                date.fromisoformat(str(value))
                filters.append("date" + op + "?")
                params.append(str(value))
        if start and end and str(start) > str(end):
            raise ValueError("Start date must precede end date")
        return self.query(
            "SELECT * FROM prices_daily WHERE "
            + " AND ".join(filters)
            + " ORDER BY date",
            params,
        )

    def statements(
        self,
        identifier,
        statement_types=None,
        frequency="annual",
        as_of_date=None,
        consolidated=None,
    ):
        from marketdata.analytics.statements import select_periods
        from datetime import date

        company = self.company(identifier)
        if not company:
            return QueryResult(pl.DataFrame())
        filters = ["company_id=?"]
        params = [company["company_id"]]
        if as_of_date:
            date.fromisoformat(str(as_of_date))
            filters.append("try_cast(filing_date AS DATE)<=cast(? AS DATE)")
            params.append(str(as_of_date))
        # Fetch all statement types to infer a consistent fiscal start for stocks.
        df = self.query(
            "SELECT * FROM financial_statements WHERE " + " AND ".join(filters), params
        ).data
        if df.is_empty():
            return QueryResult(df)
        basis_history = df
        df = df.filter(
            pl.col("filing_version")
            == pl.col("filing_version")
            .max()
            .over(["company_id", "reference_date", "period_type"])
        )
        if consolidated is None:
            df = df.filter(
                pl.col("consolidated")
                == pl.col("consolidated").max().over(["company_id", "reference_date"])
            )
        else:
            df = df.filter(pl.col("consolidated") == bool(consolidated))
        selected = select_periods(df, frequency, basis_history=basis_history)
        if statement_types and not selected.is_empty():
            selected = selected.filter(pl.col("statement_type").is_in(statement_types))
        return QueryResult(selected)

    def income_statement(
        self, ticker, frequency="annual", as_of_date=None, consolidated=None
    ):
        return self.statements(ticker, ["DRE"], frequency, as_of_date, consolidated)

    def balance_sheet(
        self, ticker, as_of_date=None, frequency="annual", consolidated=None
    ):
        return self.statements(
            ticker, ["BPA", "BPP"], frequency, as_of_date, consolidated
        )

    def cash_flow(
        self,
        ticker,
        method="indirect",
        frequency="annual",
        as_of_date=None,
        consolidated=None,
    ):
        if method not in ["indirect", "direct"]:
            raise ValueError("Unknown cash flow method")
        return self.statements(
            ticker,
            ["DFC_MI" if method == "indirect" else "DFC_MD"],
            frequency,
            as_of_date,
            consolidated,
        )

    def fundamentals(
        self, ticker, start=None, end=None, period_type=None, as_of_date=None
    ):
        if period_type and period_type.upper() not in ["ANNUAL", "QUARTERLY"]:
            raise ValueError("Invalid financial period type")
        company = self.company(ticker)
        if not company:
            return QueryResult(pl.DataFrame())
        if as_of_date:
            import yaml
            from marketdata.pipeline.gold import build_metrics, mapping_path

            with mapping_path(self.config).open(encoding="utf-8") as f:
                mappings = yaml.safe_load(f)
            frames = []
            for frequency in (
                [period_type.lower()] if period_type else ["annual", "quarterly"]
            ):
                df = self.statements(
                    ticker, frequency=frequency, as_of_date=as_of_date
                ).data
                if not df.is_empty():
                    frames.append(
                        build_metrics(
                            df.with_columns(
                                pl.lit(frequency.upper()).alias("period_type")
                            ),
                            mappings,
                        )
                    )
            df = pl.concat(frames, how="diagonal_relaxed") if frames else pl.DataFrame()
        else:
            filters = ["company_id=?"]
            params = [company["company_id"]]
            if period_type:
                filters.append("period_type=?")
                params.append(period_type.upper())
            df = self.query(
                "SELECT * FROM fundamentals WHERE "
                + " AND ".join(filters)
                + " ORDER BY reference_date",
                params,
            ).data
        if not df.is_empty():
            df = calculate_financial_ratios(df).with_columns(
                pl.lit(clean_ticker(ticker)).alias("ticker")
            )
            if start:
                df = df.filter(pl.col("reference_date") >= str(start))
            if end:
                df = df.filter(pl.col("reference_date") <= str(end))
        return QueryResult(df)

    def metric(self, tickers, metric, start=None, end=None):
        from marketdata.services.export_service import ExportService

        df = ExportService(market_data=self).export_panel_fundamentals(
            tickers=tickers, period_type="ALL"
        )
        if not df.is_empty():
            if start:
                df = df.filter(pl.col("reference_date") >= str(start))
            if end:
                df = df.filter(pl.col("reference_date") <= str(end))
        if df.is_empty():
            return QueryResult(df)
        if metric not in df.columns:
            raise ValueError(f"Unknown metric: {metric}")
        return QueryResult(
            df.select(["ticker", "reference_date", "period_type", metric])
        )

    def screen(self, filters):
        import re

        df = self.query("SELECT * FROM v_annual_fundamentals").data
        df = calculate_financial_ratios(df)
        if not df.is_empty():
            df = df.sort("reference_date", descending=True).unique(
                "company_id", keep="first"
            )
        for name, condition in filters.items():
            if name not in df.columns:
                raise ValueError(f"Unknown metric: {name}")
            match = re.fullmatch(
                r"(>=|<=|==|=|>|<)\s*(-?\d+(?:\.\d+)?)", condition.strip()
            )
            if not match:
                raise ValueError("Invalid screener condition")
            op, value = match.groups()
            expr = pl.col(name)
            number = float(value)
            predicates = {
                ">=": expr >= number,
                "<=": expr <= number,
                ">": expr > number,
                "<": expr < number,
                "=": expr == number,
                "==": expr == number,
            }
            df = df.filter(predicates[op])
        return QueryResult(df)

    def close(self):
        self.db.close()
