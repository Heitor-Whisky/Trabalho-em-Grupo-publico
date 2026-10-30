"""v17 keys of the preparation, all off by default: the TTM bridge check (D2), formation_known_date (AI1), the review of the starts of the
growth period (D10) and the log_ratio transform. Without the keys, nothing of this reaches the outputs."""
import json

import numpy as np
import pandas as pd
import polars as pl
import pytest

from marketdata.services import estimation_preparation as ep
from marketdata.services.estimation_preparation import prepare_frame
from test_estimation_common_dates import config, rows_and_metadata
from test_v9_execute import formation, preparation_config, tables  # noqa: F401 (fixture)

RULE = dict(operation="ttm_bridge", target="ttm", current="ytd", comparative="ytd_prior", annual="fy_prior", assets="avg", tolerance=0.05, difference="ponte_dif")


def bridge_panel():
    """Company A closes in December (references 2021-12-31 to 2022-12-31); B has the same values but its December statements are ITRs."""
    d, m = rows_and_metadata()
    month = pd.to_datetime(d.reference_date).dt.month
    d["document_type"] = np.where(month.eq(12) & d.company_id.eq("A"), "DFP", "ITR")
    ref = d.reference_date
    d["avg"] = 100.0
    d["ytd"] = ref.map({"2021-12-31": 40., "2022-03-30": 10., "2022-06-30": 20., "2022-09-30": 30., "2022-12-31": 50.})
    d["ytd_prior"] = ref.map({"2021-12-31": 35., "2022-03-30": 9., "2022-06-30": 18., "2022-09-30": 27., "2022-12-31": 30.})  # 2022 DFP restated 40 to 30
    d["ttm"] = ref.map({"2021-12-31": 40., "2022-03-30": 41., "2022-06-30": 80., "2022-09-30": np.nan, "2022-12-31": 50.})
    d["fy_prior"] = ep.prior_fiscal_year(d, d, "ytd")
    return d, m


def with_rule(**rule):
    features = [dict(f, checks=[{**RULE, **rule}]) if f["name"] == "extra_pct" else f for f in config()["features"]]
    return config(features=features)


def row(frame, company, reference):
    return frame[frame.company_id.eq(company) & frame.reference_date.eq(reference)].iloc[0]


def test_bridge_marks_the_ttm_away_from_its_own_bridge_and_keeps_the_row():
    d, m = bridge_panel()
    audit, s, _ = prepare_frame(d, m, with_rule(flag="ponte_marca"))
    _, before, _ = prepare_frame(d.drop(columns="fy_prior"), m, config())
    assert len(s) == len(before) and s.ponte_marca.sum() == 1  # B has no December DFP: the same values, no bridge
    hit = row(s, "A", "2022-06-30")
    assert hit.ponte_dif == pytest.approx((80 - (20 + 40 - 18)) / 100) and hit.ponte_marca and not hit.extra_pct_components_consistent
    assert not hit.complete_ampliado and hit.complete_basico and row(before, "A", "2022-06-30").complete_ampliado
    assert not ep.admissible(s, "extra_pct", with_rule()).loc[hit.name]  # so its winsorized copy is NA and it leaves the bounds
    assert s.complete_ampliado.sum() == before.complete_ampliado.sum() - 1
    assert row(audit, "A", "2022-03-30").ponte_dif == 0 and row(audit, "A", "2022-03-30").extra_pct_components_consistent


def test_bridge_has_a_configurable_tolerance_and_skips_year_ends_and_missing_operands():
    d, m = bridge_panel()
    audit = prepare_frame(d, m, with_rule())[0]
    assert audit.loc[audit.reference_date.eq("2022-12-31"), "ponte_dif"].isna().all()  # DFP: its restated comparative is no divergence
    assert np.isnan(row(audit, "A", "2022-09-30").ponte_dif) and row(audit, "A", "2022-09-30").extra_pct_components_consistent  # no ttm
    assert audit.loc[audit.company_id.eq("B"), "ponte_dif"].isna().all() and audit.loc[audit.company_id.eq("B"), "extra_pct_components_consistent"].all()
    assert row(prepare_frame(d, m, with_rule(tolerance=0.4))[1], "A", "2022-06-30").extra_pct_components_consistent
    with pytest.raises(ValueError, match="fy_prior"):
        prepare_frame(d.drop(columns="fy_prior"), m, with_rule())


