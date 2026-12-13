"""v17, phase 1: the estimation with the review's findings behind new keys (R1 to R10, T8). With every key off the output is the one of the
v16.2 code, columns included (first section); each other test turns on one key."""
import io
import json
import os
import subprocess
import sys
import tarfile
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from marketdata.estimation import analyses, core, models, same_sample
from marketdata.estimation.compare import compare_json, compare_tables
from marketdata.estimation.grid import Grid, w25
from marketdata.estimation.run import execute, read_population

ROOT = Path(__file__).resolve().parents[1]
PREVIOUS_CODE = "e33cc12"  # the last commit with the estimation of v16.2, before these keys
# as tabelas entregues da estimação da v16.2: cabeçalhos e a tabela principal inteira (a pasta estimacao_v16_2_20261030 saiu do master em 13/12/2026)
DELIVERED = Path(__file__).resolve().parent / "fixtures" / "estimacao_v16_2"
TOLERANCE = 1e-7  # MKL varies in the last digits between runs of the same code; the synthetic design is ill-conditioned and far-tail p-values amplify it
KEY = ["company_id", "formation_date"]
GRID_KEYS = ["amostra", "winsorizacao", "variante", "dependente", "conjunto"]
SETS = {"basico": ["x1_winsor"], "ampliado": ["x1_winsor", "ln_assets"],
        "mercado": ["x1_winsor", "ln_assets", "ln_me", "bm_winsor", "mom_pct_winsor", "beta_capm_winsor"]}
DEPENDENT = {"retorno": "return_future_pct_winsor"}


def _panel(companies=30, dates=20, seed=11):
    rng = np.random.default_rng(seed)
    rows = [(f"C{c:02d}", pd.Timestamp("2011-03-31") + pd.offsets.QuarterEnd(t)) for c in range(companies) for t in range(dates)]
    d = pd.DataFrame(rows, columns=KEY)
    date_shock = d.groupby("formation_date").ngroup().map(dict(enumerate(rng.normal(0, 3, dates))))
    company = d.groupby("company_id").ngroup()
    n = len(d)
    d["signal_date"] = d["formation_date"]
    d["x1"] = rng.standard_t(3, n) + 0.1 * company
    d["ln_assets"] = 15 + 0.05 * company + rng.normal(0, 0.2, n)
    d["ln_me"] = 14 + 0.05 * company + rng.normal(0, 0.3, n)
    d["equity_total"] = np.exp(rng.normal(19, 1, n)) * np.where(rng.random(n) < 0.05, -1, 1)
    d["market_value"] = np.exp(d["ln_me"])
    d["bm"] = (d["equity_total"] / d["market_value"]).where(d["equity_total"] > 0)
    d["mom_12_1"] = rng.normal(0.1, 0.4, n)
    d["mom_pct"] = 100 * d["mom_12_1"]
    d["beta_capm"] = rng.normal(1, 0.5, n)
    d["return_future_pct"] = 0.4 * d["x1"] + 0.2 * np.log(d["bm"]).fillna(0) + date_shock + 0.2 * company + rng.standard_t(3, n)
    d["return_known_date"] = d["formation_date"] + pd.offsets.QuarterEnd(1)
    d["formacao_2011"] = d["formation_date"] < pd.Timestamp("2012-01-01")
    for column in ("x1", "return_future_pct", "bm", "mom_pct", "beta_capm"):
        d[column + "_winsor"] = core.winsor_by_date(d, column)
        d[column + "_winsor_w25"] = core.winsor_by_date(d, column, (0.025, 0.975))
    for flag in ("_known_at_signal", "_components_consistent"):
        d["bm" + flag] = True
    d["bm_mixed_scope"] = False
    d["complete_basico"] = d["complete_ampliado"] = True
    d["complete_mercado"] = d["bm_winsor"].notna()
    d["capitalizacao_direitos_economicos"] = rng.random(n) < 0.05
    return d


def _write(tmp_path, d=None):
    """A delivery with every input of the existing branches: earlier base of convencao_ff3 and a formation panel of limiares."""
    d = _panel() if d is None else d
    folder = tmp_path / "base"
    folder.mkdir()
    d.to_parquet(folder / "base_principal.parquet", index=False)
    d[KEY + ["market_value", "ln_me", "bm_winsor"]].assign(ln_me=d.ln_me + 0.1).to_parquet(tmp_path / "antiga.parquet", index=False)
    d[KEY + ["mom_12_1", "beta_capm"]].assign(mom_12_1=d.mom_12_1 * 1.1).to_parquet(tmp_path / "formacao.parquet", index=False)
    return folder


def _config(tmp_path, grid=None, same=None, analysis=None, name="estimar.json", output="saida"):
    cfg = {"base": "base", "output": output,
           "grid": {"samples": {"completa": None, "desde_2012": "formacao_2011"}, "dependent": dict(DEPENDENT), "sets": SETS, "minimums": [0, 4],
                    "test_start": "2014-03-31", "w25": True,
                    "variants": {"mesmas_linhas_mercado": True, "bm_com_pl_negativo": True, "convencao_ff3": "antiga.parquet",
                                 "limiares": {"limiar": "formacao.parquet", "sem_arquivo": "nao_existe.parquet"}}, **(grid or {})},
           "same_sample": {"samples": {"completa": None}, "dependent": dict(DEPENDENT), "pairs": [["basico", "ampliado"], ["ampliado", "mercado"]],
                           "minimums": [0, 4], "modes": ["so_teste", "treino_e_teste"], **(same or {})},
           "analyses": {"main": {"amostra": "desde_2012", "winsorizacao": "1_99", "variante": "base", "dependente": "retorno"},
                        "sets": ["basico", "ampliado", "mercado"], "seed": 5, "replicas": 19, "fe_bootstrap": True, "raw_return": "return_future_pct",
                        "vif_periods": {"completa": None, "desde_2012": "formacao_2011"}, **(analysis or {})}}
    path = tmp_path / name
    path.write_text(json.dumps(cfg), encoding="utf8")
    return path


# --- neutrality: every key off -----------------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def previous_run(tmp_path_factory):
    """``estimate`` with the code of PREVIOUS_CODE on the synthetic delivery, every existing branch on."""
    tmp = tmp_path_factory.mktemp("codigo_anterior")
    archive = subprocess.run(["git", "archive", "--format=tar", PREVIOUS_CODE, "marketdata"], cwd=ROOT, capture_output=True)
    if archive.returncode:
        pytest.skip("commit da estimação da v16.2 indisponível neste clone")
    with tarfile.open(fileobj=io.BytesIO(archive.stdout)) as t:
        t.extractall(tmp / "codigo", filter="data")
    _write(tmp)
    config = _config(tmp)
    run = f"import marketdata; print(marketdata.__file__); from marketdata.estimation.run import execute; execute({str(config)!r})"
    env = {**os.environ, "PYTHONPATH": str(tmp / "codigo"), "MKL_THREADING_LAYER": "sequential", "PYTHONUTF8": "1"}
    done = subprocess.run([sys.executable, "-c", run], cwd=tmp / "codigo", env=env, check=True, capture_output=True, text=True, encoding="utf8")
    assert str(tmp / "codigo") in done.stdout.splitlines()[0]  # the old package, not the working tree
    return tmp


