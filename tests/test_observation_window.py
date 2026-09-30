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