def test_the_flag_of_the_bridge_feeds_the_inconsistent_flags_hook():
    """A regressor after the check reads its mark through features[].inconsistent_flags, as with any panel flag."""
    d, m = bridge_panel()
    cfg = with_rule(flag="ponte_marca")
    cfg["features"] = cfg["features"] + [dict(source="ratio", name="ratio_2", transform="identity", required=False, inconsistent_flags=["ponte_marca"])]
    hit = row(prepare_frame(d, m, cfg)[1], "A", "2022-06-30")
    assert not hit.extra_pct_components_consistent and not hit.ratio_2_components_consistent


def test_prior_fiscal_year_needs_a_december_dfp_and_reads_statements_no_formation_used():
    panel = pd.DataFrame({"company_id": ["A", "A", "A", "B", "C"], "reference_date": ["2022-03-31", "2022-09-30", "2022-12-31", "2022-06-30", "2022-03-31"],
                          "document_type": ["ITR", "ITR", "DFP", "ITR", "DFP"]})
    source = pd.DataFrame({"company_id": ["A", "B", "C", "A"], "reference_date": ["2021-12-31", "2021-12-31", "2021-12-31", "2020-12-31"],
                           "document_type": ["DFP", "ITR", "DFP", "DFP"], "ytd": [40., 7., 9., 1.]})
    found = ep.prior_fiscal_year(panel, source, "ytd")
    assert found.tolist()[:2] == [40., 40.] and found.iloc[2:].isna().all()  # a year-end, a December ITR (other fiscal year), a March DFP


def test_bridge_on_the_magazine_luiza_case_of_the_review():
    """D2: 2025-09-30, TTM of 23.8 billion against a bridge of 15.5 billion, 65% of the assets instead of 42%."""
    row_ = pd.DataFrame(dict(ttm=[2.383332e10], ytd=[1.005824e10], fy_prior=[1.583533e10], ytd_prior=[1.037419e10], avg=[3.6464e10]))
    assert ep.ttm_bridge_difference(row_, RULE).item() == pytest.approx(0.228, abs=0.001)


def known_dates_panel(rolled):
    """Windows ending at 2022-12-31: each company in ``rolled`` exits earlier (its last trade, days before), the others on 2022-12-31."""
    d, m = rows_and_metadata()
    d["exit_roll_sessions_3m"] = 0
    window = d.next_formation_date.eq("2022-12-31")
    for company, day in rolled.items():
        d.loc[window & d.company_id.eq(company), ["exit_3m", "exit_roll_sessions_3m"]] = [pd.Timestamp(day), 1]
    return d, m


def at_window(sample):
    return sample[sample.next_formation_date.eq("2022-12-31")].set_index("company_id")


def test_formation_known_date_is_the_last_exit_of_the_sample_at_the_date():
    """AI1: A's window ends a day before B's; its winsorized target depends on B's return, so it is known with B's."""
    d, m = known_dates_panel({"A": "2022-12-30"})
    cfg = config(return_timing_columns=True, formation_known_date=True, winsorization=dict(quantiles=[.01, .99], by="signal_date"))
    _, s, _ = prepare_frame(d, m, cfg)
    at = at_window(s)
    assert at.return_known_date["A"] == pd.Timestamp("2022-12-30") and at.formation_known_date["A"] == at.return_known_date["B"] == pd.Timestamp("2022-12-31")
    assert s.formation_known_date.ge(s.return_known_date).all() and s.groupby("formation_date").formation_known_date.nunique().eq(1).all()


def test_formation_known_date_ignores_rows_outside_the_population_of_the_target_bounds():
    """The bounds of the return come from the sample: a row out of it does not count, whatever its exit, here the last one of the date."""
    d, m = known_dates_panel({"A": "2022-12-29", "B": "2022-12-30"})
    late = d[d.company_id.eq("B")].assign(company_id="C", instrument_id="CI", provider_symbol="C.SA", presence=0.5, exit_roll_sessions_3m=0, exit_3m=lambda f: f.target_3m)
    panel = pd.concat([d, late], ignore_index=True)
    _, s, _ = prepare_frame(panel, pd.concat([m, m[m.company_id.eq("B")].assign(company_id="C")], ignore_index=True),
                            config(return_timing_columns=True, formation_known_date=True))
    assert "C" not in set(s.company_id) and at_window(s).formation_known_date.eq(pd.Timestamp("2022-12-30")).all()


def test_formation_known_date_needs_the_timing_columns_and_bounds_by_date():
    d, m = rows_and_metadata()
    with pytest.raises(ValueError, match="return_timing_columns"):
        prepare_frame(d, m, config(formation_known_date=True))
    with pytest.raises(ValueError, match="winsorization.by"):
        prepare_frame(d, m, config(return_timing_columns=True, formation_known_date=True, winsorization=dict(quantiles=[.01, .99])))


