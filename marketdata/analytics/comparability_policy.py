"""Versioned continuity scenario. Absence of a bridge is not positive evidence."""
import hashlib
import json
from decimal import Decimal
from pathlib import Path


DEFAULT = {'schema_version': 1, 'id': 'A', 'version': 'strict-1',
           'mode': 'positive_evidence', 'conflict_search': 'local_structured_and_scoped_catalog',
           'notes_review': 'only_explicit_catalog_scopes'}


class ComparabilityPolicy:
    def __init__(self, settings=None):
        self.settings = dict(DEFAULT if settings is None else settings)
        s = self.settings
        if (s.get('schema_version') != 1 or not s.get('id') or not s.get('version')
                or s.get('mode') not in {'positive_evidence', 'continuity_hypothesis'}
                or s.get('conflict_search') != 'local_structured_and_scoped_catalog'
                or s.get('notes_review') != 'only_explicit_catalog_scopes'):
            raise ValueError('Invalid comparability policy or unsupported conflict-search contract')
        self.digest = hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()
        if s.get('non_operand_revision_action', 'block_above_threshold') not in {'block_above_threshold', 'warn'}:
            raise ValueError('Invalid non-operand revision action')
        if s.get('operand_revision_action', 'block') not in {'block', 'waive_if_operands_postdate_revision'}:
            raise ValueError('Invalid operand revision action')
        # v14: a restricted (invalid or null) history row of a period that the selected operands cover with valid rows from the same
        # document or a later one no longer blocks continuity (hypothesis restricted_context_superseded); default 'block' as before.
        if s.get('restricted_context_action', 'block') not in {'block', 'ignore_when_operands_valid'}:
            raise ValueError('Invalid restricted_context_action')
        if s.get('fiscal_calendar', 'calendar_only') not in {'calendar_only', 'document_derived'}:
            raise ValueError('Invalid fiscal calendar mode')
        if not isinstance(s.get('deterministic_basis', False), bool):
            raise ValueError('deterministic_basis must be true or false')
        if s.get('basis_evidence_scope', 'accumulated') not in {'accumulated', 'consulted'}:
            raise ValueError('Invalid basis_evidence_scope')
        # v12 (E07): accumulated TTM over fiscal years ending in March, June or September at calendar quarter ends.
        if not isinstance(s.get('fiscal_quarter_end_years', False), bool) or (
                s.get('fiscal_quarter_end_years') and s.get('fiscal_calendar') != 'document_derived'):
            raise ValueError('fiscal_quarter_end_years must be true or false and requires fiscal_calendar document_derived')
        # v12 (E07): immaterial route differences accepted within an explicit fraction of the larger compared value and,
        # optionally, a cap in units of the coarsest source scale.
        relative = s.get('route_relative_tolerance')
        if relative is not None:
            valid = isinstance(relative, dict) and relative.get('version')
            fraction = Decimal(str(relative.get('fraction', 'x'))) if valid else None
            units = relative.get('max_source_units') if valid else None
            if (fraction is None or not fraction.is_finite() or not Decimal(0) < fraction <= Decimal('0.01')
                    or (units is not None and (type(units) is not int or not 1 <= units <= 10))):
                raise ValueError('route_relative_tolerance requires a version, 0 < fraction <= 0.01 and, if given, 1 <= max_source_units <= 10')
        for name in ('route_relative_tolerance', 'comparison_allowance'):
            if not isinstance((s.get(name) or {}).get('use_analytical_scale', False), bool):
                raise ValueError(name + '.use_analytical_scale must be true or false')
        # v17 (D14): a document whose declared print scale another document contradicts is restricted; see normalized_dimensions.
        guard = s.get('declared_scale_guard')
        if guard is not None:
            from marketdata.analytics.normalized_dimensions import SCALE_GUARD_DEFAULTS
            limits = {**SCALE_GUARD_DEFAULTS, **guard} if isinstance(guard, dict) else {}
            if (not limits or not guard.get('version') or not 1 < limits['ratio_min'] < limits['ratio_max']
                    or type(limits['min_accounts']) is not int or limits['min_accounts'] < 1):
                raise ValueError('declared_scale_guard requires a version, 1 < ratio_min < ratio_max and min_accounts >= 1')
        # v15 (B5 of the v14.1 review): when the two valid twelve-month routes disagree beyond every tolerance, the route anchored on the
        # current document wins (the exact reported twelve months, else YTD_t + annual_t-1 - YTD_t-1 with the comparative of the same
        # document) instead of nulling the cell; the quarter sum rests on earlier ITRs whose quarters the current YTD already revised.
        # Labeled hypothesis current_document_route_preferred (route_preference_assumption). Absent by default.
        preference = s.get('route_disagreement_action')
        if preference is not None and (not isinstance(preference, dict) or not preference.get('version')
                                       or preference.get('prefer') != 'current_document_route'):
            raise ValueError('route_disagreement_action requires a version and prefer = current_document_route')
        allowance = s.get('comparison_allowance', {})
        if allowance:
            units = Decimal(str(allowance.get('source_units', 0)))
            if (allowance.get('mode') != 'source_scale_absolute' or not allowance.get('version')
                    or not units.is_finite() or not 0 <= units <= 4):
                raise ValueError('Invalid source-scale comparison allowance')

    @classmethod
    def load(cls, path):
        return cls(json.loads(Path(path).read_text(encoding='utf8'))) if path else cls()

    def check(self, mapping, cells, result, engine, reasons, evidence):
        # A and B share every positive-evidence and hard-conflict check. B may
        # only waive this *specific* missing edge, never all insufficient context.
        allowed_reasons = {'accounting_basis_context_insufficient', 'accounting_basis_unproven_after_restatement'}
        allowed_statuses = {'missing_exact_period_bridge', 'restatement_without_period_bridge'}
        if (self.settings['mode'] != 'continuity_hypothesis'
                or not reasons.issubset(allowed_reasons)
                or not reasons
                or evidence.get('status') not in allowed_statuses
                or result.reasons
                or result.value is None or any(c.value is None or c.reasons for c in cells)):
            return reasons, evidence
        audit = evidence.get('external_documentary_evidence', {})
        if audit.get('matches') or audit.get('approval_not_applied'):
            # A matching inconclusive/conflicting review is an identified issue,
            # not the mere absence of a documentary review.
            return reasons, evidence | {'continuity_not_applied': 'scoped_documentary_issue'}
        # An unresolved finding about this concept/window must not be bypassed
        # by algebraically decomposing the same window into different operands.
        # This never broadens an approval, nor blocks other concepts or windows.
        catalog = engine.documentary_evidence
        issues = [f['id'] for f in (catalog.catalog.get('findings', []) if catalog else [])
                  if f['company_id'] == engine.observation['company_id']
                  and f['concept'] == (mapping.get('concept') or mapping['variable'])
                  and f['observation_document'] == engine.observation['document_key']
                  and engine.cutoff and f['available_date'] <= engine.cutoff
                  and (f['period_start'], f['period_end']) ==
                      (result.calculation.get('window_start'), result.calculation.get('window_end'))
                  and (f['conclusion'] != 'supported' or f['conflicts'])
                  and all(o['consolidated'] == engine.consolidated for o in f['operands'])]
        if issues:
            return reasons, evidence | {'continuity_not_applied': 'scoped_issue_cannot_be_bypassed_by_alternative_route',
                                        'scoped_documentary_issues': issues}
        origins = set().union(*(c.origins for c in cells))
        from marketdata.analytics.accounting_basis import rows_with_origins
        selected = rows_with_origins(engine, 'history', origins)
        operand_periods = {(r['start_date'], r['end_date']) for r in selected}
        active_periods = operand_periods | {(result.calculation.get('window_start'), result.calculation.get('window_end'))}
        operand_revisions = [rev for rev in evidence.get('revisions', []) if tuple(rev['period']) in active_periods]
        waived_operand_revisions = []
        if operand_revisions:
            # Optional: a restated operand period is acceptable only when every
            # selected operand comes from the restating document or a later one,
            # i.e. all operands already carry the post-restatement basis. A
            # pre-restatement operand mixed with a restated one is still blocked.
            def rank(doc):
                d = engine.document_metadata.get(doc) or {}
                return (d.get('filing_date') or '', d.get('reference_date') or '', d.get('filing_version') or 0)
            latest_restatement = max(rank(rev['new_document']) for rev in operand_revisions)
            postdate = all((r['filing_date'], r['reference_date'], r['filing_version']) >= latest_restatement for r in selected)
            # As-restated variant: each restated period must use its restating
            # document or a later one (period by period), i.e. the newest version.
            # "Later" follows the value selector: latest statement, then filing.
            def statement_rank(doc):
                d = engine.document_metadata.get(doc) or {}
                return (d.get('reference_date') or '', d.get('filing_date') or '', d.get('filing_version') or 0)
            newest = getattr(engine, 'latest_known', False) and all(
                any((r['start_date'], r['end_date']) == tuple(rev['period']) for r in selected)
                and all((r['reference_date'], r['filing_date'], r['filing_version']) >= statement_rank(rev['new_document'])
                        for r in selected if (r['start_date'], r['end_date']) == tuple(rev['period']))
                for rev in operand_revisions)
            known = all(rev['new_document'] in engine.document_metadata for rev in operand_revisions)
            if not known or not (newest or (self.settings.get('operand_revision_action') == 'waive_if_operands_postdate_revision' and postdate)):
                return reasons, evidence | {'continuity_not_applied': 'operand_period_restated',
                                            'operand_revisions': operand_revisions}
            waived_operand_revisions = operand_revisions
        required = ('company_id', 'document_key', 'filing_date', 'filing_version',
                    'start_date', 'end_date', 'statement_type', 'account_code',
                    'account_name', 'currency', 'scale')
        if (not engine.cutoff or len({r['canonical_id'] for r in selected}) != len(origins)
                or any(any(r.get(k) in (None, '') for k in required)
                       or r['filing_date'] > engine.cutoff
                       or r['company_id'] != engine.observation['company_id']
                       or r.get('quality_status') != 'available' for r in selected)):
            return reasons, evidence | {'continuity_not_applied': 'essential_metadata_missing_or_invalid'}
        from marketdata.analytics.accounting_basis import matching_rows
        periods = {(r['start_date'], r['end_date']) for r in selected}
        # AccountingBasis excludes invalid source rows from its graph. They
        # cannot become apparent "no conflicts" when B inspects local history.
        bad_rows = [r for r in matching_rows(engine, 'history', mapping)
                    if (r['start_date'], r['end_date']) in periods
                    and (r.get('quality_status') != 'available' or r.get('analytic_value') is None)]
        superseded = []
        if bad_rows and self.settings.get('restricted_context_action') == 'ignore_when_operands_valid':
            rank = lambda r: (r.get('filing_date') or '', r.get('filing_version') or 0)
            newest = {}
            for r in selected:
                key = (r['start_date'], r['end_date'])
                newest[key] = max(newest.get(key, ('', 0)), rank(r))
            superseded = [r for r in bad_rows if rank(r) <= newest[(r['start_date'], r['end_date'])]]
            bad_rows = [r for r in bad_rows if r not in superseded]
        bad = [r['canonical_id'] for r in bad_rows]
        if bad:
            return reasons, evidence | {'continuity_not_applied': 'restricted_overlapping_context',
                                        'restricted_context_origins': sorted(bad)}
        # Missing exact overlaps must not hide a contradiction observable from
        # a reported quarter and two cumulative values. Check only documents
        # involved in this candidate; do not invalidate unrelated source rows.
        from marketdata.analytics.knowledge_quarters import quarter_start, quarter_end
        from marketdata.analytics.precision import comparison_bound
        used_docs = set(evidence['documents'])
        ends = sorted({r['end_date'] for r in matching_rows(engine, 'rows', mapping) if r['document_key'] in used_docs})
        contradictions = []
        unused_reconciliations = []
        for end in ends:
            if end[5:] not in {'06-30', '09-30', '12-31'}:
                continue
            fiscal = end[:4] + '-01-01'
            direct = engine.reported(mapping, quarter_start(end), end)
            current = engine.reported(mapping, fiscal, end)
            previous = engine.reported(mapping, fiscal, quarter_end(end, -1))
            parts = [direct, current, previous]
            if any(c.value is None or c.reasons for c in parts):
                continue
            check_origins = set().union(*(c.origins for c in parts))
            check_docs = {r['document_key'] for r in rows_with_origins(engine, 'history', check_origins)}
            if not check_docs.issubset(used_docs) or len(set().union(*(c.signatures for c in parts))) != 1:
                continue
            # A subtraction not used by this result must not invalidate its
            # directly reported quarters. Re-selecting historical YTDs here
            # can combine a newer comparative with an older accumulation.
            # Quarter selection already retains/rejects that alternative with
            # its own evidence. Check it here only if both YTD operands really
            # participate in this route (e.g. Q4 or the annual/YTD bridge), or
            # the identity is contradicted within one source document.
            subtraction_origins = current.origins | previous.origins
            if not subtraction_origins.issubset(origins) and len(check_docs) > 1:
                unused_reconciliations.append({'period_end': end,
                    'origins': sorted(check_origins),
                    'reason': 'unselected_cross_document_subtraction_not_evidence_against_reported_operands'})
                continue
            delta = direct.value - (current.value - previous.value)
            if abs(delta) <= engine.tolerance:
                continue
            bound, precision_reason, _ = engine.comparison_bound(parts)
            if bound is not None and abs(delta) <= bound:
                continue
            contradictions.append({'period_end': end, 'reported': str(direct.value),
                'current_ytd': str(current.value), 'previous_ytd': str(previous.value),
                'difference': str(delta), 'precision_bound': str(bound) if bound is not None else None,
                'precision_reason': precision_reason, 'origins': sorted(check_origins)})
        if contradictions:
            return reasons, evidence | {'continuity_not_applied': 'reported_period_reconciliation_conflict',
                                        'period_reconciliation_conflicts': contradictions}
        waived_revisions = [rev for rev in evidence.get('revisions', []) if tuple(rev['period']) not in active_periods]
        if waived_revisions:
            max_revision_rel = max(
                (abs(Decimal(str(r['new_value'])) - Decimal(str(r['old_value']))) / max(abs(Decimal(str(r['old_value']))), Decimal(1))
                 for r in waived_revisions if r.get('new_value') is not None and r.get('old_value') is not None),
                default=Decimal(0)
            )
            threshold = Decimal(str(self.settings.get('material_revision_threshold', '0.22')))
            if max_revision_rel > threshold and self.settings.get('non_operand_revision_action') != 'warn':
                return reasons, evidence | {'continuity_not_applied': 'material_comparative_revision_exceeds_threshold',
                                            'max_revision_ratio': str(max_revision_rel),
                                            'threshold': str(threshold),
                                            'material_revisions': waived_revisions}
        assumption = {'policy_id': self.settings['id'], 'policy_version': self.settings['version'],
            'policy_sha256': self.digest, 'concept': mapping.get('concept') or mapping['variable'],
            'operation': result.formula, 'cutoff': engine.cutoff,
            'origins': sorted(origins), 'documents': evidence['documents'],
            'hypothesis': 'continuity_of_accounting_basis_between_unbridged_documents',
            'search_performed': ['known_local_structured_comparatives', 'scoped_external_catalog',
                                 'component_quality_dimensions_and_availability',
                                 'reported_period_reconciliations_for_used_documents'],
            'not_performed': ['exhaustive_notes_review', 'exhaustive_perimeter_and_discontinued_operations_review'],
            'notes_status': 'not_consulted_outside_explicit_catalog_scope',
            'positive_evidence_of_continuity': False,
            **({'waived_non_operand_revisions': waived_revisions} if waived_revisions else {}),
            **({'waived_operand_revisions_all_operands_postdate': waived_operand_revisions} if waived_operand_revisions else {}),
            **({'superseded_restricted_context_origins': sorted(r['canonical_id'] for r in superseded)} if superseded else {})}
        return set(), evidence | {'strict_status': evidence['status'],
            'status': 'continuity_assumed_experimental', 'compatibility': 'assumed_not_proven',
            'unselected_period_reconciliations': unused_reconciliations,
            'continuity_assumption': assumption}


