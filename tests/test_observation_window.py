from types import SimpleNamespace

from marketdata.services.quarterly_research import QuarterlyResearch


def docs():
    return [{"document_key": f"A|{t}|{r}|1|x", "company_id": "A", "reference_date": r, "document_type": t,
             "filing_date": f, "filing_version": 1, "has_original": True}
            for r, t, f in [("2010-12-31", "DFP", "2011-03-30"), ("2011-03-31", "ITR", "2011-05-10")]]


def test_documents_before_the_window_are_history_not_observations():
    service = SimpleNamespace(cfg={"observation_start": "2011-01-01"}, observations=QuarterlyResearch.observations)
    assert [o["reference_date"] for o in QuarterlyResearch.select_observations(service, docs())] == ["2011-03-31"]
    service.cfg = {}
    assert len(QuarterlyResearch.select_observations(service, docs())) == 2


def test_warmup_row_leaves_history_once_superseded():
    from marketdata.services.quarterly_research import drop_superseded_warmup
    base = dict(statement_type="DRE", account_code="3.01", consolidated=True, start_date="2010-01-01", end_date="2010-12-31")
    rows = [base | {"reference_date": "2010-12-31", "filing_date": "2011-03-30", "canonical_id": "dfp2010"},
            base | {"reference_date": "2011-12-31", "filing_date": "2012-03-30", "canonical_id": "dfp2011_comparative"},
            base | {"start_date": "2009-01-01", "end_date": "2009-12-31", "reference_date": "2010-12-31", "filing_date": "2011-03-30", "canonical_id": "fy2009"}]
    ids = lambda cutoff: [r["canonical_id"] for r in drop_superseded_warmup(rows, cutoff, "2011-01-01")]
    assert ids("2011-05-10") == ["dfp2010", "dfp2011_comparative", "fy2009"]
    assert ids("2012-05-10") == ["dfp2011_comparative", "fy2009"]
    assert drop_superseded_warmup(rows, "2012-05-10", None) == rows
