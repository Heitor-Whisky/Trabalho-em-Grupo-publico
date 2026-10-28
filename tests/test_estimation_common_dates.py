"""Common formation dates in prepare-estimation: signal column, observation key, quarter targets,
provider endpoints, feature sets, maturation rule, time split and per-date winsorization."""
import numpy as np
import pandas as pd
import pytest

from marketdata.services.estimation_preparation import GROWTH_COLUMNS, TIMING_COLUMNS, prepare_frame, winsorize

DATES = ["2022-03-31", "2022-06-30", "2022-09-30", "2022-12-31", "2023-03-31", "2023-06-30"]


def rows_and_metadata():
    rows, metadata = [], []
    for company in ["A", "B"]:
        for i, formation in enumerate(DATES):
            f = pd.Timestamp(formation)
            # The December statement (known in February) serves March and June: no first-quarter filing yet.
            ref = "2022-12-31" if formation == "2023-06-30" else str((f - pd.DateOffset(months=3)).date())
            known = str((pd.Timestamp(ref) + pd.Timedelta(days=45)).date())
            entry = f + pd.Timedelta(days=1); target = (f + pd.offsets.QuarterEnd(1)).normalize(); exit_ = target
            rows.append(dict(company_id=company, formation_date=formation, next_formation_date=str(target.date()), reference_date=ref,
                             knowledge_date=known, observation_document=company + ref, filing_version=1,
                             assets=100., ratio=-.2, extra=5. if i >= 2 else np.nan, presence=.99, coverage_fraction=1., full_history=True, calculable=True,
                             instrument_id=company + "I", provider_symbol=company + ".SA", selection_status="selected",
                             occurrence_start="2020-01-01", occurrence_end="2025-12-31", return_yahoo_adj_3m=0.1 * i,
                             entry_3m=entry, target_3m=target, exit_3m=exit_, entry_adjusted_3m=10., exit_adjusted_3m=10. * (1 + 0.1 * i),
                             technical_available_3m=True, entry_traded_3m=True, exit_traded_3m=(company, formation) != ("B", "2022-06-30")))
            for v in ["assets", "ratio", "extra"]:
                metadata.append(dict(company_id=company, reference_date=ref, variable=v, value=rows[-1][v], result_available_from=known,
                                     result_known_at_observation_cutoff=True, accepted_series_source_scopes=["True"]))
    meta = pd.DataFrame(metadata).drop_duplicates(["company_id", "reference_date", "variable"])
    return pd.DataFrame(rows), meta


def config(**patch):
    cfg = dict(horizon_months=3, reference_start="2011-01-01", reference_end="2025-12-31", market_coverage_end="2026-10-01", assessment_date="2026-10-02",
               maximum_statement_age_days=200, minimum_presence=.95, minimum_liquidity_coverage=1., require_b3_endpoints=False,
               exclude_mixed_scope_features=True, positive_denominators=["assets"],
               observation_key=["company_id", "formation_date"], signal_column="formation_date", horizon_mode="next_formation_date",
               endpoint_observed_columns=["entry_traded_3m", "exit_traded_3m"],
               features=[dict(source="assets", name="ln_assets", transform="log_positive"), dict(source="ratio", name="ratio_pct", transform="percent"),
                         dict(source="extra", name="extra_pct", transform="percent", required=False)],
               feature_sets={"basico": ["ln_assets", "ratio_pct"], "ampliado": ["ln_assets", "ratio_pct", "extra_pct"]})
    return {**cfg, **patch}


def test_common_dates_keep_a_statement_serving_two_dates_and_use_formation_as_signal():
    d, m = rows_and_metadata()
    audit, s, losses = prepare_frame(d, m, config())
    assert len(s) == 11 and s.signal_date.min() == pd.Timestamp("2022-03-31")
    assert audit.loc[audit.primary_exclusion.eq("endpoint_not_observed"), "company_id"].tolist() == ["B"]
    assert s.statement_age_days.max() == 181 and s.estimation_id.tolist()[-1] == "B|2023Q2"
    assert s[s.reference_date.eq("2022-12-31")].signal_date.dt.strftime("%Y-%m-%d").tolist() == ["2023-03-31", "2023-06-30"] * 2
    assert s.complete_basico.all() and s.complete_ampliado.sum() == 8  # extra is missing on the first two dates of each company
    assert "endpoints_observed" in audit and "b3_both_endpoints" not in audit


def test_inconsistent_flags_take_the_value_out_of_the_sets_that_use_it():
    """v15.5 features[].inconsistent_flags (revenue_growth_period_irregular): the flagged finite value is not consistent, so the row leaves
    the sets with the regressor but stays in the sample and in the sets without it."""
    d, m = rows_and_metadata()
    _, before, _ = prepare_frame(d, m, config())
    hit = before.index[before.complete_ampliado.astype(bool)][0]
    key = tuple(before.loc[hit, ["company_id", "formation_date"]])
    d["periodo_irregular"] = False
    d.loc[(d.company_id == key[0]) & (pd.to_datetime(d.formation_date) == pd.Timestamp(key[1])), "periodo_irregular"] = True
    features = [dict(f, inconsistent_flags=["periodo_irregular"]) if f["name"] == "extra_pct" else f for f in config()["features"]]
    _, after, _ = prepare_frame(d, m, config(features=features))
    row = after[(after.company_id == key[0]) & (after.formation_date == key[1])].iloc[0]
    assert len(after) == len(before) and row.complete_basico and not row.complete_ampliado and not row.extra_pct_components_consistent
    assert after.complete_ampliado.sum() == before.complete_ampliado.sum() - 1
    with pytest.raises(ValueError, match="inconsistent_flags"):
        prepare_frame(d.drop(columns="periodo_irregular"), m, config(features=features))


def test_duplicate_observation_key_fails_but_duplicate_reference_is_allowed():
    d, m = rows_and_metadata()
    with pytest.raises(ValueError, match="Duplicate company"):
        prepare_frame(pd.concat([d, d.iloc[[0]]]), m, config())


def test_quarter_target_rule_rejects_windows_not_ending_at_next_formation_date():
    d, m = rows_and_metadata()
    d.loc[0, "target_3m"] = d.loc[0, "target_3m"] + pd.Timedelta(days=1); d.loc[0, "exit_3m"] = d.loc[0, "target_3m"]
    audit, s, _ = prepare_frame(d, m, config())
    assert audit.primary_exclusion.iloc[0] == "invalid_prices_or_dates" and len(s) == 10


