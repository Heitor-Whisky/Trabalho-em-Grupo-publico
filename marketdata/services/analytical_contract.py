"""Explicit, versioned dependency recipes applied after analytical integration.

Within-observation recipes inherit evidence and restrictions. An optional,
separately versioned route may sum quarters accepted at their original cuts, and
optional cross-row ratios compare two observations of the same company. No company,
account mapping or research formula is embedded here.
"""
from decimal import Decimal
import json
import hashlib
from pathlib import Path
import polars as pl

KEYS = ['company_id', 'reference_date']


def refresh_result_metadata(frame):
    """Describe the selected result, not an obsolete rejected route.

    Can also refresh a completed integration without changing its values or
    re-running source engines. Only the hypotheses of actual operands are read.
    """
    output = frame.with_columns((pl.col('value') < 0).alias('negative_value_flag'))
    if 'hypotheses_json' in frame.columns:
        def accepted_vintage(text):
            return any(isinstance(h, dict) and h.get('hypothesis') ==
                       'accepted_quarters_comparable_across_observation_vintages'
                       for h in json.loads(text or '[]'))
        historical = pl.col('historical_series') if 'historical_series' in frame.columns else pl.lit(None, dtype=pl.String)
        output = output.with_columns(pl.when(pl.col('hypotheses_json').map_elements(
            accepted_vintage, return_dtype=pl.Boolean).fill_null(False))
            .then(pl.lit('accepted_quarters_at_original_observation_cutoffs'))
            .otherwise(historical).alias('historical_series'))
    return output


def _frame_from_rows(rows, chunk=4096):
    """Same frame as ``pl.DataFrame(rows, infer_schema_length=None)``, built in
    ordered chunks that release their Python rows as they go (bounded peak memory
    for companies whose lineage spans several GB)."""
    if len(rows) <= chunk:
        return pl.DataFrame(rows, infer_schema_length=None)
    parts = []
    for start in range(0, len(rows), chunk):
        parts.append(pl.DataFrame(rows[start:start + chunk], infer_schema_length=None))
        rows[start:start + chunk] = [None] * len(rows[start:start + chunk])
    return pl.concat(parts, how='diagonal_relaxed')


