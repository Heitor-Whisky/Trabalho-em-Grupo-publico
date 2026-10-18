"""v12 market signals of the formation (marketdata.services.market_signals): momentum 12-1, betas, market value, factor-adjusted returns."""
from datetime import date, timedelta

import numpy as np
import polars as pl
import pytest

from marketdata.services import market_signals as ms


def days(start, end):
    d, out = start, []
    while d <= end:
        if d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


CAL = days(date(2015, 1, 1), date(2021, 12, 31))


def factors(path, mkt=None, last=date(2021, 12, 31)):
    rows = []
    rng = np.random.default_rng(7)
    for d in CAL:
        if d > last:
            break
        m = mkt(d) if mkt else float(rng.normal(0, 0.01))
        rows.append({"": len(rows) + 1, "Date": d.isoformat(), "Rm_minus_Rf": m, "SMB": float(rng.normal(0, 0.005)), "HML": float(rng.normal(0, 0.005)),
                     "WML": 0.0, "IML": 0.0, "Risk_Free": 0.0002})
    pl.DataFrame(rows).write_csv(path)
    return ms.load_factors(path)


def prices_from(f, beta, symbol="AAAA3.SA", segment_break=None, start=date(2015, 1, 1)):
    """Daily prices whose excess return is beta x market factor exactly (no idiosyncratic noise)."""
    p, rows = 10.0, []
    for r in f.filter(pl.col("date") >= start).iter_rows(named=True):
        p *= 1 + r["Risk_Free"] + beta * r["Rm_minus_Rf"]
        rows.append({"provider_symbol": symbol, "date": r["date"], "adjusted_close": p, "close": p, "volume": 100.0,
                     "adjustment_segment": 1 if segment_break and r["date"] >= segment_break else 0})
    return pl.DataFrame(rows)


def formation(fd, symbol="AAAA3.SA", start="2015-01-02", entry=None, exit=None, ret=0.05):
    return pl.DataFrame([{"company_id": "A", "formation_date": fd, "provider_symbol": symbol, "occurrence_start": start,
                          "entry_3m": entry, "exit_3m": exit, "return_yahoo_adj_3m": ret}],
                        schema={"company_id": pl.String, "formation_date": pl.Date, "provider_symbol": pl.String, "occurrence_start": pl.String,
                                "entry_3m": pl.Date, "exit_3m": pl.Date, "return_yahoo_adj_3m": pl.Float64})


CAP = pl.DataFrame([{"company_id": "A", "ano_mes": "2020-06", "d": date(2020, 6, 30), "finalidade": "mensal", "me_documental": 1.5e9},
                    {"company_id": "A", "ano_mes": "2020-06", "d": date(2020, 6, 30), "finalidade": "dezembro_formacao", "me_documental": 9.9e9}])


def test_beta_recovers_the_true_beta_and_momentum_skips_the_formation_month(tmp_path):
    f = factors(tmp_path / "f.csv")
    p = prices_from(f, beta=1.3)
    fd = date(2020, 6, 30)
    out = ms.add_market_signals(formation(fd, entry=date(2020, 7, 1), exit=date(2020, 9, 30)), p, f, CAP).row(0, named=True)
    assert out["beta_capm"] == pytest.approx(1.3, abs=0.02) and out["beta_ff3_mkt"] == pytest.approx(1.3, abs=0.02)
    assert out["beta_months"] == 60
    month_end = lambda y, m: p.filter((pl.col("date").dt.year() == y) & (pl.col("date").dt.month() == m))["adjusted_close"][-1]
    assert out["mom_12_1"] == pytest.approx(month_end(2020, 5) / month_end(2019, 6) - 1)
    assert out["mom_end_date"] == date(2020, 5, 29) and out["mom_start_date"] == date(2019, 6, 28)
    assert out["market_value"] == 1.5e9 and out["market_value_date"] == date(2020, 6, 30)


def test_factor_adjusted_return_over_the_window(tmp_path):
    f = factors(tmp_path / "f.csv")
    p = prices_from(f, beta=1.0)
    entry, exit = date(2020, 7, 1), date(2020, 9, 30)
    out = ms.add_market_signals(formation(date(2020, 6, 30), entry=entry, exit=exit, ret=0.10), p, f, CAP).row(0, named=True)
    w = f.filter((pl.col("date") > entry) & (pl.col("date") <= exit))
    rf = float(np.prod(1 + w["Risk_Free"].to_numpy()) - 1)
    mkt = float(np.prod(1 + (w["Rm_minus_Rf"] + w["Risk_Free"]).to_numpy()) - 1) - rf
    assert out["factor_rf_3m"] == pytest.approx(rf) and out["factor_mkt_3m"] == pytest.approx(mkt)
    assert out["ret_capm_3m"] == pytest.approx(0.10 - rf - out["beta_capm"] * mkt)
    assert out["factor_status_3m"] == "ok"


