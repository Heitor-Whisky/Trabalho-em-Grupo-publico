"""Per-cell gap states and causes for an integrated analytical panel.

Gap states reuse ``FundamentalContinuity`` (no second definition of a sandwich
gap). A missing cell receives causes from a closed vocabulary: the lineage
reasons, plus a drill-down of absent operands located against CVM document
metadata (was the window's document filed after the cutoff, filed without the
window, or never filed?). Nothing here supplies, interpolates or re-selects a
value; the output is diagnostic and a release gate.
"""
from collections import defaultdict
from datetime import date, datetime, timezone
import glob
import json
import os
from pathlib import Path
import re
import uuid

import polars as pl

from marketdata.analytics.knowledge_quarters import quarter_end, quarter_start
from marketdata.services.fundamental_continuity import FundamentalContinuity

CONTRACT_VERSION = "gap-diagnostics-v1"
CORE_VARIABLES = ["revenue_quarter", "ebit_quarter", "net_income_total_quarter", "net_income_owners_quarter", "cfo_quarter",
                  "revenue_ttm", "ebit_ttm", "net_income_total_ttm", "net_income_owners_ttm", "cfo_ttm", "revenue_ttm_yoy",
                  "revenue_ttm_yoy_panel", "ebit_ttm_yoy_panel", "net_income_total_ttm_yoy_panel", "cfo_ttm_yoy_panel",
                  "ebit_ttm_yoy", "net_income_total_ttm_yoy", "cfo_ttm_yoy"]
# Precedence order: the first cause present is the cell's primary cause.
# scope_transition_blocked precedes the basis causes: when a scope transition blocks the operands, the basis evidence is computed
# from empty or partial origins and basis_context_unwaived would hide the real cause (41 cfo_ttm cells of v14.1).
# source_filed_under_predecessor: the quarter is missing under this company code but was filed by its declared predecessor issuer.
CAUSES = ["source_refiled_after_cutoff", "source_first_filed_after_cutoff", "source_window_never_published",
          "source_filed_under_predecessor", "source_document_absent", "source_value_null_or_conflict", "documentary_restriction_reviewed",
          "account_identity_divergence", "account_label_not_verified", "scope_transition_blocked", "basis_operand_restated",
          "basis_restatement_unbridged", "basis_context_unwaived", "basis_incompatible_overlap",
          "route_disagreement", "dimension_or_scale_mismatch",
          "non_calendar_fiscal_period", "ambiguous_original_documents", "external_break_crossed", "vehicle_company_prior_year_stock",
          "indicator_scope_unresolved", "ratio_undefined_nonpositive_denominator", "unmapped"]
