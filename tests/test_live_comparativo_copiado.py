"""Comparativo copiado de um saldo posterior (decisão de 14/12/2026 20:59 UTC, cartão "Recusar a cópia (NA)", conferência E9m da 003174)."""
import hashlib
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import comparativo_copiado as cc
from marketdata.services.accounting_controls import AccountingControls, SELECTORS

ROOT = Path(__file__).resolve().parents[1]
RULE = cc.validate(json.loads((ROOT / cc.RULE).read_text("utf8")))
CID = "BR_CVM_003174"
ACCOUNTS = {"1": 249_762.0, "1.01": 60_000.0, "1.01.01": 3_100.0, "1.02": 189_762.0, "2": 249_762.0, "2.01": 52_000.0, "2.02": 112_499.0,
            "2.03": 85_263.0}
TOTALS = 7  # every account but 1.01.01


def _row(document, version, filed, code, value, end, order, consolidated=True, statement=None, reference=None):
    statement = statement or ("BPA" if code.startswith("1") else "BPP")
    key = f"{document}|{version}|{statement}|{code}|{consolidated}|{end}|{order}"
    return {"company_id": CID, "document_id": document, "filing_version": version, "statement_type": statement, "account_code": code, "consolidated": consolidated,
            "start_date": None, "end_date": end, "currency": "REAL", "scale": "MIL", "equity_column": None, "exercise_order": order,
            "canonical_id": hashlib.sha256(key.encode()).hexdigest(), "reference_date": reference or end, "filing_date": filed,
            "analytic_value": value, "quality_status": "available"}


def _frame(rows):
    return pl.DataFrame(rows, schema_overrides={"start_date": pl.String, "equity_column": pl.String})


def _003174(copy=True, own_2010=None, later_filed="2011-05-30", reclassified=False):
    """ITR 1T11 (8744): consolidated balance of 31/03/2011 and the comparative of 31/12/2010, a copy of it unless ``copy`` is false; ``own_2010``: amounts of a
    consolidated balance of 31/12/2010 of the company's own (DFP 2010, 5000), which 003174 does not have."""
    rows = [_row("8744", 1, later_filed, c, v, "2011-03-31", "ÚLTIMO") for c, v in ACCOUNTS.items()]
    rows += [_row("8744", 1, "2011-05-30", c, (v if copy else v * 0.9) + (500.0 if reclassified and c == "1.01.01" else 0.0), "2010-12-31", "PENÚLTIMO",
                  reference="2011-03-31") for c, v in ACCOUNTS.items()]
    rows += [_row("8744", 1, "2011-05-30", "1.03", 0.0, "2010-12-31", "PENÚLTIMO", reference="2011-03-31")]  # a zero row of the block is marked too
    rows += [_row("8744", 1, "2011-05-30", c, -72_562.0 if c == "2.03" else v, "2010-12-31", "PENÚLTIMO", consolidated=False, reference="2011-03-31")
             for c, v in ACCOUNTS.items()]  # the individual comparative: out of the rule's scope
    if own_2010 is not None:
        rows += [_row("5000", 1, "2011-03-30", c, own_2010.get(c, v), "2010-12-31", "ÚLTIMO") for c, v in ACCOUNTS.items()]
    return _frame(rows)


def test_the_rule_file_is_valid_and_out_of_reach_of_the_own_period_swap():
    assert RULE["prefix"] == "MECHANICAL_COMPARATIVE_COPY_" and "Recusar a cópia (NA)" in RULE["decisao"] and RULE["consolidated"] == [True]
    for bad in ({"prefix": "MECHANICAL_ZERO_COPY_"}, {"prefix": "OUTRO_"}, {"statements": ["DRE"]}, {"min_accounts": 0}, {"min_accounts": 8}, {"consolidated": []},
                {"totals": []}, {"totals": ["3.01"]}, {"totals": ["1", "1"]}, {"extra": 1}):
        with pytest.raises(ValueError):
            cc.validate(RULE | bad)


def test_the_comparative_that_repeats_a_later_balance_becomes_na():
    found = cc.copied(_003174(), RULE)
    assert found.height == len(ACCOUNTS) + 1 and set(found["consolidated"]) == {True} and set(found["end_date"]) == {"2010-12-31"}
    assert set(found["posterior_data"]) == {"2011-03-31"} and set(found["bloco_contas_nao_zero"]) == {TOTALS}  # the totals of the whole balance, BPA and BPP
    rules = cc.rules(found, RULE, "2026-12-14")
    assert {r["evidence_available_date"] for r in rules} == {"2011-05-30"} and all(r["rule_id"].startswith(RULE["prefix"]) for r in rules)
    source = _003174().with_columns(pl.col("analytic_value").map_elements(lambda v: Decimal(str(v)), return_dtype=pl.Object).alias("raw_analytic_value"))
    controls = AccountingControls({"rules": rules})
    assert set(SELECTORS) <= set(rules[0]["match"])
    for row in source.filter(pl.col("canonical_id").is_in([r["match"]["canonical_id"] for r in rules])).to_dicts():
        (rule,) = controls._rules(row, "2026-12-14")
        assert Decimal(rule["expected_normalized_value"]) == row["raw_analytic_value"]  # the precondition of the controls holds: the row keeps its value
        assert not controls._rules(row, "2011-05-29")
    assert len(cc.rules(found, RULE, "2026-12-14", ruled={rules[0]["match"]["canonical_id"]})) == len(rules) - 1


def test_a_comparative_of_its_own_date_a_balance_that_did_not_change_and_a_later_balance_filed_after_stay():
    assert cc.copied(_003174(copy=False), RULE).height == 0
    assert cc.copied(_003174(own_2010={}), RULE).height == 0  # the own balance of 2010 has the same amounts: the balance did not change, it is not a copy
    assert cc.copied(_003174(own_2010={"2.03": -1.0}), RULE).height == len(ACCOUNTS) + 1  # the own balance differs: the comparative repeats 2011
    assert cc.copied(_003174(later_filed="2011-06-01"), RULE).height == 0  # the later balance was not known when the comparative was filed


def test_blocks_with_fewer_non_zero_accounts_than_the_minimum_stay():
    rows = [r for r in _003174().to_dicts() if r["account_code"] in {"1", "1.02", "1.01.01"}]
    assert cc.copied(_frame(rows), RULE).height == 0  # two totals not zero, below min_accounts (3); the sub-account does not count
    rows = [r for r in _003174().to_dicts() if r["account_code"] in {"1", "1.02", "2.03", "1.01.01"}]
    assert cc.copied(_frame(rows), RULE).height == 4


def test_a_reclassified_sub_account_does_not_hide_the_copy():
    """E9n: o ITR 3T11 da 003174 repete os totais de 31/03/2011, com subcontas reclassificadas; a comparação é pelos totais de 1º e 2º nível."""
    found = cc.copied(_003174(reclassified=True), RULE)
    assert found.height == len(ACCOUNTS) + 1 and set(found["posterior_data"]) == {"2011-03-31"}