def test_maturation_counts_only_prior_usable_rows_and_runs_last():
    d, m = rows_and_metadata()
    audit, s, losses = prepare_frame(d, m, config(minimum_prior_usable_quarters=2))
    a = s[s.company_id.eq("A")].signal_date.dt.strftime("%Y-%m-%d").tolist()
    assert a == DATES[2:]
    # B lost 2022-06-30 to the endpoint rule, so its third usable date is 2022-12-31.
    assert s[s.company_id.eq("B")].signal_date.min() == pd.Timestamp("2022-12-31")
    assert losses.step.iloc[-1] == "insufficient_prior_history" and losses.removed.iloc[-1] == 4


def test_time_split_and_feature_set_validation():
    d, m = rows_and_metadata()
    audit, s, _ = prepare_frame(d, m, config(evaluation_split={"construction_end": "2022-12-31"}))
    assert set(s.split) == {"construction", "test"} and (s.loc[s.split.eq("test"), "signal_date"] > pd.Timestamp("2022-12-31")).all()
    with pytest.raises(ValueError, match="não configuradas"):
        prepare_frame(d, m, config(feature_sets={"x": ["nope"]}))


def test_winsorization_by_date_uses_only_that_cross_section():
    sample = pd.DataFrame(dict(signal_date=pd.to_datetime(["2022-03-31"] * 4 + ["2022-06-30"] * 4), x=[1., 2., 3., 100., 10., 20., 30., np.nan]))
    bounds, notes = winsorize(sample, dict(winsorization=dict(quantiles=[0.25, 0.75], by="signal_date", columns=["x"])), ["x"])
    first = sample.loc[sample.signal_date.eq("2022-03-31"), "x_winsor"].tolist()
    assert first == [1.75, 2., 3., 27.25] and np.isnan(sample.x_winsor.iloc[-1])
    assert [b["n"] for b in bounds] == [4, 3] and bounds[0]["signal_date"] == "2022-03-31" and "dentro de cada signal_date" in notes[0]["formula"]
    plain = pd.DataFrame(dict(x=[1., 2., 3., 100.]))
    b2, n2 = winsorize(plain, dict(winsorization=dict(quantiles=[0.0, 0.5], columns=["x"])), ["x"])
    assert plain.x_winsor.tolist() == [1., 2., 2.5, 2.5] and b2[0]["changed"] == 2 and "retrospectivamente" in n2[0]["limitation"]
    b3, n3 = winsorize(plain, dict(winsorization=dict(quantiles=[0.0, 0.25], columns=["x"])), ["x"], suffix="_winsor_w25")
    assert plain.x_winsor_w25.tolist() == [1., 1.75, 1.75, 1.75] and plain.x_winsor.tolist() == [1., 2., 2.5, 2.5] and n3[0]["suffix"] == "_winsor_w25"


def test_benchmark_excess_return_is_optional_and_can_be_required():
    d, m = rows_and_metadata()
    d["benchmark_return_3m"] = [0.05] * len(d)
    d.loc[0, "benchmark_return_3m"] = np.nan
    bench = {"symbol": "^BVSP", "return_column": "benchmark_return", "require": False}
    audit, s, losses = prepare_frame(d, m, config(benchmark=bench))
    assert len(s) == 11 and s.benchmark_available.sum() == 10 and np.isnan(s.excess_return_pct.iloc[0])
    row = s.iloc[1]
    assert abs(row.excess_return_pct - (row.return_future_pct - 5.0)) < 1e-12 and row.benchmark_symbol == "^BVSP"
    assert "benchmark_unavailable" not in losses.step.tolist()
    _, s2, l2 = prepare_frame(d, m, config(benchmark=dict(bench, require=True)))
    assert len(s2) == 10 and l2.loc[l2.step.eq("benchmark_unavailable"), "removed"].item() == 1


def test_alternative_returns_are_carried_without_selecting_rows():
    d, m = rows_and_metadata()
    d["alt_return_yahoo_adj_3m"] = [0.2] * len(d)
    d.loc[3, "alt_return_yahoo_adj_3m"] = np.nan
    audit, s, losses = prepare_frame(d, m, config(alternative_returns=[{"name": "return_alt_pct", "column": "alt_return_yahoo_adj"}]))
    base, s0, _ = prepare_frame(d, m, config())
    assert len(s) == len(s0) and abs(s.return_alt_pct.dropna().iloc[0] - 20.0) < 1e-12 and s.return_alt_pct.isna().sum() == 1


def test_without_new_keys_nothing_changes():
    d, m = rows_and_metadata()
    audit, s, losses = prepare_frame(d, m, config())
    assert not any(c.startswith(("benchmark_", "excess_")) for c in audit.columns)
    assert "benchmark_unavailable" not in losses.step.tolist()
    # v9 keys absent: no new column, step or reason; the keys at their defaults give the same frames.
    v9 = {"formation_eligible", "recovered_company", "janela_com_alerta"} | set(TIMING_COLUMNS) | set(GROWTH_COLUMNS)
    assert not v9 & set(audit.columns) and "fora_do_periodo_confiavel_da_companhia" not in losses.step.tolist()
    assert losses.step.tolist() == ["outside_reference_period", "invalid_signal_date", "ambiguous_reference", "repeated_investment_window",
                                    "another_signal_in_quarter", "stale_statement", "liquidity_unavailable_or_below_threshold",
                                    "instrument_or_return_unavailable", "invalid_prices_or_dates", "endpoint_not_observed", "missing_or_invalid_feature",
                                    "feature_not_known_at_signal", "mixed_scope_feature", "invalid_denominator"]
    a2, s2, l2 = prepare_frame(d, m, config(maturity_basis="usable_rows", company_periods=[], return_timing_columns=False))
    pd.testing.assert_frame_equal(a2, audit); pd.testing.assert_frame_equal(s2, s); pd.testing.assert_frame_equal(l2, losses)
    w = dict(winsorization=dict(quantiles=[0.1, 0.9], by="signal_date", columns=["ratio_pct"]))
    one, two = s.copy(), s.copy()
    assert winsorize(one, w, ["ratio_pct"]) == winsorize(two, w, ["ratio_pct"], population=None)
    pd.testing.assert_frame_equal(one, two)


