"""As-restated variant: newest filing of each exact window at a fixed snapshot cutoff."""
from decimal import Decimal
from types import SimpleNamespace

import pytest

from marketdata.analytics.comparability_policy import DEFAULT, ComparabilityPolicy
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.services.quarterly_research import restated_fields, restated_observations
from tests.test_knowledge_quarters import M, docs, row

B = ComparabilityPolicy(DEFAULT | {"id": "B", "version": "t", "mode": "continuity_hypothesis", "non_operand_revision_action": "warn"})


def rows():
    return [row("2023-03-31", "2023-01-01", 10, "2023-05-01"),
            # Next-year ITR restates the Q1 2023 comparative (10 -> 12).
            row("2024-03-31", "2024-01-01", 15, "2024-05-01"),
            row("2023-03-31", "2023-01-01", 12, "2024-05-01", ref="2024-03-31")]


def engine(mode):
    r = rows()
    d = docs(r)
    obs = next(x for x in d if x["reference_date"] == "2023-03-31")
    if mode:
        obs = dict(obs, filing_date="2026-01-01", vintage_mode=mode)
    return KnowledgeQuarters(r, d, obs, comparability_policy=B)


def test_pit_keeps_original_and_restated_takes_newest_comparative():
    assert engine(None).quarter(M, "2023-03-31").value == Decimal(10)
    restated = engine("latest_known")
    cell = restated.quarter(M, "2023-03-31")
    assert cell.value == Decimal(12) and not restated.pins("2023-03-31")


def test_q4_from_next_year_comparatives():
    r = [row("2022-09-30", "2022-01-01", 70, "2022-11-01"), row("2022-12-31", "2022-01-01", 100, "2023-03-01"),
         row("2022-09-30", "2022-01-01", 72, "2023-11-01", ref="2023-09-30"),
         row("2022-12-31", "2022-01-01", 104, "2024-03-01", ref="2023-12-31")]
    d = docs(r)
    obs = dict(next(x for x in d if x["reference_date"] == "2022-12-31"), filing_date="2026-01-01", vintage_mode="latest_known")
    assert KnowledgeQuarters(r, d, obs, comparability_policy=B).quarter(M, "2022-12-31").value == Decimal(32)


def test_restated_observations_add_comparative_only_quarters():
    documents = [{"document_key": "A|ITR|2011-03-31|1|x", "company_id": "A", "reference_date": "2011-03-31", "document_type": "ITR",
                  "filing_date": "2011-05-10", "filing_version": 1, "has_original": True,
                  "economic_ends": ["2010-03-31", "2011-03-31"]},
                 {"document_key": "A|DFP|2010-12-31|1|y", "company_id": "A", "reference_date": "2010-12-31", "document_type": "DFP",
                  "filing_date": "2011-03-30", "filing_version": 1, "has_original": True, "economic_ends": ["2009-12-31", "2010-12-31"]}]
    pit = [dict(documents[0], first_version_missing=False, observation_restriction="", same_day_multiple_documents=False)]
    out = restated_observations(pit, documents, {"snapshot_cutoff": "2026-01-01", "restated_start": "2010-01-01"})
    assert [o["reference_date"] for o in out] == ["2010-03-31", "2010-12-31", "2011-03-31"]
    assert all(o["filing_date"] == "2026-01-01" and o["vintage_mode"] == "latest_known" for o in out)
    assert out[-1]["pit_knowledge_date"] == "2011-05-10" and out[0]["document_key"].split("|")[1] == "COMPARATIVE"
    with pytest.raises(ValueError):
        restated_observations(pit, documents, {})


def test_restated_fields_use_latest_source_receipt():
    engine = SimpleNamespace(latest_known=True, observation={"pit_knowledge_date": "2023-05-01"},
                             document_metadata={"a": {"filing_date": "2023-05-01"}, "b": {"filing_date": "2024-05-01"}})
    fields = restated_fields({"component_documents": ["a", "b"], "value": 1.0}, engine)
    assert fields == {"vintage": "as_restated", "pit_knowledge_date": "2023-05-01", "result_available_from": "2024-05-01"}
    assert restated_fields({}, SimpleNamespace(latest_known=False)) == {}
