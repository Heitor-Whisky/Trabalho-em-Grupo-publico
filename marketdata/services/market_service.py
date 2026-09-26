"""Market Service for price series, moving averages, candlesticks, and market statistics."""

import logging
from typing import Any, Dict, List, Optional
import pandas as pd
import polars as pl

from marketdata.api import MarketData
from marketdata.utils.identifiers import clean_ticker

logger = logging.getLogger(__name__)


def resample_prices(df, interval):
    """Aggregate observed bars; dates are last actual trading dates, not future bin labels."""
    if interval not in ["daily", "weekly", "monthly"]:
        raise ValueError("Intervalo inválido")
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.sort_values("date")
    if interval == "daily":
        return df.reset_index(drop=True)
    rule = "W-FRI" if interval == "weekly" else "ME"
    aggregations = {
        "date": "last",
        "open": "first",
        "high": "max",
        "low": "min",
        "close_raw": "last",
        "volume": "sum",
        "quantity": "sum",
        "trades_count": "sum",
        "open_adjusted": "first",
        "high_adjusted": "max",
        "low_adjusted": "min",
        "close_adjusted": "last",
        "quantity_adjusted": "sum",
        "adjustment_factor": "last",
        "share_adjustment_factor": "last",
        "adjustment_anchor": "last",
        "adjusted_price_unit": "last",
        "adjustment_coverage": "last",
        "adjustment_event_count": "last",
        "adjustment_sources": "last",
        "price_basis": "last",
        "security_id": "last",
        "ticker": "last",
    }
    return (
        df.resample(rule, on="date")
        .agg({c: v for c, v in aggregations.items() if c in df})
        .dropna(subset=["close_raw"])
        .reset_index(drop=True)
    )


class MarketService:
    """Service to handle stock price histories, technical indicators, and quote statistics."""

    def __init__(self, market_data: Optional[MarketData] = None):
        self.md = market_data or MarketData()

    def get_price_series(
        self,
        ticker: str,
        start: Optional[str] = None,
        end: Optional[str] = None,
        interval: str = "daily",
        price_basis: str = "raw_unadjusted",
    ) -> Dict[str, Any]:
        """Fetch historical price series with moving averages and summary statistics."""
        t = clean_ticker(ticker)
        res = self.md.prices(t, start=start, end=end, price_basis=price_basis)
        df_pl = res.to_polars()

        if df_pl.is_empty():
            return {
                "ticker": t,
                "df": pd.DataFrame(),
                "summary": {},
                "is_empty": True,
            }

        df = df_pl.to_pandas()
        if price_basis != "raw_unadjusted" and df["security_id"].nunique() > 1:
            raise ValueError("Ticker associado a mais de um security_id no período; selecione um intervalo sem reutilização de ticker")
        if price_basis != "raw_unadjusted" and df["close_adjusted"].isna().all():
            return {"ticker": t, "df": df, "summary": {}, "is_empty": True,
                    "reason": "Sem eventos cadastrados para calcular esta modalidade. Consulte os preços originais ou importe eventos verificados."}
        df["date"] = pd.to_datetime(df["date"])
        df = df.sort_values(by="date").reset_index(drop=True)

        raw_df = df.copy()
        df = resample_prices(df, interval)
        # Display copy uses selected OHLC; exported frame retains both bases.
        export_df = df.copy()
        if price_basis != "raw_unadjusted":
            for original in ["open", "high", "low", "close_raw"]:
                adjusted = "close_adjusted" if original == "close_raw" else original + "_adjusted"
                df[original] = df[adjusted]
            raw_df["close_raw"] = raw_df["close_adjusted"]
        for window in [21, 50, 200]:
            df[f"sma_{window}"] = (
                df["close_raw"].rolling(window, min_periods=window).mean()
            )

        # Summary calculations
        last_row = df.iloc[-1]
        prev_row = df.iloc[-2] if len(df) > 1 else last_row
        first_row = df.iloc[0]

        last_close = float(last_row["close_raw"])
        prev_close = float(prev_row["close_raw"])
        first_close = float(raw_df.iloc[0]["close_raw"])

        daily_chg = last_close - prev_close
        daily_chg_pct = (daily_chg / prev_close * 100.0) if prev_close != 0 else None
        period_ret_pct = (
            ((last_close - first_close) / first_close * 100.0)
            if first_close != 0
            else None
        )

        min_price = (
            float(df["low"].min())
            if "low" in df.columns
            else float(df["close_raw"].min())
        )
        max_price = (
            float(df["high"].max())
            if "high" in df.columns
            else float(df["close_raw"].max())
        )
        total_vol = float(df["volume"].sum())
        avg_vol = float(df["volume"].mean())

        summary = {
            "last_date": last_row["date"].strftime("%Y-%m-%d"),
            "first_date": raw_df.iloc[0]["date"].strftime("%Y-%m-%d"),
            "last_close": last_close,
            "prev_close": prev_close,
            "daily_change": daily_chg,
            "daily_change_pct": daily_chg_pct,
            "period_return_pct": period_ret_pct,
            "min_price": min_price,
            "max_price": max_price,
            "total_volume": total_vol,
            "avg_volume": avg_vol,
            "count_bars": len(df),
            "interval": interval,
            "price_basis": price_basis,
        }

        return {
            "ticker": t,
            "df": df,
            "export_df": export_df,
            "summary": summary,
            "is_empty": False,
        }

    def get_available_tickers_with_prices(self) -> List[str]:
        """Return list of tickers that have active daily quotations in the database."""
        sql = "SELECT DISTINCT ticker FROM prices_daily ORDER BY ticker;"
        try:
            df = self.md.query(sql).to_polars()
            return [t for t in df["ticker"].to_list() if t]
        except Exception:
            logger.exception("Failed to list available prices")
            raise
