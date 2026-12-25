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
        # Only texts that contain the hypothesis name can hold it: the others become null, which map_elements
        # skips and fill_null turns into False, as their parse did (same result, fewer parses).
        candidate = pl.when(pl.col('hypotheses_json').str.contains('accepted_quarters_comparable_across_observation_vintages', literal=True)
                            ).then(pl.col('hypotheses_json'))
        output = output.with_columns(pl.when(candidate.map_elements(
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


LINEAGE_MODES = (None, 'embedded', 'reference')


def _load_contract(contract):
    if isinstance(contract, (str, Path)):
        contract = json.loads(Path(contract).read_text(encoding='utf8'))
    if contract.get('schema_version') != 1 or not contract.get('version'):
        raise ValueError('Analytical contract requires schema_version=1 and version')
    if contract.get('lineage_mode') not in LINEAGE_MODES:
        raise ValueError('Unsupported lineage_mode: ' + str(contract.get('lineage_mode')))
    if contract.get('superseded_lineage') not in (None, 'reference', 'embedded'):
        raise ValueError('Unsupported superseded_lineage: ' + str(contract.get('superseded_lineage')))
    from marketdata.services import vehicle_stock
    vehicle_stock.validate(contract.get(vehicle_stock.KEY), check_evidence=False)  # the evidence sha256 is checked when the contract is written (live.update)
    return contract


def _predecessor_index(contract, frame, predecessors):
    """The documented predecessors' stock rows (contract key vehicle_prior_year_stock), from the frame itself and from
    ``predecessors`` (a frame of other companies' rows), taken before any recipe."""
    from marketdata.services import vehicle_stock
    settings = contract.get(vehicle_stock.KEY)
    if not settings:
        return {}
    # the company's own oldest balance of the window, for the detector without the prior-year one, and its own prior-year balance, for the
    # zero of the prior-year one (decisions of 13/12/2026)
    index = _oldest_in_window_index(settings, frame)
    if not settings.get('successions'):
        return index
    wanted = vehicle_stock.predecessor_companies(settings, [e['company_id'] for e in settings['successions']])
    variables = vehicle_stock.needed_variables(settings)
    rows = []
    for f in [frame, predecessors]:
        if f is not None and f.height:
            rows += f.filter(pl.col('company_id').is_in(wanted) & pl.col('variable').is_in(variables)).to_dicts()
    return vehicle_stock.predecessor_index(settings, rows) | index


def _oldest_in_window_index(settings, frame):
    from marketdata.services import vehicle_stock
    if not (settings['detector'].get('oldest_in_window') or settings['detector'].get('zero_confirmed')) or frame is None or not frame.height:
        return {}
    if 'knowledge_date' not in frame.columns:
        raise ValueError(f'{vehicle_stock.KEY}: detector.oldest_in_window e detector.zero_confirmed precisam da coluna knowledge_date')
    columns = [c for c in KEYS + ['variable', 'value', 'value_decimal', 'knowledge_date', 'observation_document', 'consolidated'] if c in frame.columns]
    return vehicle_stock.oldest_in_window_index(settings, frame.filter(pl.col('variable') == settings['detector']['current']).select(columns).to_dicts())


def _vehicle_flow_keys(contract, frame):
    """The observations of the frame whose twelve-month flows still hold the shell (vehicle_stock.flow_keys)."""
    from marketdata.services import vehicle_stock
    settings = contract.get(vehicle_stock.KEY)
    if not settings or not settings.get('flows') or frame is None or not frame.height:
        return frozenset()
    detector = [settings['detector']['current'], settings['detector']['prior']]
    columns = [c for c in KEYS + ['variable', 'value', 'value_decimal', 'knowledge_date'] if c in frame.columns]
    return frozenset(vehicle_stock.flow_keys(settings, frame.filter(pl.col('variable').is_in(detector)).select(columns).to_dicts()))


LAST_RESORT = 'ebitda_last_resort'  # record the engine writes on every EBITDA cell (ResearchIndicators._disclosed_ebitda_last_resort)
LAST_RESORT_DISCLOSED, LAST_RESORT_CALCULATED, LAST_RESORT_ESTIMATED = 'divulgado', 'calculado', 'estimado'
DISCLOSED = '__disclosed_last_resort'  # working column of the identity check; never written


def _last_resort_record(row):
    """The engine's ebitda_last_resort record at the root of a row's lineage, or None."""
    text = row.get('calculation_json')
    if not text or LAST_RESORT not in text:
        return None
    record = json.loads(text).get(LAST_RESORT)
    return record if isinstance(record, dict) else None


def lineage_sha256(text):
    """Reference to a row's calculation lineage: sha256 of its calculation_json text
    (the same digest accepted quarters already store as lineage_sha256)."""
    return hashlib.sha256((text or '{}').encode()).hexdigest()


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


def inherit_late_availability(result, operands):
    """Outside the complete series mode, date a result by an operand only known after the observation's cutoff.

    That mode dates every result. The v17 integration contract is not in it, so its derived cells (equity_controlling, from
    equity_total) left without a date, and the next contract read the missing date as the observation's own: 26 cells of the v17 say
    they were known before their operand was filed. Only a late operand writes here, and a date never moves earlier: with every operand
    known at the cutoff, the result is the same as before."""
    cutoff = result.get('knowledge_date')
    dates = [r.get('result_available_from') for r in [*operands, result] if r.get('result_available_from')]
    if result.get('value') is not None and cutoff and dates and max(dates) > cutoff:
        result.update(result_available_from=max(dates), result_known_at_observation_cutoff=False)


def _recipes_for_key(key, group, changed, contract, complete_series, original_text=None, predecessors=None, flows=frozenset()):
    """Apply every recipe to one observation's rows; return its change records.

    ``original_text`` maps each variable to its calculation_json as this contract pass
    received it (before accepted quarters or any recipe), for reference-mode lineage.
    ``predecessors``: the documented predecessors' stock rows (``vehicle_stock.predecessor_index``)
    for the contract key ``vehicle_prior_year_stock``, applied before the recipes."""
    from marketdata.services import vehicle_stock
    vehicle, changes = vehicle_stock.before_recipes(key, group, changed, contract.get(vehicle_stock.KEY), predecessors or {},
                                                    {r['variable'] for r in contract.get('recipes', [])}, flows)
    reference = contract.get('lineage_mode') == 'reference'
    if reference:
        outputs = [r['variable'] for r in contract.get('recipes', [])]
        rewritten_later = [set(outputs[i + 1:]) for i in range(len(outputs))]
        superseded_by_reference = contract.get('superseded_lineage', 'reference') == 'reference'
    for position, rule in enumerate(contract.get('recipes', [])):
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
        # Disclosed EBITDA of last resort (dictionary key disclosed_ebitda_last_resort; researcher, 08/12/2026: calculated, disclosed, estimated).
        # The engine leaves the D&A empty where it put the disclosed value in the EBITDA cell, so this recipe would erase it: the cell is kept.
        last_resort = _last_resort_record(result)
        if last_resort is not None and last_resort.get('source') == LAST_RESORT_DISCLOSED:
            sibling = group.get(name.replace('_estimated', '')) if '_estimated' in name else None
            if (sibling is not None and (_last_resort_record(sibling) or {}).get('source') == LAST_RESORT_DISCLOSED) or (sibling is None and value is None):
                continue
        # Embedded mode copies the operands' and the superseded route's whole lineage text
        # into this result (escaped again at every level of nesting). Reference mode keeps a
        # sha256 instead, but only where that exact text is stored elsewhere: an operand's in
        # its own row of the same output, unless a later recipe of this pass rewrites that row;
        # the superseded route's in this pass's input, unless this pass already changed it
        # (accepted quarters, an earlier recipe) or the contract keeps it embedded because that
        # input is not retained. Otherwise the text is embedded, as in embedded mode.
        text = result.get('calculation_json')
        if (reference and superseded_by_reference and original_text is not None
                and name in original_text and text == original_text[name]):
            previous = {'value': result['value'], 'formula': result.get('formula'), 'calculation_json_sha256': lineage_sha256(text)}
        else:
            previous = {'value': result['value'], 'formula': result.get('formula'), 'calculation_json': text}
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
        else:
            inherit_late_availability(result, components)
        # Evidence follows the operands actually used; the discarded ratio
        # remains an alternative, not an input to the new result.
        fields = ['variable','value','value_decimal','formula','canonical_components','component_documents','evidence_class']
        if reference:
            selected = [{k:r.get(k) for k in fields} | (
                {'calculation_json': r.get('calculation_json')} if r['variable'] in rewritten_later[position]
                else {'calculation_json_sha256': lineage_sha256(r.get('calculation_json'))}) for r in components]
            result['calculation_json'] = json.dumps({'method': rule['formula'], 'operation': operation, 'contract': contract['version'],
                'lineage_mode': 'reference', 'selected_components': selected, 'superseded_recipe': previous}, ensure_ascii=False)
        else:
            result['calculation_json'] = json.dumps({'method': rule['formula'], 'operation': operation, 'contract': contract['version'],
                'selected_components': [{k:r.get(k) for k in fields+['calculation_json']} for r in components],
                'superseded_recipe': previous}, ensure_ascii=False)
        if last_resort is not None:
            # the record stays at the root of the lineage, where the panel reads the source of the cell (panel_release.last_resort_source)
            source = last_resort.get('source')
            if value is None:
                source = None
            elif '_estimated' in name:
                calculated = group.get(name.replace('_estimated', ''))
                same = calculated is not None and calculated['value'] is not None and calculated['value'] == float(value)
                source = ((_last_resort_record(calculated) or {}).get('source') or LAST_RESORT_CALCULATED) if same else LAST_RESORT_ESTIMATED
            elif operation == 'alias':
                source = (_last_resort_record(components[0]) or {}).get('source') or LAST_RESORT_CALCULATED
            elif source in (None, LAST_RESORT_DISCLOSED):
                source = LAST_RESORT_CALCULATED
            lineage = json.loads(result['calculation_json'])
            lineage[LAST_RESORT] = {**last_resort, 'source': source, 'engine_source': last_resort.get('engine_source', last_resort.get('source'))}
            result['calculation_json'] = json.dumps(lineage, ensure_ascii=False)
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
        if vehicle is not None:
            vehicle_stock.after_recipe(name, result, vehicle)
            if result['value'] is None and changes[-1]['value'] is not None:
                changes[-1]['value'] = None
                if previous['value'] is not None:
                    changed.add((*key, name))
    return changes


def _apply_contract_whole(frame, contract, predecessors=None):
    """Reference implementation: the whole frame as Python rows at once.

    Kept to verify ``apply_contract`` (same output, far higher peak memory).
    """
    contract = _load_contract(contract)
    vehicle_index = _predecessor_index(contract, frame, predecessors)
    vehicle_flows = _vehicle_flow_keys(contract, frame)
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
    from marketdata.services.accepted_quarters import apply_accepted_quarters, imply_first_quarters
    original_text = {key: {v: r.get('calculation_json') for v, r in group.items()} for key, group in index.items()}
    changes = apply_accepted_quarters(index, contract.get('accepted_quarters'))
    changed = {(r['company_id'], r['reference_date'], r['variable']) for r in changes}
    for key, group in index.items():
        # after every accepted quarter was read as it was observed, and before the recipes that depend on the cell
        implied = imply_first_quarters(*key, group, contract.get('accepted_quarters')) if contract.get('accepted_quarters') else []
        changed |= {(r['company_id'], r['reference_date'], r['variable']) for r in implied}
        changes += implied
        changes += _recipes_for_key(key, group, changed, contract, complete_series, original_text[key], vehicle_index, vehicle_flows)
    # Cross-row variables read the final (post-recipe, accepted-series) TTMs.
    from marketdata.services.panel_growth import apply_cross_row_ratios
    rows.extend(apply_cross_row_ratios(index, contract.get('cross_row_ratios')))
    index.clear()
    output = refresh_result_metadata(_frame_from_rows(rows))
    del rows
    validate_contract(output, contract)
    return output, pl.DataFrame(changes, infer_schema_length=None)


def _ipc(frame):
    buffer = io.BytesIO()
    frame.write_ipc(buffer, compression='zstd', compat_level=pl.CompatLevel.oldest())
    return buffer.getvalue()


def apply_contract(frame, contract, predecessors=None):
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
    from marketdata.services.panel_growth import _validate
    cross_rules = _validate(contract.get('cross_row_ratios'))
    if frame.height == 0 or any(rule.get('lag_quarters', 4) <= 0 for rule in cross_rules):
        return _apply_contract_whole(frame, contract, predecessors)  # nothing to split, or a lead needs a later observation first
    box = [frame]
    del frame
    segments, extra, changes = _contract_parts(box, contract, lambda f: f, predecessors)
    frames = segments + ([extra] if extra is not None else [])
    del segments, extra
    output = refresh_result_metadata(frames[0] if len(frames) == 1 else pl.concat(frames, how='diagonal_relaxed'))
    del frames
    validate_contract(output, contract)
    return output, pl.DataFrame(changes, infer_schema_length=None)


def apply_contract_to_parquet(frame, contract, path, rows=2048, live_bytes=512 * 2**20, buffer_bytes=256 * 2**20, predecessors=None):
    """``apply_contract`` written to ``path`` as it is produced, with bounded memory.

    Built segments stay as live frames up to ``live_bytes`` in total and are kept as
    compressed IPC bytes beyond that (only the largest companies reach it); the output
    schema is the diagonal-relaxed union of the segments' schemas (as ``pl.concat`` would
    build it); each segment is aligned to it when it differs, refreshed and written in
    input order, gathered into row groups of up to ``rows`` rows. Same rows, order, columns,
    dtypes and change records as ``apply_contract``; only the file's row grouping differs.
    Returns (rows, changes).
    """
    contract = _load_contract(contract)
    from marketdata.services.panel_growth import _validate
    cross_rules = _validate(contract.get('cross_row_ratios'))
    if frame.height == 0 or any(rule.get('lag_quarters', 4) <= 0 for rule in cross_rules):
        output, changes = _apply_contract_whole(frame, contract, predecessors)
        return _write_frames([output], path, rows, buffer_bytes), changes
    heads, held = [], [0]

    def stage(built):
        heads.append(built.head(0))
        size = built.estimated_size()
        if held[0] + size <= live_bytes:
            held[0] += size
            return built
        return _ipc(built)
    box = [frame]
    del frame
    segments, extra, changes = _contract_parts(box, contract, stage, predecessors)
    stored = segments + ([extra] if extra is not None else [])
    del segments, extra
    schema = (pl.concat(heads, how='diagonal_relaxed') if len(heads) > 1 else heads[0]).schema
    del heads
    light = []

    def aligned():
        for i in range(len(stored)):
            part = stored[i]; stored[i] = None
            if isinstance(part, bytes):
                part = pl.read_ipc(io.BytesIO(part))
            if part.schema != schema:
                missing = [pl.lit(None, dtype=dtype).alias(name) for name, dtype in schema.items() if name not in part.columns]
                part = part.with_columns(missing).select(list(schema)).cast(dict(schema))
            part = refresh_result_metadata(part)
            light.append(_identity_rows(part))
            yield part
    total = _write_frames(aligned(), path, rows, buffer_bytes)
    validate_contract(pl.concat(light), contract)
    return total, pl.DataFrame(changes, infer_schema_length=None)


def _write_frames(frames, path, rows=2048, buffer_bytes=256 * 2**20):
    """Write frames of one schema in row groups of up to ``rows`` rows. Small frames are
    gathered (up to ``rows`` rows or ``buffer_bytes``) so a file does not get one tiny row
    group per frame; at most one slice is converted to Arrow at a time."""
    import pyarrow.parquet as pq
    state = dict(writer=None, pending=[], rows=0, bytes=0)
    total, empty = 0, None

    def flush():
        pending = state['pending']
        if not pending:
            return
        block = pending[0] if len(pending) == 1 else pl.concat(pending, how='vertical')
        state.update(pending=[], rows=0, bytes=0)
        for start in range(0, block.height, rows):
            table = block.slice(start, rows).to_arrow(compat_level=pl.CompatLevel.oldest())
            if state['writer'] is None:
                state['writer'] = pq.ParquetWriter(path, table.schema, compression='zstd', data_page_size=1024 * 1024)
            state['writer'].write_table(table, row_group_size=rows)
    try:
        for part in frames:
            if empty is None:
                empty = part.head(0)
            total += part.height
            if not part.height:
                continue
            state['pending'].append(part)
            state['rows'] += part.height
            state['bytes'] += part.estimated_size()
            del part
            if state['rows'] >= rows or state['bytes'] >= buffer_bytes:
                flush()
        flush()
        if state['writer'] is None and empty is not None and empty.width:
            empty.write_parquet(path, compression='zstd')
    finally:
        if state['writer'] is not None:
            state['writer'].close()
    return total


def _contract_parts(box, contract, stage, predecessors=None):
    """Core of ``apply_contract``: the per-observation pass. ``box`` holds the input frame
    (popped here so the caller keeps no reference); ``stage`` turns each built segment frame
    into what is stored. Returns (segments in input order, cross-row extra or None, changes)."""
    frame = box.pop()
    vehicle_index = _predecessor_index(contract, frame, predecessors)
    vehicle_flows = _vehicle_flow_keys(contract, frame)
    from marketdata.services.accepted_quarters import accept_key, imply_first_quarters, validate_accepted_settings
    from marketdata.services.panel_growth import _validate, cross_row_for_key, prior_key
    flows = validate_accepted_settings(contract.get('accepted_quarters'))
    cross_rules = _validate(contract.get('cross_row_ratios'))
    series_settings, complete_series, digest = _series_settings(contract)
    if frame.select(KEYS + ['variable']).is_duplicated().any():
        raise ValueError('Duplicate analytical key')
    parts = {}
    if flows:
        quarterly = frame.filter(pl.col('variable').is_in(sorted({f['quarter'] for f in flows})))
        hashes = ([hashlib.sha256((text or '{}').encode()).hexdigest() for text in quarterly.get_column('calculation_json')]
                  if 'calculation_json' in quarterly.columns else None)
        # the superseded-version guard reads a quarter again by its own calculation: only the quarters of a listed document keep that text
        listed = set(((contract['accepted_quarters'].get('superseded_version_guard') or {}).get('reread_in_force') or {}).get('versions') or ())
        texts = quarterly.get_column('calculation_json').to_list() if listed and 'calculation_json' in quarterly.columns else None
        for i, r in enumerate(quarterly.drop('calculation_json', strict=False).to_dicts()):
            if complete_series:
                _complete_series_row(r, series_settings, digest)
            if hashes is not None:
                r['__lineage_sha256'] = hashes[i]
            if texts is not None and not listed.isdisjoint(r.get('component_documents') or ()):
                r['__calculation_json'] = texts[i]
            parts.setdefault((r['company_id'], r['reference_date']), {})[r['variable']] = r
        del quarterly, hashes, texts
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
        original_text = {v: r.get('calculation_json') for v, r in group.items()}  # references, no copies
        accepted[key] = (accept_key(company, end, group, lambda d, v: parts.get((company, d), {}).get(v),
                                    contract['accepted_quarters']) if flows else [])
        changed = {(r['company_id'], r['reference_date'], r['variable']) for r in accepted[key]}
        # the parts are a snapshot: the later observations still read this quarter as it was observed
        implied = imply_first_quarters(company, end, group, contract['accepted_quarters']) if flows else []
        changed |= {(r['company_id'], r['reference_date'], r['variable']) for r in implied}
        recipes[key] = implied + _recipes_for_key(key, group, changed, contract, complete_series, original_text, vehicle_index, vehicle_flows)
        del original_text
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
                segments[segment_ids[start]] = stage(_frame_from_rows(rows[start:j]))
                start = j
        del rows, group
    parts.clear(); final_numerators.clear()
    extra = [r for out in cross for r in out]
    changes = [c for key in sorted(accepted) for c in accepted[key]] + [c for key in first_seen for c in recipes[key]]
    return segments, (stage(_frame_from_rows(extra)) if extra else None), changes


def _without_last_resort(broken, name, terms, disclosed):
    """The rows that break an identity, without the disclosed EBITDA of last resort that explains itself (see ``validate_contract``)."""
    def marked(variable):
        return disclosed.filter(pl.col('variable') == variable).select(KEYS)
    own = broken.join(marked(name), on=KEYS, how='semi')
    sibling = name.replace('_estimated', '')
    if sibling != name:
        if sibling not in broken.columns:
            return broken
        explained = own.join(marked(sibling), on=KEYS, how='semi').filter(pl.col(name) == pl.col(sibling))
    else:
        explained = own.filter(pl.any_horizontal(pl.col(c).is_null() for c in terms))
    return broken.join(explained.select(KEYS), on=KEYS, how='anti')


def _identity_rows(frame):
    """The columns ``validate_contract`` reads: key, variable, value and, in ``DISCLOSED``, whether the cell is the disclosed EBITDA of last resort."""
    plain = frame.select(KEYS + ['variable', 'value'])
    if 'calculation_json' not in frame.columns:
        return plain.with_columns(pl.lit(False).alias(DISCLOSED))
    texts = frame.get_column('calculation_json').cast(pl.String)
    marked = texts.str.contains(LAST_RESORT, literal=True).fill_null(False).arg_true()
    flags = [False] * frame.height
    for i, text in zip(marked, texts.gather(marked)):
        flags[i] = (_last_resort_record({'calculation_json': text}) or {}).get('source') == LAST_RESORT_DISCLOSED
    return plain.with_columns(pl.Series(DISCLOSED, flags, dtype=pl.Boolean))


def validate_contract(frame, contract):
    """Fail closed on changed values, stale aliases or contradictory components.

    An EBITDA of last resort (``ebitda_last_resort.source`` = divulgado) is not a sum of components: the engine left the D&A empty because it
    could not choose it. Its identity accepts an empty component
    (the EBIT too, where there was none to compare), and only that: with every component filled the sum is still required. The
    estimated column takes the disclosed value ahead of its own D&A estimate, which stays filled, so there the cell must equal the calculated
    column's, itself disclosed."""
    if DISCLOSED not in frame.columns:
        frame = _identity_rows(frame)
    wide = frame.select(KEYS+['variable','value']).pivot(on='variable', index=KEYS, values='value')
    disclosed = frame.filter(pl.col(DISCLOSED)).select(KEYS + ['variable'])
    for rule in contract.get('identities', []):
        name = rule['variable']
        terms = rule['components']; weights = rule.get('weights', [1]*len(terms))
        expected = sum((pl.col(c)*w for c,w in zip(terms,weights)), pl.lit(0.0))
        target = pl.col(name)
        valid = pl.all_horizontal(pl.col(c).is_not_null() for c in terms)
        mismatch = valid & target.is_not_null() & ((target-expected).abs() > float(rule.get('tolerance', '.01')))
        if rule.get('require_components', True):mismatch |= target.is_not_null() & ~valid
        if rule.get('require_available', False):mismatch |= valid & target.is_null()
        broken = wide.filter(mismatch)
        if broken.height:
            broken = _without_last_resort(broken, name, terms, disclosed)
        if broken.height:
            raise ValueError('Analytical identity violated: '+name)
    return True
