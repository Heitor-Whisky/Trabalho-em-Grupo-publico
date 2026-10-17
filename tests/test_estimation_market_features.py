"""v12: market features of the base (market_columns, transform ratio) read from the formation panel without accounting lineage."""
import copy

import numpy as np
import pandas as pd
import pytest

from marketdata.services.estimation_preparation import lineage_dependencies, prepare_frame
from marketdata.validation.research_gate import recompute_feature
from test_estimation_preparation import inputs  # noqa: F401 (fixture)


def with_market(d, cfg):
    d = d.copy()
    d["equity_total"] = 50.0
    d["market_value"] = [200.0, 0.0, np.nan, 400.0] * 2
    d["market_value_date"] = pd.to_datetime(d.knowledge_date)
    d["mom_12_1"] = 0.1
    d["mom_end_date"] = pd.to_datetime(d.knowledge_date)
    d["beta_capm"] = 1.2
    cfg = copy.deepcopy(cfg)
    cfg["market_columns"] = {"market_value": "market_value_date", "mom_12_1": "mom_end_date", "beta_capm": None}
    cfg["features"] = cfg["features"] + [
        dict(source="market_value", name="ln_me", transform="log_positive", required=False),
        dict(source="equity_total", name="bm", transform="ratio", denominator="market_value", required=False),
        dict(source="mom_12_1", name="mom", transform="percent", required=False),
        dict(source="beta_capm", name="beta", transform="identity", required=False)]
    return d, cfg


def test_market_features_need_no_lineage_and_use_their_own_dates(inputs):
    d, m, cfg = inputs
    d, cfg = with_market(d, cfg)
    meta = pd.concat([m, m.loc[m.variable.eq("assets")].assign(variable="equity_total", value=50.0)])
    audit, s, _ = prepare_frame(d, meta, cfg)
    assert len(s) == 8  # optional market features never remove rows
    first = audit.iloc[0]
    assert first.ln_me == pytest.approx(np.log(200)) and first.bm == pytest.approx(0.25) and first.mom == pytest.approx(10) and first.beta == 1.2
    assert bool(first.ln_me_known_at_signal) and bool(first.beta_known_at_signal) and not bool(first.ln_me_mixed_scope)
    assert np.isnan(audit.iloc[1].bm) and np.isnan(audit.iloc[1].ln_me)  # zero market value: no log, no ratio
    assert np.isnan(audit.iloc[2].ln_me) and not bool(audit.iloc[2].ln_me_known_at_signal)  # missing value is not known
    assert lineage_dependencies(cfg["features"][-3], cfg) == ["equity_total"]


def test_market_value_dated_after_the_signal_is_not_known(inputs):
    d, m, cfg = inputs
    d, cfg = with_market(d, cfg)
    d.loc[0, "market_value_date"] = pd.Timestamp(d.knowledge_date.iloc[0]) + pd.Timedelta(days=1)
    meta = pd.concat([m, m.loc[m.variable.eq("assets")].assign(variable="equity_total", value=50.0)])
    audit, _, _ = prepare_frame(d, meta, cfg)
    assert not bool(audit.iloc[0].ln_me_known_at_signal) and not bool(audit.iloc[0].bm_known_at_signal)
    assert bool(audit.iloc[3].ln_me_known_at_signal)


def test_research_gate_recomputes_the_ratio():
    frame = pd.DataFrame({"equity_total": [50.0, -10.0, 5.0], "market_value": [200.0, 100.0, 0.0]})
    out = recompute_feature(frame, dict(source="equity_total", name="bm", transform="ratio", denominator="market_value"))
    assert out.iloc[0] == pytest.approx(0.25) and out.iloc[1] == pytest.approx(-0.1) and np.isnan(out.iloc[2])
