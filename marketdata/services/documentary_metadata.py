"""Exact, externally reviewed period metadata corrections over immutable accounts.

Only start/end dates may change. Evidence is evaluated at the observation cutoff;
the raw identity, dates and values remain available, and rules never infer dates.
"""
from datetime import date
from pathlib import Path
import hashlib
import json

from marketdata.utils.portavel import digest_portavel, sem_caminho_local


SELECTORS = (
    "canonical_id", "company_id", "document_key", "filing_version",
    "statement_type", "account_code", "consolidated", "currency", "scale",
    "exercise_order", "start_date", "end_date",
)
DATE_FIELDS = {"start_date", "end_date"}


class DocumentaryMetadata:
    def __init__(self, path=None):
        self.catalog = json.loads(Path(path).read_text(encoding="utf8")) if path else {
            "schema_version": 1, "version": "empty", "rules": []}
        catalog = self.catalog
        if catalog.get("schema_version") != 1 or not catalog.get("version"):
            raise ValueError("Documentary metadata requires schema_version=1 and a version")
        # identity without source.local_file (finding 8 of the audit of 08/12/2026): the same catalog in another folder gives the same digest
        self.digest = digest_portavel(catalog)
        self.source_paths = []
        self.rules_by_id = {}
        seen = set()
        for rule in catalog.get("rules", []):
            required = {"rule_id", "match", "changes", "status", "reason", "source",
                        "evidence_available_date", "reviewed_at"}
            if required - rule.keys() or not rule["rule_id"] or rule["rule_id"] in seen:
                raise ValueError("Missing or duplicate documentary metadata rule identity")
            seen.add(rule["rule_id"])
            match, changes = rule["match"], rule["changes"]
            if set(SELECTORS) - match.keys() or not changes or set(changes) - DATE_FIELDS:
                raise ValueError("Metadata corrections need exact account selectors and only start/end dates")
            if rule["status"] not in {"approved", "pending", "rejected"}:
                raise ValueError("Explicit documentary metadata review status required")
            if not isinstance(match["consolidated"], bool):
                raise ValueError("Metadata scope must be an explicit boolean")
            key = match["document_key"].split("|")
            if len(key) != 5 or key[0] != match["company_id"] or int(key[3]) != match["filing_version"]:
                raise ValueError("Metadata document identity/version disagrees")
            for name in DATE_FIELDS:
                if match[name] is not None:
                    date.fromisoformat(match[name])
                if name in changes and changes[name] is not None:
                    date.fromisoformat(changes[name])
            corrected = {name: changes.get(name, match[name]) for name in DATE_FIELDS}
            if not corrected["end_date"] or (corrected["start_date"] and corrected["start_date"] > corrected["end_date"]):
                raise ValueError("Invalid documentary corrected period")
            date.fromisoformat(rule["evidence_available_date"])
            date.fromisoformat(rule["reviewed_at"])
            if rule["evidence_available_date"] > rule["reviewed_at"]:
                raise ValueError("Evidence cannot become available after its review")
            source = rule["source"]
            if any(not source.get(field) for field in ("uri", "local_file", "sha256", "locator", "availability_basis")):
                raise ValueError("Metadata evidence requires preserved source, hash, locator and availability basis")
            path = Path(source["local_file"])
            with path.open("rb") as stream:
                if hashlib.file_digest(stream, "sha256").hexdigest() != source["sha256"]:
                    raise ValueError("Documentary metadata source hash mismatch")
            self.source_paths.append(path)
            self.rules_by_id.setdefault(match["canonical_id"], []).append(rule)

    def attach(self, rows):
        """Attach catalog candidates; do not apply even approved rules before a cutoff."""
        result = []
        for original in rows:
            row = original.copy()
            rules = self.rules_by_id.get(row.get("canonical_id"), [])
            if rules:
                row["documentary_metadata_rules_json"] = json.dumps(sem_caminho_local(rules), ensure_ascii=False)
                row["documentary_metadata_version"] = self.catalog["version"]
                row["documentary_metadata_sha256"] = self.digest
            result.append(row)
        return result

    @staticmethod
    def apply_at_cutoff(rows, cutoff):
        """Pure cutoff-aware overlay; repeated application cannot compound corrections."""
        if cutoff:
            date.fromisoformat(cutoff)
        result = []
        for original in rows:
            row = original.copy()
            encoded = row.get("documentary_metadata_rules_json")
            if not encoded:
                result.append(row)
                continue
            # Always match and recompute from the same unmodified period. This also
            # permits an earlier as_of query after a later-cutoff result in memory.
            for field in DATE_FIELDS:
                raw = "source_original_" + field
                if raw not in row:
                    row[raw] = row.get(field)
                row[field] = row[raw]
            if row.get("documentary_metadata_conflict_applied"):
                row["analytic_value"] = row.get("metadata_pre_conflict_analytic_value")
                row["quality_status"] = row.get("metadata_pre_conflict_quality_status")
                row["control_restrictions"] = row.get("metadata_pre_conflict_restrictions", [])
            row["documentary_metadata_conflict_applied"] = False
            row["metadata_applied_rule_ids"] = []
            row["metadata_restrictions"] = []
            active = []
            review = []
            for rule in json.loads(encoded):
                identity_ok = all(row.get(name) == value for name, value in rule["match"].items())
                known = bool(cutoff and rule["evidence_available_date"] <= cutoff)
                usable = identity_ok and known and rule["status"] == "approved"
                review.append({"rule_id": rule["rule_id"], "available_date": rule["evidence_available_date"],
                               "match": identity_ok, "known_at_cutoff": known, "status": rule["status"],
                               "source": rule["source"], "changes": rule["changes"], "used": usable})
                if usable:
                    active.append(rule)
            # Multiple conflicting destinations are never selected by order; two
            # independent rules for distinct fields can be applied together.
            destinations = {name: {r["changes"][name] for r in active if name in r["changes"]}
                            for name in DATE_FIELDS}
            conflict = any(len(values) > 1 for values in destinations.values())
            proposed = {name: next(iter(values)) if len(values) == 1 else row.get(name)
                        for name, values in destinations.items()}
            conflict = conflict or bool(proposed["start_date"] and proposed["start_date"] > proposed["end_date"])
            if conflict:
                row["metadata_pre_conflict_analytic_value"] = row.get("analytic_value")
                row["metadata_pre_conflict_quality_status"] = row.get("quality_status")
                row["metadata_pre_conflict_restrictions"] = list(row.get("control_restrictions") or [])
                row["analytic_value"] = None
                row["quality_status"] = "documentary_metadata_rule_conflict"
                row["metadata_restrictions"] = ["documentary_metadata_rule_conflict"]
                row["control_restrictions"] = list(dict.fromkeys(row["metadata_pre_conflict_restrictions"] + row["metadata_restrictions"]))
                row["documentary_metadata_conflict_applied"] = True
            else:
                for field, values in destinations.items():
                    if values:
                        row[field] = next(iter(values))
                row["metadata_applied_rule_ids"] = sorted(r["rule_id"] for r in active)
                if active and row.get("start_date"):
                    row["period_days"] = (date.fromisoformat(row["end_date"]) - date.fromisoformat(row["start_date"])).days + 1
            row["documentary_metadata_review_json"] = json.dumps(review, ensure_ascii=False)
            result.append(row)
        return result
