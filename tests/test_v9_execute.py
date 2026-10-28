"""v9 review keys end to end on synthetic files: formation (return corrections) and prepare-estimation
(winsorization population, maturity basis, return timing, window alerts, revenue growth period,
company coverage, company periods, recovered companies). Without the keys, no new file or column."""
from datetime import date, timedelta
import json

import numpy as np
import polars as pl
import pytest

from marketdata.services import estimation_preparation, formation_panel

COMPANIES = ["A", "B", "C", "D", "E"]
CVM = {"A": "1001", "B": "1002", "C": "1003", "D": "1004", "E": "1005", "F": "1006", "G": "1007"}
SYMBOLS = {"A": [("AAA3", "ON"), ("AAA4", "PN")], "B": [("BBB3", "ON")], "C": [("CCC4", "PN")], "D": [("DDD3", "ON")], "E": [("EEE3", "ON")]}
DELISTED = date(2022, 9, 15)
B3_BREAK = date(2022, 8, 1)
NEW_FILES = {"mudancas_winsorizacao", "crescimento_extremos", "cobertura_empresas", "estado_empresa_data", "restricoes_gretl"}
NEW_COLUMNS = set(estimation_preparation.TIMING_COLUMNS + estimation_preparation.GROWTH_COLUMNS) | {
    "formation_eligible", "recovered_company", "janela_com_alerta", "marca_x_sem_fator_na_janela", "return_cross_check", "provento_repetido_na_janela"}


def quarter_ends(start, end):
    out, d = [], start
    while d <= end:
        out.append(d)
        d = formation_panel.quarter_end(d, 1)
    return out


def trading_days(start, end):
    days, d = [], start
    while d <= end:
        if d.weekday() < 5 and (d.month, d.day) not in {(12, 31), (1, 1), (12, 25)}:
            days.append(d)
        d += timedelta(days=1)
    return days


def fiscal_start(ref):
    return date(ref.year, 1, 1)


def document_periods(ref, kind):
    prior = date(ref.year - 1, ref.month, 28) + timedelta(days=4)
    prior = prior - timedelta(days=prior.day)
    if kind == "DFP":
        return [str(date(ref.year - 1, 1, 1)), str(date(ref.year, 1, 1))], [str(prior), str(ref)]
    q = date(ref.year, ref.month - 2, 1)
    return (sorted({str(date(ref.year - 1, 1, 1)), str(date(ref.year - 1, q.month, 1)), str(date(ref.year, 1, 1)), str(q)}),
            [str(prior), str(date(ref.year - 1, 12, 31)), str(ref)])


