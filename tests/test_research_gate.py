"""Quality gate of the research deliveries, on small synthetic deliveries: each rule passes when kept and fails when broken."""
import json

import numpy as np
import pandas as pd
import polars as pl
import pytest

from marketdata.validation.research_gate import FAIL, OK, ALERT, documented, market_value_scale_breaks, run, scale_rows

FEATURES = [{"name": "roa_pct", "source": "net_income", "denominator": "assets_average", "transform": "ratio_percent"},
            {"name": "ln_assets", "source": "assets", "transform": "log_positive"}]


def _base(rows=4):
    return pd.DataFrame({
        "company_id": ["A"] * 2 + ["B"] * (rows - 2), "signal_period": [f"2020Q{i % 4 + 1}" for i in range(rows)],
        "reference_date": ["2019-12-31", "2020-03-31", "2019-12-31", "2020-03-31"][:rows],
        "signal_date": pd.to_datetime(["2020-03-31", "2020-06-30", "2020-03-31", "2020-06-30"][:rows]),
        "entry_date": pd.to_datetime(["2020-04-01", "2020-07-01", "2020-04-01", "2020-07-01"][:rows]),
        "target_date": pd.to_datetime(["2020-06-30", "2020-09-30", "2020-06-30", "2020-09-30"][:rows]),
        "exit_date": pd.to_datetime(["2020-07-01", "2020-09-30", "2020-07-01", "2020-10-01"][:rows]),
        "formation_date": pd.to_datetime(["2020-03-31", "2020-06-30", "2020-03-31", "2020-06-30"][:rows]),
        "ticker": ["AAA3", "AAA3", "BBB3", "BBB3"][:rows],
        "presence": [1.0] * rows, "coverage_fraction": [1.0] * rows, "statement_age_days": [90] * rows,
        "net_income": [10.0, 12.0, -5.0, 3.0][:rows], "assets": [100.0, 110.0, 50.0, 55.0][:rows], "assets_average": [95.0, 105.0, 48.0, 52.0][:rows],
        "return_future_pct": [1.5, -2.0, 3.0, 0.5][:rows],
        "return_cross_check": ["concordante", "somente_b3", "concordante", "concordante"][:rows],
        "firm_id": [1, 1, 2, 2][:rows], "signal_period_id": [8080, 8081, 8080, 8081][:rows]})


def _delivery(tmp_path, base=None, dictionary=None, gretl_columns=None, **keys):
    folder = tmp_path / "base"
    folder.mkdir(exist_ok=True)
    b = _base() if base is None else base
    b = b.assign(roa_pct=100 * b.net_income / b.assets_average, ln_assets=np.log(b.assets)) if "roa_pct" not in b else b
    cfg = {"horizon_months": 3, "features": FEATURES, "minimum_presence": 0.95, "minimum_liquidity_coverage": 0.95, "maximum_statement_age_days": 184,
           "gretl_export": {"columns": {"firm_id": "firm", "signal_period_id": "period", "roa_pct": "roa"}}, **keys}
    (folder / "config_used.json").write_text(json.dumps(cfg), encoding="utf8")
    pl.from_pandas(b).write_parquet(folder / "base_principal.parquet")
    g = b[["firm_id", "signal_period_id", "roa_pct"]].rename(columns={"firm_id": "firm", "signal_period_id": "period", "roa_pct": "roa"})
    if gretl_columns:
        g = g.assign(**{c: 0 for c in gretl_columns})
    pl.from_pandas(g).write_parquet(folder / "base_gretl.parquet")
    names = {"firm_id": "firm", "signal_period_id": "period", "roa_pct": "roa"}
    variables = dictionary if dictionary is not None else list(b.columns)
    pl.DataFrame({"variable": variables, "gretl_name": [names.get(v, "") for v in variables]}).write_parquet(folder / "dicionario.parquet")
    (folder / "summary.json").write_text(json.dumps({"observations": len(b), "companies": int(b.company_id.nunique())}), encoding="utf8")
    return folder