def test_keys_off_reproduce_the_previous_code_columns_included(tmp_path, previous_run):
    _write(tmp_path)
    execute(_config(tmp_path))
    new, old = tmp_path / "saida", previous_run / "saida"
    files = sorted(p.relative_to(old) for p in old.rglob("*") if p.is_file())
    assert files == sorted(p.relative_to(new) for p in new.rglob("*") if p.is_file())
    for f in files:
        if f.suffix == ".csv":
            a, b = pd.read_csv(new / f), pd.read_csv(old / f)
            assert list(a.columns) == list(b.columns), f
            pd.testing.assert_frame_equal(a, b, rtol=TOLERANCE, atol=1e-11)
        elif f.suffix == ".parquet":
            pd.testing.assert_frame_equal(pd.read_parquet(new / f), pd.read_parquet(old / f), rtol=TOLERANCE, atol=1e-11)
        elif f.name != "manifest.json":
            assert compare_json(json.loads((new / f).read_text("utf8")), json.loads((old / f).read_text("utf8")), rel_tol=TOLERANCE, ignore=("base",)) == []


def test_keys_off_write_the_columns_of_the_delivered_v16_2(tmp_path):
    """Against the delivered files: a column that leaked with the keys off would show here even if PREVIOUS_CODE were unavailable."""
    _write(tmp_path)
    execute(_config(tmp_path))
    delivered = sorted(p.relative_to(DELIVERED) for p in DELIVERED.rglob("*.csv"))
    assert delivered == sorted(p.relative_to(tmp_path / "saida") for p in (tmp_path / "saida").rglob("*.csv"))
    for f in delivered:
        assert list(pd.read_csv(tmp_path / "saida" / f, nrows=0).columns) == list(pd.read_csv(DELIVERED / f, nrows=0).columns), f


def test_turning_every_key_on_keeps_the_rows_of_the_keys_off(tmp_path):
    """Keys that add do not move what was there: base rows and columns of the grid and the date bootstrap (its draws) are the same."""
    d = _panel()
    _write(tmp_path, d)
    _write_population(tmp_path, d)
    execute(_config(tmp_path))
    execute(_config(tmp_path, name="tudo.json", output="tudo",
                    grid={"cross_section_r2": True, "limits_population": "formation_eligible",
                          "variants": {**json.loads((tmp_path / "estimar.json").read_text("utf8"))["grid"]["variants"],
                                       "ln_bm": {"samples": ["completa", "desde_2012"]},
                                       "limites_no_conjunto": {"sets": ["mercado"], "samples": ["desde_2012"]}}},
                    analysis={"multiple_testing": {"family": [{"conjunto": "mercado"}]}, "two_way_magnitude": True, "cross_section_r2": True,
                              "raw_long_short": True, "company_bootstrap": True, "past_mean": {"minimum": 8}}))
    keys = ["conjunto", "modelo", "variavel"]
    new, old = pd.read_csv(tmp_path / "tudo/analises/bootstrap_selvagem.csv"), pd.read_csv(tmp_path / "saida/analises/bootstrap_selvagem.csv")
    assert compare_tables(new, old, keys, rel_tol=TOLERANCE, new_columns=("p_holm", "p_bh"))["ok"]
    new, old = pd.read_csv(tmp_path / "tudo/grade/dentro_da_amostra.csv"), pd.read_csv(tmp_path / "saida/grade/dentro_da_amostra.csv")
    base = new[new.variante.isin(old.variante.unique()) & ~new.variante.isin(["bm_com_pl_negativo", "limiar"])]  # those two change bounds under the key
    result = compare_tables(base, old[~old.variante.isin(["bm_com_pl_negativo", "limiar"])], GRID_KEYS + ["modelo", "variavel"], rel_tol=TOLERANCE)
    assert result["ok"], str({k: result[k] for k in ("celulas_diferentes", "maior_diferenca_relativa", "colunas_so_na_nova", "colunas_so_na_anterior")})
    assert {"ln_bm", "limites_no_conjunto"} <= set(new.variante)
    assert {"bootstrap_selvagem_companhia.csv", "media_do_passado.csv"} <= {p.name for p in (tmp_path / "tudo/analises").iterdir()}


# --- 1. a flag the base does not have (T8) -------------------------------------------------------------------------------------------

def test_missing_flag_is_an_error_not_the_full_sample(tmp_path):
    d = _panel(companies=8, dates=8)
    with pytest.raises(ValueError, match="marca sem_isto"):
        core.sample_rows(d, "sem_isto")
    assert len(core.sample_rows(d, None)) == len(d) and not core.sample_rows(d, "formacao_2011")["formacao_2011"].any()
    cfg = json.loads(_config(tmp_path).read_text("utf8"))
    with pytest.raises(ValueError, match="marca nao_existe"):
        Grid({**cfg["grid"], "samples": {"x": "nao_existe"}, "variants": {}, "minimums": []}).execute(d)
    with pytest.raises(ValueError, match="marca nao_existe"):
        same_sample.execute(d, {**cfg["same_sample"], "samples": {"x": "nao_existe"}}, SETS, "2014-03-31")


def test_missing_flag_of_a_later_stage_stops_before_the_grid(tmp_path):
    _write(tmp_path)
    cfg = json.loads(_config(tmp_path).read_text("utf8"))
    cfg["same_sample"]["samples"]["x"] = "nao_existe"
    (tmp_path / "estimar.json").write_text(json.dumps(cfg), encoding="utf8")
    with pytest.raises(ValueError, match="marca nao_existe"):
        execute(tmp_path / "estimar.json")
    assert not (tmp_path / "saida.partial" / "grade").exists()


# --- 2. bounds of the variants by the rule of the preparation ------------------------------------------------------------------------

def _write_population(tmp_path, d, extra=40):
    """observacoes_auditadas: the base rows plus eligible rows outside the base (without a return) and ineligible ones with wild values."""
    rng = np.random.default_rng(3)
    outside = d.sample(extra, random_state=1).assign(company_id=[f"F{i:02d}" for i in range(extra)], bm=rng.lognormal(3, 1, extra),
                                                     mom_12_1=rng.normal(3, 1, extra), beta_capm=rng.normal(5, 1, extra))
    out_ineligible = d.sample(extra, random_state=2).assign(company_id=[f"G{i:02d}" for i in range(extra)], bm=1e6, formation_eligible=False)
    audit = pd.concat([d.assign(formation_eligible=True), outside.assign(formation_eligible=True), out_ineligible])
    audit.to_parquet(tmp_path / "base" / "observacoes_auditadas.parquet", index=False)
    audit[KEY + ["mom_12_1", "beta_capm"]].to_parquet(tmp_path / "formacao.parquet", index=False)  # a formation panel covers the eligible rows too
    used = {"winsorization": {"population": "formation_eligible", "quantiles": [0.01, 0.99], "admissible_only": True, "na_inadmissible": True},
            "exclude_mixed_scope_features": True}
    (tmp_path / "base" / "config_used.json").write_text(json.dumps(used), encoding="utf8")
    return audit