def growth_case(starts, ends, itr_starts=("2017-01-01", "2017-07-01"), revenue=600., itr_revenue=400., prior=900., document_type="DFP", reference="2017-12-31", itr_reference="2017-09-30"):
    """One DFP row of a company with December fiscal year, with one ITR of the same year."""
    p = pd.DataFrame(dict(company_id=["G"], reference_date=[reference], formation_date=["2018-03-31"], next_formation_date=["2018-06-30"], observation_document=["dfp"],
                          assets=[1000.], revenue_ytd_same_doc=[revenue], revenue_ytd_same_doc_prior_year=[prior], revenue_ytd_yoy_same_doc=[revenue / prior - 1]))
    meta = pd.DataFrame([dict(company_id="G", reference_date=reference, variable=v, value=x, component_documents=["dfp"], calculation_route="reported", reasons=[])
                         for v, x in [("revenue_ytd_same_doc", revenue), ("revenue_ytd_yoy_same_doc", revenue / prior - 1)]]
                        + [dict(company_id="G", reference_date=itr_reference, variable="revenue_ytd_same_doc", value=itr_revenue, component_documents=["itr"],
                                calculation_route="reported", reasons=[])])
    docs = pd.DataFrame([dict(document_key="dfp", company_id="G", document_type=document_type, reference_date=reference, economic_starts=list(starts), economic_ends=list(ends)),
                         dict(document_key="itr", company_id="G", document_type="ITR", reference_date=itr_reference, economic_starts=list(itr_starts), economic_ends=[itr_reference])])
    return p, docs, meta


def review(case, **spec):
    return ep.revenue_growth_period(*case, dict(review_starts=True, **spec))[0].iloc[0]


GAFISA = (("2016-01-01", "2017-12-01"), ("2016-12-31", "2017-12-31"))


def test_a_dfp_start_typed_wrong_is_regular_when_the_itr_backs_the_year():
    """D10, Gafisa and Cosan Logística (2017-12-01) and Schulz (2018-01-31): without the key they stay irregular."""
    assert ep.revenue_growth_period(*growth_case(*GAFISA))[0].revenue_growth_period_irregular.item()
    r = review(growth_case(*GAFISA))
    assert (r.revenue_growth_months, r.revenue_growth_comparative_months, r.revenue_growth_expected_months) == (12, 12, 12)
    assert not r.revenue_growth_period_irregular and r.revenue_growth_start_reviewed
    assert not review(growth_case(("2016-01-01", "2017-01-31"), GAFISA[1])).revenue_growth_period_irregular


def test_a_dfp_below_the_itr_accumulated_or_without_it_stays_irregular():
    """A DFP that really is one month is below the nine months of the ITR; an ITR with another start backs nothing, as the first year of
    a company formed in the year (Ourofino, 2014-04-10)."""
    assert review(growth_case(*GAFISA, revenue=100.)).revenue_growth_period_irregular
    assert review(growth_case(*GAFISA, itr_starts=("2017-04-10", "2017-07-01"))).revenue_growth_period_irregular
    assert review(growth_case(*GAFISA, itr_reference="2016-09-30")).revenue_growth_period_irregular  # no ITR of the year


def test_the_review_is_only_for_a_dfp():
    case = growth_case(("2016-01-01", "2017-12-01"), ("2016-12-31", "2017-12-31"), document_type="ITR")
    assert review(case).revenue_growth_period_irregular


def test_a_start_on_the_eve_of_the_fiscal_year_is_its_first_day():
    """D10, Jalles Machado: the comparative of the DFP of March 2022 starts on 2020-03-31, the eve of its fiscal year (no ITR needed)."""
    case = growth_case(("2020-03-31", "2021-04-01"), ("2021-03-31", "2022-03-31"), reference="2022-03-31", itr_reference="2021-12-31", itr_starts=("2021-04-01",))
    assert np.isnan(ep.revenue_growth_period(*case)[0].revenue_growth_comparative_months.item())
    p, docs, meta = case
    docs = pd.concat([docs, docs.iloc[:1].assign(document_key="dfp_ano", reference_date="2021-03-31", economic_starts=[["2020-04-01"]], economic_ends=[["2021-03-31"]])], ignore_index=True)
    r = review((p, docs, meta))
    assert (r.revenue_growth_months, r.revenue_growth_comparative_months) == (12, 12) and not r.revenue_growth_period_irregular and r.revenue_growth_start_reviewed