def apply_contract(frame, contract):
    if isinstance(contract, (str, Path)):
        contract = json.loads(Path(contract).read_text(encoding='utf8'))
    if contract.get('schema_version') != 1 or not contract.get('version'):
        raise ValueError('Analytical contract requires schema_version=1 and version')
    rows = frame.to_dicts()
    del frame  # rows carry everything; callers pass the frame without keeping it
    series_settings = contract.get('accepted_quarters', {})
    complete_series = series_settings.get('mode') == 'accepted_series_complete'
    if complete_series:
        digest = hashlib.sha256(json.dumps(series_settings, sort_keys=True).encode()).hexdigest()
        for r in rows:
            r.update(ttm_policy_mode=series_settings['mode'], ttm_policy_version=series_settings['version'],
                     ttm_policy_sha256=digest)
            if r.get('value') is not None and not r.get('result_available_from'):
                r['result_available_from'] = r.get('knowledge_date')
            r['result_known_at_observation_cutoff'] = (
                r.get('result_available_from') <= r['knowledge_date']
                if r.get('result_available_from') and r.get('knowledge_date') else None)
    index = {}
    for r in rows:
        key = tuple(r[k] for k in KEYS)
        group = index.setdefault(key, {})
        if r['variable'] in group:
            raise ValueError('Duplicate analytical key')
        group[r['variable']] = r
    from marketdata.services.accepted_quarters import apply_accepted_quarters
    changes = apply_accepted_quarters(index, contract.get('accepted_quarters'))
    changed = {(r['company_id'], r['reference_date'], r['variable']) for r in changes}
    for key, group in index.items():
        for rule in contract.get('recipes', []):
            name = rule['variable']
            if name not in group:
                raise ValueError('Recipe output absent from schema: ' + name)
            result = group[name]
            components = [group[c] for c in rule['components']]
            if rule.get('only_if_dependency_changed') and not any((*key, c['variable']) in changed for c in components):
                continue
            for field in ['knowledge_date', 'observation_document', 'consolidated', 'comparability_policy_sha256']:
                if len({r.get(field) for r in [result, *components]}) != 1:
                    raise ValueError('Dependency context mismatch: ' + field)
            reasons = set().union(*(set(r.get('reasons') or []) for r in components))
            values = [Decimal(str(r['value_decimal'] if r.get('value_decimal') is not None else r['value']))
                      if r['value'] is not None else None for r in components]
            if any(v is None for v in values):reasons.add('missing_or_restricted_component')
            if any(v is not None and not v.is_finite() for v in values):reasons.add('nonfinite_component')
            if rule.get('positive_components') and any(v is not None and v.is_finite() and v<=0 for v in values):
                reasons.add('nonpositive_component')
            operation = rule['operation']
            if operation == 'ratio' and len(values) == 2:
                if values[1] is not None and values[1].is_finite() and values[1] <= 0:reasons.add('nonpositive_denominator')
                value = None if reasons else values[0] / values[1]
            elif operation == 'alias' and len(values) == 1:
                value = None if reasons else values[0]
            elif operation == 'mean' and len(values) == 2:
                value = None if reasons else (values[0] + values[1]) / Decimal(2)
            elif operation == 'weighted_sum':
                weights = rule.get('weights', [1] * len(values))
                if len(weights) != len(values):raise ValueError('Invalid dependency weights')
                value = None if reasons else sum(v * Decimal(str(w)) for v,w in zip(values,weights))
            elif operation == 'tax_rate' and len(values) == 2:
                if values[1] is not None and values[1].is_finite() and values[1] <= 0:reasons.add('nonpositive_pretax_profit')
                value = None if reasons else -values[0] / values[1]
                if value is not None and not 0 <= value <= 1:
                    reasons.add('tax_rate_outside_interpretable_range'); value = None
            elif operation == 'after_tax' and len(values) == 2:
                if values[1] is not None and not 0 <= values[1] <= 1:reasons.add('tax_rate_outside_interpretable_range')
                value = None if reasons else values[0] * (1 - values[1])
            else:
                raise ValueError('Unsupported integration recipe')
            previous = {'value': result['value'], 'formula': result.get('formula'),
                        'calculation_json': result.get('calculation_json')}
            if previous['value'] != (float(value) if value is not None else None):
                changed.add((*key, name))
            changes.append(dict(zip(KEYS, key)) | {'variable': name, 'previous_value': result['value'],
                          'value': float(value) if value is not None else None,
                          'contract_version': contract['version']})
            result.update(value=float(value) if value is not None else None,
                          value_decimal=str(value) if value is not None else None,
                          reasons=sorted(reasons), status='available' if value is not None else 'unavailable',
                          formula=rule['formula'], calculation_route='integrated_explicit_dependency_recipe',
                          integration_contract=contract['version'],
                          canonical_components=sorted(set().union(*(set(r.get('canonical_components') or []) for r in components))),
                          component_documents=sorted(set().union(*(set(r.get('component_documents') or []) for r in components))))
            hypothesis = any(r.get('hypothesis_dependent') is True for r in components)
            result['hypothesis_dependent'] = hypothesis
            result['evidence_class'] = 'continuity_hypothesis' if hypothesis else 'derived_from_selected_supported_components'
            if complete_series:
                availability = [r.get('result_available_from') or r.get('knowledge_date') for r in components]
                available = max(availability) if value is not None and all(availability) else None
                result['result_available_from'] = available
                result['result_known_at_observation_cutoff'] = available <= result['knowledge_date'] if available and result.get('knowledge_date') else None
                result['accepted_series_source_scopes'] = sorted({s for r in components for s in
                    (r.get('accepted_series_source_scopes') or [str(r.get('consolidated'))])})
            # Evidence follows the operands actually used; the discarded ratio
            # remains an alternative, not an input to the new result.
            result['calculation_json'] = json.dumps({'method': rule['formula'], 'operation': operation, 'contract': contract['version'],
                'selected_components': [{k:r.get(k) for k in ['variable','value','value_decimal','formula',
                    'canonical_components','component_documents','evidence_class','calculation_json']} for r in components],
                'superseded_recipe': previous}, ensure_ascii=False)
            for field in ['hypotheses_json', 'pending_checks', 'calculation_warnings', 'conflict_search_scope', 'notes_review_scope']:
                if field.endswith('_json'):
                    merged = []
                    for r in components:
                        value = json.loads(r.get(field) or '[]')
                        merged.extend(value if isinstance(value,list) else [value])
                    result[field] = json.dumps(list({json.dumps(v,sort_keys=True):v for v in merged}.values()), ensure_ascii=False)
                elif field in result:
                    selected = [r.get(field) for r in components if r.get(field) is not None]
                    if selected and isinstance(selected[0], list):
                        result[field] = sorted(set(x for value in selected for x in value))
                    elif selected:
                        result[field] = ' | '.join(dict.fromkeys(str(v) for v in selected))
    # Cross-row variables read the final (post-recipe, accepted-series) TTMs.
    from marketdata.services.panel_growth import apply_cross_row_ratios
    rows.extend(apply_cross_row_ratios(index, contract.get('cross_row_ratios')))
    index.clear()
    output = refresh_result_metadata(_frame_from_rows(rows))
    del rows
    validate_contract(output, contract)
    return output, pl.DataFrame(changes, infer_schema_length=None)


def validate_contract(frame, contract):
    """Fail closed on changed values, stale aliases or contradictory components."""
    wide = frame.select(KEYS+['variable','value']).pivot(on='variable', index=KEYS, values='value')
    for rule in contract.get('identities', []):
        terms = rule['components']; weights = rule.get('weights', [1]*len(terms))
        expected = sum((pl.col(c)*w for c,w in zip(terms,weights)), pl.lit(0.0))
        target = pl.col(rule['variable'])
        valid = pl.all_horizontal(pl.col(c).is_not_null() for c in terms)
        mismatch = valid & target.is_not_null() & ((target-expected).abs() > float(rule.get('tolerance', '.01')))
        if rule.get('require_components', True):mismatch |= target.is_not_null() & ~valid
        if rule.get('require_available', False):mismatch |= valid & target.is_null()
        if wide.filter(mismatch).height:
            raise ValueError('Analytical identity violated: '+rule['variable'])
    return True