def test_population_bounds_match_the_function_of_the_preparation():
    """The rule is repeated in core (code_identity would otherwise pull marketdata/services into the estimation): this holds the two together."""
    from marketdata.services.estimation_preparation import winsorize
    d = _panel(companies=25, dates=6)
    d.loc[d.index[::7], "bm_known_at_signal"] = False
    d.loc[d.index[::11], "bm_mixed_scope"] = True
    d.loc[d.index[::13], "bm_components_consistent"] = False
    population = pd.concat([d, d.assign(company_id=d.company_id + "x", bm=d.bm * 3)])
    sample = d.head(100).copy()
    rule = {"winsorization": {"quantiles": [0.01, 0.99], "by": "signal_date", "columns": ["bm"], "population": "formation_eligible",
                              "admissible_only": True, "na_inadmissible": True}, "exclude_mixed_scope_features": True}
    winsorize(sample, rule, ["bm"], population=population)
    pd.testing.assert_series_equal(core.winsor_on_population(sample, "bm", population, "bm"), sample["bm_winsor"], check_names=False)
    assert sample["bm_winsor"].isna().any() and not sample["bm_winsor"].equals(core.winsor_by_date(sample, "bm"))


def test_limits_population_changes_the_variants_and_needs_its_rows(tmp_path):
    d = _panel()
    _write(tmp_path, d)
    audit = _write_population(tmp_path, d)
    population = read_population(tmp_path / "base", "formation_eligible")
    assert len(population) == len(d) + 40 and population["formation_eligible"].all()
    cfg = json.loads(_config(tmp_path).read_text("utf8"))["grid"]
    limits = {"limits_population": "formation_eligible", "minimums": [], "w25": False, "samples": {"completa": None}, "variants": {
        "bm_com_pl_negativo": True, "limiares": {"limiar": tmp_path / "formacao.parquet"}}}
    with pytest.raises(ValueError, match="limits_population"):
        Grid({**cfg, **limits})
    run = Grid({**cfg, **limits}, population)
    summary = run.execute(d)
    assert summary["limites_das_variantes"] == "formation_eligible"
    inside = pd.DataFrame(run.inside)
    old = Grid({**cfg, **limits, "limits_population": None})
    old.execute(d)
    before = pd.DataFrame(old.inside)
    for variant, column in (("bm_com_pl_negativo", "bm_neg_winsor"), ("limiar", "mom_v")):
        a = inside[(inside.variante == variant) & (inside.variavel == column)].coef.to_numpy()
        b = before[(before.variante == variant) & (before.variavel == column)].coef.to_numpy()
        assert len(a) == 3 and not np.allclose(a, b, rtol=1e-6, atol=0), variant  # the eligible rows outside the base move the bounds
    assert audit["formation_eligible"].sum() == len(population)


def test_read_population_refuses_another_rule(tmp_path):
    d = _panel(companies=6, dates=4)
    _write(tmp_path, d)
    _write_population(tmp_path, d, extra=4)
    with pytest.raises(ValueError, match="desconhecida"):
        read_population(tmp_path / "base", "amostra")
    (tmp_path / "base" / "config_used.json").write_text(json.dumps({"winsorization": {"quantiles": [0.01, 0.99]}}), encoding="utf8")
    with pytest.raises(ValueError, match="não foi winsorizada"):
        read_population(tmp_path / "base", "formation_eligible")


# --- 3 and 4. ln(B/M) and bounds inside the set ----------------------------------------------------------------------------------------

def _grid(tmp_path, **keys):
    cfg = json.loads(_config(tmp_path).read_text("utf8"))["grid"]
    return Grid({**cfg, "w25": False, "minimums": [0], "variants": {}, **keys})


def test_ln_bm_runs_in_the_listed_samples_on_the_rows_of_the_set(tmp_path):
    d = _panel()
    g = _grid(tmp_path, variants={"ln_bm": {"samples": ["completa", "desde_2012"]}})
    summary = g.execute(d)
    inside = pd.DataFrame(g.inside)
    lnbm = inside[inside.variante == "ln_bm"]
    assert set(lnbm.amostra) == {"completa", "desde_2012"} and set(lnbm.conjunto) == {"mercado"}
    assert "ln_bm_winsor" in set(lnbm.variavel) and "bm_winsor" not in set(lnbm.variavel)
    assert summary["linhas_mercado"]["ln_bm"] == int(d.complete_mercado.sum())
    for amostra in ("completa", "desde_2012"):
        base = inside[(inside.variante == "base") & (inside.conjunto == "mercado") & (inside.amostra == amostra)]
        assert lnbm[lnbm.amostra == amostra].n.iloc[0] == base.n.iloc[0]
    rows = d[d.complete_mercado & ~d.formacao_2011].assign(ln_bm=np.log(d.bm))
    rows["ln_bm_winsor"] = core.winsor_by_date(d[d.complete_mercado].assign(ln_bm=np.log(d.bm)), "ln_bm")
    xs = [x if x != "bm_winsor" else "ln_bm_winsor" for x in SETS["mercado"]]
    expected = pd.DataFrame(models.in_sample(rows, "return_future_pct_winsor", xs))
    got = lnbm[lnbm.amostra == "desde_2012"]
    np.testing.assert_allclose(got.coef, expected.coef, rtol=1e-9)
    assert "ln_bm" not in d  # the base frame is not touched


def test_ln_bm_needs_book_to_market_in_the_market_set(tmp_path):
    g = _grid(tmp_path, sets={**SETS, "mercado": ["x1_winsor"]}, variants={"ln_bm": {"samples": ["completa"]}})
    with pytest.raises(ValueError, match="bm_winsor"):
        g.execute(_panel(companies=10, dates=8))


def test_an_alternative_return_changes_only_the_listed_row_in_each_dependent(tmp_path):
    d = _panel()
    row = d[d.complete_mercado & ~d.formacao_2011].iloc[0]
    target = float(row.return_future_pct_winsor) - 1.0
    spec = {"rows": [{"company_id": row.company_id, "formation_date": str(row.formation_date.date()), "return_pct": target}], "samples": ["desde_2012"]}
    g = _grid(tmp_path, variants={"retorno_alternativo": {"gpa": spec}})
    g.execute(d)
    inside = pd.DataFrame(g.inside)
    done = inside[inside.variante == "gpa"]
    assert set(done.amostra) == {"desde_2012"} and set(done.conjunto) == set(inside.conjunto)
    v = d.copy()
    hit = (v.company_id == row.company_id) & (v.formation_date == row.formation_date)
    v.loc[hit, ["return_future_pct", "return_future_pct_winsor"]] = target
    rows = v[v.complete_mercado & ~v.formacao_2011]
    expected = pd.DataFrame(models.in_sample(rows, "return_future_pct_winsor", SETS["mercado"]))
    got = done[(done.conjunto == "mercado") & (done.dependente == next(iter(g.cfg["dependent"])))]
    np.testing.assert_allclose(got.coef, expected.coef, rtol=1e-9)


def test_an_alternative_return_above_the_bound_stays_at_the_bound(tmp_path):
    d = _panel()
    row = d[d.complete_mercado & ~d.formacao_2011].iloc[0]
    hit = (d.company_id == row.company_id) & (d.formation_date == row.formation_date)
    d.loc[hit, "return_future_pct"] = row.return_future_pct_winsor + 10.0  # a row clipped from above
    spec = {"rows": [{"company_id": row.company_id, "formation_date": str(row.formation_date.date()), "return_pct": row.return_future_pct_winsor + 5.0}], "samples": ["desde_2012"]}
    g = _grid(tmp_path, variants={"retorno_alternativo": {"gpa": spec}})
    g.execute(d)
    inside = pd.DataFrame(g.inside)
    winsor = next(k for k, v in g.cfg["dependent"].items() if v.endswith("_winsor"))
    pick = lambda name: inside[(inside.variante == name) & (inside.amostra == "desde_2012") & (inside.dependente == winsor)].sort_values(["conjunto", "modelo", "variavel"])
    np.testing.assert_allclose(pick("gpa").coef, pick("base").coef, rtol=1e-9)  # the solvers differ by 1e-11 between runs