def test_a_genuine_short_comparative_stays_irregular():
    """Ourofino 2015: the comparative of the DFP starts on 2014-04-10 and the ITR of 2014 agrees, even if the ITRs of 2015 say otherwise."""
    case = growth_case(("2014-04-10", "2015-01-01"), ("2014-12-31", "2015-12-31"), reference="2015-12-31", itr_reference="2014-09-30", itr_starts=("2014-04-10", "2014-07-01"), prior=327., itr_revenue=200.)
    r = review(case)
    assert (r.revenue_growth_months, r.revenue_growth_comparative_months) == (12, 9) and r.revenue_growth_period_irregular and not r.revenue_growth_start_reviewed


def test_log_ratio_needs_both_positive_and_matches_the_gate():
    from marketdata.validation.research_gate import recompute_feature
    d, m = rows_and_metadata()
    d["equity_total"] = np.resize([50., -5., 0., 50.], len(d))
    d["market_value"] = np.resize([200., 200., 200., 0.], len(d))
    d["market_value_date"] = d.formation_date
    feature = dict(source="equity_total", denominator="market_value", name="ln_bm", transform="log_ratio", required=False)
    cfg = config(features=config()["features"] + [feature], market_columns={"market_value": "market_value_date", "equity_total": "market_value_date"})
    audit = prepare_frame(d, m, cfg)[0]
    assert audit.ln_bm.iloc[0] == pytest.approx(np.log(0.25)) and audit.ln_bm.iloc[1:4].isna().all()
    assert np.isclose(recompute_feature(audit, feature), audit.ln_bm, equal_nan=True).all()


def test_without_the_keys_no_new_column_appears():
    d, m = rows_and_metadata()
    audit, s, _ = prepare_frame(d, m, config(return_timing_columns=True))
    assert not {"formation_known_date", "ponte_dif", "fy_prior", "ponte_marca"} & (set(audit) | set(s))
    assert "revenue_growth_start_reviewed" not in ep.revenue_growth_period(*growth_case(*GAFISA))[0]
    assert ep.GROWTH_COLUMNS == ['revenue_growth_document', 'revenue_growth_months', 'revenue_growth_comparative_months', 'revenue_growth_expected_months',
                                 'revenue_growth_period_irregular', 'revenue_growth_prior_base_assets_pct', 'revenue_growth_small_base', 'revenue_current_zero',
                                 'revenue_growth_correction', 'same_statement_as_previous_date']


def test_keys_through_execute_change_only_the_new_columns_and_the_marked_values(formation):  # noqa: F811
    """Annual operand from an input (a statement no formation date used still counts), new columns exported and documented, sample and old
    columns as they were, except the winsorized copy of the marked regressor."""
    names = ["return_future_pct", "roa_pct", "equity_assets_pct", "revenue_growth_pct", "cash_assets_pct", "excess_return_pct", "excess_rf_pct"]
    v9 = dict(maturity_basis="formation_eligible", return_timing_columns=True, feature_knowledge="available_by_signal",
              winsorization=dict(quantiles=[0.1, 0.9], by="signal_date", population="formation_eligible", admissible_only=True, na_inadmissible=True, columns=names))
    def write(output, **keys):
        path = preparation_config(formation, "formacao", output=output, revenue_growth_period=dict(small_base_annual_pct=1.0, **keys.pop("growth", {})), **v9, **keys)
        cfg = json.loads(path.read_text("utf8"))
        cfg["inputs"] |= dict(documents="documents.parquet", fundamentos="panel.parquet")
        path.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
        return path
    plain = write("base_v17_sem")
    ep.execute(plain)
    source = tables(formation / "base_v17_sem")["base_principal"].to_pandas()
    features = json.loads(plain.read_text("utf8"))["features"]
    rule = dict(operation="ttm_bridge", target="revenue_ttm", current="revenue_ytd_same_doc", comparative="revenue_ytd_same_doc_prior_year", annual="receita_exercicio_anterior",
                annual_input="fundamentos", assets="assets", tolerance=0.01, difference="receita_ponte_diferenca", flag="receita_ponte_divergente")
    marked = [dict(f, checks=[rule]) if f["name"] == "cash_assets_pct" else f for f in features]
    export = json.loads(plain.read_text("utf8"))["export_columns"] + ["receita_exercicio_anterior", "receita_ponte_diferenca", "receita_ponte_divergente"]
    with_keys = write("base_v17_com", features=marked, export_columns=export, formation_known_date=True, growth=dict(review_starts=True),
                      quality_gate=dict(strict_checks=True))
    ep.execute(with_keys)
    out = tables(formation / "base_v17_com")
    base = out["base_principal"].to_pandas()
    assert len(base) == len(source) and {"formation_known_date", "revenue_growth_start_reviewed", "receita_ponte_diferenca"} <= set(base.columns)
    assert base.receita_exercicio_anterior.notna().any() and base.receita_ponte_divergente.any()
    assert base.formation_known_date.ge(base.return_known_date).all()
    assert {"formation_known_date", "revenue_growth_start_reviewed"} <= set(out["dicionario"]["variable"].to_list())
    hit = base.receita_ponte_divergente.to_numpy()
    assert not base.cash_assets_pct_components_consistent[hit].any() and base.cash_assets_pct_winsor[hit].isna().all()
    assert np.allclose(base.cash_assets_pct.to_numpy(float), source.cash_assets_pct.to_numpy(float))
    qualidade = json.loads((formation / "base_v17_com" / "qualidade" / "qualidade.json").read_text("utf8"))
    situations = {c["checagem"]: c["situacao"] for c in qualidade["checagens"]["base"]}
    assert (situations["completos_recalculados"], situations["winsor_admissivel"], situations["indicadores_recalculados"]) == ("ok", "ok", "ok")
    assert not set(pl.read_parquet_schema(formation / "base_v17_sem" / "base_principal.parquet")) & {"formation_known_date", "revenue_growth_start_reviewed", "receita_exercicio_anterior"}


