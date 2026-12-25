"""One route for the four twelve-month profit flows of an observation (A3 of the stress battery of 08/12/2026).

Net income must equal profit before tax + income tax + discontinued operations. Each quarter closes, but the engine chooses the
twelve-month route of each variable on its own: the twelve months reported (R), the accumulated route, prior annual + current year to
date - prior year to date (A), the sum of the four quarters at the current cutoff (Q), and, where the engine left the cell empty, the sum
of the quarters accepted at their own cutoffs (S, accepted_quarters). When the four come from routes that read different versions of a
document the sum stops closing (Estrela 1T22: net income and profit before tax by A, income tax by S, where the 3Q21 ITR, version 2,
carries the tax only in its nine-month column, so the published tax TTM was +22.7 million and the accumulated one -4.7 million).

The researcher's rule (08/12/2026, card), equal for every company, applied after the accepted quarters and before the recipes:
- when the four values of an observation do not close (difference above ``tolerance_units`` and above ``tolerance_relative`` of the
  largest absolute term), the four take the first route, in ``routes`` order (R, A, Q, S), that has a valid value for each of them and
  closes the identity with them;
- a route is valid for a variable when its engine candidate has a value and no reason (R, A, Q) or its accepted-quarter candidate has no
  blocker (S); a variable whose discontinued value is empty everywhere counts as zero;
- a variable that changes route takes the documents and metadata of a sibling of the family already on that route (same route, same
  window and cutoff, same statements); a route no member is on has no recorded documents and is skipped ("valor sem documento não entra");
- without such a route the four are NA with the cause ``profit_identity_routes_disagree``, and so is ``followers`` (net income of the
  owners), which shares the route of net income; the recipes then leave ROA, ROE, net margin and the tax rate NA by their missing component.

Off when the accepted-quarter settings have no ``profit_identity_family`` key, so earlier contracts give the same output.
"""
from decimal import Decimal
import json

KEY = 'profit_identity_family'
CAUSE = 'profit_identity_routes_disagree'
WARNING = 'profit_identity_common_route'
ROUTE_NAMES = {'R': 'reported_exact_twelve_months', 'A': 'prior_annual_plus_current_ytd_minus_prior_ytd',
               'Q': 'sum_four_consecutive_quarters_at_current_cutoff', 'S': 'sum_four_accepted_observation_quarters'}
ENGINE_KEYS = {'R': 'reported_route', 'A': 'accumulated_route', 'Q': 'quarter_sum_route'}
DEFAULT = {'terms': ['net_income_total_ttm', 'profit_before_tax_ttm', 'income_tax_ttm', 'discontinued_profit_ttm'],
           'followers': ['net_income_owners_ttm'], 'routes': ['R', 'A', 'Q', 'S'], 'tolerance_units': 4000, 'tolerance_relative': 0.005}
# a value of the accumulated route written by the accepted-quarter pass (conflict rule of 08/12/2026, presentation break of 29/11/2026, accumulated
# route where the quarter sums read a row contradicted by its own document of 09/12/2026)
ACCUMULATED_FORMULAS = ('accumulated_route_preferred_over_disagreeing_quarter_sum', 'accumulated_route_across_presentation_break',
                        'accumulated_route_where_quarter_sums_read_contradicted_row')
# metadata a changed variable copies from its sibling on the chosen route
COPIED = ('component_documents', 'evidence_class', 'hypothesis_dependent', 'hypotheses_json', 'pending_checks', 'result_available_from',
          'result_known_at_observation_cutoff', 'accepted_series_source_scopes', 'unit')


def validate(settings):
    """The settings with defaults, or None when absent. Raises on a malformed rule."""
    if not settings:
        return None
    if not isinstance(settings, dict) or not settings.get('version'):
        raise ValueError(KEY + ' requires a version')
    out = {**DEFAULT, **settings}
    if len(out['terms']) != 4 or len(set(out['terms'])) != 4:
        raise ValueError(KEY + ': terms are net income, profit before tax, income tax and discontinued operations')
    if not out['routes'] or set(out['routes']) - set(ROUTE_NAMES) or len(set(out['routes'])) != len(out['routes']):
        raise ValueError(KEY + ': routes among ' + ', '.join(ROUTE_NAMES))
    if float(out['tolerance_units']) < 0 or not 0 <= float(out['tolerance_relative']) < 1:
        raise ValueError(KEY + ': invalid tolerance')
    return out