def test_an_alternative_return_outside_the_base_is_refused(tmp_path):
    spec = {"rows": [{"company_id": "nao_existe", "formation_date": "2020-12-31", "return_pct": 1.0}], "samples": ["desde_2012"]}
    with pytest.raises(ValueError, match="fora da base"):
        _grid(tmp_path, variants={"retorno_alternativo": {"gpa": spec}}).execute(_panel())


def test_macro_sector_by_date_demeans_inside_the_groups_and_runs_no_out_of_sample(tmp_path):
    d = _panel()
    d["macro"] = np.where(d.company_id.str[1:].astype(int) % 2 == 0, "a", "b")
    g = _grid(tmp_path, variants={"macrossetor_data": {"column": "macro", "sets": ["ampliado"], "samples": ["desde_2012"]}})
    g.execute(d)
    inside = pd.DataFrame(g.inside)
    done = inside[inside.variante == "macrossetor_data"]
    assert set(done.modelo) == {"mqo_efeito_data", "fama_macbeth"} and set(done.conjunto) == {"ampliado"} and "macrossetor_data" not in {r["variante"] for r in g.oos}
    rows = d[d.complete_ampliado & ~d.formacao_2011].dropna(subset=SETS["ampliado"]).copy()
    groups = ["macro", "formation_date"]
    columns = ["return_future_pct_winsor"] + SETS["ampliado"]
    rows[columns] = rows[columns] - rows.groupby(groups)[columns].transform("mean")
    expected = pd.DataFrame(models.in_sample(rows, "return_future_pct_winsor", SETS["ampliado"]))
    expected = expected[expected.modelo == "mqo_efeito_data"]
    np.testing.assert_allclose(done[done.modelo == "mqo_efeito_data"].coef, expected.coef, rtol=1e-8)


def test_fixed_effects_without_size_use_the_rows_of_the_set_with_size(tmp_path):
    d = _panel()
    g = _grid(tmp_path, variants={"efeitos_fixos_sem_tamanho": {"size": ["ln_assets", "ln_me"], "sets": ["mercado"], "samples": ["desde_2012"]}})
    g.execute(d)
    inside = pd.DataFrame(g.inside)
    done = inside[inside.variante == "efeitos_fixos_sem_tamanho"]
    base = inside[(inside.variante == "base") & (inside.conjunto == "mercado") & (inside.amostra == "desde_2012") & (inside.modelo == "efeitos_fixos_companhia_data")]
    assert set(done.modelo) == {"efeitos_fixos_companhia_data"} and not {"ln_assets", "ln_me"} & set(done.variavel)
    assert done.n.iloc[0] == base.n.iloc[0] and "ln_me" in set(base.variavel)


def test_the_variants_can_run_on_their_own_set_with_their_own_bm(tmp_path):
    d = _panel()
    d["bm_anterior_winsor"] = d.bm_winsor
    d["complete_anterior"] = d.complete_mercado
    d["ln_bm_winsor"] = np.log(d.bm_winsor.where(d.bm_winsor > 0))
    sets = {**SETS, "anterior": [c.replace("bm_winsor", "bm_anterior_winsor") for c in SETS["mercado"]], "mercado": [c.replace("bm_winsor", "ln_bm_winsor") for c in SETS["mercado"]]}
    g = _grid(tmp_path, sets=sets, complete_columns={"anterior": "complete_anterior"}, variants_set="anterior", variants_bm="bm_anterior_winsor", variants={"bm_com_pl_negativo": True})
    summary = g.execute(d)
    inside = pd.DataFrame(g.inside)
    done = inside[inside.variante == "bm_com_pl_negativo"]
    assert set(done.conjunto) == {"anterior"} and "bm_neg_winsor" in set(done.variavel) and not {"bm_anterior_winsor", "ln_bm_winsor"} & set(done.variavel)
    assert summary["complete_mercado_reconstruido_difere"] == 0


def test_same_rows_set_chooses_the_rows_of_the_same_rows_variant(tmp_path):
    """v17 ran mesmas_linhas_mercado on the rows of variants_set; same_rows_set names the set, and without it the v17 rule stays."""
    d = _panel()
    d["complete_anterior"] = d.complete_mercado.copy()
    d.loc[d.index[d.complete_mercado][:5], "complete_anterior"] = False
    sets = {**SETS, "anterior": list(SETS["mercado"])}
    keys = dict(sets=sets, complete_columns={"anterior": "complete_anterior"}, variants_set="anterior", variants={"mesmas_linhas_mercado": True})
    n = {}
    for name, extra in (("v17", {}), ("mercado", {"same_rows_set": "mercado"})):
        g = _grid(tmp_path, **keys, **extra)
        g.execute(d)
        inside = pd.DataFrame(g.inside)
        n[name] = inside[(inside.variante == "mesmas_linhas_mercado") & (inside.conjunto == "basico") & (inside.modelo == "mqo_efeito_data")].n.iloc[0]
    assert n["mercado"] - n["v17"] == 5 and n["mercado"] == int(d.complete_mercado.sum())


def test_the_market_check_stays_out_when_the_market_set_has_no_market_columns(tmp_path):
    summary = _grid(tmp_path, market_set="ampliado").execute(_panel())
    assert summary["complete_mercado_reconstruido_difere"] is None and summary["linhas_mercado"] == {}


def test_bounds_redone_inside_the_set(tmp_path):
    d = _panel()
    d["complete_mercado"] &= d.x1 > d.x1.quantile(0.1)  # a selection that moves the quantiles of the set
    g = _grid(tmp_path, variants={"limites_no_conjunto": {"sets": ["mercado"], "samples": ["desde_2012"]}})
    g.execute(d)
    inside = pd.DataFrame(g.inside)
    redone = inside[inside.variante == "limites_no_conjunto"]
    assert set(redone.amostra) == {"desde_2012"} and set(redone.conjunto) == {"mercado"} and len(redone)
    rows = d[d.complete_mercado].copy()
    for column in ("x1", "bm", "mom_pct", "beta_capm", "return_future_pct"):
        rows[column + "_winsor"] = core.winsor_by_date(rows, column)
    rows = rows[~rows.formacao_2011]
    expected = pd.DataFrame(models.in_sample(rows, "return_future_pct_winsor", SETS["mercado"]))
    np.testing.assert_allclose(redone.coef, expected.coef, rtol=1e-9)
    base = inside[(inside.variante == "base") & (inside.conjunto == "mercado") & (inside.amostra == "desde_2012")]
    assert not np.allclose(redone.coef, base.coef, rtol=1e-6)


# --- 5. sets by model and the rows of a set ------------------------------------------------------------------------------------------

FE_NAME = "efeitos_fixos_companhia_data"
WITHOUT_SIZE = ["x1_winsor", "bm_winsor", "mom_pct_winsor", "beta_capm_winsor"]