def _correction_frames():
    import pandas as pd

    panel = pd.DataFrame({"company_id": ["A", "A"], "reference_date": ["2025-03-31", "2025-06-30"], "cfo_ttm": [10.0, 20.0]})
    meta = pd.DataFrame({"company_id": ["A"], "reference_date": ["2025-03-31"], "variable": ["cfo_ttm"], "value": [10.0], "reasons": [["x"]]})
    return panel, meta


def test_a_documented_value_replaces_the_panel_and_the_lineage_with_its_reason():
    import pandas as pd

    from marketdata.services.estimation_preparation import apply_value_corrections

    panel, meta = _correction_frames()
    c = pd.DataFrame({"company_id": ["A"], "reference_date": ["2025-03-31"], "variable": ["cfo_ttm"], "action": ["documented_value"],
                      "reason": ["ponte"], "evidence": ["ITR 1T25"], "new_value": ["7.5"]})
    p, m = apply_value_corrections(panel, meta, c)
    assert p.cfo_ttm.tolist() == [7.5, 20.0] and p.value_corrections.iloc[0] == "cfo_ttm:ponte" and pd.isna(p.value_corrections.iloc[1])
    assert m.value.tolist() == [7.5] and m.reasons.iloc[0] == ["x", "correcao_documental_valor:ponte"]


def test_a_documented_value_without_a_number_is_refused():
    import pandas as pd
    import pytest

    from marketdata.services.estimation_preparation import apply_value_corrections

    panel, meta = _correction_frames()
    base = {"company_id": ["A"], "reference_date": ["2025-03-31"], "variable": ["cfo_ttm"], "action": ["documented_value"], "reason": ["r"], "evidence": ["e"]}
    with pytest.raises(ValueError, match="new_value"):
        apply_value_corrections(panel, meta, pd.DataFrame(base))
    with pytest.raises(ValueError, match="new_value"):
        apply_value_corrections(panel, meta, pd.DataFrame(base | {"new_value": [None]}))


def test_an_unknown_correction_action_is_still_refused():
    import pandas as pd
    import pytest

    from marketdata.services.estimation_preparation import apply_value_corrections

    panel, meta = _correction_frames()
    c = pd.DataFrame({"company_id": ["A"], "reference_date": ["2025-03-31"], "variable": ["cfo_ttm"], "action": ["impute"], "reason": ["r"], "evidence": ["e"]})
    with pytest.raises(ValueError, match="sem imputação"):
        apply_value_corrections(panel, meta, c)


def test_a_na_correction_keeps_its_lineage_label():
    import pandas as pd

    from marketdata.services.estimation_preparation import apply_value_corrections

    panel, meta = _correction_frames()
    c = pd.DataFrame({"company_id": ["A"], "reference_date": ["2025-03-31"], "variable": ["cfo_ttm"], "action": ["na"], "reason": ["r"], "evidence": ["e"]})
    p, m = apply_value_corrections(panel, meta, c)
    assert pd.isna(p.cfo_ttm.iloc[0]) and pd.isna(m.value.iloc[0]) and m.reasons.iloc[0] == ["x", "correcao_documental_na:r"]