def _decimal(row):
    if row is None or row.get('value') is None:
        return None
    return Decimal(str(row['value_decimal'] if row.get('value_decimal') is not None else row['value']))


def closes(values, settings):
    """Whether net income = profit before tax + income tax + discontinued (None counts as zero) within the tolerance."""
    ni, pbt, tax, disc = values
    disc = disc if disc is not None else Decimal(0)
    difference = abs(ni - pbt - tax - disc)
    largest = max(abs(v) for v in (ni, pbt, tax, disc))
    return difference <= Decimal(str(settings['tolerance_units'])) or difference <= Decimal(str(settings['tolerance_relative'])) * largest


def _calculation(row):
    return json.loads(row.get('calculation_json') or '{}')


def current_route(row, end):
    """R, A, Q or S: the route the value of ``row`` came from; None for any other (a value a person proved, a break route)."""
    from marketdata.services.accepted_quarters import OVERRIDE_SUM, PROVEN_ROUTE, _ttm_selection
    if row.get('formula') == PROVEN_ROUTE or (row.get('formula') == ROUTE_NAMES['S'] and OVERRIDE_SUM in (row.get('calculation_warnings') or [])):
        return None  # the cell keeps the engine's selection underneath, but its value is the one a person read in the documents
    if row.get('formula') == ROUTE_NAMES['S']:
        return 'S'
    if row.get('formula') in ACCUMULATED_FORMULAS:
        return 'A'
    selection = _ttm_selection(_calculation(row), end)
    names = {v: k for k, v in ROUTE_NAMES.items()}
    if selection and row.get('value') is not None:
        return names.get(selection.get('selected_route'))
    return None


def candidates(row, end):
    """{route: (value, canonical_components)} of the valid candidates of one TTM cell."""
    from marketdata.services.accepted_quarters import _ttm_selection
    out = {}
    calculation = _calculation(row)
    selection = _ttm_selection(calculation, end)
    for route, key in ENGINE_KEYS.items():
        cell = (selection or {}).get(key)
        if isinstance(cell, dict) and cell.get('value') is not None and not cell.get('reasons'):
            value = Decimal(str(cell['value']))
            if value.is_finite():
                out[route] = (value, sorted(cell.get('origins') or []))
    accepted = calculation.get('accepted_quarters_candidate')
    if (isinstance(accepted, dict) and accepted.get('value_decimal') is not None and not accepted.get('blockers')
            and accepted.get('decision') != 'route_conflict_accumulated_route'):  # the sum gave way to the accumulated route
        out['S'] = (Decimal(accepted['value_decimal']), sorted({x for p in accepted.get('components') or [] for x in p.get('canonical_components') or []}))
    if row.get('formula') == ROUTE_NAMES['S'] and row.get('value') is not None:
        out['S'] = (_decimal(row), sorted(row.get('canonical_components') or []))
    if by_next_document(row):
        out.pop('A', None)  # the accumulated route a later document contradicted (decision of 13/12/2026) is not a candidate of the cell
    return out


def by_next_document(row):
    """The cell the later document gave to the sum of the accepted quarters (route conflict in the restated view, decision of 13/12/2026)."""
    from marketdata.services.accepted_quarters import NEXT_DOCUMENT_SUM
    return (row.get('value') is not None and row.get('formula') == ROUTE_NAMES['S']
            and NEXT_DOCUMENT_SUM in (row.get('calculation_warnings') or []))


def _note(row, info):
    calculation = _calculation(row)
    calculation[KEY] = info
    row['calculation_json'] = json.dumps(calculation, ensure_ascii=False)


