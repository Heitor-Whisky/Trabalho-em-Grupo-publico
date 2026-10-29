"""v16, phase 5: the Phase 1 fixes that live in the accounting engine, each behind a key that is off by default.
- fix 1 (knowledge_quarters): the DFC method invariance evaluated on the scope the engine reads once the scope policy resolved it;
- fix 3 (deferred_knowledge): replaced windows also found among the same-reference rows of a higher version."""
from decimal import Decimal

import pytest

from marketdata.analytics import deferred_knowledge as dk
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, method_invariance_for

OBS = {"company_id": "X", "filing_date": "2020-05-10", "reference_date": "2020-03-31", "document_key": "X|ITR|2020-03-31|1|1"}


class InheritsIndividual:
    """A scope policy that resolves the requested consolidated scope to the individual one (no consolidated statement)."""
    operand_equivalents = None

    def resolve(self, documents, observation, consolidated):
        return {"effective_consolidated": False}


def engine(setting):
    return KnowledgeQuarters([], [], OBS, consolidated=True, scope_policy=InheritsIndividual(), method_invariant=setting)


@pytest.mark.parametrize("excluded, before, after", [(False, True, False), (True, False, True)])
def test_invariance_is_evaluated_on_the_scope_actually_read(excluded, before, after):
    """Excluded individual scope inherited from a consolidated request: invariant before the fix, not after (the TTM would mix the
    methods); excluded consolidated scope only: the individual rows read are invariant after the fix."""
    setting = {"exclude": [{"company_id": "X", "consolidated": excluded}]}
    assert engine(setting).method_invariant is before
    fixed = engine(setting | {"effective_scope": True})
    assert fixed.method_invariant is after and fixed.consolidated is False
    assert method_invariance_for(setting, "X", False) is after  # the same answer as asking for the scope read directly


def test_invariance_without_a_scope_change_is_untouched():
    setting = {"exclude": [{"company_id": "X", "consolidated": True}], "effective_scope": True}
    plain = KnowledgeQuarters([], [], OBS, consolidated=True, method_invariant=setting)
    assert plain.method_invariant is False and plain.consolidated is True
    assert engine({"exclude": []} | {"effective_scope": True}).method_invariant is True


class Cell:
    origins = {"late"}


def windows_case():
    row = {"canonical_id": "late", "filing_date": "2020-08-01", "statement_type": "DFC_MI", "account_code": "6.02", "start_date": "2020-01-01",
           "end_date": "2020-03-31", "analytic_value": Decimal("840083")}
    old = {"canonical_id": "pinned", "analytic_value": Decimal("761477")}
    later = type("Later", (), {"history_by_origin": {}, "rows": [row]})()
    eng = type("Engine", (), {"cutoff": "2020-05-10", "index": {("DFC_MI", "6.02", "2020-01-01", "2020-03-31"): [old]}, "tolerance": Decimal("0.01"),
                              "method_invariant": False})()
    return later, eng


def test_replaced_window_of_a_higher_version_is_found_only_with_the_key():
    later, eng = windows_case()
    assert dk.replaced_windows(Cell(), later, eng) == []  # the known limit: the row is outside the later engine's history
    found = dk.replaced_windows(Cell(), later, eng, all_rows=True)
    assert found == [{"origin": "late", "replaced_origin": "pinned", "period": ["2020-01-01", "2020-03-31"], "value_at_cutoff": "761477",
                      "late_value": "840083"}]


def test_deferred_settings_accept_only_a_boolean_key():
    assert dk.settings_of(None)["replaced_windows_all_rows"] is False
    assert dk.settings_of({"replaced_windows_all_rows": True})["replaced_windows_all_rows"] is True
    with pytest.raises(ValueError, match="replaced_windows_all_rows"):
        dk.settings_of({"replaced_windows_all_rows": "sim"})