def test_fixed_effects_with_their_own_regressors_on_the_same_rows():
    d = _panel(companies=25, dates=14).query("complete_mercado")
    rows = pd.DataFrame(models.in_sample(d, "return_future_pct_winsor", SETS["mercado"], {FE_NAME: WITHOUT_SIZE}))
    fe, other = rows[rows.modelo == FE_NAME], rows[rows.modelo != FE_NAME]
    assert list(fe.variavel) == WITHOUT_SIZE and {"ln_me", "ln_assets"} <= set(other.variavel) and rows.n.nunique() == 1
    direct = pd.DataFrame(models.in_sample(d, "return_future_pct_winsor", WITHOUT_SIZE)).query("modelo == @FE_NAME")
    np.testing.assert_allclose(fe.coef, direct.coef, rtol=1e-10)
    full = pd.DataFrame(models.in_sample(d, "return_future_pct_winsor", SETS["mercado"]))
    pd.testing.assert_frame_equal(other.reset_index(drop=True), full[full.modelo != FE_NAME].reset_index(drop=True))


def test_out_of_sample_fixed_effects_follow_the_model_set():
    d = _panel(companies=25, dates=14).query("complete_mercado")
    y, start = "return_future_pct_winsor", pd.Timestamp("2013-03-31")
    new = models.out_of_sample(d, y, SETS["mercado"], 0, start, by_model={FE_NAME: WITHOUT_SIZE})
    full, small = models.out_of_sample(d, y, SETS["mercado"], 0, start), models.out_of_sample(d, y, WITHOUT_SIZE, 0, start)
    np.testing.assert_allclose(new["efeitos_fixos"], small["efeitos_fixos"], rtol=1e-10)
    np.testing.assert_allclose(new["mqo_agrupado"], full["mqo_agrupado"], rtol=1e-10)
    np.testing.assert_allclose(new["fama_macbeth"], full["fama_macbeth"], rtol=1e-10)


def test_set_with_another_name_runs_on_the_configured_rows_in_every_stage(tmp_path):
    """A market set that is not called mercado, complete_columns to say its rows and a fixed-effects set without size, through estimate."""
    d = _panel()
    _write(tmp_path, d)
    sets = {"basico": SETS["basico"], "ampliado": SETS["ampliado"], "principal": SETS["mercado"]}
    columns = {"principal": "complete_mercado"}
    model_sets = {"principal": {FE_NAME: WITHOUT_SIZE}}
    config = _config(tmp_path, grid={"sets": sets, "market_set": "principal", "complete_columns": columns, "model_sets": model_sets,
                                     "w25": True},
                     same={"pairs": [["basico", "ampliado"], ["ampliado", "principal"]]}, analysis={"sets": ["basico", "ampliado", "principal"]})
    execute(config)
    out = tmp_path / "saida"
    inside = pd.read_csv(out / "grade/dentro_da_amostra.csv")
    principal = inside[inside.conjunto == "principal"]
    assert set(principal.n[principal.variante == "base"][principal.amostra == "completa"]) == {int(d.complete_mercado.sum())}
    assert "mercado" not in set(inside.conjunto)
    for variant, row in principal.groupby("variante"):
        fe = set(row[row.modelo == FE_NAME].variavel)
        assert not fe & {"ln_me", "ln_assets"}, variant
        assert "ln_me" in set(row[row.modelo == "mqo_efeito_data"].variavel), variant
    swapped = principal[(principal.variante == "bm_com_pl_negativo") & (principal.modelo == FE_NAME)]
    assert "bm_neg_winsor" in set(swapped.variavel) and "bm_winsor" not in set(swapped.variavel)  # the variant reaches the model's list
    w = principal[(principal.winsorizacao == "2_5_97_5") & (principal.modelo == FE_NAME)]
    assert "bm_winsor_w25" in set(w.variavel)
    table = pd.read_csv(out / "mesma_amostra/comparacao_mesma_amostra.csv")
    assert set(table.par) == {"basico_x_ampliado", "ampliado_x_principal"}
    assert json.loads((out / "mesma_amostra/resumo.json").read_text("utf8"))["linhas_amostra_comum"] == int(d.complete_mercado.sum())
    dk = pd.read_csv(out / "analises/driscoll_kraay.csv")
    assert set(dk[(dk.conjunto == "principal") & (dk.modelo == FE_NAME)].variavel) == set(WITHOUT_SIZE)
    boot = pd.read_csv(out / "analises/bootstrap_selvagem.csv")
    assert set(boot[(boot.conjunto == "principal") & (boot.modelo == FE_NAME)].variavel) == set(WITHOUT_SIZE)
    assert (pd.read_csv(out / "analises/vif_por_periodo.csv").conjunto == "principal").any()


def test_same_sample_refuses_a_last_pair_outside_the_market_set(tmp_path):
    cfg = json.loads(_config(tmp_path).read_text("utf8"))["same_sample"]
    with pytest.raises(ValueError, match="conjunto principal"):
        same_sample.execute(_panel(companies=8, dates=8), cfg, SETS, "2014-03-31", {"market_set": "principal", "complete_columns": {"principal": "complete_mercado"}})


# --- 6. a raw dependent ------------------------------------------------------------------------------------------------------------

def test_raw_dependent_runs_in_the_main_and_w25_blocks(tmp_path):
    assert w25(["return_future_pct", "x_winsor"]) == ["return_future_pct", "x_winsor_w25"]
    d = _panel()
    g = _grid(tmp_path, dependent={"retorno": "return_future_pct_winsor", "bruto": "return_future_pct"}, w25=True)
    g.execute(d)
    inside = pd.DataFrame(g.inside)
    raw = inside[inside.dependente == "bruto"]
    assert set(raw.winsorizacao) == {"1_99", "2_5_97_5"}
    expected = pd.DataFrame(models.in_sample(d[d.complete_basico].dropna(subset=["x1_winsor_w25"]), "return_future_pct", ["x1_winsor_w25"]))
    got = raw[(raw.winsorizacao == "2_5_97_5") & (raw.conjunto == "basico")]
    np.testing.assert_allclose(got.coef, expected.coef, rtol=1e-9)
    winsorized = inside[(inside.dependente == "retorno") & (inside.winsorizacao == "1_99") & (inside.conjunto == "basico") & (inside.amostra == "completa")]
    assert not np.allclose(raw[(raw.winsorizacao == "1_99") & (raw.conjunto == "basico") & (raw.amostra == "completa")].coef, winsorized.coef, rtol=1e-6)


# --- 7. multiple tests ---------------------------------------------------------------------------------------------------------------

def test_holm_and_benjamini_hochberg_by_hand():
    np.testing.assert_allclose(core.holm([0.01, 0.04, 0.03, 0.005]), [0.03, 0.06, 0.06, 0.02])
    np.testing.assert_allclose(core.benjamini_hochberg([0.01, 0.04, 0.03, 0.005]), [0.02, 0.04, 0.04, 0.02])
    np.testing.assert_allclose(core.benjamini_hochberg([0.01, 0.02, 0.03, 0.04]), [0.04, 0.04, 0.04, 0.04])
    np.testing.assert_allclose(core.holm([0.01, 0.02, 0.03, 0.04]), [0.04, 0.06, 0.06, 0.06])
    np.testing.assert_allclose(core.holm([0.5, 0.9]), [1.0, 1.0])  # capped at 1
    out = core.holm([np.nan, 0.01, 0.02])
    assert np.isnan(out[0]) and out[1] == pytest.approx(0.02) and out[2] == pytest.approx(0.02)  # NaN is outside the family of 2
    assert np.isnan(core.benjamini_hochberg([np.nan])).all()