def selected_evidence(calculation):
    """Walk actual dependencies, not rejected/unused TTM alternatives."""
    if not isinstance(calculation, dict):
        return
    yield calculation
    if 'selected_route' in calculation:
        route = calculation['selected_route']
        key = {'reported_exact_twelve_months': 'reported_route',
               'sum_four_consecutive_quarters_at_current_cutoff': 'quarter_sum_route',
               'prior_annual_plus_current_ytd_minus_prior_ytd': 'accumulated_route'}.get(route)
        if key:
            yield from selected_evidence(calculation[key].get('calculation', {}))
        return
    if 'rejected_derivation' in calculation:
        yield from selected_evidence(calculation.get('reported', {}))
        return
    if calculation.get('method') in {'reported_checked_against_difference', 'reported_accepted_documented_precision', 'reported_accepted_research_allowance'}:
        yield from selected_evidence(calculation.get('inputs', [{}])[0])
        return
    for key, value in calculation.items():
        if key == 'inputs' and 'weights' in calculation and 'operand_status' in calculation:
            for weight, operand in zip(calculation['weights'], value):
                if weight != 0:
                    yield from selected_evidence(operand)
            continue
        if key == 'operand_status':
            continue
        # rejected_scope_operand_alternatives (v12): contradicted routes stay in the lineage, outside the dependencies.
        if key in {'external_documentary_evidence', 'continuity_assumption', 'account_controls', 'rejected_scope_operand_alternatives'}:
            continue
        if isinstance(value, dict):
            yield from selected_evidence(value)
        elif isinstance(value, list):
            for item in value:
                yield from selected_evidence(item)