def _situations(result, group="base"):
    return {c["checagem"]: c["situacao"] for c in result["checagens"][group]}


def test_a_clean_base_passes_every_rule(tmp_path):
    result = run(base=_delivery(tmp_path), output=tmp_path / "saida")
    s = _situations(result)
    assert all(s[k] == OK for k in ["chaves", "datas", "sobreposicao_estrita", "indicadores_recalculados", "limiares", "valores_finitos", "contagens",
                                    "dicionario_gretl", "dicionario_base"])
    assert s["fontes_retorno"] == ALERT  # one return with a single source
    assert json.loads((tmp_path / "saida" / "qualidade.json").read_text("utf8"))["situacao"] == ALERT


def test_each_broken_rule_fails(tmp_path):
    b = _base()
    b.loc[1, "signal_period"] = b.loc[0, "signal_period"]  # repeated key
    b.loc[3, "entry_date"] = pd.Timestamp("2020-06-15")  # starts before the previous exit (2020-07-01), and before its signal
    b = b.assign(roa_pct=100 * b.net_income / b.assets_average, ln_assets=np.log(b.assets))
    b.loc[2, "roa_pct"] = 99.0  # not its components
    b.loc[0, "presence"] = 0.5
    b.loc[1, "return_future_pct"] = np.nan
    result = run(base=_delivery(tmp_path, base=b, gretl_columns=["sem_nome"]))
    s = _situations(result)
    assert {k: s[k] for k in ["chaves", "datas", "sobreposicao_estrita", "indicadores_recalculados", "limiares", "valores_finitos", "dicionario_gretl"]} == {
        k: FAIL for k in ["chaves", "datas", "sobreposicao_estrita", "indicadores_recalculados", "limiares", "valores_finitos", "dicionario_gretl"]}
    assert result["situacao"] == FAIL



def test_an_exit_moved_back_by_the_endpoint_roll_needs_its_mark(tmp_path):
    b = _base()
    b.loc[1, "exit_date"] = pd.Timestamp("2020-09-29")  # one session before the target
    (tmp_path / "sem_marca").mkdir(); (tmp_path / "com_marca").mkdir()
    assert _situations(run(base=_delivery(tmp_path / "sem_marca", base=b)))["datas"] == FAIL
    b["exit_roll_sessions"] = [0, 1, 0, 0]  # v15 B2: the exit moved back to the last traded session
    assert _situations(run(base=_delivery(tmp_path / "com_marca", base=b)))["datas"] == OK

def test_scale_rows_and_scale_in_the_base(tmp_path):
    panel = pl.DataFrame({"company_id": ["A"] * 5 + ["B"] * 3, "reference_date": ["2019-12-31", "2020-03-31", "2020-06-30", "2020-09-30", "2020-12-31", "2019-12-31", "2020-03-31", "2020-06-30"],
                          "document_type": ["DFP", "ITR", "ITR", "ITR", "DFP", "DFP", "ITR", "ITR"],
                          "assets": [1e6, 1e3, 1.1e6, 1.2e6, 1.3e6, 5e4, 5.1e4, 5.2e4]})
    rows = scale_rows(panel)
    assert rows.select("company_id", "reference_date").rows() == [("A", "2020-03-31")]
    folder = tmp_path / "painel"
    folder.mkdir()
    panel.write_parquet(folder / "painel_fundamentos.parquet")
    pl.DataFrame({"variable": ["company_id", "reference_date", "document_type", "assets"]}).write_parquet(folder / "dicionario.parquet")
    result = run(base=_delivery(tmp_path), panel=folder)
    assert _situations(result, "painel")["escala_suspeita"] == ALERT
    assert _situations(result)["escala_na_base"] == FAIL  # base row A 2020-03-31 is the suspected one