def test_sector_groups_map_and_fail_on_unmapped():
    from marketdata.services.estimation_preparation import sector_groups
    spec = {"column": "macro_sector", "mapping": {"Energia Elétrica": "Utilidades", "Emp. Adm. Part. - Energia Elétrica": "Utilidades"}}
    out = sector_groups(pd.Series(["Energia Elétrica", "Emp. Adm. Part. - Energia Elétrica", None]), spec)
    assert out.tolist()[:2] == ["Utilidades", "Utilidades"] and pd.isna(out.iloc[2])
    with pytest.raises(ValueError, match="Setores sem grupo"):
        sector_groups(pd.Series(["Bancos"]), spec)


# --- v9 review keys ---------------------------------------------------------------------------------

from marketdata.services import estimation_preparation as ep


def test_maturity_basis_counts_formation_eligible_dates_without_requiring_returns():
    d, m = rows_and_metadata()
    _, old, _ = prepare_frame(d, m, config(minimum_prior_usable_quarters=2))
    audit, new, losses = prepare_frame(d, m, config(minimum_prior_usable_quarters=2, maturity_basis="formation_eligible"))
    # B lost 2022-06-30 to the endpoint rule (a return step): it still counts as an earlier eligible date.
    assert old[old.company_id.eq("B")].signal_date.min() == pd.Timestamp("2022-12-31")
    assert new[new.company_id.eq("B")].signal_date.min() == pd.Timestamp("2022-09-30") and len(new) == len(old) + 1
    b = audit[audit.company_id.eq("B")].set_index(audit[audit.company_id.eq("B")].signal_date.dt.strftime("%Y-%m-%d"))
    assert b.formation_eligible.tolist() == [False, False, True, True, True, True]
    assert b.exclusion_reasons["2022-06-30"] == ["endpoint_not_observed", "insufficient_prior_history"]
    assert losses.step.iloc[-1] == "insufficient_prior_history"
    # The mask counts formation-eligible dates under either basis; only the sample follows maturity_basis.
    a2, _, _ = prepare_frame(d, m, config(minimum_prior_usable_quarters=2, company_coverage=True))
    b2 = a2[a2.company_id.eq("B")]
    assert b2.formation_eligible.tolist() == [False, False, True, True, True, True]
    with pytest.raises(ValueError, match="maturity_basis"):
        prepare_frame(d, m, config(maturity_basis="observed"))
    rule = dict(inputs={}, maturity_basis="formation_eligible", minimum_prior_usable_quarters=4)
    assert ep.auto_scenarios(rule, set()) == [("maturacao_v8", {"maturity_basis": "usable_rows"})]
    assert ep.auto_scenarios(rule, {"maturacao_v8"}) == []
    # v14: without a maturity rule the other basis changes nothing, so the scenario is not generated
    assert ep.auto_scenarios(dict(rule, minimum_prior_usable_quarters=None), set()) == []


def test_formation_eligible_mask_never_uses_realized_returns():
    d, m = rows_and_metadata()
    d["exit_traded_3m"] = True
    # B's window formed 2022-09-30 loses its return and exits 2023-01-02, after the next formation date (2022-12-31).
    lost = d.copy()
    row = lost.company_id.eq("B") & lost.formation_date.eq("2022-09-30")
    lost.loc[row, "exit_traded_3m"] = False; lost.loc[row, "exit_3m"] = pd.Timestamp("2023-01-02")
    masks = {}
    for label, panel in [("observed", d), ("lost", lost)]:
        for basis in ["usable_rows", "formation_eligible"]:
            a, s, _ = prepare_frame(panel, m, config(minimum_prior_usable_quarters=3, maturity_basis=basis, company_coverage=True))
            assert (~a.included_main | a.formation_eligible).all()
            masks[label, basis] = a.set_index(["company_id", "formation_date"]).formation_eligible
            if (label, basis) == ("lost", "usable_rows"):
                b = a.set_index(["company_id", "formation_date"]).loc["B"]
                assert b.formation_eligible["2022-12-31"] and b.exclusion_reasons["2022-12-31"] == ["insufficient_prior_history"]
    for mask in masks.values():
        pd.testing.assert_series_equal(mask, masks["observed", "usable_rows"])


def test_winsorization_population_for_indicators_and_sample_bounds_for_returns():
    sample = pd.DataFrame(dict(signal_date=pd.to_datetime(["2022-03-31"] * 3), x=[1., 2., 3.], return_future_pct=[1., 2., 30.]))
    population = pd.DataFrame(dict(signal_date=pd.to_datetime(["2022-03-31"] * 5), x=[1., 2., 3., 10., 20.], return_future_pct=[np.nan] * 5))
    cfg = dict(winsorization=dict(quantiles=[0.25, 0.75], by="signal_date", columns=["x", "return_future_pct"]))
    bounds, notes = winsorize(sample, cfg, ["x"], population=population)
    assert sample.x_winsor.tolist() == [2., 2., 3.]  # population quartiles 2 and 10
    assert sample.return_future_pct_winsor.tolist() == [1.5, 2., 16.]  # sample quartiles
    x, r = bounds
    assert (x["lower"], x["upper"], x["n"], x["n_sample"], x["changed"], x["population"]) == (2., 10., 5, 3, 1, "formation_eligible")
    assert r["population"] == "realized_returns" and "conhecido só na saída" in notes[1]["limitation"] and "população elegível" in notes[0]["formula"]
    changes = ep.winsorization_changes(sample, cfg, ["x"], population)
    row = changes.loc[changes.variable.eq("x")].iloc[0]
    assert (row.old_upper, row.new_upper, row.values_changed) == (2.5, 10., 2) and changes.loc[changes.variable.eq("return_future_pct"), "values_changed"].item() == 0
    assert ep.return_columns(dict(alternative_returns=[dict(name="alt_pct")], winsorization={})) >= {"return_future_pct", "excess_return_pct", "alt_pct"}


