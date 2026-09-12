"""Unit tests for B3 COTAHIST 245-byte fixed width parser."""

from pathlib import Path
import pytest

from marketdata.sources.b3.cotahist import CotahistParser


def test_cotahist_parsing(sample_cotahist_zip: Path):
    parser = CotahistParser()
    df = parser.parse(sample_cotahist_zip)

    assert len(df) == 3
    assert set(df["ticker"].to_list()) == {"PETR4", "VALE3", "ITUB4"}

    # Inspect PETR4 record
    petr4 = df.filter(df["ticker"] == "PETR4").to_dicts()[0]
    assert petr4["date"] == "2023-01-02"
    assert petr4["ticker"] == "PETR4"
    assert petr4["security_id"] == "B3_PETR4"
    assert petr4["market_type"] == "VISTA"
    assert petr4["open"] == 23.40
    assert petr4["high"] == 23.48
    assert petr4["low"] == 22.80
    assert petr4["close_raw"] == 22.92
    assert petr4["volume"] == 1811378585.0
    assert petr4["isin"] == "BRPETRACNPR6"
    assert petr4["quote_factor"] == 1
    assert petr4["source"] == "B3_COTAHIST"


def test_cotahist_ticker_filter(sample_cotahist_zip: Path):
    parser = CotahistParser()
    df = parser.parse(sample_cotahist_zip, tickers=["VALE3"])

    assert len(df) == 1
    row = df.to_dicts()[0]
    assert row["ticker"] == "VALE3"
    assert row["close_raw"] == 89.40
    assert row["isin"] == "BRVALEACNOR0"