def test_holm_and_bh_reproduce_the_review_on_the_delivered_table():
    """R4: of the 57 tests of the delivered main table, 14 significant become 9 (BH) and 4 (Holm)."""
    p = pd.read_csv(DELIVERED / "analises/tabela_principal.csv")["p_principal_student"]
    assert (len(p), (p < 0.05).sum(), (core.benjamini_hochberg(p) < 0.05).sum(), (core.holm(p) < 0.05).sum()) == (57, 14, 9, 4)


def test_family_goes_to_the_table_the_magnitudes_and_the_summary(tmp_path):
    _write(tmp_path)
    family = [{"conjunto": "mercado", "modelo": "mqo_efeito_data"}, {"conjunto": "basico", "variavel": "x1_winsor"}]
    execute(_config(tmp_path, analysis={"multiple_testing": {"family": family}}))
    out = tmp_path / "saida/analises"
    main = pd.read_csv(out / "tabela_principal.csv")
    inside = (main.conjunto == "mercado") & (main.modelo == "mqo_efeito_data") | (main.conjunto == "basico") & (main.variavel == "x1_winsor")
    assert main.p_holm.notna().equals(inside) and main.p_bh.notna().equals(inside)
    np.testing.assert_allclose(main.p_holm[inside], core.holm(main.p_principal_student[inside]))
    np.testing.assert_allclose(main.p_bh[inside], core.benjamini_hochberg(main.p_principal_student[inside]))
    mags = pd.read_csv(out / "magnitudes.csv")
    assert compare_tables(mags[["conjunto", "modelo", "variavel", "p_holm", "p_bh"]], main[["conjunto", "modelo", "variavel", "p_holm", "p_bh"]],
                          ["conjunto", "modelo", "variavel"])["ok"]
    boot = pd.read_csv(out / "bootstrap_selvagem.csv")
    tested = (boot.conjunto == "mercado") & (boot.modelo == "mqo_efeito_data") | (boot.conjunto == "basico") & (boot.variavel == "x1_winsor")
    assert boot.p_holm.notna().equals(tested) and boot.p_bh.notna().equals(tested)
    np.testing.assert_allclose(boot.p_bh[tested], core.benjamini_hochberg(boot.p_bootstrap[tested]))
    summary = json.loads((out / "analises.json").read_text("utf8"))
    assert summary["familia_testes"] == int(inside.sum())
    assert {"tabela_principal_significativos_5pc_holm", "tabela_principal_significativos_5pc_bh", "bootstrap_significativos_5pc_holm",
            "bootstrap_significativos_5pc_bh"} <= set(summary)


def test_family_entry_of_a_model_outside_the_bootstrap_is_not_an_error_there():
    boot = pd.DataFrame({"conjunto": ["a"], "modelo": ["mqo_efeito_data"], "variavel": ["v"]})
    family = [{"modelo": "fama_macbeth"}, {"modelo": "mqo_efeito_data"}]
    assert analyses.family_mask(boot, family, strict=False).all()
    with pytest.raises(ValueError, match="nenhuma linha"):
        analyses.family_mask(boot, family)


def test_family_entry_without_rows_is_an_error():
    main = pd.DataFrame({"conjunto": ["a"], "modelo": pd.Categorical(["m"]), "variavel": ["v"]})
    assert analyses.family_mask(main, [{"modelo": "m"}]).all()
    with pytest.raises(ValueError, match="nenhuma linha"):
        analyses.family_mask(main, [{"modelo": "m"}, {"variavel": "outra"}])


# --- 8. cross-sectional R² -------------------------------------------------------------------------------------------------------------

def _forecasts(seed=4, dates=24, per_date=30):
    rng = np.random.default_rng(seed)
    p = pd.DataFrame({"formation_date": np.repeat(pd.date_range("2015-03-31", periods=dates, freq="QE"), per_date)})
    market = np.repeat(rng.normal(0, 10, dates), per_date)
    p["signal"] = rng.normal(size=len(p))
    p["y"] = market + p.signal + rng.normal(size=len(p))
    return p, market


def test_cross_section_r2_ignores_the_market_and_tests_against_zero():
    p, market = _forecasts()
    r2, t, pv = core.cross_section_r2(p.y, p.signal, p.formation_date)
    assert r2 == pytest.approx(0.5, abs=0.08) and t > 3 and pv < 0.01
    shifted = core.cross_section_r2(p.y, p.signal + market * 5, p.formation_date)  # a forecast of the market changes nothing here
    assert shifted[0] == pytest.approx(r2) and shifted[1] == pytest.approx(t)
    yc = p.y - p.groupby("formation_date").y.transform("mean")
    fc = p.signal - p.groupby("formation_date").signal.transform("mean")
    assert r2 == pytest.approx(1 - ((yc - fc) ** 2).sum() / (yc ** 2).sum())
    noise = np.random.default_rng(9).normal(size=len(p))
    r2_noise, t_noise, _ = core.cross_section_r2(p.y, noise, p.formation_date)
    assert r2_noise < 0 and t_noise < 0


def test_cross_section_r2_in_scores_and_oos_tests():
    p, _ = _forecasts()
    p = p.assign(company_id=[f"C{i}" for i in range(30)] * 24, media_historica=0.0, mqo_agrupado=p.signal, efeitos_fixos=p.signal, fama_macbeth=p.signal)
    assert "r2_transversal" not in models.scores(p, {})[0]
    row = models.scores(p, {"x": 1}, cross_section=True)[0]
    assert (row["r2_transversal"], row["r2_transversal_t"], row["r2_transversal_p"]) == pytest.approx(core.cross_section_r2(p.y, p.signal, p.formation_date))
    pred = p.assign(conjunto="c", minimo_treino=0)
    raw = p[["company_id", "formation_date"]].assign(retorno_bruto=p.y * 2)
    assert "r2_transversal" not in analyses.oos_tests(pred, raw)[0]
    tests = analyses.oos_tests(pred, raw, cross_section=True)[0]
    bruto = tests[(tests.modelo == "mqo_agrupado") & (tests.alvo == "bruto")].iloc[0]
    assert bruto.r2_transversal == pytest.approx(core.cross_section_r2(p.y * 2, p.signal, p.formation_date)[0])


def test_cross_section_r2_key_reaches_the_grid_tables(tmp_path):
    d = _panel()
    g = _grid(tmp_path, cross_section_r2=True)
    g.execute(d)
    assert "r2_transversal_t" in g.oos[0] and "r2_transversal" in g.by_year[0]


# --- 9. magnitude of the fixed effects ---------------------------------------------------------------------------------------------