def test_market_value_scale_break_between_neighbor_formations(tmp_path):
    b = _base().assign(estimation_id=lambda f: f.company_id + "|" + f.signal_period, market_value=[1.0e9, 1.0e9 * 0.98, 5.0e8, 5.0e8 * 1.03])
    assert market_value_scale_breaks(b).height == 0  # the changes follow the return of the window
    (tmp_path / "limpa").mkdir(); (tmp_path / "quebra").mkdir()
    assert _situations(run(base=_delivery(tmp_path / "limpa", base=b)))["escala_valor_mercado"] == OK
    b.loc[0, "market_value"] = 1.0e6  # shares read in thousands in the first formation of A
    rows = market_value_scale_breaks(b)
    assert rows.select("estimation_id", "power_of_ten").rows() == [("A|2020Q2", 3)]
    b.loc[3, "market_value"] = 5.0e8 * 1.03 * 100  # B 100 times above, beyond its return of 3%
    result = run(base=_delivery(tmp_path / "quebra", base=b))
    check = [c for c in result["checagens"]["base"] if c["checagem"] == "escala_valor_mercado"][0]
    assert check["situacao"] == ALERT and check["quebras"] == 2 and check["linhas"] == ["A|2020Q2", "B|2020Q4"]


def test_third_source_compounds_the_window(tmp_path):
    days = pd.bdate_range("2020-04-02", "2020-07-01")
    daily = pl.DataFrame({"ticker": ["AAA3"] * len(days), "data": list(days.date), "ret_ajustado": [(1.015) ** (1 / len(days)) - 1] * len(days)})
    path = tmp_path / "ff3.parquet"
    daily.write_parquet(path)
    result = run(base=_delivery(tmp_path), ff3_daily=path)
    ff3 = [c for c in result["checagens"]["base"] if c["checagem"] == "fontes_retorno"][0]["terceira_fonte_ff3"]
    assert ff3["janelas_comparaveis"] == 1 and ff3["confirmadas_1pp"] == 1


def test_documented_columns_follow_the_suffix_rules():
    variables = {"roa_pct", "assets"}
    assert documented("roa_pct_known_at_signal", variables) and documented("roa_pct_winsor_w25", variables) and documented("source_entry_snapshot", variables)
    assert not documented("roa_pct_known_at_signal", {"assets"}) and not documented("other", variables)


def test_availability_beta_months_and_winsor_bounds(tmp_path):
    """v15.5 checks: a used regressor available after the signal, a beta over the maximum months, a winsorized copy outside its bounds."""
    from marketdata.validation.research_gate import BETA_MAX_MONTHS, availability_beta_and_bounds
    base = pd.DataFrame({"estimation_id": ["A|2020Q2", "B|2020Q2"], "signal_date": ["2020-06-30"] * 2,
                         "roa_pct_available_from": ["2020-05-15", "2020-05-20"], "roa_pct_winsor": [1.0, 2.0], "beta_months": [60, 48]})
    pd.DataFrame({"variable": ["roa_pct"], "signal_date": ["2020-06-30"], "lower": [0.0], "upper": [3.0]}).to_parquet(tmp_path / "limites_winsorizacao.parquet")
    cfg = {"features": [{"name": "roa_pct", "source": "roa_ttm"}]}
    situation = lambda b: {c["checagem"]: c["situacao"] for c in availability_beta_and_bounds(tmp_path, b, cfg)}
    assert set(situation(base).values()) == {OK}
    late = base.assign(roa_pct_available_from=["2020-05-15", "2020-07-02"])
    assert situation(late)["disponibilidade_regressoras"] == FAIL
    assert situation(late.assign(roa_pct_winsor=[1.0, np.nan]))["disponibilidade_regressoras"] == OK  # inadmissible: NA, not used
    assert situation(base.assign(beta_months=[BETA_MAX_MONTHS + 1, 48]))["meses_do_beta"] == FAIL
    assert situation(base.assign(roa_pct_winsor=[1.0, 3.5]))["winsorizacao_nos_limites"] == FAIL


