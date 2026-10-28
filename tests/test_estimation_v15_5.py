"""v15.5 estimation (data/audits/estimacao_v15_5_20261028/estimar_v15_5.py): Student p-values and the R² of the date effects."""
import importlib.util
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "data/audits/estimacao_v15_5_20261028/estimar_v15_5.py"


@pytest.fixture(scope="module")
def module():
    previous = Path.cwd()
    os.chdir(SCRIPT.parents[3])  # the chain of estimation scripts resolves its files from the repository root
    try:
        spec = importlib.util.spec_from_file_location("estimar_v15_5_teste", SCRIPT)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    finally:
        os.chdir(previous)
    return m


@pytest.mark.parametrize("t, df, expected", [(2.570582, 5, 0.05), (2.228139, 10, 0.05), (1.959964, 10**7, 0.05), (2.0, 10, 0.073388),
                                             (3.0, 30, 0.005390), (0.5, 20, 0.622532), (2.0, 57, 0.050273), (-2.0, 10, 0.073388), (0.0, 20, 1.0)])
def test_student_p_matches_the_tables(module, t, df, expected):
    """Critical values of the t tables and tails computed by Simpson integration of the t density."""
    assert module.student_p(t, df) == pytest.approx(expected, abs=2e-6)


def test_student_p_is_above_the_normal_with_few_groups(module):
    normal = 2 * (1 - 0.5 * (1 + math.erf(1.98 / math.sqrt(2))))
    assert module.student_p(1.98, 57) > 0.05 > normal  # with 58 dates, t = 1.98 is not significant at 5%; under the normal it is
    assert np.isnan(module.student_p(np.nan, 10)) and np.isnan(module.student_p(1.0, 0))


def test_in_sample_adds_student_p_and_the_date_effects_r2(module):
    rng = np.random.default_rng(3)
    rows = [(f"C{c:02d}", pd.Timestamp("2015-03-31") + pd.offsets.QuarterEnd(t)) for c in range(30) for t in range(12)]
    d = pd.DataFrame(rows, columns=["company_id", "formation_date"])
    shock = d.groupby("formation_date").ngroup().map(dict(enumerate(rng.normal(0, 3, 12))))
    d["x1"], d["x2"] = rng.normal(size=len(d)), rng.normal(size=len(d))
    d["y"] = 0.3 * d.x1 + shock + rng.normal(size=len(d))
    out = pd.DataFrame(module.in_sample(d, "y", ["x1", "x2"]))
    ols = out[out.modelo == "mqo_efeito_data"].iloc[0]
    fe = out[out.modelo == "efeitos_fixos_companhia_data"].iloc[0]
    fm = out[out.modelo == "fama_macbeth"].iloc[0]
    resid = d.y - d.groupby("formation_date").y.transform("mean")
    assert ols.r2_tipo == "total" and fe.r2_tipo == "within" and ols.r2_datas == pytest.approx(1 - (resid ** 2).sum() / ((d.y - d.y.mean()) ** 2).sum())
    assert ols.r2_incremental == pytest.approx(ols.r2 - ols.r2_datas) and ols.r2_incremental > 0
    assert ols.p_duplo_t == pytest.approx(module.student_p(ols.t_duplo, 11)) and ols.p_t == pytest.approx(module.student_p(ols.t, 29))
    assert fm.p_t == pytest.approx(module.student_p(fm.t, fm.datas - 1))
