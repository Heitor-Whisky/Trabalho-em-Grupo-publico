"""Standard errors of the v15.3 estimation (data/audits/estimacao_v15_3_20261027/estimar_v15_3.py), on a small synthetic panel: the
company-clustered values of v11 stay exactly as they were, and the date-clustered and two-way ones follow their definitions."""
import importlib.util
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "data/audits/estimacao_v15_3_20261027/estimar_v15_3.py"


@pytest.fixture(scope="module")
def module():
    previous = Path.cwd()
    os.chdir(SCRIPT.parents[3])  # the chain of estimation scripts resolves its files from the repository root
    try:
        spec = importlib.util.spec_from_file_location("estimar_v15_3_teste", SCRIPT)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    finally:
        os.chdir(previous)
    return m


def _panel(companies=40, dates=12, seed=7):
    rng = np.random.default_rng(seed)
    rows = [(f"C{c:02d}", pd.Timestamp("2015-03-31") + pd.offsets.QuarterEnd(t)) for c in range(companies) for t in range(dates)]
    d = pd.DataFrame(rows, columns=["company_id", "formation_date"])
    shock_date = d.groupby("formation_date").ngroup().map(dict(enumerate(rng.normal(0, 3, dates))))
    shock_company = d.groupby("company_id").ngroup().map(dict(enumerate(rng.normal(0, 1, companies))))
    d["x1"], d["x2"] = rng.normal(size=len(d)) + 0.5 * shock_date / 3, rng.normal(size=len(d))
    d["y"] = 0.4 * d.x1 - 0.2 * d.x2 + shock_date + shock_company + rng.normal(size=len(d))
    return d


def test_company_values_are_those_of_v11(module):
    d = _panel()
    rows, largest = module.same_as_v11(d, "y", ["x1", "x2"])
    assert rows == 6 and largest < module.REL_TOL
    rows = pd.DataFrame(module.in_sample(d, "y", ["x1", "x2"]))
    panel = rows[rows.modelo != "fama_macbeth"]
    assert panel[["ep_data", "ep_duplo", "t_data", "t_duplo"]].notna().all().all()
    assert rows.loc[rows.modelo == "fama_macbeth", ["ep_data", "ep_duplo"]].isna().all().all()


@pytest.mark.parametrize("relative, accepted", [(1e-13, True), (1e-6, False)])
def test_same_as_v11_tolerates_rounding_noise_only(module, monkeypatch, relative, accepted):
    d = _panel()
    original = module.ORIGINAL_IN_SAMPLE

    def shifted(*args):
        rows = original(*args)
        rows[0]["ep"] *= 1 + relative
        return rows

    monkeypatch.setattr(module, "ORIGINAL_IN_SAMPLE", shifted)
    if accepted:
        assert module.same_as_v11(d, "y", ["x1", "x2"])[0] == 6
    else:
        with pytest.raises(SystemExit, match="difere do da v11"):
            module.same_as_v11(d, "y", ["x1", "x2"])

def test_cluster_cov_matches_cluster_se_of_v11(module):
    d = _panel()
    X = np.column_stack([np.ones(len(d)), d[["x1", "x2"]].to_numpy()])
    beta, resid = module.E.ols(d.y.to_numpy(), X)
    for groups in (d.company_id.to_numpy(), d.formation_date.to_numpy()):
        np.testing.assert_allclose(np.sqrt(np.diag(module.cluster_cov(X, resid, groups))), module.E.cluster_se(X, resid, groups), rtol=1e-10)


def test_two_way_is_the_company_one_when_each_row_is_its_own_date(module):
    d = _panel()
    d["formation_date"] = pd.Timestamp("2000-01-01") + pd.to_timedelta(np.arange(len(d)), unit="D")
    X = np.column_stack([np.ones(len(d)), d[["x1", "x2"]].to_numpy()])
    beta, resid = module.E.ols(d.y.to_numpy(), X)
    se_date, se_two, adjusted = module.two_way(X, resid, d.company_id.to_numpy(), d.formation_date.to_numpy(), slice(0, 3))
    np.testing.assert_allclose(se_two, module.E.cluster_se(X, resid, d.company_id.to_numpy()), rtol=1e-10)
    assert not adjusted.any()


def test_two_way_is_company_plus_date_minus_intersection(module):
    d = _panel()
    rows = pd.DataFrame(module.in_sample(d, "y", ["x1", "x2"]))
    x1 = rows[(rows.modelo == "mqo_efeito_data") & (rows.variavel == "x1")].iloc[0]
    dates = pd.get_dummies(d.formation_date, drop_first=True, dtype=float)
    X = np.column_stack([np.ones(len(d)), d[["x1", "x2"]].to_numpy(), dates.to_numpy()])
    beta, resid = module.E.ols(d.y.to_numpy(), X)
    pair = (d.company_id + "|" + d.formation_date.astype(str)).to_numpy()
    v = [module.cluster_cov(X, resid, g)[1, 1] for g in (d.company_id.to_numpy(), d.formation_date.to_numpy(), pair)]
    assert np.isclose(x1.ep_duplo ** 2, v[0] + v[1] - v[2]) and np.isclose(x1.ep_data ** 2, v[1])
    assert np.isclose(x1.t_duplo, x1.coef / x1.ep_duplo) and not x1.ep_duplo_ajustado
