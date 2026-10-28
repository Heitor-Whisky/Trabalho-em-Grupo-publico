"""v16, phase 3: the estimation module (marketdata.estimation). The tests of test_estimation_two_way_v15_3.py and test_estimation_v15_5.py
carried over to the module (those two stay, testing the preserved scripts the v15.3 and v15.5 deliveries cite), plus: the module against
the preserved scripts on a synthetic panel, the fixed-effects wild bootstrap, the paired comparison, the keyed comparator and a run of
``estimate`` end to end."""
import importlib.util
import json
import math
import os
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from marketdata.estimation import analyses, core, models
from marketdata.estimation.compare import compare_json, compare_tables
from marketdata.estimation.run import execute

ROOT = Path(__file__).resolve().parents[1]
TEST_START = pd.Timestamp("2017-03-31")


def _panel(companies=40, dates=12, seed=7):
    rng = np.random.default_rng(seed)
    rows = [(f"C{c:02d}", pd.Timestamp("2015-03-31") + pd.offsets.QuarterEnd(t)) for c in range(companies) for t in range(dates)]
    d = pd.DataFrame(rows, columns=["company_id", "formation_date"])
    shock_date = d.groupby("formation_date").ngroup().map(dict(enumerate(rng.normal(0, 3, dates))))
    shock_company = d.groupby("company_id").ngroup().map(dict(enumerate(rng.normal(0, 1, companies))))
    d["x1"], d["x2"] = rng.normal(size=len(d)) + 0.5 * shock_date / 3, rng.normal(size=len(d))
    d["x3"] = rng.normal(size=len(d))
    d["y"] = 0.4 * d.x1 - 0.2 * d.x2 + shock_date + shock_company + rng.normal(size=len(d))
    d["return_known_date"] = d.formation_date + pd.offsets.QuarterEnd(1)
    return d


# --- numerical core (from test_estimation_v15_5.py and test_estimation_two_way_v15_3.py) ---------------------------------------

@pytest.mark.parametrize("t, df, expected", [(2.570582, 5, 0.05), (2.228139, 10, 0.05), (1.959964, 10**7, 0.05), (2.0, 10, 0.073388),
                                             (3.0, 30, 0.005390), (0.5, 20, 0.622532), (2.0, 57, 0.050273), (-2.0, 10, 0.073388), (0.0, 20, 1.0)])
def test_student_p_matches_the_tables(t, df, expected):
    """Critical values of the t tables and tails computed by Simpson integration of the t density."""
    assert core.student_p(t, df) == pytest.approx(expected, abs=2e-6)


def test_student_p_is_above_the_normal_with_few_groups():
    normal = 2 * (1 - 0.5 * (1 + math.erf(1.98 / math.sqrt(2))))
    assert core.student_p(1.98, 57) > 0.05 > normal  # with 58 dates, t = 1.98 is not significant at 5%; under the normal it is
    assert np.isnan(core.student_p(np.nan, 10)) and np.isnan(core.student_p(1.0, 0))


def test_cluster_cov_matches_cluster_se():
    d = _panel()
    X = np.column_stack([np.ones(len(d)), d[["x1", "x2"]].to_numpy()])
    _, resid = core.ols(d.y.to_numpy(), X)
    for groups in (d.company_id.to_numpy(), d.formation_date.to_numpy()):
        np.testing.assert_allclose(np.sqrt(np.diag(core.cluster_cov(X, resid, groups))), core.cluster_se(X, resid, groups), rtol=1e-10)


def test_two_way_is_the_company_one_when_each_row_is_its_own_date():
    d = _panel()
    d["formation_date"] = pd.Timestamp("2000-01-01") + pd.to_timedelta(np.arange(len(d)), unit="D")
    X = np.column_stack([np.ones(len(d)), d[["x1", "x2"]].to_numpy()])
    _, resid = core.ols(d.y.to_numpy(), X)
    _, se_two, adjusted = core.two_way(X, resid, d.company_id.to_numpy(), d.formation_date.to_numpy(), slice(0, 3))
    np.testing.assert_allclose(se_two, core.cluster_se(X, resid, d.company_id.to_numpy()), rtol=1e-10)
    assert not adjusted.any()