RANK = {c: n for n, c in enumerate(CAUSES)}
REASON_CAUSE = {
    "null_analytical_value": "source_value_null_or_conflict", "value_conflict": "source_value_null_or_conflict",
    "missing_value": "source_value_null_or_conflict", "metadata_ambiguity": "source_value_null_or_conflict",
    "contemporaneous_candidates_disagree": "source_value_null_or_conflict",
    "documentary_restriction": "documentary_restriction_reviewed", "documented_window_not_reported": "documentary_restriction_reviewed",
    "documentary_account_conflicting": "documentary_restriction_reviewed",
    "external_documentary_incompatibility": "documentary_restriction_reviewed",
    "accounting_reconciliation_divergence": "account_identity_divergence",
    "account_definition_not_verified": "account_label_not_verified",
    "description_equivalence_not_validated_at_cutoff": "account_label_not_verified",
    "source_layout_mapping_not_validated_at_cutoff": "account_label_not_verified",
    "source_layout_description_not_verified": "account_label_not_verified",
    "conflicting_source_layout_mappings": "account_label_not_verified",
    "accounting_basis_unproven_after_restatement": "basis_restatement_unbridged",
    "accounting_basis_context_insufficient": "basis_context_unwaived",
    "incompatible_comparative_accounting_basis": "basis_incompatible_overlap",
    "direct_derived_disagreement": "route_disagreement", "valid_ttm_routes_disagree": "route_disagreement",
    "ttm_constituent_reconciliation_conflict": "route_disagreement", "valid_routes_incompatible_dimensions": "route_disagreement",
    "valid_fiscal_routes_disagree": "route_disagreement", "fiscal_derivation_alternative_restricted": "route_disagreement",
    "incompatible_account_regime_currency_scale_or_method": "dimension_or_scale_mismatch",
    "incompatible_units_or_regime": "dimension_or_scale_mismatch", "unsupported_unit": "dimension_or_scale_mismatch",
    "declared_scale_contradicted": "dimension_or_scale_mismatch",
    "non_calendar_or_irregular_period": "non_calendar_fiscal_period",
    "ambiguous_original_documents": "ambiguous_original_documents", "receipt_date_unavailable": "ambiguous_original_documents",
    "external_accounting_break_crossed": "external_break_crossed",
    # vehicle_stock (08/12/2026): the prior-year stock is the shell's of a reorganization, or the documented predecessor's is not usable
    "prior_year_stock_of_vehicle_company": "vehicle_company_prior_year_stock", "predecessor_stock_not_known_at_cutoff": "vehicle_company_prior_year_stock",
    "predecessor_stock_unavailable": "vehicle_company_prior_year_stock", "vehicle_predecessor_dependent_not_recomputed": "vehicle_company_prior_year_stock",
    "twelve_month_flow_of_vehicle_company": "vehicle_company_prior_year_stock", "growth_base_of_vehicle_company": "vehicle_company_prior_year_stock",
    # audit of 08/12/2026: causes that could appear alone and fall into "unmapped" (a failure of the gap step)
    "profit_identity_routes_disagree": "route_disagreement",
    "dre_routes_without_common_route": "route_disagreement", "dre_account_without_valid_route": "route_disagreement",
    "dre_follower_without_value_on_leader_route": "route_disagreement",
    # superseded version guard (09/12/2026): an accepted quarter read from a document superseded on or before the cutoff
    "accepted_quarter_document_superseded_before_final_cutoff": "basis_operand_restated",
    # accumulated contradiction guard (09/12/2026): the year to date of the ITR contradicted by its own quarter alone
    "accumulated_route_year_to_date_contradicted_by_own_document": "route_disagreement",
    "quarter_sum_reads_row_contradicted_by_own_document": "route_disagreement",
    # the same guard, first quarter the next ITR contradicts (09/12/2026, card K)
    "accumulated_route_reads_row_of_first_quarter_contradicted_by_next_itr": "route_disagreement",
    "quarter_sum_reads_row_of_first_quarter_contradicted_by_next_itr": "route_disagreement",
    # mixed basis guard (29/12/2026): the sum adds quarters of two accounting bases of the same fiscal year
    "accepted_quarters_mix_accounting_bases_within_fiscal_year": "basis_incompatible_overlap",
    "disclosed_EBITDA_judge_unusable": "indicator_scope_unresolved", "disclosed_EBITDA_judge_ambiguous": "indicator_scope_unresolved",
    "disclosed_EBITDA_implied_DDA_outside_source_band": "indicator_scope_unresolved",
    "disclosed_EBITDA_labelled_consolidated_not_proven_by_individual_DDA": "indicator_scope_unresolved",
    "disclosed_EBITDA_older_than_statements_read_in_restated_view": "indicator_scope_unresolved",
    "disclosed_EBITDA_statement_dates_unknown_in_restated_view": "indicator_scope_unresolved",
    "external_disclosure_not_validated": "indicator_scope_unresolved", "external_disclosure_proof_not_accepted": "indicator_scope_unresolved",
    "conflicting_external_disclosures": "indicator_scope_unresolved",
    "nonpositive_denominator": "ratio_undefined_nonpositive_denominator",
    "invalid_denominator": "ratio_undefined_nonpositive_denominator",
    "cross_row_prior_observation_absent": "source_document_absent",
    "cross_row_scope_mismatch": "scope_transition_blocked",
}
REASON_PREFIX_CAUSE = {"mapping_or_source_unavailable:": "account_label_not_verified",
                       "ambiguous_total_components_or_definitions:": "account_label_not_verified",
                       "accepted_series_": "scope_transition_blocked"}