def test_return_timing_columns():
    d, m = rows_and_metadata()
    # Windows ending at 2022-12-31 exit on the next trading day (31/12 is never a B3 session).
    late = d.next_formation_date.eq("2022-12-31")
    d.loc[late, "exit_3m"] = pd.Timestamp("2023-01-02")
    audit, s, _ = prepare_frame(d, m, config(return_timing_columns=True))
    a = audit[audit.company_id.eq("A")].set_index(audit[audit.company_id.eq("A")].signal_date.dt.strftime("%Y-%m-%d"))
    assert a.return_known_date.equals(a.exit_date)
    assert pd.isna(a.previous_window_known_at_formation["2022-03-31"]) and pd.isna(a.formation_is_trading_day["2022-03-31"])
    assert not a.previous_window_known_at_formation["2022-12-31"] and not a.formation_is_trading_day["2022-12-31"]
    assert a.previous_window_exit_date["2022-12-31"] == pd.Timestamp("2023-01-02") and a.previous_window_known_at_formation["2023-03-31"]
    assert len(s) == len(prepare_frame(d, m, config())[1])  # columns only
    with pytest.raises(ValueError, match="next_formation_date"):
        prepare_frame(d.drop(columns="next_formation_date"), m, config(return_timing_columns=True))



def test_return_timing_reads_the_window_exit_from_exits_that_did_not_roll():
    d, m = rows_and_metadata()
    late = d.next_formation_date.eq("2022-12-31")
    d.loc[late, "exit_3m"] = pd.Timestamp("2023-01-02")
    d["exit_roll_sessions_3m"] = 0
    # B2 (v15): one company's exit without a trade moves back one session; the window still exits on 2023-01-02
    moved = late & d.company_id.eq("A")
    d.loc[moved, ["exit_3m", "exit_roll_sessions_3m"]] = [pd.Timestamp("2022-12-30"), 1]
    audit, _, _ = prepare_frame(d, m, config(return_timing_columns=True))
    a = audit[audit.company_id.eq("A")].set_index(audit[audit.company_id.eq("A")].signal_date.dt.strftime("%Y-%m-%d"))
    assert a.previous_window_exit_date["2022-12-31"] == pd.Timestamp("2023-01-02")
    assert a.return_known_date.equals(a.exit_date)
    d.loc[moved, "exit_3m"] = pd.Timestamp("2023-01-03")  # a moved exit after the window's exit is an error
    with pytest.raises(ValueError, match="recuada"):
        prepare_frame(d, m, config(return_timing_columns=True))


def test_exit_rolled_back_before_the_target_is_a_valid_window():
    d, m = rows_and_metadata()
    d["exit_roll_sessions_3m"] = 0
    row = d.index[0]
    base = prepare_frame(d, m, config())[0].set_index(["company_id", "signal_date"]).primary_exclusion
    d.loc[row, "exit_3m"] = d.loc[row, "target_3m"] - pd.Timedelta(days=1)  # B2: exit moved back one session
    key = (d.loc[row, "company_id"], pd.Timestamp(d.loc[row, "formation_date"]))
    unrolled = prepare_frame(d, m, config())[0].set_index(["company_id", "signal_date"]).primary_exclusion
    assert unrolled.loc[key] == "invalid_prices_or_dates"  # without the roll mark, an exit before the target is invalid
    d.loc[row, "exit_roll_sessions_3m"] = 1
    rolled = prepare_frame(d, m, config())[0].set_index(["company_id", "signal_date"]).primary_exclusion
    assert rolled.loc[key] == base.loc[key]


def test_scope_equivalence_b3_lets_a_proven_mixed_variable_in_and_marks_the_row():
    d, m = rows_and_metadata()
    hit = m.company_id.eq("A") & m.variable.eq("ratio") & m.reference_date.eq(m.reference_date.iloc[0])
    m["accepted_series_source_scopes"] = m.accepted_series_source_scopes.astype(object)
    m.loc[hit, "accepted_series_source_scopes"] = pd.Series([["False", "True"]] * int(hit.sum()), index=m.index[hit])
    key = ("A", pd.Timestamp(d.loc[d.company_id.eq("A") & d.reference_date.eq(m.loc[hit, "reference_date"].iloc[0]), "formation_date"].iloc[0]))
    audit = prepare_frame(d, m, config())[0].set_index(["company_id", "signal_date"])
    assert audit.loc[key, "primary_exclusion"] == "mixed_scope_feature"
    m["scope_equivalence_b3"] = hit
    audit = prepare_frame(d, m, config())[0].set_index(["company_id", "signal_date"])
    assert audit.loc[key, "primary_exclusion"] != "mixed_scope_feature" and bool(audit.loc[key, "escopo_equivalente_b3"])
    assert int(audit.escopo_equivalente_b3.sum()) == 1
    # a variable read in a single (individual) scope is left as it is: the rule never creates a mixture with the other regressors
    m.loc[hit, "accepted_series_source_scopes"] = pd.Series([["False"]] * int(hit.sum()), index=m.index[hit])
    audit = prepare_frame(d, m, config())[0].set_index(["company_id", "signal_date"])
    assert not bool(audit.loc[key, "escopo_equivalente_b3"])

def test_company_periods_restrict_rows_to_the_reliable_period():
    d, m = rows_and_metadata()
    period = [dict(company_id="A", start="2022-06-30", end="2023-01-06")]
    audit, s, losses = prepare_frame(d, m, config(company_periods=period))
    # Kept: formation on or after the start and return window ending by the end (2022-09-30 exits 2022-12-31).
    assert s[s.company_id.eq("A")].signal_date.dt.strftime("%Y-%m-%d").tolist() == ["2022-06-30", "2022-09-30"]
    out = audit[audit.company_id.eq("A") & ~audit.included_main]
    assert out.primary_exclusion.eq("fora_do_periodo_confiavel_da_companhia").all() and len(out) == 4
    assert losses.set_index("step").loc["fora_do_periodo_confiavel_da_companhia", "removed"] == 4
    assert s[s.company_id.eq("B")].shape[0] == prepare_frame(d, m, config())[1].company_id.eq("B").sum()
    with pytest.raises(ValueError, match="repete"):
        prepare_frame(d, m, config(company_periods=period * 2))