def test_two_way_is_company_plus_date_minus_intersection():
    d = _panel()
    rows = pd.DataFrame(models.in_sample(d, "y", ["x1", "x2"]))
    x1 = rows[(rows.modelo == "mqo_efeito_data") & (rows.variavel == "x1")].iloc[0]
    dates = pd.get_dummies(d.formation_date, drop_first=True, dtype=float)
    X = np.column_stack([np.ones(len(d)), d[["x1", "x2"]].to_numpy(), dates.to_numpy()])
    _, resid = core.ols(d.y.to_numpy(), X)
    pair = (d.company_id + "|" + d.formation_date.astype(str)).to_numpy()
    v = [core.cluster_cov(X, resid, g)[1, 1] for g in (d.company_id.to_numpy(), d.formation_date.to_numpy(), pair)]
    assert np.isclose(x1.ep_duplo ** 2, v[0] + v[1] - v[2]) and np.isclose(x1.ep_data ** 2, v[1])
    assert np.isclose(x1.t_duplo, x1.coef / x1.ep_duplo) and not x1.ep_duplo_ajustado


def test_in_sample_adds_student_p_and_the_date_effects_r2():
    d = _panel(companies=30)
    out = pd.DataFrame(models.in_sample(d, "y", ["x1", "x2"]))
    ols = out[out.modelo == "mqo_efeito_data"].iloc[0]
    fe = out[out.modelo == "efeitos_fixos_companhia_data"].iloc[0]
    fm = out[out.modelo == "fama_macbeth"].iloc[0]
    resid = d.y - d.groupby("formation_date").y.transform("mean")
    assert ols.r2_tipo == "total" and fe.r2_tipo == "within" and ols.r2_datas == pytest.approx(1 - (resid ** 2).sum() / ((d.y - d.y.mean()) ** 2).sum())
    assert ols.r2_incremental == pytest.approx(ols.r2 - ols.r2_datas) and ols.r2_incremental > 0
    assert ols.p_duplo_t == pytest.approx(core.student_p(ols.t_duplo, 11)) and ols.p_t == pytest.approx(core.student_p(ols.t, 29))
    assert fm.p_t == pytest.approx(core.student_p(fm.t, fm.datas - 1))
    assert out.loc[out.modelo == "fama_macbeth", ["ep_data", "ep_duplo"]].isna().all().all()


# --- the module reproduces the preserved scripts ----------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def scripts():
    previous = Path.cwd()
    os.chdir(ROOT)  # the chain of estimation scripts resolves its files from the repository root
    try:
        spec = importlib.util.spec_from_file_location("estimar_v15_5_teste_modulo", ROOT / "data/audits/estimacao_v15_5_20261028/estimar_v15_5.py")
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    finally:
        os.chdir(previous)
    return m


def test_in_sample_and_out_of_sample_are_those_of_the_scripts(scripts):
    d = _panel()
    new, old = models.in_sample(d, "y", ["x1", "x2"]), scripts.in_sample(d, "y", ["x1", "x2"])
    assert [list(r) for r in new] == [list(r) for r in old]  # same keys in the same order (the column order of dentro_da_amostra.csv)
    for a, b in zip(new, old):
        for k, v in a.items():
            if isinstance(v, float):
                assert (math.isnan(v) and math.isnan(b[k])) or v == pytest.approx(b[k], rel=1e-9), k
            else:
                assert v == b[k], k
    scripts.E.TEST_START = TEST_START
    p_new = models.out_of_sample(d, "y", ["x1", "x2"], 4, TEST_START)
    p_old = scripts.E.out_of_sample(d, "y", ["x1", "x2"], 4)
    pd.testing.assert_frame_equal(p_new, p_old, rtol=1e-9)


def test_paired_comparison_reproduces_out_of_sample_for_the_larger_set():
    """The runtime check of comparar_mesma_amostra.py (v11): at minimum 0 the larger set of the pair is out_of_sample's."""
    d = _panel()
    ref = models.out_of_sample(d, "y", ["x1", "x2"], 0, TEST_START).sort_values(["formation_date", "company_id"]).reset_index(drop=True)
    p, checks = models.paired_oos(d, "y", 0, "so_teste", ["x1"], ["x1", "x2"], TEST_START)
    p = p.sort_values(["formation_date", "company_id"]).reset_index(drop=True)
    for m in models.MODELS:
        np.testing.assert_allclose(p[f"{m}_ampliado"], ref[m], rtol=1e-12)
    np.testing.assert_allclose(p["media_historica"], ref["media_historica"], rtol=1e-12)
    assert checks["treino_antes_de_t"] and checks["datas"] == ref.formation_date.nunique()
    row = models.comparison(p, {"par": "x"})[0]
    assert row["delta_r2"] == pytest.approx(row["r2_fora_ampliado"] - row["r2_fora_basico"])


