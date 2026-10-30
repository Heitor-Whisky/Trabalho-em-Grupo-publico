"""Documented rounding bounds; scale alone never establishes a quantum."""
from decimal import Decimal


def configured_comparison_bound(cells, evidence, cutoff, rows=(), settings=None, ordered=False):
    """Opt-in research allowance, distinct from documented printing precision.

    One comparison receives at most N units of its coarsest source scale, not
    N per operand. Source values remain unchanged. This convention cannot waive
    dimensions, missing components, quality restrictions or late publication.
    """
    bound, reason, sources = comparison_bound(cells, evidence, cutoff, ordered=ordered)
    policy = settings or {}
    if not policy:
        return bound, reason, sources
    units = Decimal(str(policy.get('source_units', 0)))
    if (policy.get('mode') != 'source_scale_absolute' or not policy.get('version')
            or not units.is_finite() or not 0 <= units <= 4):
        raise ValueError('Invalid source-scale allowance: explicit version and 0..4 units required')
    origins = set().union(*(set(c.origins) for c in cells))
    if not origins or any(c.value is None or getattr(c, 'reasons', set()) for c in cells):
        return bound, reason, sources
    selected = ({o: rows[o] for o in origins if o in rows} if isinstance(rows, dict)
                else {r['canonical_id']: r for r in rows if r['canonical_id'] in origins})
    if set(selected) != origins:
        return bound, reason, sources
    scales = {'UNIDADE': Decimal(1), 'MIL': Decimal(1000), 'MILHAO': Decimal(1000000)}
    factors = []
    for origin, row in selected.items():
        if (not cutoff or not row.get('filing_date') or row['filing_date'] > cutoff
                or row.get('currency') not in {'REAL', 'BRL'}
                or row.get('quality_status') != 'available'):
            return bound, reason, sources
        # use_analytical_scale (v17): the scale after the control rules, which is the source's print scale when a rule corrected it.
        factor = scales.get((row.get('analytical_scale') or row.get('scale')) if policy.get('use_analytical_scale') else row.get('scale'))
        # A documental display-scale override must itself be dated and sourced;
        # quantum alone is not automatically a display unit.
        ev = evidence.get(origin, {})
        if (ev.get('display_unit_brl') is not None and ev.get('source_sha256')
                and ev.get('source_url') and ev.get('available_date')
                and ev['available_date'] <= cutoff):
            factor = Decimal(str(ev['display_unit_brl']))
        if factor is None or not factor.is_finite() or factor <= 0:
            return bound, reason, sources
        factors.append(factor)
    currencies = {r['currency'] for r in selected.values()}
    scopes = {(r['company_id'], r['consolidated']) for r in selected.values()}
    if len(scopes) != 1 or not currencies.issubset({'REAL', 'BRL'}):
        return bound, reason, sources
    allowance = units * max(factors)
    if bound is None or allowance > bound:
        return allowance, 'research_source_scale_allowance:' + policy['version'], sorted(set(sources))
    return bound, reason, sources


def _linear_report_groups(node):
    """Selected linear source measurements, including repeated operands.

    Rejected alternatives and zero-weight controls are not measurements of the
    value. None means the route is unsupported, not a zero uncertainty bound.
    """
    if not isinstance(node,dict):return None
    if 'selected_route' in node:
        key={'reported_exact_twelve_months':'reported_route',
             'sum_four_consecutive_quarters_at_current_cutoff':'quarter_sum_route',
             'prior_annual_plus_current_ytd_minus_prior_ytd':'accumulated_route'}.get(node['selected_route'])
        return _linear_report_groups(node.get(key,{}).get('calculation')) if key else None
    if 'rejected_derivation' in node:return _linear_report_groups(node.get('reported'))
    if node.get('equivalent_candidates'):return [(set(node['equivalent_candidates']),Decimal(1))]
    if 'inputs' in node and 'weights' in node:
        groups=[]
        for child,weight in zip(node['inputs'],node['weights']):
            weight=Decimal(str(weight))
            if not weight:continue
            found=_linear_report_groups(child)
            if found is None:return None
            groups.extend((ids,w*weight) for ids,w in found)
        return groups or None
    return None