# Refinements found inside the basis evidence (``continuity_not_applied``).
CONTINUITY_CAUSE = {"operand_period_restated": "basis_operand_restated",
                    "reported_period_reconciliation_conflict": "route_disagreement",
                    "restricted_overlapping_context": "basis_context_unwaived",
                    "scoped_documentary_issue": "basis_context_unwaived",
                    "scoped_issue_cannot_be_bypassed_by_alternative_route": "basis_context_unwaived"}
# Absence markers: they say an operand is missing, not why.
GENERIC = {"missing_or_restricted_component", "account_period_not_available_at_cutoff",
           "accumulated_ttm_route_not_applicable", "missing_stock_endpoint"}
# Cross-row growth inherits the cause of its missing TTM component (t or t - 4).
COMPONENT = {"cross_row_numerator_missing": 0, "cross_row_denominator_missing": -4}
ABSENT = "account_period_not_available_at_cutoff"
ROUTES = {"reported_exact_twelve_months": "reported_route",
          "sum_four_consecutive_quarters_at_current_cutoff": "quarter_sum_route",
          "prior_annual_plus_current_ytd_minus_prior_ytd": "accumulated_route"}
# v17 config key accumulated_operand_naming ({"version": ...}; absent by default): "YTD_prior" of a quarter difference is the accumulated of the
# preceding quarter of the same year, not a prior-year window, so it gets this name; and the accumulated route is walked first, so that the
# cell's primary operand is the one that route misses (Locamerica 2T17 and 3T17: FY_prior_DFP, not the quarter route's YTD_prior).
SAME_YEAR_YTD = "YTD_preceding_quarter_same_year"
CELL_KEY = ["company_id", "reference_date", "variable"]
LIGHT = ["company_id", "reference_date", "knowledge_date", "variable", "value", "reasons", "calculation_route",
         "evidence_class", "hypotheses_json", "requested_consolidated", "consolidated"]


class GapDiagnosticsError(ValueError):
    """The panel or baseline does not satisfy the diagnostic contract."""


def _reason_cause(reason):
    if reason in REASON_CAUSE:
        return REASON_CAUSE[reason]
    for prefix, cause in REASON_PREFIX_CAUSE.items():
        if reason.startswith(prefix):
            return cause
    if "DDA" in reason or "dva" in reason.lower():
        return "indicator_scope_unresolved"
    return None


def _operand_windows(node, end, count, named=False):
    """Exact windows of positional operands, for the formulas the engine emits."""
    method = node.get("method")
    e = node.get("window_end") or end
    if not e:
        return [(None, None)] * count
    jan = e[:4] + "-01-01"
    if method == "annual_minus_nine_months":
        return [("FY_DFP", (jan, e)), ("YTD9M_ITR", (jan, quarter_end(e, -1)))]
    if method == "compatible_ytd_difference":
        return [("YTD_current", (jan, e)), (SAME_YEAR_YTD if named else "YTD_prior", (jan, quarter_end(e, -1)))]
    if method in {"fiscal_ytd_difference_noncalendar", "fiscal_annual_minus_nine_months_noncalendar"} and node.get("fiscal_start"):
        return [("FYTD_current", (node["fiscal_start"], e)), ("FYTD_prior", (node["fiscal_start"], quarter_end(e, -1)))]
    if method == "compatible_fiscal_ytd_difference" and node.get("component_periods"):
        return list(zip(["FYTD_current", "FYTD_prior"], map(tuple, node["component_periods"])))
    if method == "prior_annual_plus_current_ytd_minus_prior_ytd" and node.get("component_periods"):
        return list(zip(["FY_prior_DFP", "YTD_current", "YTD_prior_comparative"], map(tuple, node["component_periods"])))
    if method == "sum_four_consecutive_quarters_at_current_cutoff":
        return [(f"Q_t-{i}" if i else "Q_t", (quarter_start(quarter_end(e, -i)), quarter_end(e, -i))) for i in range(count)]
    if method in {"direct_and_derived_restriction", "reported_checked_against_difference"}:
        return [("Q_direct", (quarter_start(e), e))] + [(None, (None, e))] * (count - 1)
    return [(None, (None, e))] * count


