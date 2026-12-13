import hashlib
import json
from decimal import Decimal

import pytest

from marketdata.services.documentary_metadata import DocumentaryMetadata


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "official.txt"
    path.write_text("Exact comparative period in the same filed document.", encoding="utf8")
    return {"uri": "https://example.test/official-document", "local_file": str(path),
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "locator": "page 1, note 2",
            "availability_basis": "Included in the official protocol received on 2020-12-09"}


def row():
    return {"canonical_id": "original-1", "company_id": "ENTITY", "document_key": "ENTITY|ITR|2020-09-30|1|123",
            "filing_version": 1, "statement_type": "BPA", "account_code": "1", "consolidated": True,
            "currency": "REAL", "scale": "MIL", "exercise_order": "PENÚLTIMO", "start_date": None,
            "end_date": "2020-09-30", "analytic_value": Decimal("290530000"), "quality_status": "available",
            "control_restrictions": [], "filing_date": "2020-12-09"}


def rule(source, **updates):
    value = {"rule_id": "date-1", "match": {k: v for k, v in row().items() if k not in
             {"analytic_value", "quality_status", "control_restrictions", "filing_date"}},
             "changes": {"end_date": "2019-12-31"}, "status": "approved",
             "reason": "Comparative column has the current date; same-document notes establish 31 December.",
             "source": source, "evidence_available_date": "2020-12-09", "reviewed_at": "2026-09-19"}
    value.update(updates)
    return value


def service(tmp_path, rules):
    path = tmp_path / "catalog.json"
    path.write_text(json.dumps({"schema_version": 1, "version": "test-1", "rules": rules}), encoding="utf8")
    return DocumentaryMetadata(path)


def test_exact_period_overlay_preserves_current_raw_and_zero(tmp_path, source):
    svc = service(tmp_path, [rule(source)])
    before = row()
    current = before | {"canonical_id": "current-1", "exercise_order": "ÚLTIMO", "analytic_value": Decimal(0)}
    attached = svc.attach([before, current])
    assert attached[0]["end_date"] == "2020-09-30"
    after = svc.apply_at_cutoff(attached, "2020-12-09")
    assert before["end_date"] == "2020-09-30"
    assert after[0]["end_date"] == "2019-12-31"
    assert after[0]["source_original_end_date"] == "2020-09-30"
    assert after[0]["canonical_id"] == before["canonical_id"]
    assert after[0]["analytic_value"] == before["analytic_value"]
    assert after[1]["analytic_value"] == 0 and after[1]["end_date"] == "2020-09-30"
    assert after == svc.apply_at_cutoff(after, "2020-12-09")


def test_evidence_cutoff_not_review_date_and_no_retroactive_carry(tmp_path, source):
    svc = service(tmp_path, [rule(source)])
    attached = svc.attach([row()])
    late = svc.apply_at_cutoff(attached, "2021-01-01")
    early = svc.apply_at_cutoff(late, "2020-12-08")[0]
    assert early["end_date"] == "2020-09-30"
    assert early["metadata_applied_rule_ids"] == []
    assert svc.apply_at_cutoff(attached, None)[0]["end_date"] == "2020-09-30"


@pytest.mark.parametrize("field,value", [("consolidated", False), ("filing_version", 2),
    ("account_code", "2"), ("statement_type", "BPP"), ("currency", "USD"), ("exercise_order", "ÚLTIMO")])
def test_no_scope_version_or_account_leak(tmp_path, source, field, value):
    svc = service(tmp_path, [rule(source)])
    changed = row() | {field: value}
    after = svc.apply_at_cutoff(svc.attach([changed]), "2021-01-01")[0]
    assert after["end_date"] == "2020-09-30"
    assert after["metadata_applied_rule_ids"] == []


def test_conflicting_rules_restrict_not_choose_and_reset_at_earlier_cutoff(tmp_path, source):
    first = rule(source)
    second = rule(source, rule_id="date-2", changes={"end_date": "2019-09-30"}, evidence_available_date="2021-01-01")
    svc = service(tmp_path, [first, second])
    rows = svc.attach([row()])
    both = svc.apply_at_cutoff(rows, "2021-01-01")
    assert both[0]["analytic_value"] is None
    assert both[0]["end_date"] == "2020-09-30"
    assert both[0]["metadata_restrictions"] == ["documentary_metadata_rule_conflict"]
    assert svc.apply_at_cutoff(both, "2021-01-01") == both
    earlier = svc.apply_at_cutoff(both, "2020-12-09")[0]
    assert earlier["analytic_value"] == row()["analytic_value"]
    assert earlier["end_date"] == "2019-12-31"


def test_metadata_never_clears_own_quality_restriction(tmp_path, source):
    svc = service(tmp_path, [rule(source)])
    restricted = row() | {"analytic_value": None, "quality_status": "value_conflict", "control_restrictions": ["value_conflict"]}
    after = svc.apply_at_cutoff(svc.attach([restricted]), "2021-01-01")[0]
    assert after["analytic_value"] is None
    assert after["control_restrictions"] == ["value_conflict"]


def test_reject_value_corrections_and_tampered_evidence(tmp_path, source):
    with pytest.raises(ValueError, match="only start/end"):
        service(tmp_path, [rule(source, changes={"analytic_value": "0"})])
    with pytest.raises(ValueError, match="hash mismatch"):
        service(tmp_path, [rule(source | {"sha256": "0" * 64})])


def test_signature_and_pending_rules(tmp_path, source):
    first = service(tmp_path, [rule(source)])
    second = service(tmp_path, [rule(source, status="pending")])
    assert first.digest != second.digest
    after = second.apply_at_cutoff(second.attach([row()]), "2021-01-01")[0]
    assert after["end_date"] == "2020-09-30"
    assert after["metadata_applied_rule_ids"] == []


def test_distinct_rules_cannot_create_invalid_joint_period_and_loss_preserved(tmp_path, source):
    a = rule(source, changes={"start_date": "2020-01-01"})
    b = rule(source, rule_id="date-2", changes={"end_date": "2019-12-31"})
    svc = service(tmp_path, [a, b])
    assert svc.apply_at_cutoff(svc.attach([row()]), "2021-01-01")[0]["analytic_value"] is None
    svc = service(tmp_path, [b])
    loss = row() | {"analytic_value": Decimal("-1000")}
    assert svc.apply_at_cutoff(svc.attach([loss]), "2021-01-01")[0]["analytic_value"] == -1000


def test_identity_does_not_depend_on_where_the_source_sits(tmp_path, source):
    # achado 8 da auditoria de 08/12/2026 e M4 da revisão do PR 88: o caminho local da fonte não entra no digest nem na linhagem
    moved = tmp_path / "outra" / "official.txt"
    moved.parent.mkdir()
    moved.write_bytes(open(source["local_file"], "rb").read())
    a = service(tmp_path, [rule(source)])
    path = tmp_path / "catalog_b.json"
    path.write_text(json.dumps({"schema_version": 1, "version": "test-1", "rules": [rule(source | {"local_file": str(moved)})]}), encoding="utf8")
    b = DocumentaryMetadata(path)
    assert a.digest == b.digest
    ra, rb = a.attach([row()])[0], b.attach([row()])[0]
    assert ra["documentary_metadata_rules_json"] == rb["documentary_metadata_rules_json"]
    assert "local_file" not in ra["documentary_metadata_rules_json"]