def _derived_linear_bound(cell,evidence,cutoff):
    groups=_linear_report_groups(getattr(cell,'calculation',None))
    if not groups or len(groups)<=1:return None
    # Algebraic cancellation cannot manufacture documentary evidence. Validate
    # presence and timing before removing repeated signed measurements.
    for ids,_ in groups:
        if not ids:return None
        for origin in ids:
            e=evidence.get(origin)
            if not e or not e.get('source_sha256') or not e.get('source_url') or not e.get('available_date') or e['available_date']>cutoff:return None
    from math import gcd
    def lattice(quanta):
        exponent=min(q.as_tuple().exponent for q in quanta)
        unit=Decimal(10)**exponent
        result=0
        for q in quanta:result=gcd(result,int(q/unit))
        return Decimal(result)*unit
    # Repeated occurrences of the same measurement are correlated. Cancel
    # algebraic repetitions before propagating their documented uncertainty.
    merged={}
    for ids,weight in groups:
        key=frozenset(ids);merged[key]=merged.get(key,Decimal(0))+weight
    bound=Decimal(0);sources=[];grids=[]
    for ids,weight in merged.items():
        if not weight:continue
        if not weight.is_finite():return None
        entries=[evidence.get(i) for i in ids]
        if not entries or any(not e for e in entries):return None
        measurements=set()
        for e in entries:
            if (e.get('rounding') not in {'nearest','sum_of_rounded_components'} or not e.get('source_sha256') or not e.get('source_url')
                or not e.get('available_date') or e['available_date']>cutoff):return None
            q=Decimal(str(e['quantum_brl']))
            if not q.is_finite() or q<=0:return None
            source_value=e.get('source_value_brl')
            if source_value is not None:
                source_value=Decimal(str(source_value))
                if not source_value.is_finite() or source_value%q:return None
            error=q/2;grid=q
            if e['rounding']=='sum_of_rounded_components':
                parts=e.get('rounding_components',[])
                if not parts or len({p.get('canonical_id') for p in parts})!=len(parts) or any(not p.get('canonical_id') for p in parts):return None
                error=Decimal(0);total=Decimal(0);part_grids=[]
                for part in parts:
                    pq=Decimal(str(part['quantum_brl']));pv=Decimal(str(part['value']));w=Decimal(str(part['weight']))
                    if not pq.is_finite() or pq<=0 or not pv.is_finite() or w not in (Decimal(1),Decimal(-1)) or pv%pq:return None
                    error+=abs(w)*pq/2;total+=w*pv;part_grids.append(pq)
                if source_value is not None and total!=source_value:return None
                grid=lattice(part_grids)
            measurements.add((error,grid));sources.append(e['source_sha256'])
        if len(measurements)!=1:return None
        error,grid=next(iter(measurements));bound+=abs(weight)*error;grids.append(abs(weight)*grid)
    # A sum of thousands and millions need not be a multiple of a million.
    # Validate its combined precision grid, not each operand's coarser quantum.
    if cell.value is None or (grids and cell.value%lattice(grids)) or (not grids and cell.value!=0):return None
    return bound,sources