def absent_operands(node, end=None, named=False):
    """(role, window) of every selected operand with no candidate at the cutoff."""
    leaves = []

    def walk(n, end):
        if not isinstance(n, dict) or not n:
            return
        if "selected_route" in n:
            end = n.get("period_end", end)
            keys = ([ROUTES[n["selected_route"]]] if n.get("comparison") != "no_valid_route" and n.get("selected_route") in ROUTES
                    else ["accumulated_route", "quarter_sum_route"] if named else ["quarter_sum_route", "accumulated_route"])
            for key in keys:
                walk((n.get(key) or {}).get("calculation", {}), end)
            return
        if "rejected_january_route_json" in n:
            # Fiscal fallback that found nothing: diagnose the rejected January route.
            walk(json.loads(n["rejected_january_route_json"]), end)
        if "numerator" in n and "denominator" in n:
            walk(n["numerator"], end)
            walk(n["denominator"], end)
            return
        inputs, status = n.get("inputs"), n.get("operand_status")
        if isinstance(inputs, list) and isinstance(status, list) and len(inputs) == len(status):
            for (role, window), child, st in zip(_operand_windows(n, end, len(inputs), named), inputs, status):
                if not st.get("selected", True):
                    continue
                if not st.get("origins") and ABSENT in st.get("reasons", []) and not child and window and window[0]:
                    leaves.append((role, window))
                else:
                    walk(child, window[1] if window else end)
            return
        for child in n.get("inputs") or []:
            walk(child, end)

    walk(node, end)
    return leaves


def locate(documents, company, window, cutoff, consolidated=None):
    """Where the absent window's own-period document stands relative to the cutoff."""
    candidates = documents.get((company, window[1]), [])
    if not candidates:
        return "source_document_absent", None
    known = [d for d in candidates if d["filing_date"] and cutoff and d["filing_date"] <= cutoff]
    if known:
        # A document publishing only the other scope (consolidated vs individual)
        # is a scope transition, not a missing window.
        if consolidated is not None and all(d.get("regimes") is not None and consolidated not in d["regimes"] for d in known):
            return "scope_transition_blocked", known[0]
        return "source_window_never_published", known[0]
    dated = [d for d in candidates if d["filing_date"]]
    if not dated:
        return "ambiguous_original_documents", candidates[0]
    doc = min(dated, key=lambda d: d["filing_date"])
    return ("source_refiled_after_cutoff" if doc["filing_version"] >= 2 else "source_first_filed_after_cutoff"), doc


def classify(cell, calculation, documents, named=False):
    """Causes, primary cause and absent-operand evidence of one missing cell."""
    reasons = set(cell["reasons"] or [])
    causes, operands = set(), []
    for reason in reasons - GENERIC - COMPONENT.keys():
        cause = _reason_cause(reason)
        causes.add(cause or "unmapped")
    text = calculation if isinstance(calculation, str) else json.dumps(calculation or {})
    for found in set(re.findall(r'"continuity_not_applied": "([^"]+)"', text)):
        if found in CONTINUITY_CAUSE:
            causes.add(CONTINUITY_CAUSE[found])
    tree = json.loads(calculation) if isinstance(calculation, str) and calculation else (calculation or {})
    leaves = absent_operands(tree, cell["reference_date"], named)
    if not tree and ABSENT in reasons:
        # The cell itself is an absent reported window (no derivation attempted).
        end = cell["reference_date"]
        if cell["variable"].endswith("_quarter"):
            leaves.append(("Q_direct", (quarter_start(end), end)))
        else:
            leaves.append(("12M_reported", (quarter_start(quarter_end(end, -3)), end)))
    for role, window in leaves:
        cause, doc = locate(documents, cell["company_id"], window, cell["knowledge_date"], cell.get("consolidated"))
        causes.add(cause)
        operands.append({"role": role, "window_start": window[0], "window_end": window[1], "location": cause,
                         "document_key": doc["document_key"] if doc else None,
                         "document_filing_date": doc["filing_date"] if doc else None,
                         "document_filing_version": doc["filing_version"] if doc else None})
    if "basis_operand_restated" in causes:
        causes.discard("basis_restatement_unbridged")
    if not causes and reasons & COMPONENT.keys():
        return ["component_pending"], None, operands
    if not causes:
        causes.add("unmapped")
    ordered = sorted(causes, key=RANK.__getitem__)
    primary_operand = next((o["role"] for o in operands if o["location"] == ordered[0]), None)
    return ordered, primary_operand, operands


