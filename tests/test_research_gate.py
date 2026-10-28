"""Quality gate of the research deliveries, on small synthetic deliveries: each rule passes when kept and fails when broken."""
import json

import numpy as np
import pandas as pd
import polars as pl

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


def _delivery(tmp_path, base=None, dictionary=None, gretl_columns=None):
    folder = tmp_path / "base"
    folder.mkdir(exist_ok=True)
    b = _base() if base is None else base
    b = b.assign(roa_pct=100 * b.net_income / b.assets_average, ln_assets=np.log(b.assets)) if "roa_pct" not in b else b
    cfg = {"horizon_months": 3, "features": FEATURES, "minimum_presence": 0.95, "minimum_liquidity_coverage": 0.95, "maximum_statement_age_days": 184,
           "gretl_export": {"columns": {"firm_id": "firm", "signal_period_id": "period", "roa_pct": "roa"}}}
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
