"""Tests for application services layer and UI formatting utilities."""

import numpy as np
import pandas as pd
import pytest

from marketdata.services.company_service import CompanyService
from marketdata.services.financial_service import FinancialService
from marketdata.services.market_service import MarketService
from marketdata.services.update_service import UpdateService
from ui.utils.formatting import (
    format_brazilian_number,
    format_cnpj,
    format_currency,
    format_multiple,
    format_percent,
    is_null_or_nan,
)


def test_formatting_utils(md):
    # Null & NaN checks
    assert is_null_or_nan(None) is True
    assert is_null_or_nan(float("nan")) is True
    assert is_null_or_nan(float("inf")) is True
    assert is_null_or_nan(100.0) is False

    # Brazilian number formatting
    assert format_brazilian_number(1234567.89, decimals=2) == "1.234.567,89"
    assert format_brazilian_number(-50.5, decimals=2) == "-50,50"
    assert (
        format_brazilian_number(-50.5, decimals=2, parens_for_negative=True)
        == "(50,50)"
    )
    assert format_brazilian_number(None) == "N/D"

    # Currency formatting
    assert format_currency(1250.50, decimals=2) == "R$ 1.250,50"
    assert (
        format_currency(-1250.50, decimals=2, parens_for_negative=True)
        == "(R$ 1.250,50)"
    )
    assert format_currency(1250.50, decimals=2, scale_label="mi") == "R$ 1.250,50 mi"
    assert format_currency(None) == "N/D"

    # Percent formatting
    assert format_percent(15.42, decimals=2, show_sign=False) == "15,42%"
    assert (
        format_percent(0.1542, decimals=2, is_fraction=True, show_sign=True)
        == "+15,42%"
    )
    assert format_percent(-5.2, decimals=1, show_sign=True) == "-5,2%"
    assert format_percent(None) == "N/D"

    # Multiple formatting
    assert format_multiple(8.452) == "8,45x"
    assert format_multiple(None) == "N/D"

    # CNPJ formatting
    assert format_cnpj("33000167000101") == "33.000.167/0001-01"
    assert format_cnpj(None) == "N/D"


def test_company_service(md):
    svc = CompanyService(market_data=md)
    # Search
    results = svc.search_companies("PETR", limit=5)
    assert len(results) > 0
    assert any("PETR" in r.get("ticker", "") for r in results)

    # Header
    header = svc.get_company_header("PETR4")
    assert header.get("corporate_name") is not None
    assert "PETR4" in header.get("tickers", [])

    # Key metrics
    metrics = svc.get_key_metrics_summary("PETR4")
    assert metrics.get("net_revenue") is not None
    assert metrics.get("roe") is not None


def test_financial_service(md):
    svc = FinancialService(market_data=md)
    matrix = svc.get_statement_matrix("PETR4", statement_type="DRE", scale="millions")
    assert not matrix.get("is_empty")
    assert len(matrix["periods"]) > 0
    assert "data" in matrix
    assert len(matrix["data"]) > 0

    # Test single account series
    series = svc.get_statement_series(
        "PETR4", account_code="3.01", statement_type="DRE"
    )
    assert len(series.get("dates", [])) > 0


def test_market_service(md):
    svc = MarketService(market_data=md)
    tickers = svc.get_available_tickers_with_prices()
    assert len(tickers) > 0
    assert "PETR4" in tickers

    prices = svc.get_price_series("PETR4", interval="daily")
    assert not prices.get("is_empty")
    assert len(prices["df"]) > 0
    summary = prices["summary"]
    assert summary["last_close"] > 0
    assert summary["min_price"] <= summary["max_price"]


def test_update_service(md):
    svc = UpdateService(market_data=md, config=md.config)
    overview = svc.get_system_overview()
    counts = overview.get("counts", {})
    assert counts.get("companies", 0) > 0
    assert counts.get("financial_statements", 0) > 0
    assert counts.get("prices", 0) > 0