# --- fixed-effects wild bootstrap (v16) -------------------------------------------------------------------------------------------

def _naive_fe_bootstrap(d, y, xs, W):
    """One replicate at a time with demean on the replicate's own y (the definition the vectorized version must reproduce)."""
    Wd = core.demean(d, [y] + xs, ["company_id", "formation_date"])
    X, yy = Wd[xs].to_numpy(float), Wd[y].to_numpy(float)
    dates = d.formation_date.to_numpy()
    codes, _ = pd.factorize(dates)
    out = []
    for k in range(len(xs)):
        others = [j for j in range(len(xs)) if j != k]
        br, er = core.ols(yy, X[:, others])
        fit = X[:, others] @ br
        tk = []
        for w in W:
            frame = d[["company_id", "formation_date"]].assign(u=er * w[codes])
            ys = fit + core.demean(frame, ["u"], ["company_id", "formation_date"])["u"].to_numpy()
            bs, es = core.ols(ys, X)
            tk.append(bs[k] / core.cluster_se(X, es, dates)[k])
        out.append(np.abs(np.array(tk)))
    return out


def test_fe_bootstrap_matches_the_one_replicate_at_a_time_definition():
    d = _panel(companies=25, dates=10)
    W = analyses.WEBB[np.random.default_rng(1).integers(0, 6, size=(15, 10))]
    rows = analyses.wild_bootstrap_fe(d, "y", ["x1", "x2"], W)
    naive = _naive_fe_bootstrap(d, "y", ["x1", "x2"], W)
    for r, tk in zip(rows, naive):
        assert r["p_bootstrap"] == float((tk >= abs(r["t_data"])).mean()) and r["modelo"] == "efeitos_fixos_companhia_data"
    fe = pd.DataFrame(models.in_sample(d, "y", ["x1", "x2"])).query("modelo == 'efeitos_fixos_companhia_data'")
    np.testing.assert_allclose([r["t_data"] for r in rows], fe.t_data, rtol=1e-10)  # the bootstrap's observed t is the grid's date t
    np.testing.assert_allclose([r["coef"] for r in rows], fe.coef, rtol=1e-10)


def test_fe_projection_of_many_columns_is_the_demean_of_each():
    d = _panel(companies=12, dates=6)
    M = np.random.default_rng(2).normal(size=(len(d), 4))
    groups = [analyses._Groups(pd.factorize(d[k].to_numpy())[0]) for k in ("company_id", "formation_date")]
    projected = analyses.two_way_project(M, groups)
    frame = pd.concat([d[["company_id", "formation_date"]], pd.DataFrame(M, columns=list("abcd"))], axis=1)
    np.testing.assert_allclose(projected, core.demean(frame, list("abcd"), ["company_id", "formation_date"]).to_numpy(), atol=1e-9)


# --- comparator ---------------------------------------------------------------------------------------------------------------

def test_compare_tables_by_keys_with_tolerance_and_admitted_rows():
    old = pd.DataFrame({"k": ["a", "b"], "m": ["x", "x"], "v": [1.0, np.nan], "s": ["p", None]})
    new = pd.DataFrame({"k": ["b", "a", "c"], "m": ["x", "x", "y"], "v": [np.nan, 1.0 + 1e-12, 5.0], "s": [None, "p", "q"]})
    r = compare_tables(new, old, ["k", "m"], new_rows={"m": "y"})
    assert r["ok"] and r["so_na_nova_admitidas"] == 1 and r["linhas_comuns"] == 2
    assert not compare_tables(new, old, ["k", "m"])["ok"]  # the extra row is not admitted
    changed = new.assign(v=[np.nan, 1.001, 5.0])
    assert compare_tables(changed, old, ["k", "m"], new_rows={"m": "y"})["celulas_diferentes"] == {"v": 1}
    assert not compare_tables(new.drop(index=1), old, ["k", "m"], new_rows={"m": "y"})["ok"]  # a row missing from the new table
    assert compare_json({"a": [1.0, {"b": 2.0}], "base": "x", "novo": 1}, {"a": [1.0 + 1e-12, {"b": 2.0}], "base": "y"}, ignore=("base",),
                        new_keys=("novo",)) == []


