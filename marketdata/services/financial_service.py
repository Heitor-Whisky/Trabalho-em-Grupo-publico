"""Financial Statement Service for matrix transformation, scaling, and financial analysis."""

import logging
from typing import Any, Dict, List, Optional
import numpy as np
import pandas as pd
import polars as pl

from marketdata.api import MarketData
from marketdata.utils.identifiers import clean_ticker

logger = logging.getLogger(__name__)


SCALE_FACTORS = {
    "units": 1.0,
    "thousands": 1_000.0,
    "millions": 1_000_000.0,
    "billions": 1_000_000_000.0,
}

SCALE_LABELS = {
    "units": "Unidades (R$)",
    "thousands": "Milhares (R$ mil)",
    "millions": "Milhões (R$ mi)",
    "billions": "Bilhões (R$ bi)",
}


class FinancialService:
    """Service to transform raw CVM statements into structured financial reports."""

    def __init__(self, market_data: Optional[MarketData] = None):
        self.md = market_data or MarketData()

    def get_statement_matrix(
        self,
        ticker: str,
        statement_type: str = "DRE",
        frequency: str = "annual",
        scale: str = "millions",
        consolidated: Optional[bool] = None,
        as_of_date: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Convert vertical CVM lines into a clean Accounts x Periods matrix."""
        t = clean_ticker(ticker)
        stmt = statement_type.upper()
        freq = "ANNUAL" if frequency.lower() == "annual" else "QUARTERLY"

        # Fetch using MarketData methods
        if stmt == "DRE":
            res = self.md.income_statement(
                t, frequency=frequency, as_of_date=as_of_date, consolidated=consolidated
            )
        elif stmt in ("BPA", "BPP"):
            # balance_sheet returns both BPA and BPP
            res = self.md.balance_sheet(
                t, as_of_date=as_of_date, frequency=frequency, consolidated=consolidated
            )
            # Filter specifically for the requested statement
            df_full = res.to_polars()
            if not df_full.is_empty() and "statement_type" in df_full.columns:
                df_filtered = df_full.filter(pl.col("statement_type") == stmt)
                from marketdata.api import QueryResult

                res = QueryResult(df_filtered)
        elif stmt in ("DFC", "DFC_MI", "DFC_MD"):
            method = "direct" if stmt == "DFC_MD" else "indirect"
            res = self.md.cash_flow(
                t,
                method=method,
                frequency=frequency,
                as_of_date=as_of_date,
                consolidated=consolidated,
            )
        else:
            return {"error": f"Tipo de demonstrativo não suportado: {stmt}"}

        df = res.to_polars()
        if df.is_empty():
            return {
                "ticker": t,
                "statement_type": stmt,
                "periods": [],
                "data": pd.DataFrame(),
                "scale": scale,
                "scale_label": SCALE_LABELS.get(scale, scale),
                "is_empty": True,
            }

        scale_div = SCALE_FACTORS.get(scale.lower(), 1_000_000.0)

        # Work with pandas for pivot & string formatting
        pdf = df.to_pandas()

        # Build column identifier: if annual, use year; if quarterly, use YYYY-QQ
        if freq == "ANNUAL":
            pdf["period_col"] = pdf["fiscal_year"].astype(str)
        else:
            pdf["period_col"] = pdf.apply(
                lambda r: (
                    f"{r['fiscal_year']}Q{r['quarter']}"
                    if pd.notnull(r.get("quarter"))
                    else str(r["reference_date"])
                ),
                axis=1,
            )

        # Scale value_normalized
        val_col = (
            "selected_value" if "selected_value" in pdf.columns else "value_normalized"
        )
        pdf["scaled_value"] = pdf[val_col] / scale_div
        if "unit" in pdf:
            per_share = pdf["unit"] == "BRL/share"
            pdf.loc[per_share, "scaled_value"] = pdf.loc[per_share, val_col]
            pdf.loc[per_share, "account_name"] += " [R$/ação, sem escala]"

        # Deduplicate to avoid pivot issues
        pdf = pdf.sort_values(
            by=(
                ["reference_date", "filing_version"]
                if "filing_version" in pdf.columns
                else ["reference_date"]
            )
        )
        if pdf.duplicated(["account_code", "period_col"]).any():
            raise ValueError(
                "Multiple accounting periods cannot share the same display column"
            )

        # Pivot to Matrix
        names = (
            pdf.sort_values("reference_date")
            .drop_duplicates("account_code", keep="last")
            .set_index("account_code")["account_name"]
        )
        pivoted = pdf.pivot(
            index="account_code", columns="period_col", values="scaled_value"
        )
        pivoted = pivoted.reset_index()
        pivoted["account_name"] = pivoted["account_code"].map(names)

        # Sort accounts alphabetically by account_code (e.g. 1.01, 1.02)
        pivoted = pivoted.sort_values(by="account_code")

        # Sort period columns chronologically
        meta_cols = ["account_code", "account_name"]
        period_cols = [c for c in pivoted.columns if c not in meta_cols]
        period_cols = sorted(period_cols)

        # Calculate YoY variation if multiple periods exist
        has_yoy = False
        yoy_col_name = ""
        if len(period_cols) >= 2:
            last_col = period_cols[-1]
            prev_col = str(int(last_col[:4]) - 1) + last_col[4:]
            if prev_col not in period_cols:
                prev_col = None
            yoy_col_name = f"Var. YoY ({last_col}/{prev_col})"

            def calc_var(row):
                curr = row[last_col]
                prev = row[prev_col] if prev_col else np.nan
                if pd.notnull(curr) and pd.notnull(prev) and prev != 0:
                    return ((curr - prev) / abs(prev)) * 100.0
                return np.nan

            pivoted[yoy_col_name] = pivoted.apply(calc_var, axis=1)
            has_yoy = prev_col is not None
            if not has_yoy:
                pivoted = pivoted.drop(columns=[yoy_col_name])

        # Compute level / depth for UI indentation
        pivoted["level"] = pivoted["account_code"].apply(
            lambda c: str(c).count(".") if pd.notnull(c) else 0
        )

        ordered_cols = meta_cols + period_cols + ([yoy_col_name] if has_yoy else [])

        return {
            "ticker": t,
            "statement_type": stmt,
            "frequency": freq,
            "scale": scale,
            "scale_label": SCALE_LABELS.get(scale, scale),
            "periods": period_cols,
            "yoy_col": yoy_col_name if has_yoy else None,
            "ordered_cols": ordered_cols,
            "data": pivoted,
            "lineage": pdf,
            "consolidation": (
                "Consolidado"
                if pdf.get("consolidated", pd.Series([False])).all()
                else "Individual ou fallback identificado na origem"
            ),
            "is_empty": False,
        }

    def get_statement_series(
        self,
        ticker: str,
        account_code: str,
        statement_type: str = "DRE",
        frequency: str = "annual",
        scale: str = "millions",
        matrix: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Extract a single account's time series for charts."""
        matrix = (
            matrix
            if matrix is not None
            else self.get_statement_matrix(
                ticker, statement_type=statement_type, frequency=frequency, scale=scale
            )
        )
        if matrix.get("is_empty"):
            return {"dates": [], "values": [], "account_name": account_code}

        df = matrix["data"]
        match = df[df["account_code"] == account_code]
        if match.empty:
            return {"dates": [], "values": [], "account_name": account_code}

        row = match.iloc[0]
        periods = matrix["periods"]
        values = [row[p] if pd.notnull(row[p]) else None for p in periods]

        return {
            "dates": periods,
            "values": values,
            "account_code": account_code,
            "account_name": row["account_name"],
            "scale_label": (
                "R$/ação" if "R$/ação" in row["account_name"] else matrix["scale_label"]
            ),
        }