def test_window_alerts_join_flags_and_checks():
    d, _ = rows_and_metadata()
    d["formation_date"] = pd.to_datetime(d.formation_date)
    alerts = pd.DataFrame(dict(company_id=["A", "A", "B"], formation_date=["2022-03-31", "2022-06-30", "2022-09-30"],
                               return_cross_check=["concordante", "divergente_inconclusivo", None], marca_x_sem_fator_na_janela=[False, False, True],
                               provento_alternativo=[0.1, 0.2, 0.3]))
    out, columns = ep.join_window_alerts(d, alerts)
    assert columns == ["return_cross_check", "marca_x_sem_fator_na_janela", "provento_alternativo"]
    assert out.marca_x_sem_fator_na_janela.dtype == bool and out.marca_x_sem_fator_na_janela.sum() == 1 and out.return_cross_check.notna().sum() == 2
    flagged = out.loc[out.janela_com_alerta, ["company_id", "formation_date"]].astype(str).values.tolist()
    assert flagged == [["A", "2022-06-30"], ["B", "2022-09-30"]]  # neither 'concordante' nor the numeric column flag
    assert ep.join_window_alerts(d, alerts, dict(neutral_values=[]))[0].janela_com_alerta.sum() == 3
    assert ep.join_window_alerts(d, alerts, dict(flag_columns=["marca_x_sem_fator_na_janela"]))[0].janela_com_alerta.sum() == 1
    with pytest.raises(ValueError, match="repetidos"):
        ep.join_window_alerts(d, pd.concat([alerts, alerts]))
    with pytest.raises(ValueError, match="sem linha"):
        ep.join_window_alerts(d, alerts.assign(company_id="Z"))
    with pytest.raises(ValueError, match="já existem"):
        ep.join_window_alerts(d.assign(return_cross_check=1), alerts)
    labels = [label for label, _ in ep.auto_scenarios(dict(inputs={"window_alerts": "x"}), set())]
    flag = ep.auto_scenarios(dict(inputs={"window_alerts": "x"}), set())[0][1]["exclusion_flags"][0]
    assert labels == ["sem_janelas_com_alerta"] and flag["return_dependent"] and flag["column"] == "janela_com_alerta"


def test_recovered_company_flag_and_scenario():
    d, m = rows_and_metadata()
    universe = pd.DataFrame(dict(company_id=["A", "B", "C"], recovered=[False, True, True]))
    d["recovered_company"] = ep.recovered_flags(d, universe)
    assert d.groupby("company_id").recovered_company.all().to_dict() == {"A": False, "B": True}
    (label, patch), = ep.auto_scenarios(dict(inputs={}, recovered_company=True), set())
    _, s, losses = prepare_frame(d, m, config(**patch))
    assert label == "sem_recuperadas" and set(s.company_id) == {"A"} and "recovered_company" in losses.step.tolist()
    with pytest.raises(ValueError, match="repetida"):
        ep.recovered_flags(d, pd.concat([universe, universe]))


def growth_inputs():
    d, m = rows_and_metadata()
    d = d[d.company_id.eq("A")].reset_index(drop=True)
    d["observation_document"] = "doc|" + d.reference_date
    d["revenue_ytd_same_doc"] = [100., 0., 300., 400., 100., 100.]
    d["revenue_ytd_same_doc_prior_year"] = [80., 150., 1., 360., 90., 90.]
    d["revenue_ytd_yoy_same_doc"] = d.revenue_ytd_same_doc / d.revenue_ytd_same_doc_prior_year - 1
    meta = []
    for r in d.drop_duplicates("reference_date").itertuples():
        for v in ["revenue_ytd_same_doc", "revenue_ytd_yoy_same_doc"]:
            meta.append(dict(company_id="A", reference_date=r.reference_date, variable=v, value=getattr(r, v), component_documents=[r.observation_document],
                             calculation_route="reported", reasons=[]))
    meta = pd.DataFrame(meta)
    docs = []
    for ref in sorted(set(d.reference_date)):
        r = pd.Timestamp(ref); y = r.year
        kind = "DFP" if r.month == 12 else "ITR"
        starts = [f"{y - 1}-01-01", f"{y}-01-01"] + ([] if kind == "DFP" else [str((r - pd.offsets.QuarterBegin(startingMonth=1)).date())])
        ends = [str((r - pd.DateOffset(months=12)).date()), str(r.date())]
        if ref == "2022-06-30":
            starts = [s.replace("2022-01-01", "2022-02-01") for s in starts]  # five-month current period
        docs.append(dict(document_key="doc|" + ref, company_id="A", document_type=kind, reference_date=ref, economic_starts=starts, economic_ends=ends))
    return d, meta, pd.DataFrame(docs)


def test_revenue_growth_period_months_alerts_and_same_statement():
    d, meta, docs = growth_inputs()
    p, meta2 = ep.revenue_growth_period(d, docs, meta, dict(small_base_annual_pct=1.0))
    r = p.set_index(p.formation_date)
    # 2022-03-31 uses the December 2021 DFP (12 months); 2022-09-30 the five-month 2022-06-30 window.
    assert r.revenue_growth_months["2022-03-31"] == 12 and r.revenue_growth_comparative_months["2022-03-31"] == 12
    assert r.revenue_growth_months["2022-09-30"] == 5 and r.revenue_growth_expected_months["2022-09-30"] == 6 and r.revenue_growth_period_irregular["2022-09-30"]
    assert not r.revenue_growth_period_irregular.drop("2022-09-30").any()
    assert r.revenue_current_zero["2022-06-30"] and r.revenue_growth_correction.isna().all()
    # Prior base 1 over assets 100 in six comparative months: 100 × 1 × 12 / 6 / 100 = 2% (not below 1%); 360 in nine months = 480%.
    assert abs(r.revenue_growth_prior_base_assets_pct["2022-09-30"] - 2.0) < 1e-12 and not r.revenue_growth_small_base.any()
    assert abs(r.revenue_growth_prior_base_assets_pct["2022-12-31"] - 480.0) < 1e-9
    assert ep.revenue_growth_period(d, docs, meta, dict(small_base_annual_pct=3.0))[0].revenue_growth_small_base.sum() == 1
    # The December statement serves March and June 2023.
    assert r.same_statement_as_previous_date.tolist() == [False, False, False, False, False, True]
    assert meta2.equals(meta)
    # A zero the lineage does not report (other route or reasons) is an absence: growth nulled, correction documented.
    ref = d.loc[d.formation_date.eq("2022-06-30"), "reference_date"].item()
    meta.at[meta.index[meta.reference_date.eq(ref) & meta.variable.eq("revenue_ytd_same_doc")][0], "reasons"] = ["documentary_restriction"]
    p3, meta3 = ep.revenue_growth_period(d, docs, meta)
    assert pd.isna(p3.set_index("formation_date").revenue_ytd_yoy_same_doc["2022-06-30"]) and p3.revenue_growth_correction.notna().sum() == 1
    fixed = meta3[meta3.reference_date.eq(ref) & meta3.variable.eq("revenue_ytd_yoy_same_doc")].iloc[0]
    assert pd.isna(fixed.value) and fixed.reasons[-1] == "correcao_receita_zero_por_ausencia"
    with pytest.raises(ValueError, match="períodos econômicos"):
        ep.revenue_growth_period(d, pd.concat([docs, docs.assign(economic_starts=[["2000-01-01"]] * len(docs))]), meta)