def test_presence_below_the_main_level_only_in_the_flexible_rows(tmp_path):
    """v15.5: a row with presence below 0.95 that is not of the flexible liquidity level breaks the rule of the formation."""
    from marketdata.validation.research_gate import MAIN_PRESENCE
    b = _base().assign(presence=[0.99, 0.92, 0.97, 0.96], liquidez_flexivel=[False, True, False, False])
    (tmp_path / "ok").mkdir(); (tmp_path / "falha").mkdir()
    check = lambda folder, frame: [c for c in run(base=_delivery(folder, base=frame))["checagens"]["base"] if c["checagem"] == "limiares"][0]
    assert check(tmp_path / "ok", b)["presenca_abaixo_do_nivel_principal_fora_do_flexivel"] == 0
    bad = check(tmp_path / "falha", b.assign(liquidez_flexivel=[False, False, False, False]))
    assert bad["presenca_abaixo_do_nivel_principal_fora_do_flexivel"] == 1 and bad["situacao"] == FAIL and MAIN_PRESENCE == 0.95


# v17: keys of quality_gate in the configuration, all off by default
ROA_CHECKED = {"name": "roa_pct", "source": "roa_ttm", "transform": "percent", "dependencies": ["net_income", "assets_average"],
               "checks": [{"operation": "ratio", "target": "roa_ttm", "numerator": "net_income", "denominator": "assets_average"}]}
STRICT = {"quality_gate": {"strict_checks": True}}


def _roa_base():
    b = _base().assign(roa_ttm=lambda f: f.net_income / f.assets_average, ln_assets=lambda f: np.log(f.assets))
    return b.assign(roa_pct=100 * b.roa_ttm, roa_pct_components_consistent=True)


def _check_of(result, code):
    return [c for c in result["checagens"]["base"] if c["checagem"] == code][0]


def _folder(tmp_path, name):
    (tmp_path / name).mkdir()
    return tmp_path / name


def test_the_new_checks_only_run_behind_their_keys(tmp_path):
    """Without the keys the result has the same checks and the same details of the earlier versions, even over a base that breaks them."""
    b = _roa_base()
    b["net_income"] = b.net_income * 2  # roa_ttm no longer is its components
    features = [ROA_CHECKED, {"name": "ln_me", "source": "nao_existe", "transform": "log_positive"}]
    result = run(base=_delivery(tmp_path, base=b, features=features, quality_gate={"require": True}))
    assert {"completos_recalculados", "winsor_admissivel", "excursao_quantidade", "capitalizacao_referencia"}.isdisjoint(_situations(result))
    check = _check_of(result, "indicadores_recalculados")
    assert check["situacao"] == OK and set(check) == {"checagem", "situacao", "descricao", "divergencias"}
    assert set(_check_of(result, "disponibilidade_regressoras")) == {"checagem", "situacao", "descricao", "linhas_por_regressora"}


def test_recomputed_indicators_reapply_the_checks_and_stop_skipping_columns(tmp_path):
    good = run(base=_delivery(_folder(tmp_path, "boa"), base=_roa_base(), features=[ROA_CHECKED], **STRICT))
    assert _situations(good)["indicadores_recalculados"] == OK
    b = _roa_base()
    b.loc[1, "net_income"] = 50.0  # the numerator is no longer the one behind roa_ttm, and the row says it is consistent
    bad = _check_of(run(base=_delivery(_folder(tmp_path, "quebra"), base=b, features=[ROA_CHECKED], **STRICT)), "indicadores_recalculados")
    assert bad["situacao"] == FAIL and bad["divergencias"]["roa_pct"]["falha_de_componentes_marcada_consistente"] == 1
    b.loc[1, "roa_pct_components_consistent"] = False  # the preparation marked it: nothing wrong
    marked = run(base=_delivery(_folder(tmp_path, "marcada"), base=b, features=[ROA_CHECKED], **STRICT))
    assert _situations(marked)["indicadores_recalculados"] == OK
    missing = [{**ROA_CHECKED, "dependencies": ["net_income", "coluna_fora"]}, {"name": "ln_me", "source": "market_value", "transform": "log_positive"}]
    result = _check_of(run(base=_delivery(_folder(tmp_path, "faltam"), base=_roa_base(), features=missing, **STRICT)), "indicadores_recalculados")
    assert result["situacao"] == ALERT and result["nao_verificadas"] == {"roa_pct": ["coluna_fora"], "ln_me": ["ln_me", "market_value"]}


