"""Opt-in rolling flows using quarters accepted at their own observation cuts.

This is an explicit vintage convention, not evidence that all filings have the
same accounting basis. Existing usable TTM routes keep priority. Known conflicts
and future information cannot be bypassed. Ratios and stocks are not additive.
"""
from datetime import date
from decimal import Decimal
import hashlib
import json


SOFT_REASONS = {'missing_or_restricted_component', 'account_period_not_available',
                'accounting_basis_context_insufficient', 'accounting_basis_unproven_after_restatement'}
HARD_DECISIONS = {'operand_period_restated', 'scoped_documentary_issue',
                  'scoped_issue_cannot_be_bypassed_by_alternative_route',
                  'restricted_overlapping_context', 'reported_period_reconciliation_conflict'}


def quarter_ends(end):
    d = date.fromisoformat(end)
    if (d.month, d.day) not in {(3, 31), (6, 30), (9, 30), (12, 31)}:
        return []
    q = d.year * 4 + (d.month - 1) // 3
    return [f'{i // 4:04d}-{("03-31", "06-30", "09-30", "12-31")[i % 4]}'
            for i in range(q - 3, q + 1)]


def _hard_evidence(value):
    """Inspect active/alternative conflicts, never their unrelated prose."""
    if isinstance(value, dict):
        if value.get('continuity_not_applied') in HARD_DECISIONS:
            return True
        if value.get('status') in {'incompatible_comparative_accounting_basis', 'conflict'}:
            return True
        return any(_hard_evidence(v) for v in value.values())
    return isinstance(value, list) and any(_hard_evidence(v) for v in value)


def apply_accepted_quarters(index, settings):
    if not settings:
        return []
    if (settings.get('mode') != 'accepted_observation_quarters' or not settings.get('version')
            or settings.get('schema_version') != 1):
        raise ValueError('Invalid accepted-quarter contract')
    rules = settings['flows']
    if any(r.get('kind') != 'additive_flow' or r['quarter'] == r['ttm'] for r in rules):
        raise ValueError('Accepted-quarter recipes require explicitly declared additive flows')
    changes = []
    for (company, end), group in sorted(index.items()):
        dates = quarter_ends(end)
        if not dates:
            continue
        for rule in rules:
            target = group.get(rule['ttm'])
            if target is None:
                raise ValueError('TTM output absent from schema: ' + rule['ttm'])
            parts = [index.get((company, d), {}).get(rule['quarter']) for d in dates]
            if any(p is None or p.get('value') is None or p.get('reasons') for p in parts):
                continue
            values = [Decimal(str(p.get('value_decimal') or p['value'])) for p in parts]
            if not all(v.is_finite() for v in values):
                continue
            blockers = []
            for field in ['company_id', 'consolidated', 'unit', 'comparability_policy_sha256']:
                vals = {p.get(field) for p in [target, *parts]}
                if len(vals) != 1 or None in vals:
                    blockers.append('accepted_quarters_dimension_mismatch:' + field)
            cutoff = target.get('knowledge_date')
            if not cutoff or any(not p.get('knowledge_date') or p['knowledge_date'] > cutoff for p in parts):
                blockers.append('accepted_quarter_not_available_at_final_cutoff')
            if any(not p.get('canonical_components') or not p.get('component_documents') for p in parts):
                blockers.append('accepted_quarter_source_metadata_missing')
            original_calc = json.loads(target.get('calculation_json') or '{}')
            hard_reasons = set(target.get('reasons') or []) - SOFT_REASONS
            if target['value'] is None and (hard_reasons or _hard_evidence(original_calc)):
                blockers.append('existing_ttm_scope_or_conflict_requires_resolution')
            total = sum(values)
            candidate = {'method': 'sum_four_accepted_observation_quarters', 'version': settings['version'],
                         'window_end': end, 'cutoff': cutoff, 'value_decimal': str(total),
                         'blockers': blockers, 'components': [{k: p.get(k) for k in
                             ['company_id', 'reference_date', 'variable', 'value', 'value_decimal',
                              'knowledge_date', 'observation_document', 'component_documents',
                              'canonical_components', 'consolidated', 'unit', 'evidence_class',
                              'hypothesis_dependent', 'calculation_route']} | {
                                  'lineage_sha256': hashlib.sha256((p.get('calculation_json') or '{}').encode()).hexdigest()}
                              for p in parts]}
            # Keep a valid annual/current-cut route; equality is not proof of basis.
            if target['value'] is not None:
                candidate['decision'] = 'existing_valid_route_preserved'
                candidate['difference_from_selected'] = str(total - Decimal(str(target.get('value_decimal') or target['value'])))
                if Decimal(candidate['difference_from_selected']) != 0:
                    target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) |
                        {'accepted_vintages_alternative_differs_from_selected_TTM'})
            elif blockers:
                candidate['decision'] = 'candidate_restricted'
            else:
                candidate['decision'] = 'selected'
                target.update(value=float(total), value_decimal=str(total), reasons=[], status='available',
                    formula='sum_four_accepted_observation_quarters', calculation_route='sum_four_accepted_observation_quarters',
                    evidence_class='accepted_vintages_continuity_hypothesis', hypothesis_dependent=True,
                    canonical_components=sorted({x for p in parts for x in p['canonical_components']}),
                    component_documents=sorted({x for p in parts for x in p['component_documents']}))
                assumptions = [h for p in parts for h in json.loads(p.get('hypotheses_json') or '[]')]
                assumptions.append({'hypothesis': 'accepted_quarters_comparable_across_observation_vintages',
                    'contract_version': settings['version'], 'cutoff': cutoff,
                    'not_performed': ['new_documentary_review_of_cross_vintage_continuity']})
                target['hypotheses_json'] = json.dumps(assumptions, ensure_ascii=False)
                target['pending_checks'] = sorted({x for p in parts for x in p.get('pending_checks', [])} |
                    {'new_documentary_review_of_cross_vintage_continuity'})
                changes.append({'company_id': company, 'reference_date': end, 'variable': rule['ttm'],
                    'previous_value': None, 'value': float(total), 'contract_version': settings['version']})
            if original_calc.get('method') == 'accepted_quarters_route_selection':
                original_calc = original_calc['original_route']
            target['calculation_json'] = json.dumps({'method': 'accepted_quarters_route_selection',
                'original_route': original_calc, 'accepted_quarters_candidate': candidate}, ensure_ascii=False)
    return changes
