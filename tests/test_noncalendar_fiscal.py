"""Opt-in quarters/TTM for a fiscal year ending in February (CAMIL-like)."""
from decimal import Decimal

from marketdata.analytics.comparability_policy import DEFAULT, ComparabilityPolicy
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.services.accepted_quarters import quarter_ends
from tests.test_knowledge_quarters import M, docs, row

B = DEFAULT | {"id": "B", "version": "t", "mode": "continuity_hypothesis", "non_operand_revision_action": "warn"}


def rows():
    return [row("2023-02-28", "2022-03-01", 400, "2023-05-01", document_type="DFP"),
            row("2023-05-31", "2023-03-01", 110, "2023-07-01"),
            row("2023-08-31", "2023-03-01", 230, "2023-10-01"),
            row("2022-08-31", "2022-03-01", 200, "2023-10-01", ref="2023-08-31")]


def engine(mode):
    r = rows()
    d = docs(r)
    obs = next(x for x in d if x["reference_date"] == "2023-08-31")
    policy = ComparabilityPolicy(B | ({"fiscal_calendar": mode} if mode else {}))
    return KnowledgeQuarters(r, d, obs, comparability_policy=policy)


def test_calendar_only_keeps_restriction():
    assert "non_calendar_or_irregular_period" in engine(None).quarter(M, "2023-08-31").reasons


def test_document_derived_fiscal_quarter_and_ttm():
    e = engine("document_derived")
    q2 = e.quarter(M, "2023-08-31")
    assert q2.value == Decimal(120) and q2.formula == "fiscal_ytd_difference_noncalendar"
    assert q2.calculation["fiscal_calendar"]["fiscal_start"] == "2023-03-01"
    assert e.quarter(M, "2023-05-31").value == Decimal(110)
    ttm = e.ttm_accumulated(M, "2023-08-31")
    # FY(Mar22-Feb23) + 6M(Mar-Aug23) - 6M(Mar-Aug22) = 400 + 230 - 200
    assert ttm.value == Decimal(430)
    assert ttm.calculation["component_periods"][0] == ["2022-03-01", "2023-02-28"]


def test_accepted_quarter_ends_for_fiscal_calendar():
    assert quarter_ends("2023-08-31") == []
    assert quarter_ends("2023-08-31", "document_derived") == ["2022-11-30", "2023-02-28", "2023-05-31", "2023-08-31"]
    assert quarter_ends("2023-12-31", "document_derived") == ["2023-03-31", "2023-06-30", "2023-09-30", "2023-12-31"]