def test_a_required_dependency_not_finite_and_an_inconsistent_flag_are_caught(tmp_path):
    b = _roa_base().assign(periodo_irregular=[False, True, False, False])
    b["assets_average_2"] = b.assets_average
    b.loc[2, "assets_average_2"] = np.nan
    feature = {**ROA_CHECKED, "dependencies": ["assets_average_2"], "inconsistent_flags": ["periodo_irregular"]}
    check = _check_of(run(base=_delivery(tmp_path, base=b, features=[feature], **STRICT)), "indicadores_recalculados")
    assert check["situacao"] == FAIL and check["divergencias"]["roa_pct"] == {"marca_de_inconsistencia_marcada_consistente": 1, "dependencia_nao_finita": 1}


def test_the_ttm_bridge_rule_is_reapplied_from_its_operands(tmp_path):
    rule = {"operation": "ttm_bridge", "target": "ttm", "current": "ytd", "annual": "fy", "comparative": "ytd_prior", "assets": "assets_average", "tolerance": 0.05}
    feature = {"name": "roa_pct", "source": "roa_ttm", "transform": "percent", "checks": [rule]}
    b = _roa_base().assign(ttm=[40., 42., 40., 40.], ytd=[10., 12., 10., 10.], fy=[40., 40., np.nan, 40.], ytd_prior=[10., 10., 10., 10.])
    b.loc[1, "ttm"] = 90.0
    bad = _check_of(run(base=_delivery(_folder(tmp_path, "a"), base=b, features=[feature], **STRICT)), "indicadores_recalculados")
    assert bad["divergencias"]["roa_pct"]["falha_de_componentes_marcada_consistente"] == 1  # row 2 has no annual operand: no divergence
    assert _situations(run(base=_delivery(_folder(tmp_path, "b"), base=b.assign(roa_pct_components_consistent=[True, False, True, True]), features=[feature], **STRICT)))["indicadores_recalculados"] == OK
    without = _check_of(run(base=_delivery(_folder(tmp_path, "c"), base=b.drop(columns="fy"), features=[feature], **STRICT)), "indicadores_recalculados")
    assert without["situacao"] == ALERT and without["nao_verificadas"] == {"roa_pct": ["fy"]}


def test_availability_covers_the_regressors_without_a_winsorized_copy(tmp_path):
    from marketdata.validation.research_gate import availability_beta_and_bounds
    base = pd.DataFrame({"signal_date": ["2020-06-30"] * 3, "ln_me": [1.0, 2.0, np.nan], "ln_me_available_from": ["2020-06-30", "2020-07-02", "2020-07-02"],
                         "complete_mercado": [True, True, False]})
    cfg = {"features": [{"name": "ln_me", "source": "market_value"}], "feature_sets": {"mercado": ["ln_me"]}}
    situation = lambda b, c: [x for x in availability_beta_and_bounds(tmp_path, b, c) if x["checagem"] == "disponibilidade_regressoras"][0]
    assert situation(base, cfg)["situacao"] == OK  # the rule of v15.5 needs the winsorized copy
    hit = situation(base, {**cfg, **STRICT})
    assert hit["situacao"] == FAIL and hit["linhas_por_regressora"] == {"ln_me": 1} and hit["sem_copia_winsorizada"] == ["ln_me"]
    assert situation(base.assign(complete_mercado=[True, False, False]), {**cfg, **STRICT})["situacao"] == OK  # known late, but out of the set that uses it


