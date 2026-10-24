"""Synthetic temporal/accounting edge cases; no research data fixtures."""
from decimal import Decimal
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, Cell, quarter_end
from marketdata.services.quarterly_research import QuarterlyResearch, ratio, mean_stock


M = {"variable": "flow", "kind": "flow", "statements": ["DRE"], "code": "x", "names": ["Defined total"]}


def row(end, start, value, receipt=None, version=1, ref=None, **kw):
    ref = ref or end
    receipt = receipt or ref[:4] + "-12-31"
    key = f"{ref}|{version}|{receipt}"
    return dict(company_id="C", document_key=key, document_id=key, document_type="DFP" if ref.endswith("12-31") else "ITR",
                reference_date=ref, filing_date=receipt, filing_version=version,
                canonical_id=f"{key}|{start}|{end}|{kw.get('statement_type','DRE')}",
                statement_type="DRE", account_code="x", account_name="Defined total",
                consolidated=True, currency="REAL", scale="MIL", quality_status="available",
                analytic_value=None if value is None else Decimal(value), start_date=start, end_date=end,
                **{}) | kw


def docs(rows):
    return list({r["document_key"]: {k: r[k] for k in ("document_key", "company_id", "reference_date", "document_type", "filing_date", "filing_version")} | {"has_original": True} for r in rows}.values())


def engine(rows, obs=-1):
    documents = docs(rows)
    return KnowledgeQuarters(rows, documents, documents[obs])


def test_cumulative_and_q4():
    rows = [row("2023-03-31", "2023-01-01", 10), row("2023-06-30", "2023-01-01", 30), row("2023-09-30", "2023-01-01", 60), row("2023-12-31", "2023-01-01", 100)]
    rows += [row(r['end_date'],r['start_date'],r['analytic_value'],ref='2023-12-31') for r in rows[:3]]
    e = engine(rows)
    assert [e.quarter(M, r["end_date"]).value for r in rows[:4]] == [10, 20, 30, 40]
    assert e.ttm(M, "2023-12-31").value == 100


def test_future_restatement_cannot_leak():
    rows = [row("2023-03-31", "2023-01-01", 10, "2023-05-01"), row("2023-06-30", "2023-01-01", 30, "2023-08-01"), row("2023-03-31", "2023-01-01", 100, "2024-01-01", 2)]
    rows.append(row('2023-03-31','2023-01-01',10,'2023-08-01',ref='2023-06-30'))
    c = engine(rows, 1).quarter(M, "2023-06-30")
    assert c.value == 20
    assert rows[2]["canonical_id"] not in c.origins


def test_restated_comparative_only_when_known():
    rows = [row("2023-03-31", "2023-01-01", 10, "2023-05-01"), row("2023-06-30", "2023-01-01", 30, "2023-08-01"), row("2023-03-31", "2023-01-01", 12, "2023-08-01", ref="2023-06-30")]
    assert engine(rows).quarter(M, "2023-06-30").value == 18


def test_conflict_inherits_without_poisoning_other_version():
    a = row("2023-03-31", "2023-01-01", 10, "2023-05-01")
    b = row("2023-03-31", "2023-01-01", None, "2024-01-01", 2, quality_status="value_conflict")
    assert engine([a, b], 0).quarter(M, a["end_date"]).value == 10
    assert "value_conflict" in engine([a, b]).quarter(M, a["end_date"]).reasons


def test_direct_and_derived_disagreement():
    rows = [row("2023-03-31", "2023-01-01", 10), row("2023-06-30", "2023-01-01", 30), row("2023-06-30", "2023-04-01", 25)]
    rows.append(row('2023-03-31','2023-01-01',10,ref='2023-06-30'))
    assert "direct_derived_disagreement" in engine(rows).quarter(M, "2023-06-30").reasons

def test_valid_direct_quarter_survives_restricted_cumulative_alternative():
    rows=[row('2023-03-31','2023-01-01',10),row('2023-06-30','2023-01-01',None,quality_status='accounting_reconciliation_divergence'),row('2023-06-30','2023-04-01',20)]
    assert engine(rows).quarter(M,'2023-06-30').value==20


def test_restricted_direct_not_bypassed():
    rows = [row("2023-03-31", "2023-01-01", 10), row("2023-06-30", "2023-01-01", 30), row("2023-06-30", "2023-04-01", None, quality_status="metadata_ambiguity")]
    assert engine(rows).quarter(M, "2023-06-30").value is None


def test_stock_is_not_differenced():
    m = M | {"kind": "stock"}
    rows = [row("2023-03-31", None, 10), row("2023-06-30", None, 30)]
    assert engine(rows).quarter(m, "2023-06-30").value == 30


