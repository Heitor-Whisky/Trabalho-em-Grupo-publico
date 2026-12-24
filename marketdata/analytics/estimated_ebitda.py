"""Optional EBITDA estimate; does not replace validated or disclosed measures."""
from copy import deepcopy
from marketdata.analytics.advanced_indicators import DVA_DFC_DIVERGENCE, arithmetic, ratio, unavailable
from marketdata.analytics.knowledge_quarters import quarter_end


def estimate_dda(calculator, end, ttm, validated, policy):
    engine = calculator.engine
    order = policy.get('source_priority', [])
    if (not policy.get('version') or not order or len(set(order)) != len(order)
            or any(n not in {'dda_dva', 'dda_dfc_candidate'} for n in order)):
        raise ValueError('Estimated EBITDA needs a versioned, explicit D&A source priority')
    if validated.value is not None and not validated.reasons:
        # The validated selector already adjudicated scope and alternatives.
        # A redundant, rejected candidate must not invalidate that decision.
        selected=deepcopy(validated)
        selected.calculation={'method':'estimated_variant_uses_validated_DDA',
            'weights':[1],'inputs':[selected.calculation],
            'estimation_assumption':{'method':'no_additional_DDA_scope_assumption',
                'version':policy['version'],'source':'validated_result_scope',
                'period_end':end,'ttm':ttm,'validated_result_scope':True,
                'not_performed':[]}}
        selected.formula='estimated_variant_uses_validated_DDA'
        return selected
    candidates = {n: calculator.component(n, end, ttm) for n in order}
    # v12 operand scope: a source read from an individual-equivalent operand never competes with a consolidated-only source
    operand_scope = getattr(engine, 'operand_scope_dependent', lambda cell: False)
    if any(operand_scope(c) for c in candidates.values()) and any(c.value is not None and not operand_scope(c) for c in candidates.values()):
        candidates = {n: c for n, c in candidates.items() if not operand_scope(c)}
    known_source_divergences = {'known_DVA_DFC_scope_divergence',
        'known_YTD_DVA_DFC_scope_divergence', 'secondary_DDA_source_quality_conflict'}
    if validated.reasons & known_source_divergences:
        return unavailable('estimated_DDA_preserves_known_source_divergence', [validated])
    available = [(n,c) for n,c in candidates.items() if c.value is not None and not c.reasons]
    if available:
        source, selected = available[0]; selected = deepcopy(selected)
    else:
        return unavailable('estimated_DDA_no_valid_period_candidate', list(candidates.values()))
    if selected.value < 0:
        return unavailable('estimated_DDA_negative_normalized_candidate', [selected])
    # A known conflicting source is not merely unexamined scope. Unknown
    # coverage may be flagged, but conflicting amounts cannot be chosen away.
    hard = {'value_conflict', 'documentary_restriction', 'ambiguous_semantic_mapping',
            'overlapping_semantic_sources', 'direct_derived_disagreement',
            'valid_ttm_routes_disagree', 'incompatible_comparative_accounting_basis'}
    if any(c.reasons & hard for c in candidates.values()):
        return unavailable('estimated_DDA_known_candidate_conflict', list(candidates.values()))
    checks=[]
    periods=[(end,ttm)]+([(quarter_end(end,-i),False) for i in range(4)] if ttm else [])
    for finish, annual in periods:
        a=calculator.component('dda_dva',finish,annual)
        b=calculator.component('dda_dfc_candidate',finish,annual)
        reading=getattr(calculator,'divergent_reading',None)
        if reading:b=reading('dda_dfc_candidate',b,a,calculator.component('dda_rou_candidate',finish,annual),finish,annual,engine.reconciliation_limit)
        if a.value is not None and b.value is None and DVA_DFC_DIVERGENCE in b.reasons:
            return unavailable('estimated_DDA_known_DVA_DFC_disagreement',[a,b])
        if a.value is None or b.value is None:
            checks.append({'end':finish,'ttm':annual,'comparison':'not_verifiable'});continue
        if operand_scope(a) != operand_scope(b):
            checks.append({'end':finish,'ttm':annual,'comparison':'scope_operand_side_not_compared'});continue
        delta=a.value-b.value;limit=engine.reconciliation_limit([a,b])
        if abs(delta)>limit:
            rou=calculator.component('dda_rou_candidate',finish,annual)
            agrees=getattr(calculator,'dfc_alternative_agrees',lambda *args,**kw:None)
            alternative=agrees(a,lambda name:calculator.component(name,finish,annual),engine.reconciliation_limit)
            if alternative is not None:
                checks.append({'end':finish,'ttm':annual,'comparison':'alternative_DFC_reading_within_limit',
                               'reading':alternative.calculation.get('dfc_reading'),'value':str(alternative.value),'divergent_main_reading':str(b.value)})
                continue
            if rou.value is None or rou.reasons or abs(delta-rou.value)>engine.reconciliation_limit([a,b,rou]):
                return unavailable('estimated_DDA_known_DVA_DFC_disagreement',[a,b])
            checks.append({'end':finish,'ttm':annual,'comparison':'explained_by_separate_ROU',
                           'difference':str(delta),'rou':str(rou.value),'no_second_addition':True})
            continue
        checks.append({'end':finish,'ttm':annual,'comparison':'within_configured_limit',
                       'difference':str(delta),'limit':str(limit),
                       'origins':sorted(a.origins|b.origins)})
    assumption={'method':'reported_DDA_assumed_compatible_with_EBIT',
                'version':policy['version'],'source':source,'period_end':end,'ttm':ttm,
                'not_performed':[
                    'complete_capitalized_DDA_reconciliation','complete_continuing_operations_DDA_allocation'],
                'validated_result_scope':False,
                'original_validated_restrictions':sorted(validated.reasons),
                'no_sum_between_DVA_and_DFC':True,'no_absolute_value_transformation':True}
    selected.calculation={'method':'estimated_DDA_selected_single_source','weights':[1],
        'inputs':[selected.calculation],'estimation_assumption':assumption,
        'secondary_source_checks':checks,'candidate_diagnostics':[
            {'source':n,'value':str(c.value) if c.value is not None else None,
             'reasons':sorted(c.reasons),'origins':sorted(c.origins)} for n,c in candidates.items()]}
    selected.formula='estimated_DDA_selected_single_source'
    return selected


def add_estimates(calculator, out, end, policy):
    if not policy.get('enabled',False):return
    for suffix,ttm in [('quarter',False),('ttm',True)]:
        dda=estimate_dda(calculator,end,ttm,out['dda_income_'+suffix],policy)
        out['dda_estimated_'+suffix]=dda
        out['ebitda_estimated_'+suffix]=arithmetic([out['ebit_'+suffix],dda],[1,1],
            'EBIT_plus_reported_DDA_scope_estimate')
    estimated_ratios(out)


def estimated_ratios(out):
    """Margin and net debt over the estimated EBITDA; called again when the last resort puts the disclosed EBITDA in the estimated column."""
    out['ebitda_margin_estimated']=ratio(out['ebitda_estimated_ttm'],out['revenue_ttm'],
        'estimated_EBITDA_TTM_over_positive_revenue')
    for variant in ['identified','with_leases','without_leases']:
        out['net_debt_ebitda_estimated_'+variant]=ratio(out['net_debt_'+variant],out['ebitda_estimated_ttm'],
            'net_debt_'+variant+'_over_positive_estimated_EBITDA')
