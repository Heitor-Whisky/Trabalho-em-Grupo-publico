"""Point-in-time financial statements query engine (eliminates look-ahead bias)."""

import logging
from typing import Optional
import polars as pl
import duckdb

logger = logging.getLogger(__name__)


def query_as_reported(
    conn: duckdb.DuckDBPyConnection,
    as_of_date: str,
    ticker: Optional[str] = None,
    company_id: Optional[str] = None,
) -> pl.DataFrame:
    """Reconstruct financial statements exactly as they were known to the market on as_of_date.

    Guarantees:
    - Only filings received by CVM on or before as_of_date (filing_date <= as_of_date) are visible.
    - If multiple versions were submitted prior to as_of_date, the latest version as of that date is chosen.
    - Completely prevents look-ahead bias in quantitative backtesting.
    """
    filters = [f"filing_date <= '{as_of_date}'"]
    if ticker:
        filters.append(f"ticker = '{ticker}'")
    if company_id:
        filters.append(f"company_id = '{company_id}'")

    where_clause = " AND ".join(filters)

    sql = f"""
    WITH filtered AS (
        SELECT fs.*, s.ticker
        FROM financial_statements fs
        LEFT JOIN securities s ON fs.company_id = s.company_id
        WHERE {where_clause}
    ),
    ranked AS (
        SELECT *,
            ROW_NUMBER() OVER (
                PARTITION BY company_id, reference_date, statement_type, account_code, consolidated, exercise_order
                ORDER BY filing_version DESC
            ) as rn
        FROM filtered
    )
    SELECT * EXCLUDE (rn)
    FROM ranked
    WHERE rn = 1
    ORDER BY reference_date, account_code;
    """
    try:
        arrow_res = conn.execute(sql).arrow()
        return pl.from_arrow(arrow_res)
    except Exception as e:
        logger.error("Error executing as_reported query: %s", e)
        raise


def query_latest_restated(
    conn: duckdb.DuckDBPyConnection,
    ticker: Optional[str] = None,
    company_id: Optional[str] = None,
) -> pl.DataFrame:
    """Retrieve financial statements using the most up-to-date restated figures available."""
    filters = []
    if ticker:
        filters.append(f"ticker = '{ticker}'")
    if company_id:
        filters.append(f"company_id = '{company_id}'")

    where_clause = f"WHERE {' AND '.join(filters)}" if filters else ""

    sql = f"""
    SELECT lf.*, s.ticker
    FROM v_latest_financials lf
    LEFT JOIN securities s ON lf.company_id = s.company_id
    {where_clause}
    ORDER BY reference_date, account_code;
    """
    try:
        arrow_res = conn.execute(sql).arrow()
        return pl.from_arrow(arrow_res)
    except Exception as e:
        logger.error("Error executing latest_restated query: %s", e)
        raise
