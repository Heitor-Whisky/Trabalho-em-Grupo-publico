"""Common formation dates in prepare-estimation: signal column, observation key, quarter targets,
provider endpoints, feature sets, maturation rule, time split and per-date winsorization."""
import numpy as np
import pandas as pd
import pytest

from marketdata.services.estimation_preparation import prepare_frame, winsorize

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


def test_sector_groups_map_and_fail_on_unmapped():
    from marketdata.services.estimation_preparation import sector_groups
    spec = {"column": "macro_sector", "mapping": {"Energia Elétrica": "Utilidades", "Emp. Adm. Part. - Energia Elétrica": "Utilidades"}}
    out = sector_groups(pd.Series(["Energia Elétrica", "Emp. Adm. Part. - Energia Elétrica", None]), spec)
    assert out.tolist()[:2] == ["Utilidades", "Utilidades"] and pd.isna(out.iloc[2])
    with pytest.raises(ValueError, match="Setores sem grupo"):
        sector_groups(pd.Series(["Bancos"]), spec)
