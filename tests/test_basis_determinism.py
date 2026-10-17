"""v12 keys of the accounting basis: deterministic comparisons (no PYTHONHASHSEED dependence) and evidence scoped to each check."""
import json
import os
import subprocess
import sys
from decimal import Decimal
from pathlib import Path

from marketdata.analytics.accounting_basis import AccountingBasis
from marketdata.analytics.comparability_policy import ComparabilityPolicy
from tests.test_knowledge_quarters import M, row

ROOT = Path(__file__).resolve().parents[1]
ALLOWANCE = {"mode": "source_scale_absolute", "version": "teste-4", "source_units": 4}


def overlapping_rows():
    """Eight documents that republish the same windows with small differences (inside the 4-unit allowance)."""
    rows = []
    ends = ["2020-03-31", "2020-06-30", "2020-09-30", "2020-12-31", "2021-03-31", "2021-06-30", "2021-09-30", "2021-12-31"]
    for i, ref in enumerate(ends):
        receipt = f"{ref[:4]}-{int(ref[5:7]) + 1:02d}-15" if ref[5:7] != "12" else f"{int(ref[:4]) + 1}-02-15"
        for j, end in enumerate(ends[: i + 1]):
            start = end[:4] + "-01-01"
            rows.append(row(end, start, 100 + 10 * j + (i + j) % 3, receipt, ref=ref))
    return rows


SCRIPT = """
import json, sys
from decimal import Decimal
sys.path.insert(0, {root!r})
from tests.test_basis_determinism import overlapping_rows, ALLOWANCE, M
from marketdata.analytics.accounting_basis import AccountingBasis
rows = overlapping_rows()
b = AccountingBasis(rows, M, Decimal('0.01'), {{}}, '2099-12-31', ALLOWANCE, deterministic={det}, evidence_scope={scope!r})
pick = lambda refs: {{r['canonical_id'] for r in rows if r['reference_date'] in refs and r['end_date'] in ('2021-12-31', '2020-12-31', '2021-06-30')}}
print(json.dumps([b.check(pick(refs)) for refs in (('2021-12-31', '2020-12-31'), ('2021-06-30', '2020-12-31', '2021-12-31'))],
                 default=lambda x: sorted(x) if isinstance(x, set) else str(x), sort_keys=True))
"""


def run(seed, det, scope):
    env = {**os.environ, "PYTHONHASHSEED": str(seed)}
    out = subprocess.run([sys.executable, "-c", SCRIPT.format(root=str(ROOT), det=det, scope=scope)], capture_output=True, text=True, env=env, cwd=ROOT)
    assert out.returncode == 0, out.stderr
    return out.stdout


def test_deterministic_basis_does_not_depend_on_the_hash_seed():
    outputs = {run(seed, True, "consulted") for seed in (0, 12345, 777, 31)}
    assert len(outputs) == 1 and '"status": "' in outputs.pop()
    assert run(0, True, "accumulated") == run(12345, True, "accumulated")


def test_consulted_scope_keeps_only_the_check_comparisons():
    rows = overlapping_rows()
    accumulated = AccountingBasis(rows, M, Decimal("0.01"), {}, "2099-12-31", ALLOWANCE, deterministic=True)
    scoped = AccountingBasis(rows, M, Decimal("0.01"), {}, "2099-12-31", ALLOWANCE, deterministic=True, evidence_scope="consulted")
    late = {r["canonical_id"] for r in rows if r["reference_date"] == "2021-12-31"}
    early = {r["canonical_id"] for r in rows if r["reference_date"] == "2020-03-31"}
    for basis in (accumulated, scoped):
        basis.check(late)
    reasons_a, evidence_a = accumulated.check(early)
    reasons_s, evidence_s = scoped.check(early)
    assert reasons_a == reasons_s and evidence_a["status"] == evidence_s["status"]
    kept, total = evidence_s["precision_comparisons"], evidence_a["precision_comparisons"]
    assert total and len(kept) < len(total) and all(c in total for c in kept)
    docs = set(evidence_s["documents"]) | set(evidence_s.get("bridge_documents", []))
    assert all(r["document"] in docs for r in evidence_s["reported_candidate_reconciliations"])
    assert evidence_s["basis_evidence_scope"] == "consulted_comparisons_and_check_documents"


def test_default_keeps_the_earlier_evidence():
    rows = overlapping_rows()
    old = AccountingBasis(rows, M, Decimal("0.01"), {}, "2099-12-31", ALLOWANCE)
    assert old.check({r["canonical_id"] for r in rows})[1]["precision_comparisons"] is old.precision_comparisons


def test_policy_validates_the_new_keys():
    base = {"schema_version": 1, "id": "B", "version": "t", "mode": "continuity_hypothesis", "conflict_search": "local_structured_and_scoped_catalog",
            "notes_review": "only_explicit_catalog_scopes"}
    ComparabilityPolicy({**base, "deterministic_basis": True, "basis_evidence_scope": "consulted"})
    for bad in ({"deterministic_basis": "sim"}, {"basis_evidence_scope": "tudo"}):
        try:
            ComparabilityPolicy({**base, **bad})
        except ValueError:
            continue
        raise AssertionError(bad)