def test_revenue_growth_period_tolerates_a_key_without_lineage_row():
    # A panel key with no lineage row for the year-to-date revenue reindexes to NaN: the observation's document is used.
    d, meta, docs = growth_inputs()
    ref = d.reference_date.iloc[0]
    p, _ = ep.revenue_growth_period(d, docs, meta[~(meta.reference_date.eq(ref) & meta.variable.eq("revenue_ytd_same_doc"))])
    assert p.loc[p.reference_date.eq(ref), "revenue_growth_document"].eq("doc|" + ref).all()


def test_expected_months_follow_the_latest_dfp_on_or_before_the_reference():
    # M closes its fiscal year in March until 2012-03 and in December from the 2012 transition DFP (April to
    # December) on: the whole-history mode (December) must not flag its regular March-calendar periods.
    # N has a single March DFP; its earlier row falls back to the most frequent DFP month (March).
    periods = {("M", "2011-03-31", "DFP"): ("2010-04-01", "2011-03-31"), ("M", "2011-06-30", "ITR"): ("2011-04-01", "2011-06-30"),
               ("M", "2012-03-31", "DFP"): ("2011-04-01", "2012-03-31"), ("M", "2012-09-30", "ITR"): ("2012-04-01", "2012-09-30"),
               ("M", "2012-12-31", "DFP"): ("2012-04-01", "2012-12-31"), ("M", "2013-06-30", "ITR"): ("2013-01-01", "2013-06-30"),
               ("M", "2013-12-31", "DFP"): ("2013-01-01", "2013-12-31"), ("M", "2014-12-31", "DFP"): ("2014-01-01", "2014-12-31"),
               ("N", "2010-12-31", "ITR"): ("2010-04-01", "2010-12-31"), ("N", "2011-03-31", "DFP"): ("2010-04-01", "2011-03-31")}
    docs, rows = [], []
    for (company, ref, kind), (start, end) in periods.items():
        year = lambda x: str((pd.Timestamp(x) - pd.DateOffset(years=1)).date())
        docs.append(dict(document_key=f"{company}|{ref}", company_id=company, document_type=kind, reference_date=ref,
                         economic_starts=[year(start), start], economic_ends=[year(end), end]))
        formation = pd.Timestamp(ref) + pd.offsets.QuarterEnd(1)
        rows.append(dict(company_id=company, reference_date=ref, formation_date=formation, next_formation_date=formation + pd.offsets.QuarterEnd(1),
                         observation_document=f"{company}|{ref}", revenue_ytd_same_doc=110., revenue_ytd_same_doc_prior_year=100.,
                         revenue_ytd_yoy_same_doc=0.1, assets=1000.))
    d = pd.DataFrame(rows)
    meta = d[["company_id", "reference_date"]].assign(variable="revenue_ytd_same_doc", value=110.)
    p, _ = ep.revenue_growth_period(d, pd.DataFrame(docs), meta)
    r = p.set_index(p.company_id + " " + p.reference_date)
    assert r.revenue_growth_expected_months.to_dict() == {"M 2011-03-31": 12, "M 2011-06-30": 3, "M 2012-03-31": 12, "M 2012-09-30": 6,
                                                          "M 2012-12-31": 12, "M 2013-06-30": 6, "M 2013-12-31": 12, "M 2014-12-31": 12,
                                                          "N 2010-12-31": 9, "N 2011-03-31": 12}
    assert r.revenue_growth_months["M 2012-12-31"] == 9 and r.revenue_growth_comparative_months["M 2012-12-31"] == 9
    # Only the nine-month transition DFP is irregular.
    assert r.index[r.revenue_growth_period_irregular].tolist() == ["M 2012-12-31"]


def test_revenue_growth_key_replaces_the_revenue_ttm_alert_and_classifies_extremes():
    d, m = rows_and_metadata()
    d["revenue_ttm"] = 0.01
    _, s, _ = prepare_frame(d, m, config(small_denominator_fields=["revenue_ttm"]))
    _, s2, _ = prepare_frame(d, m, config(small_denominator_fields=["revenue_ttm"], revenue_growth_period=True))
    assert "revenue_ttm_small_warning" in s and "revenue_ttm_small_warning" not in s2
    sample = pd.DataFrame(dict(revenue_growth_pct=[500., -100., 400., 350., 10.], revenue_current_zero=[False, True, False, False, False],
                               revenue_growth_period_irregular=[True, False, False, False, False], revenue_growth_small_base=[True, False, True, False, False]))
    x = ep.growth_extremes(sample)
    assert x.classification.tolist() == ["receita_atual_zero", "sem_causa_mecanica", "base_anterior_pequena", "periodo_irregular"]
    (label, patch), = ep.auto_scenarios(dict(inputs={}, revenue_growth_period=True), set())
    assert label == "crescimento_sem_base_pequena" and patch["exclusion_flags"][0]["column"] == "revenue_growth_small_base"
    script = ep.gretl_restrictions({"revenue_growth_small_base": "growth_small_base", "recovered_company": "recovered"})
    assert "smpl growth_small_base == 0 --restrict" in script and "smpl recovered == 0 --restrict" in script and ep.gretl_restrictions({}) is None