def test_missing_values_have_a_cause(tmp_path):
    f = factors(tmp_path / "f.csv", last=date(2020, 8, 31))
    p = prices_from(f, beta=1.0)
    late = ms.add_market_signals(formation(date(2020, 6, 30), entry=date(2020, 7, 1), exit=date(2020, 9, 30)), p, f, CAP).row(0, named=True)
    assert late["ret_capm_3m"] is None and late["factor_status_3m"] == "nefin_sem_cobertura"
    short = ms.add_market_signals(formation(date(2020, 6, 30), start="2019-01-02", entry=date(2020, 7, 1), exit=date(2020, 8, 31)), p, f, CAP).row(0, named=True)
    assert short["beta_months"] == 16  # 02/2019 (previous bar 31/01/2019) to 05/2020 and short["beta_capm"] is None and short["factor_status_3m"] == "sem_beta"
    assert short["mom_12_1"] is not None  # 06/2019 is after the occurrence start
    none = ms.add_market_signals(formation(date(2020, 6, 30), ret=None), p, f, CAP).row(0, named=True)
    assert none["factor_status_3m"] == "sem_retorno" and none["market_value"] == 1.5e9


def test_adjustment_break_and_other_issuer_history_are_not_used(tmp_path):
    f = factors(tmp_path / "f.csv")
    p = prices_from(f, beta=1.0, segment_break=date(2020, 1, 15))
    out = ms.add_market_signals(formation(date(2020, 6, 30), entry=date(2020, 7, 1), exit=date(2020, 9, 30)), p, f, CAP).row(0, named=True)
    assert out["mom_12_1"] is None  # 06/2019 and 05/2020 in different segments
    assert out["beta_months"] == 59  # the month across the break is dropped
    late_listing = ms.add_market_signals(formation(date(2020, 6, 30), start="2019-07-01"), prices_from(f, 1.0), f, CAP).row(0, named=True)
    assert late_listing["mom_12_1"] is None and late_listing["beta_months"] == 10


def test_market_value_must_be_known_at_formation_and_rows_unchanged(tmp_path):
    f = factors(tmp_path / "f.csv")
    bad = CAP.with_columns(pl.lit(date(2020, 7, 1)).alias("d"))
    with pytest.raises(ValueError, match="depois da formação"):
        ms.add_market_signals(formation(date(2020, 6, 30)), prices_from(f, 1.0), f, bad)
    with pytest.raises(ValueError, match="já existem"):
        ms.add_market_signals(formation(date(2020, 6, 30)).with_columns(pl.lit(1.0).alias("beta_capm")), prices_from(f, 1.0), f, CAP)


def test_b3_trades_prove_the_monthly_bars_only_with_signal_b3_trades(tmp_path):
    """v13: provider volume rounded to zero (later reverse splits) leaves the monthly series empty; a B3 trade proves the bar."""
    f = factors(tmp_path / "f.csv")
    p = prices_from(f, beta=1.2).with_columns(pl.lit(0.0).alias("volume"))
    fd = date(2020, 6, 30)
    row = formation(fd, entry=date(2020, 7, 1), exit=date(2020, 9, 30))
    off = ms.add_market_signals(row, p, f, CAP).row(0, named=True)
    assert off["mom_12_1"] is None and off["beta_months"] == 0
    trades = p.select("provider_symbol", "date")
    on = ms.add_market_signals(row, p, f, CAP, {"signal_b3_trades": True}, trades=trades).row(0, named=True)
    ref = ms.add_market_signals(row, prices_from(f, beta=1.2), f, CAP).row(0, named=True)
    assert on["mom_12_1"] == pytest.approx(ref["mom_12_1"]) and on["beta_months"] == 60 and on["beta_capm"] == pytest.approx(ref["beta_capm"])
    # a month whose only B3 trade is missing keeps no bar: the B3 does not invent trades
    sparse = trades.filter(~((pl.col("date").dt.year() == 2019) & (pl.col("date").dt.month() == 6)))
    gap = ms.add_market_signals(row, p, f, CAP, {"signal_b3_trades": True}, trades=sparse).row(0, named=True)
    assert gap["mom_12_1"] is None
    with pytest.raises(ValueError):
        ms.add_market_signals(row, p, f, CAP, {"signal_b3_trades": True})
