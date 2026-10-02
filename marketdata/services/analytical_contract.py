"""Explicit, versioned dependency recipes applied after analytical integration.

Within-observation recipes inherit evidence and restrictions. An optional,
separately versioned route may sum quarters accepted at their original cuts, and
optional cross-row ratios compare two observations of the same company. No company,
account mapping or research formula is embedded here.
"""
from decimal import Decimal
import hashlib
import io
import json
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


def _load_contract(contract):
    if isinstance(contract, (str, Path)):
        contract = json.loads(Path(contract).read_text(encoding='utf8'))
    if contract.get('schema_version') != 1 or not contract.get('version'):
        raise ValueError('Analytical contract requires schema_version=1 and version')
    return contract


def _series_settings(contract):
    series_settings = contract.get('accepted_quarters', {})
    complete_series = series_settings.get('mode') == 'accepted_series_complete'
    digest = hashlib.sha256(json.dumps(series_settings, sort_keys=True).encode()).hexdigest() if complete_series else None
    return series_settings, complete_series, digest


def _complete_series_row(r, series_settings, digest):
    r.update(ttm_policy_mode=series_settings['mode'], ttm_policy_version=series_settings['version'],
             ttm_policy_sha256=digest)
    if r.get('value') is not None and not r.get('result_available_from'):
        r['result_available_from'] = r.get('knowledge_date')
    r['result_known_at_observation_cutoff'] = (
        r.get('result_available_from') <= r['knowledge_date']
        if r.get('result_available_from') and r.get('knowledge_date') else None)


def _recipes_for_key(key, group, changed, contract, complete_series):
    """Apply every recipe to one observation's rows; return its change records."""
    changes = []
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
    return changes


def _apply_contract_whole(frame, contract):
    """Reference implementation: the whole frame as Python rows at once.

    Kept to verify ``apply_contract`` (same output, far higher peak memory).
    """
    contract = _load_contract(contract)
    rows = frame.to_dicts()
    del frame
    series_settings, complete_series, digest = _series_settings(contract)
    if complete_series:
        for r in rows:
            _complete_series_row(r, series_settings, digest)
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
        changes += _recipes_for_key(key, group, changed, contract, complete_series)
    # Cross-row variables read the final (post-recipe, accepted-series) TTMs.
    from marketdata.services.panel_growth import apply_cross_row_ratios
    rows.extend(apply_cross_row_ratios(index, contract.get('cross_row_ratios')))
    index.clear()
    output = refresh_result_metadata(_frame_from_rows(rows))
    del rows
    validate_contract(output, contract)
    return output, pl.DataFrame(changes, infer_schema_length=None)