def test_missing_quarter_ttm_null():
    rows = [row("2023-03-31", "2023-01-01", 0), row("2023-09-30", "2023-07-01", 30), row("2023-12-31", "2023-10-01", 40)]
    e = engine(rows)
    assert e.quarter(M, "2023-03-31").value == 0
    assert e.ttm(M, "2023-12-31").value is None


def test_irregular_dates_not_approximated():
    r = row("2023-06-30", "2023-04-02", 30)
    assert engine([r]).quarter(M, r["end_date"]).value is None
    assert engine([r]).quarter(M, "2023-05-31").value is None


def test_scale_incompatibility():
    a, b = row("2023-03-31", "2023-01-01", 10), row("2023-06-30", "2023-01-01", 30, scale="UNIDADE")
    assert engine([a, b]).quarter(M, b["end_date"]).value is None


def test_individual_no_fallback():
    r = row("2023-03-31", "2023-01-01", 10, consolidated=False)
    assert engine([r]).quarter(M, r["end_date"]).value is None


def test_dfc_methods_never_added():
    rows = [row("2023-03-31", "2023-01-01", 10, statement_type=s) for s in ["DFC_MI", "DFC_MD"]]
    m = M | {"statements": ["DFC_MI", "DFC_MD"]}
    assert engine(rows).quarter(m, "2023-03-31").value is None


def test_first_available_delivery_and_missing_v1():
    rows = [row("2023-03-31", "2023-01-01", 10, "2023-05-01", 2), row("2023-03-31", "2023-01-01", 12, "2024-01-01", 3)]
    obs = QuarterlyResearch.observations(docs(rows))
    assert len(obs) == 1 and obs[0]["filing_date"] == "2023-05-01" and obs[0]["first_version_missing"]


def test_negative_profit_preserved_but_negative_denominator_unavailable():
    assert ratio(Cell(Decimal(-10)), Cell(Decimal(20)), "x").value == Decimal("-.5")
    assert ratio(Cell(Decimal(10)), Cell(Decimal(-20)), "x").value is None
    assert mean_stock(Cell(Decimal(-1)), Cell(Decimal(20))).value is None


def test_no_account_fuzzy_matching():
    r = row("2023-03-31", "2023-01-01", 10, account_name="Looks like Defined total")
    assert engine([r]).quarter(M, r["end_date"]).value is None


def test_quarter_calendar_rollover():
    assert quarter_end("2023-03-31", -1) == "2022-12-31"
    assert quarter_end("2023-12-31", -4) == "2022-12-31"


def test_external_break_does_not_join_compatible_looking_accounts():
    rows = [row("2023-03-31", "2023-01-01", 10), row("2023-06-30", "2023-01-01", 30)]
    d = docs(rows)
    e = KnowledgeQuarters(rows, d, d[-1], breaks=["2023-05-01"])
    assert "external_accounting_break_crossed" in e.quarter(M, "2023-06-30").reasons
    assert e.quarter(M, "2023-03-31").value == 10


def test_new_document_does_not_fill_missing_account_from_old_version():
    a = row("2023-03-31", "2023-01-01", 10, "2023-05-01")
    b = row("2023-03-31", "2023-01-01", 20, "2023-06-01", 2, account_code="other")
    assert engine([a, b]).quarter(M, "2023-03-31").value is None


def test_pinned_observation_does_not_use_other_reference_comparative():
    a = row("2023-03-31", "2023-01-01", 10, "2024-05-01", 2)
    b = row("2023-03-31", "2023-01-01", 20, "2024-05-01", ref="2024-03-31")
    assert engine([a, b], 0).quarter(M, "2023-03-31").value == 10


def test_service_resume_is_idempotent_and_rejects_outside_selection(tmp_path):
    import json
    import polars as pl
    import pytest
    source, target = tmp_path / "input", tmp_path / "output"
    (source / "accounting_released").mkdir(parents=True)
    r = row("2023-03-31", "2023-01-01", 10) | dict(cd_cvm="000001", cnpj="00000000000001", source_file="fixture.zip",
        source_sha256="hash", equity_column="", exercise_order="ÚLTIMO")
    pl.DataFrame([r]).write_parquet(source / "accounting_released/fixture.parquet")
    pl.DataFrame({"company_id": ["C"]}).write_parquet(source / "included_companies.parquet")
    (source / "delivery_manifest.json").write_text("{}")
    dictionary = tmp_path / "dictionary.json"
    dictionary.write_text(json.dumps({"version": "test", "accounts": [M], "ratios": []}))
    config = tmp_path / "config.json"
    config.write_text(json.dumps({"input": str(source), "output": str(target), "dictionary": str(dictionary)}))
    first = QuarterlyResearch(config).execute()
    second = QuarterlyResearch(config).execute()
    assert first.equals(second)
    assert json.loads((target / "manifest.json").read_text())["full"]["reused_partitions"] == 1
    assert first.select("company_id", "reference_date", "variable").unique().height == first.height
    with pytest.raises(ValueError, match="fora da seleção"):
        QuarterlyResearch(config).execute(["OTHER"])