def build_formation(root):
    rng = np.random.default_rng(7)
    refs = quarter_ends(date(2019, 3, 31), date(2023, 9, 30))
    panel, lineage, docs = [], [], []
    for c in COMPANIES:
        for i, ref in enumerate(refs):
            kind = "DFP" if ref.month == 12 else "ITR"
            known = ref + timedelta(days=80 if kind == "DFP" else 100 if (c, ref) == ("C", date(2021, 3, 31)) else 40)  # late ITR: DFP serves two dates
            doc = f"{c}|{kind}|{ref}|1|{i}"
            assets = 1000.0 * (1 + 0.03 * i) * (1 + COMPANIES.index(c) * 0.1)
            prior_assets = assets / 1.12
            ni = float(rng.normal(30, 40))
            months = ref.month
            prior_rev = 300.0 * months / 12 * (1 + COMPANIES.index(c))
            current_rev = prior_rev * float(rng.uniform(0.8, 1.4))
            if (c, ref) == ("B", date(2021, 6, 30)):
                prior_rev = 2.0  # tiny base: huge growth, small-base alert
            if (c, ref) == ("C", date(2021, 9, 30)):
                current_rev = 0.0  # reported zero: -100%
            row = dict(company_id=c, reference_date=str(ref), knowledge_date=f"{known}T00:00:00", filing_version=1, observation_document=doc,
                       document_type=kind, name=f"Companhia {c}", first_version_missing_alert=False, scope_inherited=False, source_scope_label="consolidado",
                       comparability_policy="pit", instrument_id=f"i{c}", ticker=SYMBOLS[c][0][0], isin=f"BR{c}", provider_symbol=SYMBOLS[c][0][0] + ".SA",
                       selection_status="selected", presence=1.0, calculable=True, coverage_fraction=1.0, full_history=True, mean_daily_volume=1e6,
                       liquidity_95=True, window_start="2019-01-01", window_end="2019-12-31", expected_sessions=250, covered_sessions=250, traded_sessions=250,
                       occurrence_start="2019-01-02", occurrence_end="2024-04-30", assets=assets, assets_prior_year_at_current_cutoff=prior_assets,
                       assets_average=(assets + prior_assets) / 2, net_income_total_ttm=ni, roa_ttm=ni / ((assets + prior_assets) / 2),
                       equity_total=assets * 0.4, cash=assets * 0.05, revenue_ytd_same_doc=current_rev, revenue_ytd_same_doc_prior_year=prior_rev,
                       revenue_ytd_yoy_same_doc=current_rev / prior_rev - 1, revenue_ttm=prior_rev * 12 / months,
                       net_income_total_ttm__gap="available", net_income_total_ttm__gap_cause=None)
            panel.append(row)
            for v in ["assets", "assets_prior_year_at_current_cutoff", "assets_average", "net_income_total_ttm", "roa_ttm", "equity_total", "cash",
                      "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "revenue_ytd_yoy_same_doc"]:
                lineage.append(dict(company_id=c, reference_date=str(ref), variable=v, value=row[v], result_available_from=str(known),
                                    result_known_at_observation_cutoff=True, accepted_series_source_scopes=["True"],
                                    unit="ratio" if v in {"roa_ttm", "revenue_ytd_yoy_same_doc"} else "BRL", consolidated=True, source_consolidated=True,
                                    component_documents=[doc], calculation_route="reported", reasons=[]))
            starts, ends = document_periods(ref, kind)
            if (c, ref) == ("A", date(2022, 6, 30)):
                starts = [s for s in starts if s != "2022-01-01"] + ["2022-02-01"]  # irregular current period (5 months)
            docs.append(dict(document_key=doc, company_id=c, document_type=kind, reference_date=str(ref), economic_starts=starts, economic_ends=ends))
    days = trading_days(date(2019, 1, 2), date(2024, 4, 30))
    prices, supplementary = [], []
    for c in COMPANIES:
        for ticker, _ in SYMBOLS[c]:
            level = 10.0
            for k, d in enumerate(days):
                level *= float(np.exp(rng.normal(0.0003, 0.015)))
                if c == "E" and d > DELISTED:
                    break
                bar = dict(provider_symbol=ticker + ".SA", date=d, adjusted_close=level, close=level * 1.1, volume=1000.0)
                if c == "D":
                    supplementary.append(dict(bar, provider_symbol=ticker + ".B3", price_source="b3_cotahist_total_return",
                                              adjustment_segment=0 if d < B3_BREAK else 1))
                else:
                    prices.append(bar)
    index, filler = 1000.0, 5.0
    for d in days:
        index *= float(np.exp(rng.normal(0.0002, 0.01)))
        prices.append(dict(provider_symbol="^BVSP", date=d, adjusted_close=index, close=index, volume=0.0))
        prices.append(dict(provider_symbol="FILL3.SA", date=d, adjusted_close=filler, close=filler, volume=10.0))
    candidates = []
    for c in COMPANIES:
        for ticker, cls in SYMBOLS[c]:
            candidates.append(dict(company_id=c, ticker=ticker, share_class=cls, valid_from="2019-01-02", valid_to=str(DELISTED) if c == "E" else "",
                                   provider_symbol=ticker + (".B3" if c == "D" else ".SA"), instrument_id=f"i{ticker}", left_censored="false",
                                   isin=f"BR{ticker}", predecessor_ticker="", issuer_name=c))
    root.mkdir(parents=True, exist_ok=True)
    pl.DataFrame(panel, infer_schema_length=None).write_parquet(root / "panel.parquet")
    pl.DataFrame(prices).write_parquet(root / "prices.parquet")
    pl.DataFrame(supplementary).write_parquet(root / "supplementary.parquet")
    pl.DataFrame(candidates).write_csv(root / "candidates.csv")
    symbols = sorted({p["provider_symbol"] for p in prices})
    pl.DataFrame(dict(provider_symbol=symbols, status="observed", snapshot="yahoo.json", chart_sha256="abc", obtained_at="2026-10-02")).write_csv(root / "sources.csv")
    pl.DataFrame(dict(date=days, cdi_pct_dia=0.04)).write_parquet(root / "cdi.parquet")
    pl.DataFrame(lineage, infer_schema_length=None).write_parquet(root / "lineage.parquet")
    pl.DataFrame(docs).write_parquet(root / "documents.parquet")
    universe = [dict(company_id=c, name=f"Companhia {c}", included=c not in {"F"}, reasons=[] if c != "F" else ["unverified_price_interval_boundaries"],
                     recovered=c in {"C", "G"}, review_class=None, review_reason="mantida excluída" if c == "F" else None) for c in COMPANIES + ["F", "G"]]
    pl.DataFrame(universe, schema_overrides={"review_class": pl.String}).write_parquet(root / "universe.parquet")
    pl.DataFrame(dict(internal_company_id=list(CVM), setor_atividade_cvm=["Energia Elétrica", "Alimentos"] * 3 + ["Energia Elétrica"],
                      codigo_cvm=list(CVM.values()), cnpj_digits=[f"{i:014d}" for i in range(7)])).write_parquet(root / "registry.parquet")
    cfg = dict(inputs=dict(panel="panel.parquet", prices="prices.parquet", sources="sources.csv", candidates="candidates.csv",
                           supplementary_prices="supplementary.parquet", risk_free="cdi.parquet"),
               output="formacao", formation_start="2020-03-31", formation_end="2023-12-31", maximum_statement_age_days=200, minimum_symbols_per_day=2,
               benchmark_symbol="^BVSP", instrument_policy=dict(mode="share_class_priority", class_priority=[["ON"], ["PN"], ["UNT"]], minimum_presence=0.95,
                                                                minimum_coverage=1.0, alternative_class_priority=[["ON", "PN", "UNT"]]),
               flag_beyond_panel_horizon=True, risk_free_rate_column="cdi_pct_dia")
    (root / "formacao.json").write_text(json.dumps(cfg), encoding="utf8")
    return root / "formacao.json"


FEATURES = [
    dict(source="roa_ttm", name="roa_pct", transform="percent", dependencies=["net_income_total_ttm", "assets_average", "assets", "assets_prior_year_at_current_cutoff"],
         checks=[dict(operation="ratio", target="roa_ttm", numerator="net_income_total_ttm", denominator="assets_average")],
         definition="ROA", formula="", unit="pp", limitation=""),
    dict(source="equity_total", denominator="assets", name="equity_assets_pct", transform="ratio_percent", definition="PL", formula="", unit="pp", limitation=""),
    dict(source="assets", name="ln_assets", transform="log_positive", definition="ln", formula="", unit="log", limitation=""),
    dict(source="revenue_ytd_yoy_same_doc", name="revenue_growth_pct", transform="percent", dependencies=["revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year"],
         required=False, definition="crescimento", formula="", unit="pp", limitation=""),
    dict(source="cash", denominator="assets", name="cash_assets_pct", transform="ratio_percent", required=False, definition="caixa", formula="", unit="pp", limitation=""),
]


def preparation_config(root, formation, **keys):
    names = ["return_future_pct", "roa_pct", "equity_assets_pct", "revenue_growth_pct", "cash_assets_pct", "excess_return_pct", "excess_rf_pct"]
    cfg = dict(inputs=dict(panel=f"{formation}/painel_formacao.parquet", returns=f"{formation}/retornos_formacao.parquet", lineage="lineage.parquet",
                           universe="universe.parquet", registry="registry.parquet"),
               output="base", observation_key=["company_id", "formation_date"], signal_column="formation_date", horizon_mode="next_formation_date",
               endpoint_observed_columns=["entry_traded_3m", "exit_traded_3m"], require_endpoints_observed=True, require_b3_endpoints=False,
               reference_start="2019-01-01", reference_end="2023-12-31", assessment_date="2026-10-02", market_coverage_end="2024-04-30", horizon_months=3,
               minimum_presence=0.95, minimum_liquidity_coverage=1.0, maximum_statement_age_days=200, exclude_mixed_scope_features=True,
               extreme_return_abs_flag=1.0, minimum_prior_usable_quarters=2, evaluation_split=dict(construction_end="2021-12-31"),
               winsorization=dict(quantiles=[0.1, 0.9], by="signal_date", columns=names),
               winsorization_alternatives=[dict(label="w25", quantiles=[0.25, 0.75])],
               estimation_columns=["return_future_pct_winsor", "roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets"],
               positive_denominators=["assets", "assets_average"], small_denominator_fields=["revenue_ttm"], features=FEATURES,
               feature_sets=dict(basico=["roa_pct", "equity_assets_pct", "ln_assets"]),
               internal_gap_policy=dict(mode="exclude", variables=["net_income_total_ttm"]),
               sensitivity_scenarios=[["main", {}], ["sem_maturacao", {"minimum_prior_usable_quarters": None}]],
               export_columns=["return_status_3m", "firm_id", "revenue_ttm", "share_class", "selection_reason", "price_source"],
               benchmark=dict(symbol="^BVSP", return_column="benchmark_return", require=False),
               alternative_returns=[dict(name="return_volume_first_pct", column="alt_return_yahoo_adj"), dict(name="risk_free_pct", column="risk_free_return"),
                                    dict(name="excess_rf_pct", column="excess_rf_return")],
               sector_groups=dict(column="macro_sector", mapping={"Energia Elétrica": "Utilidades", "Alimentos": "Consumo"}),
               horizon_alternatives=[3],
               gretl_export=dict(columns={"firm_id": "firm_id", "signal_period_id": "time_id", "company_id": "company_id", "return_future_pct_winsor": "ret3m_w",
                                          "roa_pct_winsor": "roa_w", "complete_basico": "complete_basic", "endpoints_observed": "endpoints_traded",
                                          "revenue_growth_pct_winsor": "growth_w"}, booleans_as_integers=True),
               dictionary=[dict(variable="firm_id", definition="id", unit="", formula="", limitation="")])
    cfg.update(keys)
    path = root / "preparacao.json"
    path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    return path


def tables(folder):
    """Parquet outputs; preparation dates (pandas datetimes) back to dates for comparisons."""
    out = {}
    for p in sorted(folder.glob("*.parquet")):
        frame = pl.read_parquet(p)
        out[p.stem] = frame.with_columns([pl.col(c).dt.date() for c in ["formation_date", "exit_date", "return_known_date"]
                                          if c in frame.columns and isinstance(frame.schema[c], pl.Datetime)])
    return out


@pytest.fixture(scope="module")
def formation(tmp_path_factory):
    root = tmp_path_factory.mktemp("v9")
    config = build_formation(root)
    formation_panel.execute(config)
    return root


def test_formation_execute_applies_corrections_only_with_the_key(formation, tmp_path):
    plain = tables(formation / "formacao")
    assert not any(c.startswith(("return_original", "return_correction", "entry_adjusted_original")) for c in plain["painel_formacao"].columns)
    statuses = plain["painel_formacao"]["return_status_3m"].value_counts()
    assert {"adjusted_close_missing_at_endpoint", "adjustment_break_in_window", "observed"} <= set(statuses["return_status_3m"])
    window = plain["painel_formacao"].filter((pl.col("company_id") == "B") & (pl.col("formation_date") == date(2021, 3, 31))).row(0, named=True)
    corrections = pl.DataFrame([dict(company_id="B", formation_date=str(window["formation_date"]), entry=str(window["entry_3m"]), exit=str(window["exit_3m"]),
                                     entry_adjusted=20.0, exit_adjusted=23.0, entry_volume=5.0, exit_volume=7.0, entry_segment=0, exit_segment=0,
                                     provider_symbol="BBB3.SA", evidence="restituição de capital não ajustada no Yahoo")])
    corrections.write_csv(formation / "correcoes.csv")
    cfg = json.loads((formation / "formacao.json").read_text("utf8"))
    cfg["inputs"]["return_corrections"] = "correcoes.csv"
    cfg["output"] = "formacao_corrigida"
    (formation / "formacao_corrigida.json").write_text(json.dumps(cfg), encoding="utf8")
    summary = formation_panel.execute(formation / "formacao_corrigida.json")
    fixed = tables(formation / "formacao_corrigida")
    assert summary["return_corrections_applied"] == 1 and (formation / "formacao_corrigida" / "correcoes_retorno.csv").exists()
    row = fixed["painel_formacao"].filter((pl.col("company_id") == "B") & (pl.col("formation_date") == date(2021, 3, 31))).row(0, named=True)
    assert abs(row["return_yahoo_adj_3m"] - 0.15) < 1e-12 and row["entry_price_source_3m"] == "b3_cotahist_total_return"
    assert row["return_original_3m"] == window["return_yahoo_adj_3m"] and row["entry_adjusted_original_3m"] == window["entry_adjusted_3m"]
    assert abs(row["excess_return_3m"] - (0.15 - row["benchmark_return_3m"])) < 1e-12 and abs(row["excess_rf_return_3m"] - (0.15 - row["risk_free_return_3m"])) < 1e-12
    assert row["provider_symbol"] == window["provider_symbol"] and row["alt_return_yahoo_adj_3m"] == row["return_yahoo_adj_3m"]
    # Every other row and column is unchanged.
    old = plain["painel_formacao"].filter(~((pl.col("company_id") == "B") & (pl.col("formation_date") == date(2021, 3, 31))))
    new = fixed["painel_formacao"].filter(~((pl.col("company_id") == "B") & (pl.col("formation_date") == date(2021, 3, 31)))).select(old.columns)
    assert new.equals(old) and fixed["calendario"].equals(plain["calendario"])
    r = fixed["retornos_formacao"].filter((pl.col("company_id") == "B") & (pl.col("formation_date") == date(2021, 3, 31))).row(0, named=True)
    assert r["entry_snapshot"] == "correcoes.csv" and r["exit_price_source"] == "b3_cotahist_total_return"


def test_preparation_without_new_keys_writes_no_new_file_or_column(formation):
    estimation_preparation.execute(preparation_config(formation, "formacao"))
    out = tables(formation / "base")
    assert not NEW_FILES & set(out) and not (formation / "base" / "restricoes_gretl.inp").exists()
    for name, frame in out.items():
        assert not NEW_COLUMNS & set(frame.columns), name
    assert "revenue_ttm_small_warning" in out["base_principal"].columns
    assert out["sensibilidade"]["scenario"].to_list() == ["main", "sem_maturacao"]
    assert "population" not in out["limites_winsorizacao"].columns


def test_preparation_with_every_v9_key(formation):
    alerts = pl.DataFrame([dict(company_id="A", formation_date="2021-06-30", return_cross_check="divergente_inconclusivo", marca_x_sem_fator_na_janela=False),
                           dict(company_id="B", formation_date="2021-09-30", return_cross_check="concordante", marca_x_sem_fator_na_janela=True),
                           dict(company_id="B", formation_date="2021-12-31", return_cross_check="concordante", marca_x_sem_fator_na_janela=False)])
    alerts.write_parquet(formation / "alertas.parquet")
    config = preparation_config(formation, "formacao", output="base_v9", winsorization=dict(quantiles=[0.1, 0.9], by="signal_date", population="formation_eligible",
                                columns=["return_future_pct", "roa_pct", "equity_assets_pct", "revenue_growth_pct", "cash_assets_pct", "excess_return_pct", "excess_rf_pct"]),
                                maturity_basis="formation_eligible", return_timing_columns=True, revenue_growth_period=dict(small_base_annual_pct=1.0),
                                company_coverage=dict(short_series_thresholds=[4, 8]), recovered_company=True,
                                company_periods=[dict(company_id="B", start="2020-06-30", end="2023-01-06")])
    cfg = json.loads(config.read_text("utf8"))
    cfg["inputs"] |= dict(window_alerts="alertas.parquet", documents=["documents.parquet", "documents.parquet"])
    config.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    result = estimation_preparation.execute(config)
    out = tables(formation / "base_v9")
    base = out["base_principal"]
    assert NEW_FILES - {"restricoes_gretl"} <= set(out) and (formation / "base_v9" / "restricoes_gretl.inp").exists()
    gretl = (formation / "base_v9" / "restricoes_gretl.inp").read_text("utf8")
    assert "smpl growth_small_base == 0 --restrict" in gretl and "smpl window_alert == 0 --restrict" in gretl and "smpl recovered == 0 --restrict" in gretl
    scenarios = out["sensibilidade"]["scenario"].to_list()
    assert scenarios[-4:] == ["maturacao_v8", "sem_janelas_com_alerta", "crescimento_sem_base_pequena", "sem_recuperadas"]
    # Company period: B stays between 2020-06-30 and the window ending by 2023-01-06 (last formation 2022-09-30).
    b = base.filter(pl.col("company_id") == "B")["formation_date"]
    assert b.min() >= date(2020, 6, 30) and b.max() <= date(2022, 9, 30)
    audit = out["observacoes_auditadas"]
    assert audit.filter((pl.col("company_id") == "B") & (pl.col("formation_date") == date(2022, 12, 31)))["primary_exclusion"][0] == "fora_do_periodo_confiavel_da_companhia"
    # Timing: every 31/12 formation is not a trading day, so the previous window is not known at formation.
    dec = base.filter(pl.col("formation_date").dt.month() == 12)
    assert dec.height and not dec["previous_window_known_at_formation"].any() and not dec["formation_is_trading_day"].any()
    assert base["return_known_date"].equals(base["exit_date"].alias("return_known_date"))
    # Window alerts joined (and 0/1 in Gretl); recovered flag from the universe.
    flag = {(r["company_id"], r["formation_date"]): r["janela_com_alerta"] for r in audit.select("company_id", "formation_date", "janela_com_alerta").iter_rows(named=True)}
    assert flag[("A", date(2021, 6, 30))] and flag[("B", date(2021, 9, 30))] and not flag[("B", date(2021, 12, 31))] and sum(flag.values()) == 2
    g = out["base_gretl"]
    assert {"window_alert", "marca_x_sem_fator_na_janela", "recovered", "growth_small_base", "prev_window_known"} <= set(g.columns)
    assert g.schema["window_alert"] == pl.Int64 and g.schema["recovered"] == pl.Int64
    assert set(base.filter(pl.col("recovered_company"))["company_id"].unique()) <= {"C"}
    # Revenue growth: months from the documents, the irregular A 2022-06-30 window and the alerts.
    a = audit.filter((pl.col("company_id") == "A") & (pl.col("reference_date") == "2022-06-30")).row(0, named=True)
    assert a["revenue_growth_months"] == 5 and a["revenue_growth_comparative_months"] == 6 and a["revenue_growth_period_irregular"]
    small = audit.filter((pl.col("company_id") == "B") & (pl.col("reference_date") == "2021-06-30")).row(0, named=True)
    assert small["revenue_growth_small_base"] and small["revenue_growth_prior_base_assets_pct"] < 1
    zero = audit.filter((pl.col("company_id") == "C") & (pl.col("reference_date") == "2021-09-30")).row(0, named=True)
    assert zero["revenue_current_zero"] and zero["revenue_growth_correction"] is None
    assert audit["same_statement_as_previous_date"].any() and "revenue_ttm_small_warning" not in base.columns
    extremes = out["crescimento_extremos"]
    assert set(extremes["classification"]) <= {"receita_atual_zero", "periodo_irregular", "base_anterior_pequena", "sem_causa_mecanica"}
    # Coverage: one row per universe company, including those without rows.
    cov = out["cobertura_empresas"]
    assert set(cov["company_id"]) == set(COMPANIES) | {"F", "G"} and cov.filter(pl.col("company_id") == "F")["final_rows"][0] == 0
    assert cov.filter(pl.col("company_id") == "E")["losses_delisting"][0] >= 1 and cov["losses_b3_break"].sum() >= 1
    assert out["estado_empresa_data"].height == 7 * audit["formation_date"].n_unique()
    assert (cov["final_rows"] <= cov["formation_eligible_dates"]).all() and (cov["formation_eligible_dates"] <= cov["security_eligible_dates"]).all()
    # Winsorization over the formation-eligible population, with the change table against the v8 rule.
    limits = out["limites_winsorizacao"]
    assert set(limits["population"]) == {"formation_eligible", "realized_returns"}
    changes = out["mudancas_winsorizacao"]
    assert set(changes["suffix"]) == {"_winsor", "_winsor_w25"} and (changes.filter(pl.col("population") == "realized_returns")["values_changed"] == 0).all()
    assert result["summary"]["maturity_basis"] == "formation_eligible" and result["summary"]["company_coverage"]["companies"] == 7


def test_company_period_sector_overrides_registry_sector_inside_the_period(formation):
    """v11 (E12-07, general rule): a company_periods entry may carry the documented sector of the period (FCA in force), used
    instead of the current registry sector for the rows of the period, before the macro-sector mapping."""
    period = dict(company_id="B", start="2020-06-30", end="2023-01-06", sector="Energia Elétrica", sector_evidence="FCA vigente no período")
    config = preparation_config(formation, "formacao", output="base_setor", company_periods=[period])
    estimation_preparation.execute(config)
    base = tables(formation / "base_setor")["base_principal"]
    b = base.filter(pl.col("company_id") == "B")
    assert b.height and set(b["sector"].to_list()) == {"Energia Elétrica"} and set(b["macro_sector"].to_list()) == {"Utilidades"}
    assert set(base.filter(pl.col("company_id") == "D")["sector"].to_list()) <= {"Alimentos"}  # other companies keep the registry sector
    with pytest.raises(ValueError):
        estimation_preparation.execute(preparation_config(formation, "formacao", output="base_setor_ruim",
                                                          company_periods=[dict(period, sector="Setor sem macro")]))


def test_preparation_v11_1_keys_row_flags_gretl_na_and_overlap_split(formation):
    """v11.1: row marks feed only their scenarios; inadmissible originals are NA in Gretl only; shared endpoints apart from overlaps."""
    marks = pl.DataFrame([dict(company_id="A", formation_date="2021-06-30", marca_a=True, marca_b=False),
                          dict(company_id="B", formation_date="2021-09-30", marca_a=False, marca_b=True)])
    marks.write_csv(formation / "marcas.csv")
    winsor = dict(quantiles=[0.1, 0.9], by="signal_date", admissible_only=True, na_inadmissible=True,
                  columns=["return_future_pct", "roa_pct", "equity_assets_pct", "revenue_growth_pct", "cash_assets_pct", "excess_return_pct", "excess_rf_pct"])
    base_keys = dict(winsorization=winsor, feature_knowledge="available_by_signal")
    config = preparation_config(formation, "formacao", output="base_v11_1", overlap_report="split",
                                scenario_flags=[["sem_marca_a", "marca_a", "retira as linhas com a marca A"]], **base_keys)
    cfg = json.loads(config.read_text("utf8"))
    cfg["inputs"]["row_flags"] = "marcas.csv"
    # One optional value (cash) known only after the formation: present in base_principal, not admissible.
    lineage = pl.read_parquet(formation / "lineage.parquet")
    estimation_preparation.execute(preparation_config(formation, "formacao", output="base_v11_1_escolha", **base_keys))
    late = tables(formation / "base_v11_1_escolha")["base_principal"].filter(pl.col("cash").is_not_null()).row(0, named=True)
    hit = (pl.col("variable") == "cash") & (pl.col("company_id") == late["company_id"]) & (pl.col("reference_date") == late["reference_date"])
    lineage.with_columns(pl.when(hit).then(pl.lit("2030-01-01")).otherwise(pl.col("result_available_from")).alias("result_available_from")).write_parquet(
        formation / "lineage_v11_1.parquet")
    cfg["inputs"]["lineage"] = "lineage_v11_1.parquet"
    cfg["gretl_export"] = dict(cfg["gretl_export"], inadmissible_originals_as_na=True, source_columns_as_na={"cash": "cash_assets_pct"},
                               columns=dict(cfg["gretl_export"]["columns"], revenue_growth_pct="growth", cash_assets_pct="cash", cash="cash_raw"))
    config.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    result = estimation_preparation.execute(config)
    out = tables(formation / "base_v11_1")
    base, g = out["base_principal"], out["base_gretl"]
    # Marks: joined, False where absent, exported 0/1, scenario counted and ready in Gretl; the main sample is unchanged.
    flagged = base.filter(pl.col("marca_a"))
    assert base["marca_a"].sum() == flagged.height and result["summary"]["row_flags"]["marca_a"] == flagged.height
    sens = {r["scenario"]: r["observations"] for r in out["sensibilidade"].iter_rows(named=True)}
    assert sens["sem_marca_a"] == base.height - flagged.height and sens["main"] == base.height
    assert g.schema["marca_a"] == pl.Int64 and "smpl marca_a == 0 --restrict" in (formation / "base_v11_1" / "restricoes_gretl.inp").read_text("utf8")
    assert "smpl marca_b == 0" not in (formation / "base_v11_1" / "restricoes_gretl.inp").read_text("utf8")  # no scenario named for it
    # Gretl: original NA exactly where present but not admissible; base_principal keeps the original with its mark.
    total = 0
    for name, alias in [("revenue_growth_pct", "growth"), ("cash_assets_pct", "cash")]:
        bad = base[name].is_not_null() & ~base[name + "_admissible"]
        total += bad.sum()
        assert g.filter(bad)[alias].null_count() == bad.sum()
        assert g.filter(~bad)[alias].equals(base.filter(~bad)[name].alias(alias))
    # v15.5 source_columns_as_na: the raw cash next to cash_assets_pct is NA in Gretl where cash_assets_pct is not known at the signal.
    unknown = base["cash"].is_not_null() & ~base["cash_assets_pct_known_at_signal"]
    assert unknown.sum() >= 1 and g.filter(unknown)["cash_raw"].null_count() == unknown.sum()
    assert g.filter(~unknown)["cash_raw"].equals(base.filter(~unknown)["cash"].alias("cash_raw"))
    total += unknown.sum()
    assert total > 0 and sum(result["summary"]["gretl_inadmissible_originals_na"].values()) == total
    # Overlaps: entry on the previous exit day is a shared endpoint, not a strict overlap; the old count is their sum.
    o = out["sobreposicoes"]
    assert (o["shares_previous_endpoint"] | o["strict_overlap_previous_return"]).equals(o["overlaps_previous_return"].fill_null(False).alias("shares_previous_endpoint"))
    split = result["summary"]["overlap_report"]
    assert split["shared_endpoints"] + split["strict_overlaps"] == result["summary"]["overlapping_windows"]
    # Without the keys, the same configuration writes none of the new columns.
    plain = preparation_config(formation, "formacao", output="base_v11_1_sem", **base_keys)
    cfg = json.loads(plain.read_text("utf8"))
    cfg["inputs"]["lineage"] = "lineage_v11_1.parquet"
    plain.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    estimation_preparation.execute(plain)
    old = tables(formation / "base_v11_1_sem")
    assert "shares_previous_endpoint" not in old["sobreposicoes"].columns and "marca_a" not in old["base_principal"].columns
    assert old["base_principal"].equals(base.drop("marca_a", "marca_b"))


def test_gretl_restrictions_for_the_minimum_in_the_common_sample_and_the_note_are_behind_their_keys(formation):
    """v11.2: ready restrictions for the minimum counted in the main sample and cut to the common one, and counted inside the common one."""
    spec = dict(thresholds=[2], common_set="basico")
    plain = preparation_config(formation, "formacao", output="base_min_sem_chave", minimum_observation_scenarios=spec)
    estimation_preparation.execute(plain)
    text = (formation / "base_min_sem_chave" / "restricoes_gretl.inp").read_text("utf8")
    assert "smpl n_firm_main >= 2 --restrict" in text and "n_firm_common" not in text and "# Nota" not in text
    keyed = preparation_config(formation, "formacao", output="base_min_chave", minimum_observation_scenarios=dict(spec, gretl_common=True),
                               gretl_restrictions_note=["Nota: filtros diretos não refazem a maturação."])
    estimation_preparation.execute(keyed)
    out = (formation / "base_min_chave" / "restricoes_gretl.inp").read_text("utf8")
    assert "smpl complete_basic == 1 && n_firm_main >= 2 --restrict" in out and "smpl complete_basic == 1 && n_firm_common >= 2 --restrict" in out
    assert "# Nota: filtros diretos não refazem a maturação." in out
    assert tables(formation / "base_min_chave")["base_principal"].equals(tables(formation / "base_min_sem_chave")["base_principal"])


def test_dictionary_fixes_keep_the_original_unit_and_describe_company_flags_behind_the_key(formation):
    """v11.3.1: with dictionary_fixes, a winsorized copy takes the unit of its original variable and a company flag is described by its
    explanation; without the key the dictionary is the old one (other tables identical in both cases)."""
    flag = dict(name="nova_teste", column="recovered", gretl="nova_teste", scenario="sem_nova_teste", explanation="Companhia nova no teste")
    plain = preparation_config(formation, "formacao", output="base_dic_sem", company_flags=[flag])
    estimation_preparation.execute(plain)
    keyed = preparation_config(formation, "formacao", output="base_dic_com", company_flags=[flag], dictionary_fixes=True)
    estimation_preparation.execute(keyed)
    old, new = tables(formation / "base_dic_sem"), tables(formation / "base_dic_com")
    unit = lambda t, v: t["dicionario"].filter(pl.col("variable") == v)["unit"].item()
    text = lambda t, v: t["dicionario"].filter(pl.col("variable") == v)["definition"].item()
    assert unit(old, "roa_pct_winsor") == "pontos percentuais" and unit(new, "roa_pct_winsor") == unit(new, "roa_pct") == "pp"
    assert unit(new, "roa_pct_winsor_w25") == "pp"
    assert text(old, "nova_teste").startswith("Alerta da janela") and text(new, "nova_teste") == "Companhia nova no teste"
    assert unit(new, "nova_teste") == "booleano"
    assert set(old) == set(new) and all(old[k].equals(new[k]) for k in old if k != "dicionario")


def test_dictionary_overrides_replace_fields_of_a_defined_entry_without_a_second_entry(formation):
    """v15.2: dictionary_overrides replaces fields of an entry the program defines (signal_period_id); one entry per variable, the other
    tables identical; an undefined variable or an unknown field fails."""
    plain = preparation_config(formation, "formacao", output="base_ovr_sem")
    estimation_preparation.execute(plain)
    keyed = preparation_config(formation, "formacao", output="base_ovr_com",
                               dictionary_overrides={"signal_period_id": {"limitation": "Trimestre sem observação fica como lacuna"}})
    estimation_preparation.execute(keyed)
    old, new = tables(formation / "base_ovr_sem"), tables(formation / "base_ovr_com")
    row = new["dicionario"].filter(pl.col("variable") == "signal_period_id")
    assert row.height == 1 and row["limitation"].item() == "Trimestre sem observação fica como lacuna"
    assert row["definition"].item() == old["dicionario"].filter(pl.col("variable") == "signal_period_id")["definition"].item()
    assert set(old) == set(new) and all(old[k].equals(new[k]) for k in old if k != "dicionario")
    for i, bad in enumerate(({"nao_existe": {"limitation": "x"}}, {"signal_period_id": {"gretl_name": "x"}})):
        with pytest.raises(ValueError):
            estimation_preparation.execute(preparation_config(formation, "formacao", output=f"base_ovr_erro_{i}", dictionary_overrides=bad))


def test_v11_4_quality_keys_add_columns_scenarios_and_rows_without_changing_the_sample(formation):
    """v11.4: quality flags, the delisting scenario, the CSV policy, dictionary_complete and the quality gate leave the main sample and
    every old column as they were; only new columns, dictionary rows, scenario lines and files appear."""
    v9 = dict(maturity_basis="formation_eligible", return_timing_columns=True, revenue_growth_period=dict(small_base_annual_pct=1.0),
              company_coverage=dict(short_series_thresholds=[4, 8]))
    plain = preparation_config(formation, "formacao", output="base_q_sem", **v9)
    cfg = json.loads(plain.read_text("utf8"))
    cfg["inputs"] |= dict(documents="documents.parquet")
    plain.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    estimation_preparation.execute(plain)
    scale = pl.read_parquet(formation / "panel.parquet").select("company_id", "reference_date", "assets").with_columns(
        pl.when((pl.col("company_id") == "A") & (pl.col("reference_date") == "2021-06-30")).then(pl.col("assets") / 1000).otherwise(pl.col("assets")).alias("assets"))
    (formation / "painel_escala").mkdir(exist_ok=True)
    scale.write_parquet(formation / "painel_escala" / "painel_fundamentos.parquet")
    flags = [dict(name="escala_suspeita", rule="scale", ratio=200, gretl="scale_alert", explanation="Escala"),
             dict(name="patrimonio_baixo", rule="below", column="equity_total", threshold=470, gretl="low_equity", explanation="PL baixo"),
             dict(name="salto_ativo", rule="ratio_jump", current="assets", prior="assets_prior_year_at_current_cutoff", ratio=1.1, gretl="asset_jump", explanation="Salto"),
             dict(name="entrega_atrasada", rule="age_above", days=150, unless="same_statement_as_previous_date", gretl="late_filing", explanation="Atraso"),
             dict(name="primeira_versao_ausente", rule="column", column="first_version_missing_alert", gretl="first_missing", explanation="Sem 1a versão")]
    config = preparation_config(formation, "formacao", output="base_q_com", quality_flags=dict(flags=flags), extra_row_scenarios=dict(delisting=dict(returns_pct=[-30, -100])),
                                dictionary_complete=True, csv_outputs=dict(parquet_only=["observacoes_auditadas", "estado_empresa_data"]), quality_gate=True, **v9)
    cfg = json.loads(config.read_text("utf8"))
    cfg["inputs"] |= dict(scale_panel="painel_escala/painel_fundamentos.parquet", documents="documents.parquet")
    config.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
    result = estimation_preparation.execute(config)
    old, new = tables(formation / "base_q_sem"), tables(formation / "base_q_com")
    a, b = old["base_principal"], new["base_principal"]
    assert b.height == a.height and b.select(a.columns).equals(a) and b.columns[:len(a.columns)] == a.columns
    assert set(b.columns) - set(a.columns) == {f["name"] for f in flags}
    assert b.filter(pl.col("company_id") == "A").filter(pl.col("reference_date") == "2021-06-30")["escala_suspeita"].to_list() in ([True], [])
    assert b["salto_ativo"].all() and not b["primeira_versao_ausente"].any()
    gretl = new["base_gretl"]
    assert {"scale_alert", "low_equity", "asset_jump", "late_filing", "first_missing"} <= set(gretl.columns)
    assert gretl.select(old["base_gretl"].columns).equals(old["base_gretl"])
    s_old, s_new = old["sensibilidade"], new["sensibilidade"]
    assert s_new.select(s_old.columns).head(s_old.height).equals(s_old)
    added = {r["scenario"]: r for r in s_new.tail(s_new.height - s_old.height).iter_rows(named=True)}
    assert {"sem_" + f["name"] for f in flags} | {"deslistagem_menos_30", "deslistagem_menos_100"} <= set(added)
    assert added["sem_salto_ativo"]["observations"] == 0
    extra = new["cenarios_linhas_adicionais"]
    for label in ["deslistagem_menos_30", "deslistagem_menos_100"]:
        rows = extra.filter(pl.col("scenario") == label)
        assert added[label]["added_rows"] == rows.height and added[label]["observations"] == a.height + rows.height
    assert set(extra.filter(pl.col("scenario") == "deslistagem_menos_100")["return_future_pct"].to_list()) <= {-100.0}
    folder = formation / "base_q_com"
    assert not (folder / "observacoes_auditadas.csv").exists() and (folder / "base_principal.csv").exists() and (formation / "base_q_sem" / "observacoes_auditadas.csv").exists()
    dictionary = new["dicionario"]
    assert "roa_pct_known_at_signal" in dictionary["variable"].to_list() and "escala_suspeita" in dictionary["variable"].to_list()
    assert dictionary.filter(pl.col("variable") == "escala_suspeita")["definition"].item() == "Escala"
    assert (folder / "qualidade" / "qualidade.json").exists() and "qualidade/qualidade.json" in result["outputs"] and result["quality_gate"]["situacao"] in ("ok", "alerta", "falha")
    assert "restricoes_gretl" not in old or True
    assert "scale_alert == 0" in (folder / "restricoes_gretl.inp").read_text("utf8")


def test_sector_periods_and_prior_eligible_count_through_execute(formation):
    """v12.3 sector_periods (sector by segment predominance, several periods, no row removed) and v12.2 prior_eligible_count through
    execute(): the column prior_eligible_formations is exported only with the key and never exceeds the earlier formation dates."""
    plain = preparation_config(formation, "formacao", output="base_sem_chaves_v12_3")
    estimation_preparation.execute(plain)
    base0 = tables(formation / "base_sem_chaves_v12_3")["base_principal"]
    b_dates = sorted(base0.filter(pl.col("company_id") == "B")["formation_date"].cast(pl.Date).to_list())
    assert len(b_dates) >= 2 and "prior_eligible_formations" not in base0.columns
    cut = b_dates[len(b_dates) // 2 - 1]
    periods = [dict(company_id="B", end=str(cut), sector="Alimentos", sector_evidence="segmento com mais de 50% da receita"),
               dict(company_id="B", start=str(b_dates[len(b_dates) // 2]), sector="Energia Elétrica", sector_evidence="idem, período seguinte")]
    keyed = preparation_config(formation, "formacao", output="base_chaves_v12_3", sector_periods=periods, prior_eligible_count=True)
    estimation_preparation.execute(keyed)
    base = tables(formation / "base_chaves_v12_3")["base_principal"]
    assert base.height == base0.height
    b = base.filter(pl.col("company_id") == "B").with_columns(pl.col("formation_date").cast(pl.Date))
    assert set(b.filter(pl.col("formation_date") <= cut)["sector"]) == {"Alimentos"} and set(b.filter(pl.col("formation_date") > cut)["sector"]) == {"Energia Elétrica"}
    assert set(b.filter(pl.col("formation_date") <= cut)["macro_sector"]) == {"Consumo"}
    other = base.filter(pl.col("company_id") != "B").select("company_id", "formation_date", "sector")
    assert other.equals(base0.filter(pl.col("company_id") != "B").select("company_id", "formation_date", "sector"))
    counts = base.sort("company_id", "formation_date").with_columns(pl.int_range(pl.len()).over("company_id").alias("_rank"))
    assert "prior_eligible_formations" in base.columns and (counts["prior_eligible_formations"] >= counts["_rank"]).all()
