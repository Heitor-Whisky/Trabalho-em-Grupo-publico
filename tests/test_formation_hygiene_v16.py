"""v16, phase 2 (formation hygiene): one B3 symbol, one predecessor count, the reading of inputs.signal_reference_series by the
formation (synthetic formation with factors, capitalization and a B3 correction) and its guard against a symbol in two files."""
import json
from datetime import date, timedelta

import numpy as np
import pandas as pd
import polars as pl
import pytest

from marketdata.services import estimation_preparation as ep
from marketdata.services import formation_panel as fp
from marketdata.services import market_signals as ms
from marketdata.utils.identifiers import b3_symbol, b3_symbol_expr
from marketdata.utils.paths import portable
from tests.test_formation_panel import correction_frame, panel, prices


def test_b3_symbol_scalar_and_expression_agree():
    symbols = ["AAA3.SA", "BBB11.SA", "CCC3.B3", "^BVSP", None, "SA.SA"]
    assert [b3_symbol(s) for s in symbols] == ["AAA3.B3", "BBB11.B3", None, None, None, "SA.B3"]
    out = pl.DataFrame({"provider_symbol": symbols}).select(b3_symbol_expr())["provider_symbol"].to_list()
    assert out == [b3_symbol(s) for s in symbols]


def frame():
    d = pd.DataFrame({"company_id": ["S"] * 3 + ["P"] * 3 + ["X"] * 2,
                      "signal_date": pd.to_datetime(["2020-03-31", "2020-06-30", "2020-09-30", "2019-12-31", "2020-03-31", "2020-06-30",
                                                     "2020-03-31", "2020-06-30"])})
    return d, pd.Series(True, index=d.index)


def test_one_predecessor_count_behind_maturity_and_prior_count():
    d, pool = frame()
    pairs = [{"company_id": "S", "predecessor": "P"}]
    # Distinct dates of S and P before each S row: 2019-12-31 | 2020-03-31 | 2020-06-30 -> 1, 2, 3.
    assert ep.prior_eligible_formations(d, pool, pairs)[d.company_id.eq("S")].tolist() == [1, 2, 3]
    assert ep.prior_eligible_formations(d, pool)[d.company_id.eq("S")].tolist() == [0, 1, 2]
    mature = ep._prior_count(d, pool, pool).ge(2)
    via = ep.predecessor_maturity(d, pool, mature, 2, pairs)
    # Only rows not already mature on their own count: S 2020-06-30 (1 own, 2 with P); S 2020-09-30 is mature by itself.
    assert via[d.company_id.eq("S")].tolist() == [False, True, False] and not via[~d.company_id.eq("S")].any()
    with pytest.raises(ValueError, match="ausente do painel"):
        ep.predecessor_maturity(d, pool, mature, 2, [{"company_id": "S", "predecessor": "Z"}])
    with pytest.raises(ValueError, match="par repetido"):
        ep.predecessor_maturity(d, pool, mature, 2, pairs * 2)


def days(start, end):
    return [start + timedelta(n) for n in range((end - start).days + 1) if (start + timedelta(n)).weekday() < 5]


def b3_series(symbol, closes):
    """Daily B3 bars from the formation fixture's calendar, one close per month (constant within the month)."""
    rows = [{"provider_symbol": symbol, "date": d, "adjusted_close": closes[d.month], "volume": 10.0, "adjustment_segment": 3}
            for d in days(date(2022, 3, 25), date(2022, 12, 30)) if d.month in closes]
    return pl.DataFrame(rows, schema={"provider_symbol": pl.String, "date": pl.Date, "adjusted_close": pl.Float64, "volume": pl.Int64,
                                      "adjustment_segment": pl.Int32})


def synthetic(tmp_path, reference_files, event=True):
    tmp_path.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(3)
    f = pl.DataFrame([{"Date": d.isoformat(), "Rm_minus_Rf": float(rng.normal(0, 0.01)), "SMB": 0.0, "HML": 0.0, "Risk_Free": 0.0002}
                      for d in days(date(2021, 1, 1), date(2023, 3, 31))])
    f.write_csv(tmp_path / "fatores.csv")
    pl.DataFrame([{"company_id": c, "ano_mes": "2022-03", "d": date(2022, 3, 31), "finalidade": "mensal", "me_documental": 1e9} for c in "ABC"]
                 ).write_parquet(tmp_path / "cap.parquet")
    panel().write_parquet(tmp_path / "painel.parquet")
    prices().write_parquet(tmp_path / "precos.parquet")
    correction_frame(correction_type="b3_series").write_csv(tmp_path / "correcoes.csv")
    for name, series in reference_files.items():
        series.write_parquet(tmp_path / name)
    cfg = {"output": "saida", "formation_start": "2022-03-31", "formation_end": "2022-06-30", "maximum_statement_age_days": 365,
           "minimum_symbols_per_day": 2, "market_signals": {"event_corrections": {}} if event else {},
           "inputs": {"panel": "painel.parquet", "prices": "precos.parquet", "return_corrections": "correcoes.csv", "market_factors": "fatores.csv",
                      "market_capitalization": "cap.parquet", "signal_reference_series": list(reference_files)}}
    (tmp_path / "formacao.json").write_text(json.dumps(cfg), encoding="utf8")
    return tmp_path / "formacao.json"


