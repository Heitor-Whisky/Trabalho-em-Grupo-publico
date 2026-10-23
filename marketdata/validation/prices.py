"""Data quality checks and sanity rules for quotation price series."""

import logging
from typing import Any, Dict, List, Optional
import polars as pl

logger = logging.getLogger(__name__)


class PriceValidationReport:
    """Report detailing price anomalies, duplicates, and rule checks."""

    def __init__(self):
        self.total_records: int = 0
        self.missing_values: int = 0
        self.negative_prices: int = 0
        self.negative_volume: int = 0
        self.invalid_high_low: int = 0
        self.open_out_of_bounds: int = 0
        self.close_out_of_bounds: int = 0
        self.duplicate_keys: int = 0
        self.anomalies: List[Dict[str, Any]] = []

    def is_valid(self) -> bool:
        """Returns True if no critical violations were encountered."""
        return (
            self.total_records > 0
            and self.missing_values == 0
            and self.open_out_of_bounds == 0
            and self.close_out_of_bounds == 0
            and self.negative_prices == 0
            and self.negative_volume == 0
            and self.invalid_high_low == 0
            and self.duplicate_keys == 0
        )

    def summary(self) -> Dict[str, Any]:
        return {
            "total_records": self.total_records,
            "missing_values": self.missing_values,
            "negative_prices": self.negative_prices,
            "negative_volume": self.negative_volume,
            "invalid_high_low": self.invalid_high_low,
            "open_out_of_bounds": self.open_out_of_bounds,
            "close_out_of_bounds": self.close_out_of_bounds,
            "duplicate_keys": self.duplicate_keys,
            "is_valid": self.is_valid(),
        }


def validate_prices_dataframe(df: pl.DataFrame) -> PriceValidationReport:
    """Run comprehensive OHLC and volume sanity validations over prices dataframe."""
    report = PriceValidationReport()
    if df.is_empty():
        return report

    report.total_records = len(df)
    required = ["open", "high", "low", "close_raw", "volume", "quantity"]
    if not all(c in df.columns for c in required):
        report.missing_values = len(df)
        return report
    report.missing_values = df.filter(
        pl.any_horizontal(
            [pl.col(c).is_null() | ~pl.col(c).is_finite() for c in required]
        )
    ).height

    # 1. Negative OHLC
    neg = df.filter(
        (pl.col("open") < 0)
        | (pl.col("high") < 0)
        | (pl.col("low") < 0)
        | (pl.col("close_raw") < 0)
    )
    report.negative_prices = len(neg)

    # 2. Negative volume
    neg_vol = df.filter((pl.col("volume") < 0) | (pl.col("quantity") < 0))
    report.negative_volume = len(neg_vol)

    # 3. High/Low consistency: low <= high
    bad_hl = df.filter(pl.col("low") > pl.col("high"))
    report.invalid_high_low = len(bad_hl)

    # 4. Open within [low, high]
    bad_open = df.filter(
        (pl.col("open") < pl.col("low")) | (pl.col("open") > pl.col("high"))
    )
    report.open_out_of_bounds = len(bad_open)

    # 5. Close within [low, high]
    bad_close = df.filter(
        (pl.col("close_raw") < pl.col("low")) | (pl.col("close_raw") > pl.col("high"))
    )
    report.close_out_of_bounds = len(bad_close)

    # 6. Duplicates on key: date, ticker, market_type_code
    if (
        "date" in df.columns
        and "ticker" in df.columns
        and "market_type_code" in df.columns
    ):
        dups = len(df) - len(
            df.unique(
                subset=[
                    c
                    for c in [
                        "date",
                        "ticker",
                        "market_type_code",
                        "isin",
                        "dist_number",
                    ]
                    if c in df.columns
                ]
            )
        )
        report.duplicate_keys = dups

    return report


def validate_prices_parquet(path):
    """Validate historical prices with SQL aggregates, without loading all bars into RAM."""
    import duckdb

    report = PriceValidationReport()
    with duckdb.connect() as con:
        con.from_parquet(str(path)).create_view("prices")
        columns = set(con.sql("SELECT * FROM prices LIMIT 0").columns)
        numeric = ["open", "high", "low", "close_raw", "volume", "quantity"]
        keys = [
            c
            for c in ["date", "ticker", "market_type_code", "isin", "dist_number"]
            if c in columns
        ]
        report.total_records = con.execute("SELECT count(*) FROM prices").fetchone()[0]
        if not all(c in columns for c in numeric):
            report.missing_values = report.total_records
            return report
        predicates = {
            "missing_values": " OR ".join(
                c + " IS NULL OR NOT isfinite(" + c + ")" for c in numeric
            ),
            "negative_prices": "open<0 OR high<0 OR low<0 OR close_raw<0",
            "negative_volume": "volume<0 OR quantity<0",
            "invalid_high_low": "low>high",
            "open_out_of_bounds": "open<low OR open>high",
            "close_out_of_bounds": "close_raw<low OR close_raw>high",
        }
        query = (
            "SELECT "
            + ",".join("count(*) FILTER(WHERE " + p + ")" for p in predicates.values())
            + " FROM prices"
        )
        for name, count in zip(predicates, con.execute(query).fetchone()):
            setattr(report, name, count)
        unique_count = con.execute(
            "SELECT count(*) FROM (SELECT DISTINCT " + ",".join(keys) + " FROM prices)"
        ).fetchone()[0]
        report.duplicate_keys = report.total_records - unique_count
    return report