def test_company_coverage_tables():
    d, m = rows_and_metadata()
    audit, s, _ = prepare_frame(d, m, config(minimum_prior_usable_quarters=2, maturity_basis="formation_eligible", company_coverage=True))
    audit["return_status_3m"] = "observed"
    audit.loc[audit.company_id.eq("B") & audit.formation_date.eq("2022-06-30"), "return_status_3m"] = "adjustment_break_in_window"
    universe = pd.DataFrame(dict(company_id=["A", "B", "C"], name=["a", "b", "c"], included=[True, True, False],
                                 reasons=[[], [], ["unverified_price_interval_boundaries"]], recovered=[False, True, False]))
    cov, state = ep.company_coverage(audit, universe, dict(company_coverage=dict(short_series_thresholds=[4, 5]), horizon_months=3))
    c = cov.set_index("company_id")
    assert state.shape[0] == 3 * 6 and state.loc[state.company_id.eq("C"), "primary_exclusion"].eq("sem_demonstracao").all()
    assert c.loc["A", "statement_dates"] == 6 and c.loc["A", "final_rows"] == 4 and c.loc["A", "longest_run"] == 4 and c.loc["A", "segments"] == 1
    assert c.loc["B", "return_observed_dates"] == 5 and c.loc["B", "formation_eligible_dates"] == 4 and c.loc["B", "final_rows"] == 4
    assert c.loc["B", "losses_b3_break"] == 1 and c.loc["B", "losses_insufficient_prior_history"] == 1 and c.loc["B", "losses_endpoint_not_observed"] == 1
    assert c.loc["C", "final_rows"] == 0 and not c.loc["C", "in_panel"] and c.loc["C", "universe_reasons"] == "unverified_price_interval_boundaries"
    assert c.short_series_lt_5.tolist() == [True, True, True] and not c.short_series_lt_4.loc["A"] and c.loc["B", "recovered"]
    assert s.company_id.value_counts().to_dict() == c.final_rows[c.final_rows > 0].to_dict()


# --- v11 keys: knowledge by the signal date, admissible winsorization, value corrections, comparability alerts,
# suspended returns, minimum-observation scenarios and the statement fallback ------------------------------------------

def test_feature_knowledge_available_by_signal_drops_only_the_cutoff_mark():
    d, m = rows_and_metadata()
    late = m.company_id.eq("A") & m.reference_date.eq("2022-06-30") & m.variable.eq("ratio")
    m.loc[late, "result_known_at_observation_cutoff"] = False  # deferred: not in the statement's cutoff, but available by the formation date
    m["calculation_route"] = "reported"
    audit, s, _ = prepare_frame(d, m, config())
    assert (audit.company_id.eq("A") & audit.formation_date.eq("2022-09-30") & audit.primary_exclusion.eq("feature_not_known_at_signal")).any()
    audit2, s2, _ = prepare_frame(d, m, config(feature_knowledge="available_by_signal"))
    assert len(s2) == len(s) + 1 and "ratio_pct_cutoff_mark" in s2 and s2.ratio_pct_routes.eq("reported").all()
    row = audit2[audit2.company_id.eq("A") & audit2.formation_date.eq("2022-09-30")].iloc[0]
    assert row.ratio_pct_known_at_signal and not row.ratio_pct_cutoff_mark
    m.loc[late, "result_available_from"] = "2022-10-15"  # available only after the formation date: still unknown
    audit3, s3, _ = prepare_frame(d, m, config(feature_knowledge="available_by_signal"))
    assert len(s3) == len(s)
    with pytest.raises(ValueError, match="feature_knowledge"):
        prepare_frame(d, m, config(feature_knowledge="x"))


def test_winsorization_admissible_only_and_na_inadmissible():
    sample = pd.DataFrame(dict(signal_date=pd.to_datetime(["2022-03-31"] * 5), x=[1., 2., 3., 4., 1000.],
                               x_known_at_signal=[True, True, True, True, False], x_components_consistent=True, x_mixed_scope=False))
    cfg = dict(exclude_mixed_scope_features=True, winsorization=dict(quantiles=[0.0, 1.0], by="signal_date", columns=["x"], admissible_only=True, na_inadmissible=True))
    bounds, notes = winsorize(sample, cfg, ["x"])
    assert bounds[0]["upper"] == 4.0 and bounds[0]["n"] == 4 and np.isnan(sample.x_winsor.iloc[-1]) and sample.x.iloc[-1] == 1000.
    assert sample.x_admissible.tolist() == [True] * 4 + [False] and "admissíveis" in notes[0]["limitation"]
    plain = sample[["signal_date", "x"]].copy()
    winsorize(plain, dict(winsorization=dict(quantiles=[0.0, 1.0], by="signal_date", columns=["x"])), ["x"])
    assert plain.x_winsor.iloc[-1] == 1000. and "x_admissible" not in plain  # without the keys nothing changes


def test_value_corrections_set_na_with_reason_and_never_impute():
    d, m = rows_and_metadata()
    vc = pd.DataFrame([dict(company_id="A", reference_date="2022-06-30", variable="ratio", action="na", reason="ttm_misturado", evidence="DFP p. 3")])
    p, m2 = ep.apply_value_corrections(d, m, vc)
    hit = p.company_id.eq("A") & p.reference_date.eq("2022-06-30")
    assert p.loc[hit, "ratio"].isna().all() and p.loc[hit, "value_corrections"].eq("ratio:ttm_misturado").all() and p.loc[~hit, "value_corrections"].isna().all()
    assert m2.loc[m2.company_id.eq("A") & m2.reference_date.eq("2022-06-30") & m2.variable.eq("ratio"), "value"].isna().all()
    audit, s, _ = prepare_frame(p, m2, config())
    assert audit.loc[audit.company_id.eq("A") & audit.reference_date.eq("2022-06-30"), "primary_exclusion"].eq("missing_or_invalid_feature").all()
    for patch, message in [(dict(action="fill"), "action=na"), (dict(evidence=" "), "evidência"), (dict(reference_date="2001-01-01"), "sem linha")]:
        with pytest.raises(ValueError, match=message):
            ep.apply_value_corrections(d, m, vc.assign(**patch))