def route_class(row):
    """Broad route family of an available value, for the panel's lineage flags."""
    route, kind = row.get("calculation_route") or "", row.get("evidence_class") or ""
    hypotheses = row.get("hypotheses_json") or ""
    if "operand_surviving_version_filed_after_cutoff" in hypotheses:
        return "deferred_knowledge"
    if route == "sum_four_accepted_observation_quarters":
        return "accepted_vintages"
    return {"reported": "reported", "continuity_hypothesis": "continuity_hypothesis",
            "derived_with_component_evidence": "same_cutoff_derivation",
            "documentary_supported_derivation": "same_cutoff_derivation",
            "externally_reported": "externally_reported", "estimated_DDA_scope": "estimate",
            "scope_hypothesis": "scope_hypothesis"}.get(kind, kind or "unknown")


def _document_index(path):
    wanted = ["document_key", "company_id", "reference_date", "document_type", "filing_version", "filing_date",
              "has_original", "regimes"]
    docs = pl.read_parquet(path, columns=[c for c in wanted if c in pl.read_parquet_schema(path)])
    index = defaultdict(list)
    for d in docs.to_dicts():
        index[(d["company_id"], d["reference_date"])].append(d)
    return index


def _absent_rows(frame):
    """Calendar-step reference dates missing between two consecutive observations."""
    rows = []
    for company, dates in frame.group_by("company_id").agg(pl.col("reference_date").unique().sort()).iter_rows():
        for a, b in zip(dates, dates[1:]):
            k = 1
            while (e := quarter_end(a, k)) < b and (date.fromisoformat(b) - date.fromisoformat(e)).days > 20:
                rows.append({"company_id": company, "reference_date": e})
                k += 1
    return pl.DataFrame(rows, schema={"company_id": pl.String, "reference_date": pl.String})


def gap_states(light, variables):
    """Available / internal / leading / trailing / never per cell, via FundamentalContinuity."""
    observed = light.select("company_id", "reference_date").unique()
    absent = _absent_rows(observed)
    grid = pl.concat([observed.with_columns(pl.lit(False).alias("row_absent")),
                      absent.with_columns(pl.lit(True).alias("row_absent"))])
    grid = grid.join(pl.DataFrame({"variable": variables}), how="cross")
    window = pl.when(pl.col("variable").str.ends_with("_quarter")).then(pl.lit("quarter")).otherwise(pl.lit("ttm"))
    expected = grid.select("company_id", "reference_date", pl.col("variable").alias("concept"), window.alias("window"),
                           pl.lit("consolidated").alias("scope"), pl.lit(True).alias("expected"),
                           (pl.col("variable") != "revenue_ttm_yoy").alias("is_basic"))
    values = light.select("company_id", "reference_date", pl.col("variable").alias("concept"), window.alias("window"),
                          pl.lit("consolidated").alias("scope"), pl.col("value").cast(pl.Float64))
    cells = FundamentalContinuity().evaluate(expected, values).cells
    state = (pl.when(pl.col("available")).then(pl.lit("available"))
             .when(pl.col("internal_gap")).then(pl.lit("internal"))
             .when(pl.col("leading_gap")).then(pl.lit("leading"))
             .when(pl.col("trailing_gap")).then(pl.lit("trailing"))
             .otherwise(pl.lit("never")))
    cells = cells.select("company_id", pl.col("reference_date").cast(pl.String), pl.col("concept").alias("variable"),
                         state.alias("gap_state"))
    return cells.join(grid.select("company_id", "reference_date", "variable", "row_absent"), on=CELL_KEY, how="left")


