"""Opt-in growth between two panel rows of the same company (t and t - lag).

The at-cutoff YoY compares two TTMs selected at one observation's cutoff and
requires them to share an accounting basis. This separate variable instead
divides the TTM *published at each observation* (the panel's own values). It
never replaces the at-cutoff variable; its block reason is carried as an alert
and the size of the restatement between vintages is reported when measurable.
"""
from decimal import Decimal, InvalidOperation
import json

from marketdata.analytics.knowledge_quarters import quarter_end

HYPOTHESIS = "cross_vintage_ttm_growth"


def _decimal(row):
    if row is None or row.get("value") is None:
        return None
    try:
        value = Decimal(str(row["value_decimal"] if row.get("value_decimal") is not None else row["value"]))
    except InvalidOperation:
        return None
    return value if value.is_finite() else None


def _validate(settings):
    if not settings:
        return []
    if settings.get("schema_version") != 1 or not settings.get("version") or not isinstance(settings.get("rules"), list):
        raise ValueError("cross_row_ratios requer schema_version=1, version e rules")
    for rule in settings["rules"]:
        if not rule.get("variable") or not rule.get("numerator") or not isinstance(rule.get("lag_quarters", 4), int):
            raise ValueError("Regra cross_row_ratios inválida: " + json.dumps(rule))
    return settings["rules"]


def apply_cross_row_ratios(index, settings):
    """Return new analytical rows; ``index`` maps (company, reference_date) -> {variable: row}."""
    rules = _validate(settings)
    output = []
    for rule in rules:
        lag = rule.get("lag_quarters", 4)
        for (company, reference), group in sorted(index.items()):
            current = group.get(rule["numerator"])
            if current is None:
                continue
            if rule["variable"] in group:
                raise ValueError("Variável cross_row já existe no painel: " + rule["variable"])
            prior_group = index.get((company, quarter_end(reference, -lag)))
            prior = (prior_group or {}).get(rule["numerator"])
            num, den = _decimal(current), _decimal(prior)
            reasons = set()
            if prior_group is None:
                reasons.add("cross_row_prior_observation_absent")
            elif num is None or den is None:
                reasons.add("missing_or_restricted_component")
                reasons |= ({"cross_row_numerator_missing"} if num is None else set()) | ({"cross_row_denominator_missing"} if den is None else set())
            elif den <= 0:
                reasons.add("nonpositive_denominator")
            if prior is not None and current.get("unit") != prior.get("unit"):
                reasons.add("incompatible_units_or_regime")
            if prior is not None and current.get("consolidated") != prior.get("consolidated"):
                reasons.add("cross_row_scope_mismatch")
            value = None if reasons else num / den - 1
            at_cutoff = group.get(rule.get("at_cutoff_variable")) if rule.get("at_cutoff_variable") else None
            restated_prior = _decimal(group.get(rule.get("prior_at_cutoff_variable"))) if rule.get("prior_at_cutoff_variable") else None
            gap = restated_prior / den - 1 if restated_prior is not None and den not in (None, 0) else None
            availability = [r.get("result_available_from") or r.get("knowledge_date") for r in (current, prior) if r is not None]
            available = max(availability) if value is not None and all(availability) else None
            assumption = {"hypothesis": HYPOTHESIS, "rule_version": settings["version"], "lag_quarters": lag,
                          "numerator_observation": current.get("observation_document"),
                          "denominator_observation": prior.get("observation_document") if prior else None,
                          "not_performed": ["same_accounting_basis_between_observation_vintages"]}
            hypotheses = [h for r in (current, prior) if r is not None for h in json.loads(r.get("hypotheses_json") or "[]")]
            hypotheses.append(assumption)
            output.append({**current, "variable": rule["variable"], "unit": "ratio",
                "value": float(value) if value is not None else None,
                "value_decimal": str(value) if value is not None else None,
                "status": "available" if value is not None else "unavailable", "reasons": sorted(reasons),
                "formula": f"{rule['numerator']}(t)/{rule['numerator']}(t-{lag}q)-1",
                "calculation_route": "cross_row_panel_ratio", "evidence_class": "continuity_hypothesis" if value is not None else "unavailable",
                "hypothesis_dependent": True,
                "hypotheses_json": json.dumps(list({json.dumps(h, sort_keys=True): h for h in hypotheses}.values()), ensure_ascii=False),
                "canonical_components": sorted(set(current.get("canonical_components") or []) | set((prior or {}).get("canonical_components") or [])),
                "component_documents": sorted(set(current.get("component_documents") or []) | set((prior or {}).get("component_documents") or [])),
                "result_available_from": available,
                "result_known_at_observation_cutoff": (available <= current["knowledge_date"]) if available and current.get("knowledge_date") else None,
                "yoy_basis_alert": sorted(at_cutoff.get("reasons") or []) if at_cutoff is not None and at_cutoff.get("value") is None else [],
                "yoy_restatement_gap": str(gap) if gap is not None else None,
                "calculation_json": json.dumps({"method": "cross_row_panel_ratio", "assumption": assumption,
                    "numerator": {k: current.get(k) for k in ("reference_date", "knowledge_date", "value_decimal", "calculation_route")},
                    "denominator": {k: prior.get(k) for k in ("reference_date", "knowledge_date", "value_decimal", "calculation_route")} if prior else None,
                    "at_cutoff_variable": rule.get("at_cutoff_variable")}, ensure_ascii=False)})
    return output