def apply(company, end, group, settings, contract_version):
    """The rule on one observation's rows (``group``: variable -> row, changed in place); returns the change records."""
    settings = validate(settings)
    if not settings:
        return []
    terms = [group.get(t) for t in settings['terms']]
    if any(r is None for r in terms):
        raise ValueError(KEY + ': term absent from schema: ' + ', '.join(t for t, r in zip(settings['terms'], terms) if r is None))
    values = [_decimal(r) for r in terms]
    if any(v is None for v in values[:3]) or closes(values, settings):
        return []
    routes = {t: current_route(r, end) for t, r in zip(settings['terms'], terms)}
    options = {t: candidates(r, end) for t, r in zip(settings['terms'], terms)}
    disc_name = settings['terms'][3]
    disc_absent = values[3] is None and not options[disc_name]
    followers = [group[f] for f in settings['followers'] if f in group]
    tried = []
    chosen = None
    for route in settings['routes']:
        names = settings['terms'][:3] if disc_absent else settings['terms']
        if any(route not in options[t] for t in names):
            tried.append({'route': route, 'outcome': 'not_valid_for_every_term'})
            continue
        new = [options[t][route][0] if t in names else None for t in settings['terms']]
        if not closes(new, settings):
            tried.append({'route': route, 'outcome': 'does_not_close', 'values': [str(v) if v is not None else None for v in new]})
            continue
        donors = [r for t, r in zip(settings['terms'], terms) if routes[t] == route]
        if not donors:
            tried.append({'route': route, 'outcome': 'no_member_on_route_documents_unknown'})
            continue
        chosen = (route, new, donors[0])
        break
    changes = []
    info = {'version': settings['version'], 'previous_values': [str(v) if v is not None else None for v in values],
            'previous_routes': [routes[t] for t in settings['terms']], 'tried': tried}

    def record(row, previous):
        changes.append({'company_id': company, 'reference_date': end, 'variable': row['variable'], 'previous_value': previous,
                        'value': row['value'], 'contract_version': contract_version})

    if chosen is None:
        info['decision'] = 'routes_disagree_na'
        for row in terms + followers:
            previous = row.get('value')
            row.update(value=None, value_decimal=None, status='unavailable', reasons=sorted(set(row.get('reasons') or []) | {CAUSE}))
            _note(row, info)
            record(row, previous)
        return changes
    route, new, donor = chosen
    info.update(decision='common_route', route=route)
    for name, row, value in zip(settings['terms'], terms, new):
        if value is None or _decimal(row) == value:  # same number: nothing the identity or a reader can tell apart
            continue
        previous = row.get('value')
        _switch(row, value, options[name][route][1], route, donor, info)
        record(row, previous)
    for row in followers:
        own = candidates(row, end).get(route)
        if current_route(row, end) == route:
            continue
        previous = row.get('value')
        if own is None:
            row.update(value=None, value_decimal=None, status='unavailable', reasons=sorted(set(row.get('reasons') or []) | {CAUSE}))
            _note(row, {**info, 'follower': 'no_valid_candidate_on_route'})
        else:
            _switch(row, own[0], own[1], route, donor, info)
        record(row, previous)
    return changes


def _switch(row, value, origins, route, donor, info):
    # the engine's routes of a cell completed at a later cutoff (deferred_knowledge) read a document filed then: the donor's date does not cover it
    own = row.get('result_available_from') if route != 'S' and row.get('formula') != ROUTE_NAMES['S'] else None
    row.update(value=float(value), value_decimal=str(value), reasons=[], status='available', formula=ROUTE_NAMES[route],
               calculation_route=ROUTE_NAMES[route], canonical_components=origins)
    for field in COPIED:
        if field in donor:
            row[field] = donor[field]
    if own and own > (row.get('result_available_from') or row.get('knowledge_date') or ''):
        row.update(result_available_from=own, result_known_at_observation_cutoff=own <= (row.get('knowledge_date') or ''))
    row['calculation_warnings'] = sorted(set(row.get('calculation_warnings') or []) | {WARNING})
    _note(row, info)