def diagnose(partitions, documents_path, variables=None, predecessors=None, operand_naming=None):
    """Return (cells, operands) for every expected cell of the selected variables.

    ``predecessors``: optional list of {company_id, predecessor} (the shape of the base's ``maturity_predecessors``); a quarter
    missing under the successor's code but filed by the predecessor issuer is labelled ``source_filed_under_predecessor``.
    ``operand_naming``: the config key accumulated_operand_naming.
    """
    if operand_naming is not None and (not isinstance(operand_naming, dict) or not operand_naming.get("version")):
        raise GapDiagnosticsError("accumulated_operand_naming requer version")
    chain = defaultdict(list)
    for pair in predecessors or []:
        chain[pair["company_id"]].append(pair["predecessor"])
    files = sorted(glob.glob(str(Path(partitions) / "*.parquet")))
    if not files:
        raise GapDiagnosticsError(f"Nenhuma partição encontrada em {partitions}")
    present = set(pl.scan_parquet(files[0]).select("variable").unique().collect()["variable"])
    # Optional variables (e.g. cross-row growth) are diagnosed only when the panel has them.
    variables = [v for v in (variables or CORE_VARIABLES) if variables or v in present]
    documents = _document_index(documents_path)
    records, operand_rows = [], []
    # Series are per company; processing one partition at a time bounds memory
    # (lineage JSON can reach gigabytes per company).
    for path in files:
        scan = pl.scan_parquet(path).filter(pl.col("variable").is_in(variables))
        present = [c for c in LIGHT if c in scan.collect_schema()]
        light = scan.select(present).collect()
        if light.select(CELL_KEY).is_duplicated().any():
            raise GapDiagnosticsError(f"Chave companhia/data/variável duplicada em {Path(path).name}")
        missing = light.filter(pl.col("value").is_null()).select("reference_date", "variable")
        calculations = ({row[:3]: row[3] for row in scan.join(missing.lazy(), on=["reference_date", "variable"]).select(
            "company_id", "reference_date", "variable", "calculation_json").collect().iter_rows()} if missing.height else {})
        cells = gap_states(light, variables).join(light, on=CELL_KEY, how="left")
        company_records = []
        _classify_company(cells, calculations, documents, company_records, operand_rows, chain, bool(operand_naming))
        _inherit_component_causes(company_records)
        records.extend(company_records)
    return _frames(records, operand_rows)


def _classify_company(cells, calculations, documents, records, operand_rows, chain=None, named=False):
    for row in cells.iter_rows(named=True):
        record = {k: row[k] for k in CELL_KEY + ["gap_state", "row_absent"]}
        record["knowledge_date"] = row.get("knowledge_date")
        record["quarter"] = int(row["reference_date"][5:7]) // 3 if row["reference_date"][5:7] in ("03", "06", "09", "12") else None
        if row["gap_state"] == "available":
            record.update(primary_cause=None, causes=[], primary_operand=None, route_class=route_class(row))
        elif row["row_absent"]:
            docs = documents.get((row["company_id"], row["reference_date"]), [])
            elsewhere = any(documents.get((p, row["reference_date"])) for p in (chain or {}).get(row["company_id"], []))
            cause = ("source_window_never_published" if docs else
                     "source_filed_under_predecessor" if elsewhere else "source_document_absent")
            record.update(primary_cause=cause, causes=[cause], primary_operand="observation_row", route_class=None)
        else:
            causes, operand, operands = classify(row, calculations.get((row["company_id"], row["reference_date"], row["variable"])), documents, named)
            record.update(primary_cause=causes[0], causes=causes, primary_operand=operand, route_class=None)
            operand_rows += [{k: row[k] for k in CELL_KEY} | {"gap_state": row["gap_state"]} | o for o in operands]
        record["reasons"] = list(row.get("reasons") or [])
        records.append(record)


def _inherit_component_causes(records):
    """Resolve cross-row growth cells from their component TTM cells (same company)."""
    by_key = {(r["reference_date"], r["variable"]): r for r in records}
    for r in records:
        if r["primary_cause"] != "component_pending":
            continue
        components = [(quarter_end(r["reference_date"], offset) if offset else r["reference_date"], r["variable"].removesuffix("_yoy_panel"))
                      for reason, offset in COMPONENT.items() if reason in r["reasons"]]
        causes = sorted({c for key in components for c in (by_key.get(key) or {}).get("causes") or []}, key=RANK.__getitem__)
        r["causes"] = causes or ["unmapped"]
        r["primary_cause"] = r["causes"][0]
        r["primary_operand"] = "component_" + components[0][1] if components else None