def result_metadata(cell, engine):
    nodes = list(selected_evidence(cell.calculation))
    hypotheses = {json.dumps(n['continuity_assumption'], sort_keys=True): n['continuity_assumption']
                  for n in nodes if 'continuity_assumption' in n}
    estimates = {json.dumps(n['estimation_assumption'], sort_keys=True): n['estimation_assumption']
                 for n in nodes if 'estimation_assumption' in n
                 and not n['estimation_assumption'].get('validated_result_scope',False)}
    # Labeled scope hypotheses on selected operands (e.g. D&A scope confirmed by
    # the DFC add-back, absent intangible capex line taken as zero).
    scopes = {json.dumps(n['scope_assumption'], sort_keys=True): n['scope_assumption']
              for n in nodes if 'scope_assumption' in n}
    # v12: attribution resolved by the controls layer (owners_equal_total_no_nci_proven) and immaterial route
    # differences accepted under route_relative_tolerance.
    controls = {json.dumps(n[k], sort_keys=True): n[k] for n in nodes
                for k in ('control_assumption', 'tolerance_assumption', 'route_preference_assumption') if k in n}
    continuity = bool(hypotheses)
    hypotheses.update(estimates)
    hypotheses.update(scopes)
    hypotheses.update(controls)
    scope = getattr(engine, 'scope_resolution', None)
    if scope and scope['inherited']:
        assumption = {**scope, 'not_performed': scope['not_performed']}
        hypotheses[json.dumps(assumption, sort_keys=True)] = assumption
    from marketdata.analytics.accounting_basis import rows_with_origins
    documents = sorted({r['document_key'] for r in rows_with_origins(engine, 'history', cell.origins)}
                       | {n['document'] for n in nodes if n.get('method') == 'externally_disclosed_exact_period'})
    if cell.value is None:
        kind = 'unavailable'
    elif estimates:
        kind = 'estimated_DDA_scope'
    elif continuity or (scope and scope['inherited']):
        kind = 'continuity_hypothesis'
    elif scopes:
        kind = 'scope_hypothesis'
    elif controls:
        kind = 'control_hypothesis'
    elif any(n.get('method') == 'externally_disclosed_exact_period' for n in nodes):
        kind = 'externally_reported'
    elif cell.formula in {'reported', 'reported_exact_twelve_months', 'reported_with_incompatible_derivation_rejected',
                         'reported_checked_against_difference', 'reported_accepted_documented_precision', 'reported_accepted_research_allowance'}:
        kind = 'reported'
    elif any(n.get('compatibility') == 'supported_by_documentary_review' for n in nodes):
        kind = 'documentary_supported_derivation'
    else:
        kind = 'derived_with_component_evidence'
    policy = engine.comparability_policy
    warnings = set()
    if scope and scope['inherited']:
        warnings.add('individual_scope_inherited_under_no_subsidiaries_assumption')
    for node in nodes:
        if node.get('continuity_assumption', {}).get('waived_non_operand_revisions'):
            warnings.add('non_operand_comparative_revision_continuity_assumed')
        if node.get('continuity_assumption', {}).get('waived_operand_revisions_all_operands_postdate'):
            warnings.add('operands_postdate_restatement')
        if node.get('continuity_assumption', {}).get('superseded_restricted_context_origins'):
            warnings.add('restricted_context_superseded')
        if node.get('scope_assumption', {}).get('hypothesis') == 'prior_year_balance_individual_scope':
            warnings.add('prior_year_balance_individual_scope')
        if node.get('rejected_hypothetical_alternatives'):
            warnings.add('hypothetical_route_contradicted_by_valid_reported_window')
        if node.get('scope_assumption', {}).get('hypothesis') == 'scope_operand_individual_equivalent':
            warnings.add('scope_operand_individual_equivalent')
        if node.get('control_assumption', {}).get('hypothesis') == 'owners_equal_total_no_nci_proven':
            warnings.add('owners_equal_total_no_nci_proven')
        if node.get('rejected_scope_operand_alternatives'):
            warnings.add('scope_operand_route_contradicted_by_consolidated_route')
        if node.get('tolerance_assumption'):
            warnings.add('route_difference_accepted_relative_immaterial')
        rejected = node.get('rejected_derivation', {}).get('accounting_basis', {})
        if rejected.get('continuity_not_applied'):
            warnings.add('rejected_derivation:' + rejected['continuity_not_applied'])
    from marketdata.analytics.scope_policy import scope_result_metadata
    return {**scope_result_metadata(engine), 'comparability_policy': policy.settings['id'], 'comparability_policy_version': policy.settings['version'],
            'comparability_policy_sha256': policy.digest, 'evidence_class': kind,
            'calculation_route': cell.formula, 'component_documents': documents,
            'hypotheses_json': json.dumps(list(hypotheses.values()), sort_keys=True),
            'hypothesis_dependent': bool(hypotheses),
            'calculation_warnings': sorted(warnings),
            'pending_checks': sorted({v for h in hypotheses.values() for v in h['not_performed']}),
            'conflict_search_scope': policy.settings['conflict_search'],
            'comparison_allowance_json': json.dumps(policy.settings.get('comparison_allowance', {}), sort_keys=True),
            'notes_review_scope': policy.settings['notes_review']}