def test_two_way_magnitude_is_a_new_column_of_the_fixed_effects_rows(tmp_path):
    d = _panel()
    _write(tmp_path, d)
    execute(_config(tmp_path))
    execute(_config(tmp_path, name="dois.json", output="dois", analysis={"two_way_magnitude": True}))
    old, new = pd.read_csv(tmp_path / "saida/analises/magnitudes.csv"), pd.read_csv(tmp_path / "dois/analises/magnitudes.csv")
    assert list(new.columns)[:len(old.columns)] == list(old.columns)
    pd.testing.assert_frame_equal(new[old.columns], old)
    fe = new[(new.modelo == FE_NAME) & (new.conjunto == "ampliado")]
    rows = d[~d.formacao_2011].dropna(subset=SETS["ampliado"])
    sd = core.demean(rows, ["return_future_pct_winsor"] + SETS["ampliado"], ["company_id", "formation_date"]).std()
    x = fe[fe.variavel == "ln_assets"].iloc[0]
    assert x.dp_dois_sentidos == pytest.approx(sd["ln_assets"]) and x.efeito_1dp_dois_sentidos_pp == pytest.approx(x.coef * sd["ln_assets"])
    assert x.dp_dois_sentidos < x.dp_dentro_da_data  # the company means are out of the two-way projection
    assert new.loc[new.modelo != FE_NAME, "dp_dois_sentidos"].isna().all()


# --- 10. Clark-West by date ----------------------------------------------------------------------------------------------------------

def test_clark_west_date_mean_differs_from_the_sum_only_with_unequal_dates():
    rng = np.random.default_rng(6)
    balanced = pd.DataFrame({"v": rng.normal(0.1, 1, 200), "d": np.repeat(range(20), 10)})
    assert models.clark_west(balanced.v, balanced.d, True) == pytest.approx(models.clark_west(balanced.v, balanced.d, False))
    uneven = balanced.iloc[np.r_[:60, 60:200:7]]
    by_mean, by_sum = models.clark_west(uneven.v, uneven.d, True), models.clark_west(uneven.v, uneven.d, False)
    assert by_mean == pytest.approx(core.nw_t(uneven.groupby("d").v.mean().sort_index().to_numpy())[0]) and by_mean != pytest.approx(by_sum)


def test_clark_west_key_reaches_the_paired_comparison(tmp_path):
    d = _panel()
    d = d[~((d.company_id > "C10") & (d.formation_date.dt.year % 2 == 0))]  # dates of different sizes
    cfg = json.loads(_config(tmp_path).read_text("utf8"))
    table_sum = same_sample.execute(d, cfg["same_sample"], SETS, "2014-03-31")[0]
    table_mean = same_sample.execute(d, {**cfg["same_sample"], "cw_date_mean": True}, SETS, "2014-03-31")[0]
    assert list(table_sum.columns) == list(table_mean.columns)
    keys = ["amostra", "dependente", "par", "minimo_treino", "aplicacao_minimo", "modelo"]
    result = compare_tables(table_mean, table_sum, keys)
    assert set(result["celulas_diferentes"]) == {"cw_estat", "cw_p", "cw_menor_vs_media_p", "cw_maior_vs_media_p"}


def test_clark_west_between_sets_needs_the_smaller_inside_the_larger(tmp_path):
    cfg = json.loads(_config(tmp_path).read_text("utf8"))
    on = {**cfg["same_sample"], "cw_so_aninhados": True}
    table = same_sample.execute(_panel(), on, SETS, "2014-03-31")[0]
    assert table["aninhado"].all() and table["cw_p"].notna().all()
    apart = {**SETS, "mercado": [c for c in SETS["mercado"] if c != "ln_assets"]}  # the v17 market set has no ln_assets, which ampliado has
    assert "aninhado" not in same_sample.execute(_panel(), cfg["same_sample"], apart, "2014-03-31")[0]  # key off: the v17 table
    table = same_sample.execute(_panel(), on, apart, "2014-03-31")[0]
    pair = table[table["par"] == "ampliado_x_mercado"]
    assert not pair["aninhado"].any() and pair["cw_p"].isna().all() and pair["dm_p"].notna().all() and pair["cw_menor_vs_media_p"].notna().all()


# --- 11. wild bootstrap by company ---------------------------------------------------------------------------------------------------

def test_cluster_bootstrap_by_date_is_the_existing_one():
    d = _panel(companies=20, dates=9)
    xs = ["x1", "ln_me"]
    y = "return_future_pct"
    W = analyses.WEBB[np.random.default_rng(1).integers(0, 6, size=(39, 9))]
    for model, keys, ref in (("efeitos_fixos_companhia_data", ["company_id", "formation_date"], analyses.wild_bootstrap_fe(d, y, xs, W)),
                             ("mqo_efeito_data", ["formation_date"], analyses.wild_bootstrap(d, y, xs, W))):
        rows = analyses.wild_bootstrap_cluster(d, y, xs, W, "formation_date", keys, model)
        for r, e in zip(rows, ref):
            assert r["p_bootstrap"] == e["p_bootstrap"] and r["coef"] == pytest.approx(e["coef"]) and r["t_grupo"] == pytest.approx(e["t_data"])


def test_company_bootstrap_matches_the_one_replicate_at_a_time_definition():
    d = _panel(companies=12, dates=8)
    xs, y, keys = ["x1", "ln_me"], "return_future_pct", ["company_id", "formation_date"]
    W = analyses.WEBB[np.random.default_rng(2).integers(0, 6, size=(9, 12))]
    rows = analyses.wild_bootstrap_cluster(d, y, xs, W, "company_id", keys, "efeitos_fixos_companhia_data")
    Wd = core.demean(d, [y] + xs, keys)
    X, yy = Wd[xs].to_numpy(float), Wd[y].to_numpy(float)
    clusters = d.company_id.to_numpy()
    codes, _ = pd.factorize(clusters)
    for k, r in enumerate(rows):
        others = [j for j in range(2) if j != k]
        br, er = core.ols(yy, X[:, others])
        fit = X[:, others] @ br
        tk = []
        for w in W:
            frame = d[keys].assign(u=er * w[codes])
            ys = fit + core.demean(frame, ["u"], keys)["u"].to_numpy()
            bs, es = core.ols(ys, X)
            tk.append(abs(bs[k] / core.cluster_se(X, es, clusters)[k]))
        assert r["p_bootstrap"] == float((np.array(tk) >= abs(r["t_grupo"])).mean())
        beta, e = core.ols(yy, X)
        assert r["t_grupo"] == pytest.approx(beta[k] / core.cluster_se(X, e, clusters)[k])


def test_company_bootstrap_key_writes_its_own_file(tmp_path):
    _write(tmp_path)
    execute(_config(tmp_path, analysis={"company_bootstrap": True}))
    out = tmp_path / "saida/analises"
    boot = pd.read_csv(out / "bootstrap_selvagem_companhia.csv")
    assert boot.groupby("modelo").size().to_dict() == {FE_NAME: 9, "mqo_efeito_data": 9} and (boot.grupos == 30).all()
    assert "bootstrap_companhia_p_menor_que_5pc" in json.loads((out / "analises.json").read_text("utf8"))


# --- 12. past-only mean ----------------------------------------------------------------------------------------------------------------