def test_different_document_types_same_date_are_ambiguous_even_with_different_versions():
    a = row("2023-12-31", "2023-01-01", 10, "2024-03-01", document_type="ITR")
    b = row("2023-12-31", "2023-01-01", 10, "2024-03-01", version=2)
    assert QuarterlyResearch.observations(docs([a, b]))[0]["observation_restriction"] == "ambiguous_original_documents"


def test_short_dfp_exact_quarter_is_reported_but_not_twelve_months():
    a = row("2023-03-31", "2023-01-01", 10, document_type="DFP")
    assert engine([a]).quarter(M, "2023-03-31").value == Decimal(10)
    assert engine([a]).ttm(M, "2023-03-31").value is None
    short = row("2023-03-31", "2023-02-01", 10, document_type="DFP")
    assert engine([short]).quarter(M, "2023-03-31").value is None
    restricted = row("2023-03-31", "2023-01-01", 10, document_type="DFP", quality_status="value_conflict")
    assert engine([restricted]).quarter(M, "2023-03-31").value is None


def test_policy_b_preserves_reported_flow_and_ttm_with_break_warning():
    from marketdata.analytics.comparability_policy import ComparabilityPolicy, DEFAULT
    policy_b = ComparabilityPolicy(DEFAULT | {'id': 'B', 'version': 'exp-1', 'mode': 'continuity_hypothesis'})
    # Reported 1Q flow crossing a break date (e.g. Suzano or BALM4)
    r = row("2022-03-31", "2022-01-01", 100, "2022-05-16")
    d = docs([r])
    # Policy A rejects with external_accounting_break_crossed
    strict = KnowledgeQuarters([r], d, d[0], breaks=["2022-03-28"])
    assert strict.quarter(M, "2022-03-31").value is None
    assert "external_accounting_break_crossed" in strict.quarter(M, "2022-03-31").reasons

    # Policy B preserves the reported CVM statement with a warning
    b = KnowledgeQuarters([r], d, d[0], breaks=["2022-03-28"], comparability_policy=policy_b)
    q = b.quarter(M, "2022-03-31")
    assert q.value == Decimal(100)
    assert not q.reasons
    assert any(x.get('warning') == 'external_accounting_break_crossed' for x in q.calculation.get('description_equivalence', []))


def test_zero_comparative_is_replaced_by_the_prior_period_document_when_configured():
    """v15 same_document_growth.zero_comparative_from_prior_document (B11 of the v14.1 review, e.g. Unipar 2014): the current ITR reports
    its prior-year comparative as 0 while the prior ITR published 80 for the same window; the 0 is a placeholder."""
    rows = [row("2022-06-30", "2022-01-01", 80, "2022-08-01"),  # the prior period's own document
            row("2023-06-30", "2023-01-01", 100, "2023-08-01"),
            row("2022-06-30", "2022-01-01", 0, "2023-08-01", ref="2023-06-30")]  # the comparative column of the current document
    e = engine(rows)
    assert e.same_document(M, "2022-01-01", "2022-06-30").value == 0
    assert e.prior_document_window(M, "2022-01-01", "2022-06-30").value == 80

    class Fake:
        dictionary = {"same_document_growth": {"variables": ["flow"], "zero_comparative_from_prior_document": {"version": "teste"}}}
    current, comparative = e.same_document(M, "2023-01-01", "2023-06-30"), e.same_document(M, "2022-01-01", "2022-06-30")
    out = QuarterlyResearch.zero_comparative_from_prior_document(Fake(), e, M, "2022-01-01", "2022-06-30", current, comparative)
    assert out.value == 80 and out.calculation["control_assumption"]["hypothesis"] == "zero_comparative_replaced_by_prior_document"
    Fake.dictionary = {"same_document_growth": {"variables": ["flow"]}}
    assert QuarterlyResearch.zero_comparative_from_prior_document(Fake(), e, M, "2022-01-01", "2022-06-30", current, comparative) is None
    Fake.dictionary = {"same_document_growth": {"zero_comparative_from_prior_document": {"version": "teste"}}}
    genuine = [r for r in rows if r["document_key"] != rows[0]["document_key"]] + [row("2022-06-30", "2022-01-01", 0, "2022-08-01")]
    g = engine(genuine)
    assert QuarterlyResearch.zero_comparative_from_prior_document(Fake(), g, M, "2022-01-01", "2022-06-30", g.same_document(M, "2023-01-01", "2023-06-30"),
                                                                  g.same_document(M, "2022-01-01", "2022-06-30")) is None  # really zero before