def _sets_base():
    b = _roa_base().assign(roa_pct_known_at_signal=True, roa_pct_mixed_scope=False, ln_assets_known_at_signal=True, ln_assets_components_consistent=True,
                           ln_assets_mixed_scope=False, complete_basico=True, roa_pct_admissible=True)
    return b.assign(roa_pct_winsor=b.roa_pct, roa_pct_winsor_w25=b.roa_pct, return_future_pct_winsor=b.return_future_pct)


SETS = dict(feature_sets={"basico": ["roa_pct", "ln_assets"]}, exclude_mixed_scope_features=True, winsorization_alternatives=[{"label": "w25"}],
            winsorization={"columns": ["return_future_pct", "roa_pct"], "na_inadmissible": True}, **STRICT)


def test_complete_sets_are_recomputed_against_the_column(tmp_path):
    good = _check_of(run(base=_delivery(_folder(tmp_path, "boa"), base=_sets_base(), **SETS)), "completos_recalculados")
    assert good["situacao"] == OK
    bad = _sets_base()
    bad.loc[1, "roa_pct_known_at_signal"] = False  # not known and still in the set
    wrong = _check_of(run(base=_delivery(_folder(tmp_path, "quebra"), base=bad, **SETS)), "completos_recalculados")
    assert wrong["situacao"] == FAIL and wrong["divergencias"] == {"basico": 1}
    absent = _check_of(run(base=_delivery(_folder(tmp_path, "falta"), base=_sets_base().drop(columns="ln_assets_mixed_scope"), **SETS)), "completos_recalculados")
    assert absent["situacao"] == ALERT and absent["nao_verificadas"] == {"basico": ["ln_assets_mixed_scope"]}


def test_a_winsorized_copy_is_null_exactly_where_the_value_is_not_admissible(tmp_path):
    assert _situations(run(base=_delivery(_folder(tmp_path, "boa"), base=_sets_base(), **SETS)))["winsor_admissivel"] == OK
    b = _sets_base()
    b.loc[0, "roa_pct_winsor"] = np.nan  # admissible and null
    b.loc[1, "roa_pct_admissible"] = False  # not admissible and with a value
    b.loc[1, "roa_pct_winsor_w25"] = np.nan
    b.loc[2, "return_future_pct_winsor"] = np.nan  # finite return without a copy
    check = _check_of(run(base=_delivery(_folder(tmp_path, "quebra"), base=b, **SETS)), "winsor_admissivel")
    assert check["situacao"] == FAIL and check["presente_sem_ser_admissivel"] == {"roa_pct_winsor": 1}
    assert check["nulo_com_valor_admissivel"] == {"roa_pct_winsor": 1, "return_future_pct_winsor": 1}


def _series(market_values, returns, company="A", start="2020-03-31"):
    days = pd.date_range(start, periods=len(market_values), freq="QE")
    return pd.DataFrame({"company_id": company, "estimation_id": [f"{company}|{d.date()}" for d in days], "formation_date": days,
                         "market_value": market_values, "return_future_pct": returns})


def test_quantity_excursion_goes_and_comes_back_outside_the_powers_of_ten():
    from marketdata.validation.research_gate import market_value_scale_breaks, quantity_excursions
    # 11 times for two formations (Altona), with the market value following a return of 10% a window
    b = _series([100., 110., 121. * 11, 133.1 * 11, 146.41, 161.05], [10.0] * 6)
    assert market_value_scale_breaks(b).height == 0  # the rule of 10^k does not see it
    rows = quantity_excursions(b)
    assert rows.select("first_formation", "last_formation", "formations").rows() == [(pd.Timestamp("2020-09-30").date(), pd.Timestamp("2020-12-31").date(), 2)]
    assert rows["factor"].item() == pytest.approx(11) and rows["linhas"].item() == "A|2020-09-30;A|2020-12-31"


