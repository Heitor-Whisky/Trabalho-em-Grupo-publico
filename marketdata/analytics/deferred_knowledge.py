"""Re-evaluate cells that failed only because an operand was not yet filed.

CVM open data keeps one (the surviving) version per document, dated by its own
receipt. A refiled prior-period ITR can therefore appear after the observation's
cutoff, leaving e.g. Q4 = FY - 9M without its 9M operand. This module retries
such cells at the earliest later receipt date that completes them.

Scope of the hypothesis (recorded in lineage): the operand was first available
in a later filing; earlier availability of a first version is not verifiable in
open data. The observation document stays pinned and documents of later
reference periods are not admitted. A cell is retried only when an operand was
absent; the retried result is accepted only if fully valid under the same rules,
and never when one of its operands comes from a late filing that replaces a
window already known (with another value) at the original cutoff. Values valid
at the original cutoff are never replaced. Recovered values carry
``result_available_from`` = the deferred cutoff.

v14.1 key ``same_reference_documents`` (False by default): a later document of the observation's own reference
(e.g. the DFP received after an ITR of the same date) is also a candidate cutoff, and a cell whose account is
absent from every document known at the cutoff (``mapping_or_source_unavailable:``) is also retried. The
observation document stays pinned; the value carries the receipt date of the later document. Known limit:
``replaced_windows`` reads the engine history, which leaves out same-reference rows of a version above the
observation's; a later same-reference document of a higher version is not checked for replaced windows.
v16 key ``replaced_windows_all_rows`` (False by default; phase 1 fix 3): ``replaced_windows`` also finds an operand among all rows of
the later engine, so a later same-reference document of a higher version is checked too (JBS 2016-03-31, capex of the v2 against the
pinned v1).
"""
from marketdata.analytics.knowledge_quarters import quarter_end

HYPOTHESIS = "operand_surviving_version_filed_after_cutoff"
ABSENT = "account_period_not_available_at_cutoff"
ACCOUNT_ABSENT = "mapping_or_source_unavailable:"
DEFAULTS = {"enabled": False, "lookback_quarters": 9, "max_candidates": 4, "same_reference_documents": False,
            "replaced_windows_all_rows": False}


def settings_of(config):
    settings = {**DEFAULTS, **(config or {})}
    if not isinstance(settings["lookback_quarters"], int) or not 1 <= settings["lookback_quarters"] <= 12:
        raise ValueError("deferred_knowledge.lookback_quarters deve estar entre 1 e 12")
    if not isinstance(settings["max_candidates"], int) or not 1 <= settings["max_candidates"] <= 8:
        raise ValueError("deferred_knowledge.max_candidates deve estar entre 1 e 8")
    for key in ("same_reference_documents", "replaced_windows_all_rows"):
        if not isinstance(settings[key], bool):
            raise ValueError(f"deferred_knowledge.{key} deve ser verdadeiro ou falso")
    return settings


def deferrable(cell, same_reference=False):
    """Null with at least one operand absent at the cutoff (other reasons may coexist); with same_reference, also
    a mapped account absent from every document known at the cutoff."""
    if cell.value is not None:
        return False
    return ABSENT in cell.reasons or (same_reference and any(r.startswith(ACCOUNT_ABSENT) for r in cell.reasons))


def replaced_windows(cell, later, engine, all_rows=False):
    """Operands from late filings whose exact window already had another value at the cutoff. ``all_rows`` (v16): an operand
    outside the later engine's history (a same-reference row of a higher version) is found among all its rows."""
    replaced = []
    every = {r["canonical_id"]: r for r in later.rows} if all_rows else {}
    for origin in sorted(cell.origins):
        row = later.history_by_origin.get(origin) or every.get(origin)
        if not row or not engine.cutoff or row["filing_date"] <= engine.cutoff:
            continue
        key = (row["statement_type"], row["account_code"], row["start_date"], row["end_date"])
        olds = list(engine.index.get(key, []))
        if getattr(engine, "method_invariant", False):  # v13: a late filing under the other DFC method replaces the same total
            from marketdata.analytics.knowledge_quarters import CASH_FLOW_METHODS, cash_flow_family
            if cash_flow_family(row["statement_type"], row["account_code"]) == "DFC":
                for other in sorted(CASH_FLOW_METHODS - {row["statement_type"]}):
                    olds += engine.index.get((other, row["account_code"], row["start_date"], row["end_date"]), [])
        for old in olds:
            if (old["analytic_value"] is None or row["analytic_value"] is None
                    or abs(old["analytic_value"] - row["analytic_value"]) > engine.tolerance):
                replaced.append({"origin": origin, "replaced_origin": old["canonical_id"], "period": [key[2], key[3]],
                                 "value_at_cutoff": str(old["analytic_value"]), "late_value": str(row["analytic_value"])})
    return replaced


def candidate_cutoffs(docs, obs, lookback, same_reference=False):
    cutoff, end = obs.get("filing_date"), obs["reference_date"]
    if not cutoff:
        return []
    lower = quarter_end(end, -lookback)
    return sorted({d["filing_date"] for d in docs if d.get("filing_date") and d["filing_date"] > cutoff
                   and (lower <= d["reference_date"] < end or (same_reference and d["reference_date"] == end
                                                              and d["document_key"] != obs.get("document_key")))})


