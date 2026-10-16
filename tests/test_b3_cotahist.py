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


def detail(ticker="PETR4", date="20230102", market="010", fatcot="0000001", prazot="   ", datven="99991231", dismes="100", close=2292):
    """One 245-character COTAHIST detail record (TIPREG 01) with the layout positions of the B3 manual."""
    line = ("01" + date + "02" + ticker.ljust(12) + market + "PETROBRAS".ljust(12) + "PN      N2".ljust(10) + prazot + "R$".ljust(4)
            + "0000000002340" + "0000000002348" + "0000000002280" + "0000000002300" + f"{close:013d}" + "0000000002291" + "0000000002292"
            + "12345" + "000000000000001000" + "000000000181137858" + "0000000000000" + "0" + datven + fatcot + "0000000000000"
            + "BRPETRACNPR6" + dismes)
    assert len(line) == 245
    return line + "\n"


def test_cotahist_vectorized_fields_filters_and_line_numbers():
    parser = CotahistParser()
    lines = ["00HEADER\n", detail(), detail("VALE3", market="070", prazot="030", datven="20230317", fatcot="0000100", dismes="   "), "99TRAILER\n"]
    df = parser.parse_lines(lines)
    assert df["source_line"].to_list() == [2, 3] and df["market_type"].to_list() == ["VISTA", "OPCOES_COMPRA"]
    petr, vale = df.to_dicts()
    assert petr["term_days"] is None and petr["expiration_date"] is None and petr["dist_number"] == 100 and petr["close_per_unit"] == 22.92
    assert vale["term_days"] == 30 and vale["expiration_date"] == "2023-03-17" and vale["quote_factor"] == 100 and vale["dist_number"] == 0
    assert vale["close_per_unit"] == 22.92 / 100 and petr["volume"] == 1811378.58 and petr["trades_count"] == 12345
    assert parser.parse_lines(lines, tickers={"VALE3"})["ticker"].to_list() == ["VALE3"]
    assert parser.parse_lines(lines, market_types={"010"})["ticker"].to_list() == ["PETR4"]
    assert parser.parse_lines(lines, tickers={"XXXX3"}).is_empty() and parser.parse_lines(["00HEADER\n"]).is_empty()


def test_cotahist_rejects_bad_length_and_quote_factor():
    parser = CotahistParser()
    with pytest.raises(ValueError, match="245"):
        parser.parse_lines([detail()[:-5] + "\n"])
    with pytest.raises(ValueError, match="FATCOT"):
        parser.parse_lines([detail(fatcot="0000000")])
    with pytest.raises(Exception):
        parser.parse_lines([detail(date="20231399")])