def test_quantity_excursion_needs_the_way_back_the_size_and_neighbor_formations():
    from marketdata.validation.research_gate import quantity_excursions
    assert quantity_excursions(_series([100., 200., 200., 200.], [0.0] * 4)).height == 0  # a capital increase: it stays there
    assert quantity_excursions(_series([100., 150., 100., 100.], [0.0] * 4)).height == 0  # 1.5 times is below the limit
    assert quantity_excursions(_series([100., 170., 100., 100.], [0.0] * 4)).height == 1
    assert quantity_excursions(_series([100., 170., 125., 125.], [0.0] * 4)).height == 0  # back only to 25%
    assert quantity_excursions(_series([100., 170., 170., 100.], [0.0] * 4), formations=1).height == 0  # too long
    assert quantity_excursions(_series([100., 170., 100.], [70.0, -41.18, 0.0])).height == 0  # the return explains it
    gap = _series([100., 170., 100.], [0.0] * 3)
    gap.loc[2, "formation_date"] = pd.Timestamp("2021-06-30")
    assert quantity_excursions(gap).height == 0  # not 3 months apart: no comparison


def test_quantity_excursion_with_a_capital_event_is_kept_apart_and_reads_a_quantity_column():
    from marketdata.validation.research_gate import excursion_check, quantity_excursions
    b = _series([100., 170., 100., 100.], [0.0] * 4).assign(evento_societario=[None, "cisao", None, None])
    check, table = excursion_check(b, True)
    assert check["situacao"] == OK and check["excursoes"] == 0 and check["com_evento"] == 1 and table["com_evento"].item()
    q = b.assign(acoes=[10., 20., 10., 10.], market_value=[100.] * 4)
    assert quantity_excursions(q, column="acoes", events=()).height == 1 and quantity_excursions(q, events=()).height == 0
    check, table = excursion_check(q, {"column": "sem_coluna"})
    assert table is None and check["situacao"] == ALERT and check["executada"] is False and check["colunas_ausentes"] == ["sem_coluna"]


def _long_base():
    days = pd.date_range("2020-03-31", periods=5, freq="QE")
    return pd.DataFrame({"company_id": "A", "signal_period": [f"{d.year}Q{d.quarter}" for d in days], "reference_date": [str((d - pd.offsets.QuarterEnd(1)).date()) for d in days],
                         "signal_date": days, "formation_date": days, "entry_date": days + pd.Timedelta(days=1), "target_date": days + pd.offsets.QuarterEnd(1),
                         "exit_date": days + pd.offsets.QuarterEnd(1), "ticker": "AAA3", "presence": 1.0, "coverage_fraction": 1.0, "statement_age_days": 90,
                         "net_income": 10.0, "assets": 100.0, "assets_average": 95.0, "return_future_pct": 0.0, "return_cross_check": "concordante",
                         "firm_id": 1, "signal_period_id": range(8080, 8085), "market_value": [100., 100., 170., 100., 100.], "estimation_id": [f"A|{i}" for i in range(5)]})


def test_scale_checks_through_the_gate_report_a_check_that_did_not_run(tmp_path):
    gate = {"quality_gate": {"quantity_excursion": True, "reference_capitalization": "mktcap_ref"}}
    result = run(base=_delivery(_folder(tmp_path, "sem"), base=_long_base(), **gate), output=tmp_path / "saida")
    excursion, reference = _check_of(result, "excursao_quantidade"), _check_of(result, "capitalizacao_referencia")
    assert excursion["situacao"] == ALERT and excursion["excursoes"] == 1 and excursion["linhas"] == 1
    assert reference["situacao"] == ALERT and reference["executada"] is False and reference["colunas_ausentes"] == ["mktcap_ref"]
    assert (tmp_path / "saida" / "base_excursao_quantidade.parquet").exists() and "capitalizacao_referencia" in result["alertas"]
    assert not (tmp_path / "saida" / "base_capitalizacao_referencia.parquet").exists()
    near = _long_base().assign(mktcap_ref=[110., 90., 100., 150., np.nan])
    check = _check_of(run(base=_delivery(_folder(tmp_path, "perto"), base=near, **gate)), "capitalizacao_referencia")
    assert check["situacao"] == OK and check["executada"] and (check["comparadas"], check["sem_referencia"], check["divergentes"]) == (4, 1, 0)
    far = _long_base().assign(mktcap_ref=[110., 90., 40., 150., 300.])
    result = run(base=_delivery(_folder(tmp_path, "longe"), base=far, **gate), output=tmp_path / "saida2")
    check = _check_of(result, "capitalizacao_referencia")
    assert check["situacao"] == ALERT and check["divergentes"] == 2 and check["empresas"] == 1  # 170 / 40 and 100 / 300
    rows = pl.read_parquet(tmp_path / "saida2" / "base_capitalizacao_referencia.parquet")
    assert rows["estimation_id"].to_list() == ["A|2", "A|4"] and rows["ln_razao"][0] == pytest.approx(np.log(4.25))
    empty = _check_of(run(base=_delivery(_folder(tmp_path, "vazia"), base=_long_base().assign(mktcap_ref=np.nan), **gate)), "capitalizacao_referencia")
    assert empty["situacao"] == ALERT and empty["executada"] is False and empty["sem_referencia"] == 5


