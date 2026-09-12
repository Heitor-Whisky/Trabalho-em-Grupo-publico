"""Unit tests for data validation rules and sanity checkers."""

import polars as pl
import pytest

from marketdata.validation.financials import validate_balance_sheet_equation
from marketdata.validation.prices import validate_prices_dataframe


def test_price_validation_rules():
    # 1. Clean data: should pass with zero violations
    clean_data = [
        {
            "date": "2023-01-02",
            "ticker": "PETR4",
            "market_type_code": "010",
            "open": 20.0,
            "high": 25.0,
            "low": 19.0,
            "close_raw": 22.0,
            "volume": 1000.0,
            "quantity": 50,
        }
    ]
    report_clean = validate_prices_dataframe(pl.DataFrame(clean_data))
    assert report_clean.is_valid()
    assert report_clean.negative_prices == 0
    assert report_clean.invalid_high_low == 0

    # 2. Corrupt data with anomalies
    bad_data = [
        # Negative price
        {
            "date": "2023-01-02",
            "ticker": "PETR4",
            "market_type_code": "010",
            "open": -10.0,
            "high": 25.0,
            "low": 19.0,
            "close_raw": 22.0,
            "volume": 1000.0,
            "quantity": 50,
        },
        # low > high
        {
            "date": "2023-01-03",
            "ticker": "VALE3",
            "market_type_code": "010",
            "open": 30.0,
            "high": 20.0,
            "low": 35.0,
            "close_raw": 25.0,
            "volume": 1000.0,
            "quantity": 50,
        },
        # Duplicate key
        {
            "date": "2023-01-03",
            "ticker": "VALE3",
            "market_type_code": "010",
            "open": 30.0,
            "high": 35.0,
            "low": 20.0,
            "close_raw": 25.0,
            "volume": 1000.0,
            "quantity": 50,
        },
    ]
    report_bad = validate_prices_dataframe(pl.DataFrame(bad_data))
    assert not report_bad.is_valid()
    assert report_bad.negative_prices == 1
    assert report_bad.invalid_high_low == 1
    assert report_bad.duplicate_keys == 1


def test_balance_sheet_equation_validation():
    # 1. Balanced sheet
    balanced = [
        {
            "company_id": "BR_CVM_009512",
            "ticker": "PETR4",
            "reference_date": "2023-12-31",
            "total_assets": 1000.0,
            "current_liabilities": 300.0,
            "non_current_liabilities": 200.0,
            "equity": 500.0,
            "total_liabilities_and_equity": 1000.0,
        }
    ]
    report_b = validate_balance_sheet_equation(pl.DataFrame(balanced))
    assert report_b.is_valid()
    assert report_b.balanced_periods == 1
    assert report_b.imbalanced_periods == 0

    # 2. Imbalanced sheet
    imbalanced = [
        {
            "company_id": "BR_CVM_009512",
            "ticker": "PETR4",
            "reference_date": "2023-12-31",
            "total_assets": 1000.0,
            "current_liabilities": 300.0,
            "non_current_liabilities": 200.0,
            "equity": 100.0,  # Sum = 600 != 1000
            "total_liabilities_and_equity": 600.0,
        }
    ]
    report_imb = validate_balance_sheet_equation(pl.DataFrame(imbalanced))
    assert not report_imb.is_valid()
    assert report_imb.imbalanced_periods == 1
    assert len(report_imb.imbalance_details) == 1