def _frames(records, operand_rows):
    schema = {"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "gap_state": pl.String,
              "row_absent": pl.Boolean, "knowledge_date": pl.String, "quarter": pl.Int64, "primary_cause": pl.String,
              "causes": pl.List(pl.String), "primary_operand": pl.String, "route_class": pl.String, "reasons": pl.List(pl.String)}
    operand_schema = {**{k: pl.String for k in CELL_KEY + ["gap_state", "role", "window_start", "window_end", "location",
                                                          "document_key", "document_filing_date"]},
                      "document_filing_version": pl.Int64}
    return (pl.DataFrame(records, schema=schema).sort(CELL_KEY),
            pl.DataFrame(operand_rows, schema=operand_schema) if operand_rows else pl.DataFrame(schema=operand_schema))


def taxonomy(cells):
    missing = cells.filter(pl.col("gap_state") != "available")
    # Ties on (variable, state, cells) are broken by cause and quarter: a group_by's own
    # order varies between runs, and the published table should not.
    return missing.group_by("variable", "gap_state", "primary_cause", "quarter").agg(
        pl.len().alias("cells"), pl.col("company_id").n_unique().alias("companies")).sort(
        "variable", "gap_state", "cells", "primary_cause", "quarter", descending=[False, False, True, False, False])


def panel_flags(cells):
    """Wide per-observation flags: ``V__gap``, ``V__gap_cause``, ``V__gap_operand``, ``V__route_class``."""
    long = cells.select("company_id", "reference_date", "variable", pl.col("gap_state").alias("gap"),
                        pl.col("primary_cause").alias("gap_cause"), pl.col("primary_operand").alias("gap_operand"),
                        "route_class")
    wide = long.pivot(on="variable", index=["company_id", "reference_date"],
                      values=["gap", "gap_cause", "gap_operand", "route_class"], separator="__")
    # polars names pivoted columns value__variable; the contract is variable__value.
    wide = wide.rename({c: c.split("__", 1)[1] + "__" + c.split("__", 1)[0] for c in wide.columns if "__" in c})
    internal = cells.filter(pl.col("gap_state") == "internal").group_by("company_id", "reference_date").agg(
        pl.len().alias("core_internal_gap_count"), pl.col("variable").sort().alias("core_internal_gap_variables"))
    return wide.join(internal, on=["company_id", "reference_date"], how="left").with_columns(
        pl.col("core_internal_gap_count").fill_null(0)).sort("company_id", "reference_date")


def gate(before, after, reclassifications=None):
    """Release acceptance failures between two diagnoses of the same key universe.

    A cell may become internal (partial recovery turns a leading/trailing gap
    into a sandwich) or change cause only when listed with a justification.
    """
    typed = [pl.col(c).cast(pl.String) for c in CELL_KEY + ["gap_state", "primary_cause"]]
    before, after = before.with_columns(typed), after.with_columns(typed)
    # New variables have no baseline; they are reported, not gated.
    shared = set(before["variable"]) & set(after["variable"])
    before, after = before.filter(pl.col("variable").is_in(shared)), after.filter(pl.col("variable").is_in(shared))
    listed = (reclassifications.with_columns([pl.col(c).cast(pl.String) for c in CELL_KEY]).select(CELL_KEY).unique().with_columns(pl.lit(True).alias("listed"))
              if reclassifications is not None and reclassifications.height else
              pl.DataFrame(schema={**{k: pl.String for k in CELL_KEY}, "listed": pl.Boolean}))
    joined = before.select(CELL_KEY + [pl.col("gap_state").alias("before_state"), pl.col("primary_cause").alias("before_cause")]).join(
        after.select(CELL_KEY + ["gap_state", "primary_cause"]), on=CELL_KEY, how="full", coalesce=True).join(
        listed, on=CELL_KEY, how="left").with_columns(pl.col("listed").fill_null(False))
    failures = [
        joined.filter(pl.col("gap_state").is_null() | pl.col("before_state").is_null()).with_columns(pl.lit("key_universe_changed").alias("failure")),
        joined.filter((pl.col("before_state") == "available") & (pl.col("gap_state") != "available")).with_columns(pl.lit("available_value_lost").alias("failure")),
        joined.filter((pl.col("gap_state") == "internal") & (pl.col("before_state") != "internal") & ~pl.col("listed")).with_columns(pl.lit("became_internal_without_reclassification").alias("failure")),
        joined.filter((pl.col("gap_state") == "internal") & (pl.col("primary_cause") == "unmapped")).with_columns(pl.lit("internal_gap_unmapped").alias("failure")),
    ]
    unlisted = joined.filter(~pl.col("listed"))
    counts = unlisted.filter(pl.col("before_state") == "internal").group_by("variable", pl.col("before_cause").alias("cause")).len("before").join(
        unlisted.filter(pl.col("gap_state") == "internal").group_by("variable", pl.col("primary_cause").alias("cause")).len("after"),
        on=["variable", "cause"], how="full", coalesce=True).with_columns(pl.col("before").fill_null(0), pl.col("after").fill_null(0))
    increased = counts.filter(pl.col("after") > pl.col("before")).with_columns(pl.lit("internal_count_increased_for_cause").alias("failure"))
    return pl.concat(failures + [increased], how="diagonal_relaxed")


