"""Unit tests for point-in-time as_reported queries vs latest_restated."""

from pathlib import Path
import polars as pl
import pytest

from marketdata.analytics.point_in_time import query_as_reported, query_latest_restated
from marketdata.database.duckdb import DatabaseManager


def test_point_in_time_bias_elimination(temp_env):
    cfg = temp_env
    silver_stmt = cfg.storage.silver_dir / "financial_statements.parquet"
    silver_sec = cfg.storage.silver_dir / "securities.parquet"

    # Securities
    sec_data = [
        {
            "security_id": "B3_PETR4",
            "company_id": "BR_CVM_009512",
            "ticker": "PETR4",
            "isin": "BRPETRACNPR6",
            "share_class": "PN",
            "listing_segment": "Nível 2",
            "active": True,
            "source": "B3",
        }
    ]
    pl.DataFrame(sec_data).write_parquet(silver_sec)

    # Statements: Two versions of 2022 annual Net Income
    # Version 1 filed on 2023-03-01: value = 100.0
    # Version 2 (restated) filed on 2023-09-01: value = 115.0
    stmt_data = [
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2022-12-31",
            "fiscal_year": 2022,
            "quarter": 4,
            "period_type": "ANNUAL",
            "statement_type": "DRE",
            "consolidated": True,
            "account_code": "3.11",
            "account_name": "Lucro Líquido",
            "value": 100.0,
            "value_normalized": 100.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 1,
            "filing_date": "2023-03-01",
            "start_date": "2022-01-01",
            "end_date": "2022-12-31",
            "source": "CVM_ENET",
            "source_file": "dfp_cia_aberta_2022.zip",
            "ingestion_timestamp": "2023-03-01T10:00:00",
        },
        {
            "company_id": "BR_CVM_009512",
            "cnpj": "33000167000101",
            "cd_cvm": "009512",
            "reference_date": "2022-12-31",
            "fiscal_year": 2022,
            "quarter": 4,
            "period_type": "ANNUAL",
            "statement_type": "DRE",
            "consolidated": True,
            "account_code": "3.11",
            "account_name": "Lucro Líquido",
            "value": 115.0,
            "value_normalized": 115.0,
            "scale": "UNIDADE",
            "currency": "REAL",
            "exercise_order": "ÚLTIMO",
            "filing_version": 2,
            "filing_date": "2023-09-01",
            "start_date": "2022-01-01",
            "end_date": "2022-12-31",
            "source": "CVM_ENET",
            "source_file": "dfp_cia_aberta_2022.zip",
            "ingestion_timestamp": "2023-09-01T10:00:00",
        },
    ]
    pl.DataFrame(stmt_data).write_parquet(silver_stmt)

    db = DatabaseManager(cfg)
    conn = db.get_connection()

    # 1. As-of 2023-05-01 (before restatement on 2023-09-01):
    # Must return Version 1 (value = 100.0) -> NO LOOK-AHEAD BIAS!
    df_may = query_as_reported(conn, as_of_date="2023-05-01", ticker="PETR4")
    assert len(df_may) == 1
    row_may = df_may.to_dicts()[0]
    assert row_may["filing_version"] == 1
    assert row_may["value"] == 100.0

    # 2. As-of 2023-10-01 (after restatement):
    # Must return Version 2 (value = 115.0)
    df_oct = query_as_reported(conn, as_of_date="2023-10-01", ticker="PETR4")
    assert len(df_oct) == 1
    row_oct = df_oct.to_dicts()[0]
    assert row_oct["filing_version"] == 2
    assert row_oct["value"] == 115.0

    # 3. Latest restated:
    # Must return Version 2 (value = 115.0)
    df_latest = query_latest_restated(conn, ticker="PETR4")
    assert len(df_latest) == 1
    row_latest = df_latest.to_dicts()[0]
    assert row_latest["filing_version"] == 2
    assert row_latest["value"] == 115.0

    db.close()
