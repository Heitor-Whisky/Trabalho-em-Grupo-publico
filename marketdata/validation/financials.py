"""Accounting consistency checks and sanity validation for financial statements."""

import logging
from typing import Any, Dict, List, Optional
import polars as pl

logger = logging.getLogger(__name__)


class FinancialValidationReport:
    """Report detailing balance sheet equilibrium and accounting consistency checks."""

    def __init__(self):
        self.total_periods_checked: int = 0
        self.balanced_periods: int = 0
        self.imbalanced_periods: int = 0
        self.imbalance_details: List[Dict[str, Any]] = []

    def is_valid(self) -> bool:
        return self.total_periods_checked > 0 and self.imbalanced_periods == 0

    def summary(self) -> Dict[str, Any]:
        return {
            "total_periods_checked": self.total_periods_checked,
            "balanced_periods": self.balanced_periods,
            "imbalanced_periods": self.imbalanced_periods,
            "balance_sheet_accuracy_pct": round(
                (
                    (self.balanced_periods / self.total_periods_checked * 100.0)
                    if self.total_periods_checked > 0
                    else 0.0
                ),
                2,
            ),
            "is_valid": self.is_valid(),
        }


def validate_balance_sheet_equation(
    df_fundamentals: pl.DataFrame,
    tolerance_pct: float = 0.01,
) -> FinancialValidationReport:
    """Verify that Total Assets ≈ Total Liabilities + Equity within rounding tolerance."""
    report = FinancialValidationReport()
    if df_fundamentals.is_empty():
        return report

    req_cols = ["total_assets", "equity"]
    if not all(c in df_fundamentals.columns for c in req_cols):
        return report

    # If total_liabilities_and_equity is available, use it directly; otherwise use liabilities + equity
    has_total_liab = "total_liabilities_and_equity" in df_fundamentals.columns

    for row in df_fundamentals.iter_rows(named=True):
        assets = row.get("total_assets")
        if assets is None or assets == 0:
            continue

        if has_total_liab and row.get("total_liabilities_and_equity") is not None:
            liab_eq = row.get("total_liabilities_and_equity")
        else:
            if any(
                row.get(c) is None
                for c in ["current_liabilities", "non_current_liabilities", "equity"]
            ):
                continue
            curr_l = row["current_liabilities"]
            non_curr_l = row["non_current_liabilities"]
            eq = row["equity"]
            liab_eq = curr_l + non_curr_l + eq

        report.total_periods_checked += 1
        diff = abs(assets - liab_eq)
        rel_diff = diff / abs(assets) if abs(assets) > 0 else 0.0

        if rel_diff <= tolerance_pct:
            report.balanced_periods += 1
        else:
            report.imbalanced_periods += 1
            report.imbalance_details.append(
                {
                    "company_id": row.get("company_id"),
                    "ticker": row.get("ticker"),
                    "reference_date": row.get("reference_date"),
                    "assets": assets,
                    "liabilities_plus_equity": liab_eq,
                    "diff": diff,
                    "rel_diff": rel_diff,
                }
            )

    return report
