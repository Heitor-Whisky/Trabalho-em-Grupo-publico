"""v13 method_invariant_cash_flow_totals: a cash-flow total published by the direct method in the annual DFP and by the indirect method in
the ITRs is one comparable series; sub-accounts and the key off keep the old behaviour."""
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, cash_flow_family, method_invariant_mapping
from tests.test_knowledge_quarters import docs, row

CFO = {"variable": "cfo", "kind": "flow", "statements": ["DFC_MI", "DFC_MD"], "code": "6.01", "names": ["Defined total"]}


def rows():
    annual = row("2022-12-31", "2022-01-01", 100, "2023-03-01", statement_type="DFC_MD", account_code="6.01")
    q1 = row("2023-03-31", "2023-01-01", 30, "2023-05-01", statement_type="DFC_MI", account_code="6.01")
    q1_prior = row("2022-03-31", "2022-01-01", 20, "2023-05-01", ref="2023-03-31", statement_type="DFC_MI", account_code="6.01")
    q1_prior_original = row("2022-03-31", "2022-01-01", 20, "2022-05-01", statement_type="DFC_MI", account_code="6.01")
    return [q1_prior_original, annual, q1, q1_prior]


def engine(flag):
    r = rows()
    d = docs(r)
    obs = next(x for x in d if x["reference_date"] == "2023-03-31")
    return KnowledgeQuarters(r, d, obs, method_invariant=flag)


def test_family_only_for_cash_flow_totals():
    assert cash_flow_family("DFC_MD", "6.01") == "DFC" and cash_flow_family("DFC_MI", "6.05") == "DFC"
    assert cash_flow_family("DFC_MD", "6.01.01") == "DFC_MD" and cash_flow_family("DRE", "6.01") == "DRE"
    assert method_invariant_mapping(CFO, True) and not method_invariant_mapping(CFO, False)
    assert not method_invariant_mapping(CFO | {"code": "6.01.02"}, True) and not method_invariant_mapping(CFO | {"statements": ["DRE"]}, True)


def test_annual_by_direct_method_and_quarters_by_indirect_method():
    """With the key, mixing the methods gives the same outcome as a series published by one method only (here the default policy still
    asks for the period bridge that policy B supplies); without it, the methods are incompatible."""
    old = engine(False).ttm_accumulated(CFO, "2023-03-31")
    new = engine(True).ttm_accumulated(CFO, "2023-03-31")
    same = [dict(r, statement_type="DFC_MI", canonical_id=r["canonical_id"].replace("DFC_MD", "DFC_MI")) for r in rows()]
    d = docs(same)
    baseline = KnowledgeQuarters(same, d, next(x for x in d if x["reference_date"] == "2023-03-31")).ttm_accumulated(CFO, "2023-03-31")
    assert {"incompatible_account_regime_currency_scale_or_method", "incompatible_comparative_accounting_basis"} <= old.reasons
    assert new.reasons == baseline.reasons and new.calculation["component_values"] == ["100", "30", "20"]
    assert engine(True).reported(CFO, "2022-01-01", "2022-12-31").signatures == {("DFC", "6.01", "Defined total", True, "REAL", "MIL")}


def test_excluded_company_scopes_keep_the_methods_separated():
    from marketdata.analytics.knowledge_quarters import method_invariance_for
    setting = {"exclude": [{"company_id": "X", "consolidated": True}, {"company_id": "Y", "consolidated": False}]}
    assert method_invariance_for(True, "X", True) and not method_invariance_for(False, "X", True)
    assert not method_invariance_for(setting, "X", True) and method_invariance_for(setting, "X", False)
    assert method_invariance_for(setting, "Y", True) and not method_invariance_for(setting, "Y", True, allow_individual_fallback=True)
    assert method_invariance_for(setting, "Z", True)