def test_past_mean_uses_only_earlier_rows():
    d = pd.DataFrame({"company_id": ["A"] * 4 + ["B"] * 2, "formation_date": pd.to_datetime(["2015-03-31", "2015-06-30", "2015-09-30", "2015-12-31"] * 1 + ["2015-03-31", "2015-06-30"]),
                      "x": [1.0, 3.0, 8.0, 100.0, 5.0, 7.0]})
    past = d.sort_values(["company_id", "formation_date"]).groupby("company_id")[["x"]].transform(lambda c: c.shift(1).expanding().mean())
    assert past.x.tolist()[:4] == [pytest.approx(v, nan_ok=True) for v in (np.nan, 1.0, 2.0, 4.0)]
    panel = _panel(companies=20, dates=16)
    changed = panel.copy()  # the last row of each company must not touch the adjusted value of an earlier row
    last = changed.groupby("company_id").formation_date.transform("max") == changed.formation_date
    changed.loc[last, "ln_me"] += 50
    rows = analyses.past_mean_rows(panel[~last], "return_future_pct", ["x1", "ln_me"], 8)
    again = analyses.past_mean_rows(changed[~last], "return_future_pct", ["x1", "ln_me"], 8)
    assert [r["coef"] for r in rows] == [r["coef"] for r in again]


def test_past_mean_rows_keep_the_minimum_and_compare_on_the_same_rows():
    d = _panel(companies=20, dates=16)
    xs = ["x1", "ln_me"]
    rows = pd.DataFrame(analyses.past_mean_rows(d, "return_future_pct", xs, 8))
    assert rows.modelo.tolist() == ["media_do_passado"] * 2 + [FE_NAME] * 2
    expected_rows = d[d.groupby("company_id").cumcount() >= 8]
    assert (rows.n == len(expected_rows)).all()
    s = d.sort_values(KEY).copy()
    for x in xs:
        s[x + "_p"] = s[x] - s.groupby("company_id")[x].transform(lambda c: c.shift(1).expanding().mean())
    s = s[s.groupby("company_id").cumcount() >= 8]
    direct = pd.DataFrame(models.in_sample(s.drop(columns=xs).rename(columns={x + "_p": x for x in xs}), "return_future_pct", xs)).query("modelo == 'mqo_efeito_data'")
    np.testing.assert_allclose(rows[rows.modelo == "media_do_passado"].coef, direct.coef, rtol=1e-10)
    assert analyses.past_mean_rows(d, "return_future_pct", xs, 99) == []


def test_past_mean_recovers_a_slope_that_the_two_way_within_biases():
    """The review's R1 in small: a size that is the running sum of past returns gives fixed effects a mechanical negative slope; the past-only
    mean does not have it."""
    rng = np.random.default_rng(13)
    rows = []
    for c in range(80):
        size = rng.normal(0, 1)
        for t in range(32):
            r = rng.normal(0, 0.2)
            rows.append((f"C{c}", pd.Timestamp("2010-03-31") + pd.offsets.QuarterEnd(t), size, r))
            size += r
    d = pd.DataFrame(rows, columns=KEY + ["ln_me", "ret"])
    result = pd.DataFrame(analyses.past_mean_rows(d, "ret", ["ln_me"], 8)).set_index("modelo")
    assert result.loc[FE_NAME, "coef"] < -0.02 and abs(result.loc["media_do_passado", "coef"]) < abs(result.loc[FE_NAME, "coef"]) / 3


def test_past_mean_key_writes_its_file(tmp_path):
    _write(tmp_path)
    execute(_config(tmp_path, analysis={"past_mean": {"minimum": 8}}))
    table = pd.read_csv(tmp_path / "saida/analises/media_do_passado.csv")
    assert set(table.conjunto) == {"basico", "ampliado", "mercado"} and set(table.modelo) == {"media_do_passado", FE_NAME}


# --- 13. long-short of the raw return ----------------------------------------------------------------------------------------------

def test_raw_long_short_next_to_the_winsorized_target():
    p, _ = _forecasts()
    p = p.assign(company_id=[f"C{i}" for i in range(30)] * 24, media_historica=0.0, mqo_agrupado=p.signal, efeitos_fixos=p.signal, fama_macbeth=p.signal)
    pred = p.assign(conjunto="c", minimo_treino=0, y=p.y.clip(-5, 5))
    raw = p[["company_id", "formation_date"]].assign(retorno_bruto=p.y)
    assert "long_short_bruto_medio_pp" not in analyses.oos_tests(pred, raw)[0]
    tests = analyses.oos_tests(pred, raw, raw_long_short=True)[0]
    tests = tests[tests.modelo == "mqo_agrupado"].set_index("alvo")
    assert tests.loc["winsorizado", "long_short_bruto_medio_pp"] == pytest.approx(tests.loc["bruto", "long_short_medio_pp"])
    assert tests.loc["winsorizado", "long_short_bruto_t"] == pytest.approx(tests.loc["bruto", "long_short_t"])
    assert tests.loc["winsorizado", "long_short_medio_pp"] != pytest.approx(tests.loc["bruto", "long_short_medio_pp"])


def test_raw_long_short_reaches_the_summary(tmp_path):
    _write(tmp_path)
    execute(_config(tmp_path, analysis={"raw_long_short": True, "cross_section_r2": True}))
    record = json.loads((tmp_path / "saida/analises/analises.json").read_text("utf8"))["fora_da_amostra_minimo_0_alvo_winsorizado"][0]
    assert {"long_short_bruto_medio_pp", "long_short_bruto_t", "r2_transversal", "r2_transversal_t", "r2_transversal_p"} <= set(record)


# --- 14. the date of the training rule -------------------------------------------------------------------------------------------------

def test_training_respects_the_configured_known_date():
    d = _panel(companies=25, dates=14)
    d["formation_known_date"] = d["return_known_date"] + pd.offsets.QuarterEnd(2)  # known two quarters later
    y, xs, start = "return_future_pct_winsor", ["x1_winsor"], pd.Timestamp("2013-03-31")
    default = models.out_of_sample(d, y, xs, 0, start)
    later = models.out_of_sample(d, y, xs, 0, start, known="formation_known_date")
    assert (later.groupby("formation_date").linhas_treino.first() < default.groupby("formation_date").linhas_treino.first()).all()
    same = models.out_of_sample(d.assign(formation_known_date=d.return_known_date), y, xs, 0, start, known="formation_known_date")
    pd.testing.assert_frame_equal(same, default)
    p, checks = models.paired_oos(d, y, 0, "so_teste", xs, xs + ["ln_me"], start, known="formation_known_date")
    assert checks["treino_antes_de_t"] and (p.groupby("formation_date").linhas_treino.first() == later.groupby("formation_date").linhas_treino.first()).all()


def test_known_date_key_is_read_as_a_date_and_reaches_every_stage(tmp_path):
    d = _panel()
    d["formation_known_date"] = (d["return_known_date"] + pd.offsets.QuarterEnd(2)).dt.strftime("%Y-%m-%d")  # text in the file, a date in memory
    _write(tmp_path, d)
    execute(_config(tmp_path, grid={"known_date_column": "formation_known_date"}))
    execute(_config(tmp_path, name="padrao.json", output="padrao"))
    new, old = (pd.read_parquet(tmp_path / f"{o}/grade/previsoes.parquet", columns=["formation_date", "linhas_treino"]) for o in ("saida", "padrao"))
    assert new.linhas_treino.min() < old.linhas_treino.min()
    new, old = (pd.read_parquet(tmp_path / f"{o}/mesma_amostra/previsoes_mesma_amostra.parquet", columns=["linhas_treino"]) for o in ("saida", "padrao"))
    assert new.linhas_treino.min() < old.linhas_treino.min()
