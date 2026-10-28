"""v15.5 (review of 28/10/2026, modules without tests): the identifiers behind company_id and the basic ratios of analytics.metrics."""
import polars as pl
import pytest

from marketdata.analytics.metrics import calculate_financial_ratios
from marketdata.utils.identifiers import (build_company_id, build_security_id, clean_cnpj, clean_cvm_code, extract_share_class,
                                          format_cnpj)


def test_company_and_security_identifiers():
    assert clean_cvm_code(" 14176 ") == "014176" and build_company_id("14176") == "BR_CVM_014176"
    assert build_company_id(None, "61.695.227/0001-93") == "BR_CNPJ_61695227000193" and build_company_id(None, None) == "UNKNOWN_COMPANY"
    assert clean_cnpj("1.234/0001-9") == "00000123400019"  # digits only, zero-padded to 14
    assert clean_cnpj("61695227000193") == "61695227000193" and len(clean_cnpj("123")) == 14 and clean_cnpj("abc") == ""
    assert format_cnpj("61695227000193") == "61.695.227/0001-93"
    assert build_security_id("elpl3", "brelplacnor1") == "ISIN_BRELPLACNOR1" and build_security_id("elpl3") == "B3_ELPL3"


@pytest.mark.parametrize("ticker, spec, expected", [("PETR3", None, "ON"), ("PETR4", None, "PN"), ("CLSC6", None, "PNB"), ("ELPL5", None, "PNA"),
                                                    ("TAEE11", None, "UNT"), ("AAPL34", None, "BDR"), ("XPTO", None, "OTHER"),
                                                    ("CMIG4", "ON", "ON"), ("ABCD3", "PNA", "PNA"), ("SANB11", "UNIT", "UNT")])
def test_share_class_from_the_specification_or_the_ticker(ticker, spec, expected):
    assert extract_share_class(ticker, spec) == expected


def test_ratios_divide_safely_and_never_invent_values():
    df = pl.DataFrame({"revenue": [100.0, 0.0, None], "gross_profit": [40.0, 5.0, 1.0], "ebit": [20.0, 1.0, None], "net_income": [10.0, 1.0, 2.0],
                       "equity": [50.0, -10.0, 0.0], "total_assets": [200.0, 100.0, None], "invested_capital": [100.0, 0.0, 50.0],
                       "gross_debt": [30.0, 10.0, 5.0], "net_debt": [20.0, 5.0, 1.0]})
    out = calculate_financial_ratios(df)
    assert out["gross_margin"].to_list() == [0.4, None, None]  # zero or missing revenue: no margin
    assert out["roa"].to_list() == [0.05, 0.01, None] and out["roe"].to_list()[:2] == [0.2, -0.1] and out["roe"][2] is None
    assert out["roic"].to_list()[0] == pytest.approx(20 * 0.66 / 100) and out["roic"][1] is None  # non-positive invested capital
    assert calculate_financial_ratios(pl.DataFrame()).is_empty()