def test_recompute_feature_knows_log_ratio():
    from marketdata.validation.research_gate import recompute_feature
    frame = pd.DataFrame({"pl": [50.0, -5.0, 50.0], "me": [200.0, 200.0, 0.0]})
    out = recompute_feature(frame, {"source": "pl", "denominator": "me", "transform": "log_ratio"})
    assert out[0] == pytest.approx(np.log(0.25)) and out[1:].isna().all()


def test_profit_identity_finds_ttm_routes_that_stop_adding_up(tmp_path):
    from marketdata.validation.research_gate import profit_identity_rows
    # A closes; B is the Estrela 1T22 case (tax from another route); C differs by rounding; D lacks the discontinued value
    panel = pl.DataFrame({"company_id": ["A", "B", "C", "D"], "reference_date": ["2022-03-31"] * 4, "document_type": ["ITR"] * 4, "assets": [1.0] * 4,
                          "net_income_total_ttm": [-9_682_000.0, -9_682_000.0, 1_000_000_000.0, 50_000.0],
                          "profit_before_tax_ttm": [-4_953_000.0, -4_953_000.0, 1_400_000_000.0, 70_000.0],
                          "income_tax_ttm": [-4_729_000.0, 22_659_000.0, -399_990_000.0, -20_000.0],
                          "discontinued_profit_ttm": [0.0, 0.0, 0.0, None]})
    rows = profit_identity_rows(panel)
    assert rows.select("company_id", "classe").rows() == [("B", "material"), ("C", "arredondamento")]
    assert rows.filter(pl.col("company_id") == "B")["diferenca"].item() == -27_388_000.0
    folder = tmp_path / "painel"
    folder.mkdir()
    panel.write_parquet(folder / "painel_fundamentos.parquet")
    result = run(panel=folder, output=tmp_path / "qualidade")
    check = {c["checagem"]: c for c in result["checagens"]["painel"]}
    assert check["identidade_lucro_ttm"]["situacao"] == ALERT and check["identidade_lucro_ttm"]["linhas_material"] == 1
    assert check["identidade_lucro_trimestre"]["situacao"] == ALERT and check["identidade_lucro_trimestre"]["executada"] is False
    assert (tmp_path / "qualidade" / "painel_identidade_lucro_ttm.parquet").exists()
    closed = panel.filter(pl.col("company_id") == "A").with_columns(**{f"{t}_quarter": pl.col(f"{t}_ttm") for t in
                                                                      ["net_income_total", "profit_before_tax", "income_tax", "discontinued_profit"]})
    closed.write_parquet(folder / "painel_fundamentos.parquet")
    check = {c["checagem"]: c["situacao"] for c in run(panel=folder)["checagens"]["painel"]}
    assert check["identidade_lucro_ttm"] == OK and check["identidade_lucro_trimestre"] == OK
