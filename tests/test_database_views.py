"""Unit tests for DuckDB catalog and analytical views."""

import polars as pl
import pytest

from marketdata.database.duckdb import DatabaseManager


def test_duckdb_views_queries(populated_env):
    cfg = populated_env
    db = DatabaseManager(cfg)
    conn = db.get_connection()

    # 1. Test v_company_securities
    cs = db.query("SELECT * FROM v_company_securities WHERE ticker = 'PETR4';")
    assert len(cs) == 1
    row_cs = cs.to_dicts()[0]
    assert row_cs["company_id"] == "BR_CVM_009512"
    assert row_cs["ticker"] == "PETR4"
    assert row_cs["isin"] == "BRPETRACNPR6"
    assert row_cs["corporate_name"] == "PETROLEO BRASILEIRO S.A. PETROBRAS"

    # 2. Test v_prices (filters standard lot 010)
    pr = db.query("SELECT * FROM v_prices WHERE ticker = 'PETR4';")
    assert len(pr) == 1
    assert pr.to_dicts()[0]["close_raw"] == 22.92

    # 3. Test v_latest_financials
    lf = db.query(
        "SELECT * FROM v_latest_financials WHERE company_id = 'BR_CVM_009512' AND statement_type = 'DRE';"
    )
    assert len(lf) == 1
    assert lf.to_dicts()[0]["account_code"] == "3.01"

    # 4. Test v_annual_fundamentals
    af = db.query("SELECT * FROM v_annual_fundamentals WHERE ticker = 'PETR4';")
    assert len(af) == 1
    assert af.to_dicts()[0]["revenue"] == 500000.0

    # 5. Test direct SQL aggregates
    agg = db.query(
        "SELECT ticker, SUM(volume) as tot_vol FROM prices_daily GROUP BY ticker;"
    )
    assert len(agg) == 1
    assert agg.to_dicts()[0]["tot_vol"] == 1811378585.0

    db.close()