def test_suspended_return_is_its_own_return_step():
    d, m = rows_and_metadata()
    d["return_suspension_3m"] = None
    d.loc[0, "return_suspension_3m"] = "grupamento ignorado pelo provedor"
    d.loc[0, "return_yahoo_adj_3m"] = np.nan; d.loc[0, "technical_available_3m"] = False
    audit, s, losses = prepare_frame(d, m, config())
    assert audit.primary_exclusion.iloc[0] == "return_suspended" and "return_suspended" in losses.step.tolist() and len(s) == 10
    assert "return_suspended" in ep.return_steps(config())


def test_comparability_alerts_and_minimum_observation_scenarios():
    d, m = rows_and_metadata()
    alerts = pd.DataFrame([dict(company_id="A", formation_date="2022-09-30", quebra_comparabilidade_crescimento=True, quebra_comparabilidade_nivel=False,
                                evento_societario="fusão", data_evento_economico="2022-08-01")])
    p, columns = ep.join_window_alerts(d, alerts, {"flag_columns": ep.COMPARABILITY_COLUMNS, "neutral_values": []}, flag_name="quebra_comparabilidade")
    assert p.quebra_comparabilidade.sum() == 1 and "janela_com_alerta" not in p and p.evento_societario.notna().sum() == 1
    labels = [label for label, _ in ep.auto_scenarios(config(inputs={"comparability_alerts": "x"}), set())]
    assert "sem_quebra_comparabilidade" in labels
    audit, s, _ = prepare_frame(p, m, config())
    rows, extra = ep.minimum_observation_scenarios(s, {"thresholds": [6, 5], "common_set": "ampliado"})
    main = {r["scenario"]: r for r in rows}
    assert s.company_rows_main.tolist() == [6] * 6 + [5] * 5 and main["minimo_6_obs"]["companies"] == 1 and main["minimo_5_obs"]["observations"] == 11
    assert main["minimo_5_obs_comum"]["observations"] == 0 and extra[0][1] == "n_firm_main >= 6"


def test_statement_fallback_takes_the_previous_statement_for_the_rule_failures():
    d, m = rows_and_metadata()
    late = m.company_id.eq("A") & m.reference_date.eq("2022-06-30") & m.variable.eq("ratio")
    m.loc[late, "result_available_from"] = "2022-10-15"  # the latest statement at 2022-09-30 has a component published after it
    audit, s, _ = prepare_frame(d, m, config())
    previous = d[d.company_id.eq("A") & d.reference_date.eq("2022-03-30")][["company_id", "reference_date", "knowledge_date", "observation_document",
                                                                           "filing_version", "assets", "ratio", "extra"]].assign(formation_date="2022-09-30")
    p, m2, n = ep.fallback_panel(d, m, config(), previous, "R1", audit, lambda a, b: (a, b))
    assert n == 1 and p.statement_fallback_used.sum() == 1
    _, s2, _ = prepare_frame(p, m2, config())
    row = s2[s2.company_id.eq("A") & s2.formation_date.eq("2022-09-30")].iloc[0]
    assert len(s2) == len(s) + 1 and row.reference_date == "2022-03-30" and row.statement_fallback_used
    with pytest.raises(ValueError, match="regra"):
        ep.fallback_panel(d, m, config(), previous, "R9", audit, lambda a, b: (a, b))


def test_code_succession_window_may_exit_after_the_old_code_occurrence():
    """v11.1 (E19): the documented succession window exits on the successor code, after the old code's occurrence; any other
    source with the exit outside the occurrence stays invalid (as before; the OPA cash exit keeps its own exception)."""
    d, m = rows_and_metadata()
    d["entry_price_source_3m"] = "yahoo_chart_adjusted_close"
    d.loc[0, "occurrence_end"] = "2022-05-02"  # the old code's last session, inside the window
    audit, s, _ = prepare_frame(d, m, config())
    assert audit.primary_exclusion.iloc[0] == "invalid_prices_or_dates"
    for source, kept in [("documental_reconstruction", False), ("documental_code_succession", True)]:
        d.loc[0, "entry_price_source_3m"] = source
        audit, s, _ = prepare_frame(d, m, config())
        assert (audit.primary_exclusion.iloc[0] == "included") is kept
    assert s.loc[s.price_source.eq("documental_code_succession"), "return_source"].str.startswith("Documented code succession").all()


def test_no_maturity_rule_keeps_the_predecessor_column_false():
    """v14: minimum_prior_usable_quarters null with maturity_predecessors configured: no maturity step, and the export column
    maturity_via_predecessor exists with every row False (nothing matures through the predecessor)."""
    d, m = rows_and_metadata()
    pairs = [{"company_id": "B", "predecessor": "A"}]
    audit, sample, losses = prepare_frame(d, m, config(minimum_prior_usable_quarters=None, maturity_basis="formation_eligible", maturity_predecessors=pairs))
    _, matured, _ = prepare_frame(d, m, config(minimum_prior_usable_quarters=2, maturity_basis="formation_eligible", maturity_predecessors=pairs))
    assert "insufficient_prior_history" not in set(losses.step) and len(sample) > len(matured)
    assert "maturity_via_predecessor" in sample.columns and not sample.maturity_via_predecessor.any()


def test_company_coverage_labels_a_stale_statement_inside_the_span():
    """A date without a formation row after the company's first statement: the last known statement passed the age limit."""
    d, m = rows_and_metadata()
    audit, s, _ = prepare_frame(d, m, config(minimum_prior_usable_quarters=2, maturity_basis="formation_eligible", company_coverage=True))
    audit["return_status_3m"] = "observed"
    dates = sorted(audit.loc[audit.company_id.eq("A"), "signal_date"].unique())
    first, middle = dates[0], dates[2]
    audit = audit.loc[~(audit.company_id.eq("A") & audit.signal_date.isin([first, middle]))]
    universe = pd.DataFrame(dict(company_id=["A", "B", "C"], name=["a", "b", "c"], included=[True, True, False],
                                 reasons=[[], [], []], recovered=[False, False, False]))
    _, state = ep.company_coverage(audit, universe, dict(company_coverage=dict(short_series_thresholds=[4]), horizon_months=3))
    a = state.loc[state.company_id.eq("A")].set_index("formation_date").primary_exclusion
    assert a.loc[first] == "sem_demonstracao" and a.loc[middle] == "demonstracao_defasada"
    assert state.loc[state.company_id.eq("C"), "primary_exclusion"].eq("sem_demonstracao").all()
