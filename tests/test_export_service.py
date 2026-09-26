"""Unit tests for ExportService multi-company, multi-period, and multi-statement extraction."""

import io
import pandas as pd
import polars as pl
import pytest

from marketdata.services.export_service import ExportService


def test_export_service_tickers_parsing(md):
    svc = ExportService(market_data=md)
    # Test ticker parser
    raw = "PETR4, VALE3; ITUB4\nABEV3   RADL3"
    tickers = svc.parse_pasted_tickers(raw)
    assert tickers == ["PETR4", "VALE3", "ITUB4", "ABEV3", "RADL3"]

    empty = svc.parse_pasted_tickers("")
    assert empty == []


def test_export_service_sectors(md):
    svc = ExportService(market_data=md)
    sectors = svc.get_available_sectors()
    assert len(sectors) > 0
    assert isinstance(sectors[0], str)

    # Fetch tickers for first sector
    tickers = svc.get_tickers_by_sector(sectors[0])
    assert isinstance(tickers, list)


def test_export_panel_fundamentals(md):
    svc = ExportService(market_data=md)
    df = svc.export_panel_fundamentals(
        tickers=["PETR4", "VALE3"],
        start_year=2020,
        end_year=2023,
        include_ratios=True,
    )
    assert isinstance(df, pl.DataFrame)
    if not df.is_empty():
        assert "ticker" in df.columns
        assert "fiscal_year" in df.columns
        assert "roe" in df.columns  # calculated ratio


def test_export_statements_multi(md):
    svc = ExportService(market_data=md)
    stmts = svc.export_statements_multi(
        tickers=["PETR4", "VALE3"],
        statement_types=["DRE", "BPA"],
        start_year=2020,
        end_year=2023,
    )
    assert isinstance(stmts, dict)
    assert "DRE" in stmts
    assert "BPA" in stmts
    assert isinstance(stmts["DRE"], pd.DataFrame)
    if not stmts["DRE"].empty:
        assert "ticker" in stmts["DRE"].columns
        assert "account_code" in stmts["DRE"].columns


def test_export_prices_panel_with_returns(md):
    svc = ExportService(market_data=md)
    df = svc.export_prices_panel(
        tickers=["PETR4", "VALE3"],
        compute_returns=True,
    )
    assert isinstance(df, pl.DataFrame)
    if not df.is_empty():
        assert "ticker" in df.columns
        assert "close_raw" in df.columns
        assert "return_daily" in df.columns
        assert "log_return_daily" in df.columns


def test_export_multisheet_excel_and_csv(md):
    svc = ExportService(market_data=md)
    df_sample1 = pd.DataFrame({"ticker": ["PETR4", "VALE3"], "lucro": [100.0, 80.0]})
    df_sample2 = pd.DataFrame({"ticker": ["PETR4", "VALE3"], "ativo": [500.0, 400.0]})

    excel_bytes = svc.build_multisheet_excel({"DRE": df_sample1, "BPA": df_sample2})
    assert len(excel_bytes) > 0
    # Verify readable with pandas
    excel_read = pd.read_excel(io.BytesIO(excel_bytes), sheet_name=None)
    assert "DRE" in excel_read
    assert "BPA" in excel_read

    csv_intl = svc.build_csv(df_sample1, standard="intl")
    assert b"100.0" in csv_intl

    csv_br = svc.build_csv(df_sample1, standard="br")
    assert b"100,0" in csv_br or b"100" in csv_br

    pq_bytes = svc.build_parquet(df_sample1)
    assert len(pq_bytes) > 0
