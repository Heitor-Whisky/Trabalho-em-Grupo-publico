"""Available-filings queries; missing historical snapshots are never invented."""

import polars as pl
from datetime import date
from marketdata.analytics.statements import LATEST_SQL
from marketdata.utils.duckdb_results import to_polars


def _query(conn, ticker=None, company_id=None, as_of_date=None):
    filters = []
    params = []
    if ticker:
        filters.append(
            "EXISTS (SELECT 1 FROM securities s WHERE s.company_id=fs.company_id AND s.ticker=?)"
        )
        params.append(ticker)
    if company_id:
        filters.append("fs.company_id=?")
        params.append(company_id)
    if as_of_date:
        date.fromisoformat(str(as_of_date))
        filters.append("try_cast(fs.filing_date AS DATE)<=cast(? AS DATE)")
        params.append(str(as_of_date))
    where = " WHERE " + " AND ".join(filters) if filters else ""
    return to_polars(conn.sql("SELECT fs.* FROM financial_statements fs"
        + where
        + " QUALIFY filing_version=max(filing_version) OVER (PARTITION BY fs.company_id,reference_date,period_type) ORDER BY reference_date,account_code", params=params))


def query_as_reported(conn, as_of_date, ticker=None, company_id=None):
    return _query(conn, ticker, company_id, as_of_date)


def query_latest_restated(conn, ticker=None, company_id=None):
    return _query(conn, ticker, company_id)