def _write(output, name, frame, manifest, csv=False):
    from marketdata.utils.files import compute_file_sha256
    for extension in (["parquet", "csv"] if csv else ["parquet"]):
        destination = output / f"{name}.{extension}"
        temporary = output / f"{name}.{uuid.uuid4().hex}.tmp"
        if extension == "parquet":
            frame.write_parquet(temporary)
        else:
            nested = [c for c, t in frame.schema.items() if t.is_nested()]
            frame.with_columns([pl.col(c).list.join(";") for c in nested]).write_csv(temporary)
        os.replace(temporary, destination)
        manifest["files"][destination.name] = {"sha256": compute_file_sha256(destination), "rows": frame.height}


def run_configured(config_path, output_directory):
    """CLI/interface entry: JSON config with ``partitions``, ``documents`` and optional ``baseline``."""
    from marketdata.utils.files import compute_file_sha256
    config_path = Path(config_path).resolve()
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))

    def located(value):
        path = Path(value)
        return (path if path.is_absolute() else config_path.parent / path).resolve()

    output = Path(output_directory).resolve()
    if output.exists():
        raise GapDiagnosticsError("A saída já existe; escolha uma pasta nova")
    partitions, documents = located(config["partitions"]), located(config["documents"])
    output.mkdir(parents=True)
    manifest = {"contract": CONTRACT_VERSION, "created_at": datetime.now(timezone.utc).isoformat(), "config": config,
                "code_sha256": compute_file_sha256(Path(__file__)),
                "inputs": {"documents": {"path": str(documents), "sha256": compute_file_sha256(documents)},
                           "partitions": {"path": str(partitions), "sha256": {p.name: compute_file_sha256(p) for p in sorted(partitions.glob("*.parquet"))}}},
                "causes": CAUSES, "imputation": False, "files": {}}
    cells, operands = diagnose(partitions, documents, config.get("variables"), config.get("predecessors"),
                               config.get("accumulated_operand_naming"))
    _write(output, "celulas", cells, manifest)
    _write(output, "operandos", operands, manifest)
    _write(output, "taxonomia", taxonomy(cells), manifest, csv=True)
    _write(output, "sinalizacao_painel", panel_flags(cells), manifest)
    summary = cells.group_by("variable", "gap_state").len().sort("variable", "gap_state")
    _write(output, "resumo", summary, manifest, csv=True)
    manifest["internal_gaps"] = cells.filter(pl.col("gap_state") == "internal").height
    manifest["internal_unmapped"] = cells.filter((pl.col("gap_state") == "internal") & (pl.col("primary_cause") == "unmapped")).height
    if config.get("baseline"):
        before = pl.read_parquet(located(config["baseline"]))
        reclass = pl.read_csv(located(config["reclassifications"])) if config.get("reclassifications") else None
        failures = gate(before, cells, reclass)
        _write(output, "trava", failures, manifest, csv=True)
        manifest["gate_failures"] = failures.height
    (output / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    return {k: v for k, v in manifest.items() if k not in {"inputs"}}