def comparison_bound(cells, evidence, cutoff, ordered=False):
    """Triangle bound for reported - current YTD + preceding YTD.

    Evidence is keyed by canonical row ID, hence version-specific. Each quantum
    is in analytical BRL, round-to-nearest, backed by a source and available at
    the cutoff. Equivalent duplicated origins are not added multiple times.
    """
    bounds, sources = [], []
    for cell in cells:
        # A sum/difference of several printed amounts is not one rounded
        # measurement. Propagate documented operand precision through the
        # selected linear route; never infer precision from MIL alone.
        linear=_derived_linear_bound(cell,evidence,cutoff)
        if linear is not None:
            bounds.append(linear[0]);sources.extend(linear[1]);continue
        # ordered (v12, deterministic_basis): the first failing origin, hence the reason text, must not follow the hash order
        entries = [evidence.get(origin) for origin in (sorted(cell.origins) if ordered else cell.origins)]
        if not entries or any(not e for e in entries):
            return None, 'precision_not_documented', []
        quanta = set()
        for e in entries:
            if e.get('rounding') not in {'nearest', 'sum_of_rounded_components'} or not e.get('source_sha256') or not e.get('source_url'):
                return None, 'precision_evidence_incomplete', []
            if not e.get('available_date') or e['available_date'] > cutoff:
                return None, 'precision_evidence_after_cutoff', []
            if e['rounding'] == 'sum_of_rounded_components':
                parts = e.get('rounding_components', [])
                if not parts or len({p.get('canonical_id') for p in parts}) != len(parts) or any(
                        not p.get('canonical_id') for p in parts):
                    return None, 'precision_composition_incomplete', []
                q = Decimal(0); total = Decimal(0)
                for part in parts:
                    pq = Decimal(str(part['quantum_brl'])); pv = Decimal(str(part['value']))
                    weight = Decimal(str(part['weight']))
                    if (not pq.is_finite() or pq <= 0 or not pv.is_finite() or
                            weight not in (Decimal(1), Decimal(-1)) or pv % pq):
                        return None, 'precision_composition_invalid', []
                    q += pq * abs(weight); total += pv * weight
                if total != cell.value:
                    return None, 'precision_composition_does_not_reconcile', []
            else:
                q = Decimal(str(e['quantum_brl']))
                if not q.is_finite() or q <= 0 or cell.value is None or cell.value % q:
                    return None, 'value_incompatible_with_precision', []
            quanta.add(q)
            sources.append(e['source_sha256'])
        if len(quanta) != 1:
            return None, 'ambiguous_precision', []
        bounds.append(next(iter(quanta))/2)
    return sum(bounds, Decimal(0)), 'documented_component_rounding_bound', sorted(set(sources))


def select_structured_corroborated_by_annex(rows, evidence, cutoff):
    """Prefer an unchanged structured value only after bounded exact-row agreement.

    All alternative originals are retained by the caller. This is not a general
    rounding repair or a choice between inconsistent structured source values.
    """
    from types import SimpleNamespace
    from marketdata.analytics.normalized_dimensions import comparison_scale, normalize_dimension_rows
    rows = normalize_dimension_rows(rows)
    structured=[r for r in rows if r.get('source_kind')!='reviewed_documentary_reported']
    supplements=[r for r in rows if r.get('source_kind')=='reviewed_documentary_reported']
    fields=('company_id','document_key','statement_type','account_code','account_name',
            'consolidated','currency','start_date','end_date','equity_column')
    dimensions={tuple(r.get(k) or '' for k in fields)+(comparison_scale(r),) for r in rows}
    if (not structured or not supplements or len(dimensions)!=1
        or any(r.get('quality_status')!='available' or r.get('analytic_value') is None for r in rows)
        or len({r['analytic_value'] for r in structured})!=1):return None,None
    anchor=SimpleNamespace(value=structured[0]['analytic_value'],origins={r['canonical_id'] for r in structured})
    checks=[]
    for row in supplements:
        other=SimpleNamespace(value=row['analytic_value'],origins={row['canonical_id']})
        bound,why,sources=comparison_bound([anchor,other],evidence,cutoff)
        delta=other.value-anchor.value
        checks.append({'origin':row['canonical_id'],'value':str(other.value),'difference':str(delta),
            'bound':str(bound) if bound is not None else None,'reason':why,'sources':sources,
            'accepted':bound is not None and abs(delta)<=bound})
    if not all(c['accepted'] for c in checks):return None,checks
    return structured,{'selection':'structured_value_with_documented_rounding_corroboration',
                       'alternatives':checks,'no_average_or_value_correction':True}