def admitted(docs, rows, obs):
    """Documents of periods up to the observation, plus anything already known at the cutoff."""
    cutoff, end = obs["filing_date"], obs["reference_date"]
    keys = {d["document_key"] for d in docs if d["reference_date"] <= end or (d.get("filing_date") and d["filing_date"] <= cutoff)}
    return [d for d in docs if d["document_key"] in keys], [r for r in rows if r["document_key"] in keys]


def recover(factory, compute, rows, docs, obs, engine, cells, config):
    """Return ({name: (cell, engine, cutoff)}, audit) for cells completed at a later cutoff.

    ``factory(rows, docs, observation)`` builds an engine like the original one;
    ``compute(engine)`` returns the same cell dictionary as the original run.
    With ``same_reference_documents`` (v14.1) a second pass runs after the original one, only for the cells still
    missing and only at the receipt dates of later documents of the observation's own reference; there a cell is
    accepted only if it uses a row of such a document (the original pass is unchanged).
    """
    settings = settings_of(config)
    audit = {"attempted": [], "rejected": None}
    if not settings["enabled"] or obs.get("observation_restriction") or not obs.get("filing_date"):
        return {}, audit
    same = settings["same_reference_documents"]
    pending = {name for name, cell in cells.items() if deferrable(cell)}
    extra = {name for name, cell in cells.items() if deferrable(cell, True)} - pending if same else set()
    if not pending and not extra:
        return {}, audit
    docs2, rows2 = admitted(docs, rows, obs)
    recovered = {}
    passes = [(candidate_cutoffs(docs, obs, settings["lookback_quarters"])[:settings["max_candidates"]], False)]
    if same:
        own = sorted({d["filing_date"] for d in docs if d.get("filing_date") and d["filing_date"] > obs["filing_date"]
                      and d["reference_date"] == obs["reference_date"] and d["document_key"] != obs["document_key"]})
        passes.append((own[:settings["max_candidates"]], True))
    for cutoffs, supplement in passes:
        if supplement:
            pending = (pending | extra) - recovered.keys()
        for cutoff in cutoffs:
            if not pending:
                break
            later = factory(rows2, docs2, {**obs, "filing_date": cutoff, **({"same_reference_supplement": True, "original_filing_date": obs["filing_date"]}
                                                                            if supplement else {})})
            audit["attempted"].append(cutoff)
            if later.consolidated != engine.consolidated:
                audit["rejected"] = {"cutoff": cutoff, "reason": "deferred_cutoff_changed_scope"}
                break
            retried = compute(later)
            # Other variables may legitimately change with a later comparative; they
            # keep their original values. Record it, but judge each cell separately.
            changed = sorted(n for n, c in cells.items() if c.value is not None and n in retried and retried[n].value != c.value)
            if changed:
                audit.setdefault("values_changed_at_deferred_cutoff_not_applied", {})[cutoff] = changed[:20]
            late = sorted(d["document_key"] for d in docs2 if d.get("filing_date") and obs["filing_date"] < d["filing_date"] <= cutoff)
            own_docs = sorted(getattr(later, "supplement_docs", set())) if supplement else []
            origin_docs = {r["canonical_id"]: r["document_key"] for r in later.rows} if supplement else {}
            for name in sorted(pending):
                cell = retried.get(name)
                if cell is None or cell.value is None or cell.reasons:
                    continue
                if supplement and not any(origin_docs.get(o) in later.supplement_docs for o in cell.origins):
                    audit.setdefault("rejected_cells", {})[name] = {"cutoff": cutoff, "reason": "same_reference_cutoff_without_same_reference_operand"}
                    continue
                replaced = replaced_windows(cell, later, engine, settings["replaced_windows_all_rows"])
                if replaced:
                    audit.setdefault("rejected_cells", {})[name] = {"cutoff": cutoff, "reason": "deferred_cutoff_changed_existing_operand",
                                                                   "replaced_windows": replaced[:10]}
                    continue
                cell.calculation["continuity_assumption"] = {
                    "hypothesis": HYPOTHESIS, "cutoff_original": obs["filing_date"], "cutoff_deferred": cutoff,
                    "observation_document": obs["document_key"], "late_documents": late,
                    **({"same_reference_documents": own_docs} if supplement else {}),
                    "scope": "documents of periods up to the observation; later-period comparatives not admitted",
                    "not_performed": ["first_version_values_from_RAD_ENET", "proof_of_availability_before_original_cutoff"]}
                recovered[name] = (cell, later, cutoff)
            pending -= recovered.keys()
    return recovered, audit


def record_fields(recovered, name, enabled):
    """Temporal fields written on every record when the feature is enabled."""
    if not enabled:
        return {}
    if name in recovered:
        cutoff = recovered[name][2]
        return {"deferred_cutoff": cutoff, "result_available_from": cutoff, "result_known_at_observation_cutoff": False}
    return {"deferred_cutoff": None}