def apply_contract(frame, contract):
    """Apply the contract one observation (company, reference_date) at a time.

    Same result as ``_apply_contract_whole`` (rows, row and column order, dtypes,
    change records), but only one observation is held as Python rows:
    - accepted-quarter parts come from a snapshot of the quarterly rows taken
      before any recipe (in the whole pass, all accepted quarters precede all
      recipes); their ``calculation_json`` is kept only as its sha256;
    - observations run in sorted order, so a cross-row ratio reads the prior
      observation's final numerators from a small snapshot;
    - output frames are built per contiguous run of input rows and concatenated
      in input order, followed by the cross-row rows, rule by rule.
    Callers pass the frame without keeping it: it is staged per observation as
    compressed bytes and released, so the peak stays close to the output size.
    """
    contract = _load_contract(contract)
    from marketdata.services.accepted_quarters import accept_key, validate_accepted_settings
    from marketdata.services.panel_growth import _validate, cross_row_for_key, prior_key
    flows = validate_accepted_settings(contract.get('accepted_quarters'))
    cross_rules = _validate(contract.get('cross_row_ratios'))
    if frame.height == 0 or any(rule.get('lag_quarters', 4) <= 0 for rule in cross_rules):
        return _apply_contract_whole(frame, contract)  # nothing to split, or a lead needs a later observation first
    series_settings, complete_series, digest = _series_settings(contract)
    if frame.select(KEYS + ['variable']).is_duplicated().any():
        raise ValueError('Duplicate analytical key')
    parts = {}
    if flows:
        quarterly = frame.filter(pl.col('variable').is_in(sorted({f['quarter'] for f in flows})))
        hashes = ([hashlib.sha256((text or '{}').encode()).hexdigest() for text in quarterly.get_column('calculation_json')]
                  if 'calculation_json' in quarterly.columns else None)
        for i, r in enumerate(quarterly.drop('calculation_json', strict=False).to_dicts()):
            if complete_series:
                _complete_series_row(r, series_settings, digest)
            if hashes is not None:
                r['__lineage_sha256'] = hashes[i]
            parts.setdefault((r['company_id'], r['reference_date']), {})[r['variable']] = r
        del quarterly, hashes
    first_seen = frame.select(KEYS).unique(maintain_order=True).rows()
    every_key = set(first_seen)
    run = pl.any_horizontal([pl.col(k).ne_missing(pl.col(k).shift()) for k in KEYS]).fill_null(True)
    frame = frame.with_columns((run.cast(pl.Int64).cum_sum() - 1).alias('__segment'))
    segments = [None] * ((frame.get_column('__segment').max() + 1) if frame.height else 0)
    # Partitions are views into the input's buffers, which would stay alive until
    # the last one is dropped. Each observation is staged as compact zstd IPC bytes
    # instead, so the input is released before the output is built.
    partitions, order = [], []
    for part in frame.partition_by(KEYS, maintain_order=True):
        order.append(tuple(part.row(0, named=True)[k] for k in KEYS))
        buffer = io.BytesIO()
        part.write_ipc(buffer, compression='zstd', compat_level=pl.CompatLevel.oldest())
        partitions.append(buffer.getvalue())
    del frame, part, buffer
    if order != first_seen:
        raise ValueError('Partition order differs from first appearance')
    accepted, recipes, cross = {}, {}, [[] for _ in cross_rules]
    numerators = {rule['numerator'] for rule in cross_rules}
    final_numerators = {}
    for i in sorted(range(len(partitions)), key=lambda i: first_seen[i]):
        key = company, end = first_seen[i]
        part = pl.read_ipc(io.BytesIO(partitions[i])); partitions[i] = None
        segment_ids = part.get_column('__segment').to_list()
        rows = part.drop('__segment').to_dicts()
        del part
        group = {}
        for r in rows:
            if complete_series:
                _complete_series_row(r, series_settings, digest)
            group[r['variable']] = r
        accepted[key] = (accept_key(company, end, group, lambda d, v: parts.get((company, d), {}).get(v),
                                    contract['accepted_quarters']) if flows else [])
        changed = {(r['company_id'], r['reference_date'], r['variable']) for r in accepted[key]}
        recipes[key] = _recipes_for_key(key, group, changed, contract, complete_series)
        for rule, out in zip(cross_rules, cross):
            prior = prior_key(rule, company, end)
            row = cross_row_for_key(rule, contract['cross_row_ratios'], group,
                                    final_numerators.get(prior, {}) if prior in every_key else None)
            if row is not None:
                out.append(row)
        final_numerators[key] = {v: {k: x for k, x in group[v].items() if k != 'calculation_json'}
                                 for v in numerators if v in group}
        start = 0
        for j in range(1, len(rows) + 1):
            if j == len(rows) or segment_ids[j] != segment_ids[start]:
                segments[segment_ids[start]] = _frame_from_rows(rows[start:j])
                start = j
        del rows, group
    parts.clear(); final_numerators.clear()
    extra = [r for out in cross for r in out]
    frames = segments + ([_frame_from_rows(extra)] if extra else [])
    del segments, extra, cross
    output = refresh_result_metadata(frames[0] if len(frames) == 1 else pl.concat(frames, how='diagonal_relaxed'))
    del frames
    validate_contract(output, contract)
    changes = [c for key in sorted(accepted) for c in accepted[key]] + [c for key in first_seen for c in recipes[key]]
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