def spy(monkeypatch):
    seen = {}
    real = ms.add_market_signals

    def wrapper(*args, **kwargs):
        seen["reference"] = kwargs.get("reference")
        return real(*args, **kwargs)
    monkeypatch.setattr(ms, "add_market_signals", wrapper)
    return seen


def test_formation_reads_every_reference_file_into_the_signals(tmp_path, monkeypatch):
    seen = spy(monkeypatch)
    a, b = b3_series("AAA3.B3", {4: 20.0, 5: 22.0, 6: 25.0}), b3_series("BBB3.B3", {4: 5.0, 5: 5.0, 6: 5.0})
    summary = fp.execute(synthetic(tmp_path, {"ref_a.parquet": a, "ref_b.parquet": b}))
    ref = seen["reference"]
    assert ref.columns == fp.REFERENCE_COLUMNS and ref.schema["adjustment_segment"] == pl.Int64 and ref.schema["volume"] == pl.Float64
    assert ref.height == a.height + b.height and sorted(ref["provider_symbol"].unique().to_list()) == ["AAA3.B3", "BBB3.B3"]
    recorded = summary["inputs"]
    assert {portable(tmp_path / n) for n in ["ref_a.parquet", "ref_b.parquet"]} <= set(recorded)
    out = pl.read_parquet(tmp_path / "saida" / "painel_formacao.parquet")
    assert set(ms.EVENT_COLUMNS) <= set(out.columns) and "beta_capm" in out.columns
    assert summary["market_signals"]["filled"]["market_value"] > 0
    # The corrected window (A, 2022-03-31: April-June 2022) reaches the 2022-06-30 series: with the B3 bars one month takes the B3
    # return and one leaves the regression; without the reference files both months leave it.
    june = lambda f: f.filter((pl.col("company_id") == "A") & (pl.col("formation_date") == date(2022, 6, 30))).row(0, named=True)
    assert (june(out)["beta_months_replaced"], june(out)["beta_months_excluded"], june(out)["beta_months"]) == (1, 1, 1)
    cfg_path = synthetic(tmp_path / "sem", {})
    cfg = json.loads(cfg_path.read_text("utf8"))
    del cfg["inputs"]["signal_reference_series"]
    cfg_path.write_text(json.dumps(cfg), encoding="utf8")
    fp.execute(cfg_path)
    without = june(pl.read_parquet(tmp_path / "sem" / "saida" / "painel_formacao.parquet"))
    assert (without["beta_months_replaced"], without["beta_months_excluded"], without["beta_months"]) == (0, 2, 0)


def test_reference_files_without_event_corrections_are_not_read(tmp_path, monkeypatch):
    seen = spy(monkeypatch)
    fp.execute(synthetic(tmp_path, {"ref_a.parquet": b3_series("AAA3.B3", {4: 20.0})}, event=False))
    assert seen["reference"] is None


def test_a_symbol_in_two_reference_files_or_a_repeated_bar_fails(tmp_path):
    a = b3_series("AAA3.B3", {4: 20.0, 5: 22.0})
    with pytest.raises(ValueError, match="AAA3.B3 está em dois arquivos"):
        fp.execute(synthetic(tmp_path / "dois", {"ref_a.parquet": a, "ref_a2.parquet": a.filter(pl.col("date").dt.month() == 5)}))
    with pytest.raises(ValueError, match="barra repetida"):
        fp.load_signal_reference_series([*_write(tmp_path, {"rep.parquet": pl.concat([a, a.head(1)])})])


def _write(tmp_path, files):
    tmp_path.mkdir(parents=True, exist_ok=True)
    for name, f in files.items():
        f.write_parquet(tmp_path / name)
        yield tmp_path / name
