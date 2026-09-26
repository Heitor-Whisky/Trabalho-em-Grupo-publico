"""Economic invariants and boundary tests for historical adjustments."""
import io
import zipfile
import pandas as pd
import polars as pl
import pytest

from marketdata.analytics.price_adjustments import adjust_prices
from marketdata.services.export_service import ExportService
from marketdata.services.market_service import resample_prices


def prices():
    return pl.DataFrame({"security_id": ["ISIN_TEST"] * 4, "ticker": ["TEST3"] * 4,
                         "date": ["2023-01-02", "2023-01-03", "2023-01-04", "2023-01-05"],
                         "open": [100., 50., 45., 46.], "high": [100., 50., 45., 46.],
                         "low": [100., 50., 45., 46.], "close_raw": [100., 50., 45., 46.],
                         "quantity": [10, 20, 20, 20], "volume": [1000., 1000., 900., 920.]})


def event(kind="SPLIT", ex="2023-01-03", factor=2., cash=None, payment=None):
    return {"security_id": "ISIN_TEST", "ticker": "TEST3", "ex_date": ex,
            "event_type": kind, "adjustment_factor": factor, "cash_value": cash,
            "payment_date": payment, "source_reference": "https://example.org/official-notice"}


def test_split_ex_date_and_raw_invariance():
    raw = prices()
    result = adjust_prices(raw, pl.DataFrame([event()]), "split_adjusted")
    assert result["close_adjusted"].to_list() == [50., 50., 45., 46.]
    assert result["quantity_adjusted"].to_list() == [20., 20., 20., 20.]
    assert result.select(raw.columns).drop("price_basis", strict=False).equals(raw)


def test_cash_and_split_accumulate_backward():
    events = pl.DataFrame([event(), event("DIVIDEND", "2023-01-04", None, 5.)])
    result = adjust_prices(prices(), events, "cash_adjusted")
    assert result["close_adjusted"].to_list() == [45., 45., 45., 46.]
    assert result["adjustment_factor"].to_list() == [.45, .9, 1., 1.]
    assert result["volume"].to_list() == prices()["volume"].to_list()


def test_same_day_installments_are_added_not_multiplied():
    events = pl.DataFrame([event("DIVIDEND", "2023-01-03", None, 3., "2023-02-01"),
                           event("DIVIDEND", "2023-01-03", None, 2., "2023-03-01")])
    assert adjust_prices(prices(), events, "cash_adjusted")["close_adjusted"][0] == 95.


def test_cash_uses_per_share_price_when_quoted_per_lot():
    raw = prices().with_columns(pl.lit(100).alias("quote_factor"),
                               *(pl.col(c) * 100 for c in ["open", "high", "low", "close_raw"]))
    result = adjust_prices(raw, pl.DataFrame([event("DIVIDEND", "2023-01-03", None, 5.)]), "cash_adjusted")
    assert result["close_adjusted"][0] == pytest.approx(95.)
    assert result["close_adjusted"][1] == 50.
    assert result["adjustment_factor"][0] == pytest.approx(.0095)


def test_anchor_excludes_future_events_and_stable_on_crop():
    raw = prices().head(2)
    events = pl.DataFrame([event(), event("DIVIDEND", "2023-01-04", None, 5.)])
    result = adjust_prices(raw, events, "cash_adjusted", "2023-01-03")
    assert result["close_adjusted"].to_list() == [50., 50.]


@pytest.mark.parametrize("factor", [float("nan"), float("inf"), 0., -1.])
def test_invalid_factors_rejected(factor):
    with pytest.raises(ValueError):
        adjust_prices(prices(), pl.DataFrame([event(factor=factor)]), "split_adjusted")


def test_reverse_split_and_bonus():
    result = adjust_prices(prices(), pl.DataFrame([event("REVERSE_SPLIT", factor=.1),
                          event("BONUS", "2023-01-04", 1.1)]), "split_adjusted")
    assert result["close_adjusted"][0] == pytest.approx(100 / .1 / 1.1)


def test_missing_events_are_not_advertised_as_adjusted():
    result = adjust_prices(prices(), pl.DataFrame(), "cash_adjusted")
    assert result["close_adjusted"].null_count() == 4
    assert result["adjustment_coverage"].unique().to_list() == ["no_registered_events"]


def test_other_security_events_do_not_leak():
    other = event()
    other["security_id"] = "OTHER"
    assert adjust_prices(prices(), pl.DataFrame([other]), "split_adjusted")["close_adjusted"].null_count() == 4


@pytest.mark.parametrize("events", [[event(), event()], [event("SUBSCRIPTION")],
                                   [event("DIVIDEND", cash=200.)]])
def test_ambiguous_unsupported_and_invalid_cash_rejected(events):
    with pytest.raises(ValueError):
        adjust_prices(prices(), pl.DataFrame(events), "cash_adjusted")


def test_adjust_before_resample():
    result = adjust_prices(prices(), pl.DataFrame([event()]), "split_adjusted")
    weekly = resample_prices(result.to_pandas(), "weekly")
    assert weekly.iloc[0]["high_adjusted"] == 50.
    assert weekly.iloc[0]["high"] == 100.
    assert weekly.iloc[0]["close_adjusted"] == 46.


def test_api_export_and_market_service_agree(md):
    from marketdata.services.market_service import MarketService

    raw = prices().with_columns(pl.lit("010").alias("market_type_code"))
    raw.write_parquet(md.config.storage.silver_dir / "prices_daily.parquet")
    pl.DataFrame([event(), event("DIVIDEND", "2023-01-04", None, 5.)]).write_parquet(
        md.config.storage.silver_dir / "corporate_actions.parquet")
    api = md.prices("TEST3", start="2023-01-03", end="2023-01-05", price_basis="cash_adjusted").data
    assert api["close_adjusted"].to_list() == [45., 45., 46.]
    export = ExportService(market_data=md).export_prices_panel(["TEST3"], "2023-01-03", "2023-01-05", price_basis="cash_adjusted")
    assert export["close_adjusted"].to_list() == api["close_adjusted"].to_list()
    assert export["return_daily"].to_list() == [None, 0., pytest.approx(46 / 45 - 1)]
    series = MarketService(md).get_price_series("TEST3", price_basis="cash_adjusted")
    assert series["summary"]["period_return_pct"] == pytest.approx((46 / 45 - 1) * 100)
    assert series["export_df"]["close_raw"].to_list() == [100., 50., 45., 46.]


@pytest.mark.parametrize("fmt", ["CSV brasileiro", "Parquet"])
def test_export_tables_keep_separate_schema(fmt):
    payload, ext = ExportService.build_table_files({"DRE": pd.DataFrame({"account": ["3.01"], "value": [1.5]}),
                                                   "Cotacoes": prices().to_pandas()}, fmt)
    assert ext == "zip"
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        assert len(archive.namelist()) == 2
        if fmt == "Parquet":
            frame = pd.read_parquet(io.BytesIO(archive.read("DRE.parquet")))
            assert frame.columns.to_list() == ["account", "value"]
        else:
            assert "1,5" in archive.read("DRE.csv").decode("utf-8-sig")