# --- estimate end to end ------------------------------------------------------------------------------------------------------

def _base(tmp_path):
    d = _panel(companies=30, dates=16)
    d["return_future_pct_winsor"], d["return_future_pct"] = d.y, d.y * 1.1
    d["formacao_2011"] = d.formation_date < pd.Timestamp("2015-12-31")
    d["complete_basico"], d["complete_ampliado"], d["complete_mercado"] = True, True, d.x3 > -1.5
    folder = tmp_path / "base"
    folder.mkdir()
    d.drop(columns="y").to_parquet(folder / "base_principal.parquet", index=False)
    return folder


def _config(tmp_path):
    sets = {"basico": ["x1"], "ampliado": ["x1", "x2"], "mercado": ["x1", "x2", "x3"]}
    dependent = {"retorno": "return_future_pct_winsor"}
    cfg = {"base": "base", "output": "saida",
           "grid": {"samples": {"completa": None, "desde_2012": "formacao_2011"}, "dependent": dependent, "sets": sets, "minimums": [0, 4],
                    "test_start": "2017-03-31", "w25": False, "variants": {"mesmas_linhas_mercado": True}},
           "same_sample": {"samples": {"completa": None}, "dependent": dependent, "pairs": [["basico", "ampliado"], ["ampliado", "mercado"]],
                           "minimums": [0, 4], "modes": ["so_teste", "treino_e_teste"]},
           "analyses": {"main": {"amostra": "desde_2012", "winsorizacao": "1_99", "variante": "base", "dependente": "retorno"},
                        "sets": ["basico", "ampliado", "mercado"], "seed": 5, "replicas": 19, "fe_bootstrap": True, "raw_return": "return_future_pct",
                        "vif_periods": {"completa": None, "desde_2012": "formacao_2011"}}}
    path = tmp_path / "estimar.json"
    path.write_text(json.dumps(cfg), encoding="utf8")
    return path


def test_estimate_runs_every_stage_and_refuses_an_existing_output(tmp_path):
    _base(tmp_path)
    manifest = execute(_config(tmp_path))
    out = tmp_path / "saida"
    assert manifest["stages"] == ["grade", "mesma_amostra", "analises"] and (out / "manifest.json").exists()
    assert {"grade/dentro_da_amostra.csv", "grade/previsoes.parquet", "mesma_amostra/comparacao_mesma_amostra.csv",
            "analises/bootstrap_selvagem.csv", "analises/analises.json"} <= set(manifest["outputs"])
    inside = pd.read_csv(out / "grade/dentro_da_amostra.csv")
    assert set(inside.amostra) == {"completa", "desde_2012"} and set(inside.variante) == {"base", "mesmas_linhas_mercado"}
    boot = pd.read_csv(out / "analises/bootstrap_selvagem.csv")
    assert boot.groupby("modelo").size().to_dict() == {"efeitos_fixos_companhia_data": 6, "mqo_efeito_data": 6}
    table = pd.read_csv(out / "mesma_amostra/comparacao_mesma_amostra.csv")
    assert set(table.par) == {"basico_x_ampliado", "ampliado_x_mercado"} and "r2_fora_maior" in table.columns
    with pytest.raises(ValueError, match="já existe"):
        execute(_config(tmp_path))
    execute(_config(tmp_path), output=tmp_path / "outra")  # deterministic (fixed seed) up to the last digits of MKL
    keys = ["conjunto", "modelo", "variavel"]
    assert compare_tables(pd.read_csv(tmp_path / "outra/analises/bootstrap_selvagem.csv"), boot, keys)["ok"]
    assert compare_tables(pd.read_csv(tmp_path / "outra/grade/dentro_da_amostra.csv"), inside,
                          ["amostra", "winsorizacao", "variante", "dependente", "conjunto", "modelo", "variavel"])["ok"]
