"""One twelve-month route for the whole income statement of an observation (researcher's decisions of 08/12/2026).

The twelve-month value (TTM) of each income statement account can come from four routes: the twelve months reported in the document (R),
the sum of the four quarters at the current cutoff (Q), the accumulated route, prior annual + current year to date - prior year to date
(A), and, where the engine left the cell empty, the sum of the quarters accepted at their own cutoffs (S). Each account chose its route on
its own, so in one row revenue could come from Q and net income from S: the margin mixed two arithmetics and net income could stop
closing with profit before tax and income tax (A3 of the stress battery of 08/12/2026).

The rule, equal for every company, applied after the accepted quarters and before the recipes, on every observation:
- ``accounts`` (revenue, EBIT, profit before tax, income tax, net income) take the first route, in ``routes`` order (the engine's: R, Q,
  A, S), that is valid for every account that has a valid route at all;
- a route is valid for an account when its engine candidate has a value and no reason (R, Q, A) or its accepted-quarter candidate has no
  blocker (S) (``profit_identity.candidates``);
- a value the presentation-break rule or the conflict rule put on the accumulated route stays there, marked
  ``dre_single_route_exception_accumulated_route_by_rule``, and does not restrict the choice of the other accounts: the break touches that
  account only, and on the rodada4 trail taking the whole row to the accumulated route changed net income in 70 of 151 rows (004448
  2025-06: -4.33 billion, which the documents support, to -0.42 billion);
- a value the later document gave to the sum of the accepted quarters (route conflict in the restated view, decision of 13/12/2026) stays on
  S, marked ``dre_single_route_exception_quarter_sum_by_next_document``, does not restrict the others, and its followers go to S with it;
- an account with a value from one of the four routes and no valid candidate on any of them does not restrict the choice and is alone NA,
  with the cause ``dre_account_without_valid_route``;
- ``companions`` (discontinued operations) restrict the choice only when they have a valid route (empty everywhere counts as zero);
- when net income, profit before tax and income tax are all on the route, they must close the identity net income = profit before tax +
  income tax + discontinued (tolerance of the profit identity rule); a route that does not close is not taken;
- an account that changes to R, Q or A takes the documents and metadata of a sibling already on that route; such a route no member is on
  has no recorded documents and is skipped ("valor sem documento não entra"); an account that changes to S takes the documents of its own
  accepted quarters, so S needs no sibling; an account already on the chosen route keeps its published value;
- without such a route, the accounts and companions with a value are NA with the cause ``dre_routes_without_common_route``;
- ``followers`` (``{follower: leader}``: net income of the owners follows total net income, and the round-7 copies of revenue and EBIT
  follow revenue and EBIT) are always on the leader's route; without a
  valid value on it, or when the leader is NA, they are NA with the cause ``dre_follower_without_value_on_leader_route``;
- a cell a person left empty after reading its documents (or whose proven value is not known yet at the cutoff) stays empty and does not restrict:
  the routes it would take are the ones the reading contradicted (003182 in 2013-09 and 2014-03, found on 25/12/2026);
- with the optional key ``agreement`` ({version, tolerance_units, tolerance_relative}), two cells the rules above empty keep their number, marked
  ``dre_single_route_kept_by_agreement``, because the routes give the same number and mixing them mixes nothing:
  a follower without a valid value on the leader's route takes its own on another route where the leader's candidate equals the leader's
  published value (only the route it is already on, or S, whose documents are its own); and, without a common route, an account whose
  accumulated candidate equals every other valid one (at least one of R, Q or S) stays as published, the three profit lines only when they
  close the identity together;
- the optional ``owner_split`` of the agreement ({company: {corrected, undivided}}, the first 20 characters of the canonical ids of the owners'
  lines) keeps out a follower whose route reads both a window with the corrected split of the profit and one where the published line gives the
  owners the whole profit and the individual statement of the same document gives another number: the total agrees on both routes, the split
  does not (review of PR 247, 021636 in 2013-09);
- a value that came from none of the four routes (a value a person proved from the documents) is left as it is and does not restrict.

Operating cash flow is not part of the rule. With this key the accepted-quarter pass does not run ``profit_identity_family``: the rule
above contains it. Off when the accepted-quarter settings have no ``dre_single_route`` key, so earlier contracts give the same output.
"""
from decimal import Decimal
import json

from marketdata.services import profit_identity

KEY = 'dre_single_route'
CAUSE_NO_ROUTE = 'dre_routes_without_common_route'
CAUSE_EMPTY = 'dre_account_without_valid_route'
CAUSE_FOLLOWER = 'dre_follower_without_value_on_leader_route'
CAUSES = (CAUSE_NO_ROUTE, CAUSE_EMPTY, CAUSE_FOLLOWER)
WARNING = 'dre_single_route_changed_route'
EXCEPTION = 'dre_single_route_exception_accumulated_route_by_rule'
# the cell the later document gave to the sum of the accepted quarters (decision of 13/12/2026; review of PR 91, A1) stays on it, like the
# accumulated route by rule: it does not restrict the other accounts, and its followers go with it to S
EXCEPTION_SUM = 'dre_single_route_exception_quarter_sum_by_next_document'
KEPT = 'dre_single_route_kept_by_agreement'
ID = 20  # characters of the canonical id in owner_split, as in the rule ids
PERSON_EMPTY = {'accepted_quarters_presentation_break_route_contradicted_by_documents', 'accepted_quarters_presentation_break_proof_filed_after_cutoff'}
DEFAULT = {'accounts': ['revenue_ttm', 'ebit_ttm', 'profit_before_tax_ttm', 'income_tax_ttm', 'net_income_total_ttm'],
           'companions': ['discontinued_profit_ttm'], 'followers': {'net_income_owners_ttm': 'net_income_total_ttm', 'round7__revenue_ttm': 'revenue_ttm', 'round7__ebit_ttm': 'ebit_ttm'},
           'identity': ['net_income_total_ttm', 'profit_before_tax_ttm', 'income_tax_ttm', 'discontinued_profit_ttm'],
           'routes': ['R', 'Q', 'A', 'S'], 'tolerance_units': 4000, 'tolerance_relative': 0.005}


def validate(settings):
    """The settings with defaults, or None when absent. Raises on a malformed rule."""
    if not settings:
        return None
    if not isinstance(settings, dict) or not settings.get('version'):
        raise ValueError(KEY + ' requires a version')
    out = {**DEFAULT, **settings}
    names = list(out['accounts']) + list(out['companions'])
    if not out['accounts'] or len(set(names)) != len(names) or not all(isinstance(n, str) for n in names):
        raise ValueError(KEY + ': accounts and companions are distinct variable names')
    if not isinstance(out['followers'], dict) or set(out['followers']) & set(names) or set(out['followers'].values()) - set(out['accounts']):
        raise ValueError(KEY + ': followers map a variable outside the accounts to one of the accounts')
    if not out['routes'] or set(out['routes']) - set(profit_identity.ROUTE_NAMES) or len(set(out['routes'])) != len(out['routes']):
        raise ValueError(KEY + ': routes among ' + ', '.join(profit_identity.ROUTE_NAMES))
    if len(out['identity']) != 4 or set(out['identity'][:3]) - set(out['accounts']) or out['identity'][3] not in names:
        raise ValueError(KEY + ': identity is net income, profit before tax, income tax (accounts) and discontinued operations')
    if float(out['tolerance_units']) < 0 or not 0 <= float(out['tolerance_relative']) < 1:
        raise ValueError(KEY + ': invalid tolerance')
    agreement = out.get('agreement')
    if agreement is not None:
        if not isinstance(agreement, dict) or set(agreement) - {'owner_split'} != {'version', 'tolerance_units', 'tolerance_relative'} or not agreement['version']:
            raise ValueError(KEY + ': agreement takes version, tolerance_units, tolerance_relative and, optionally, owner_split')
        for windows in agreement.get('owner_split', {}).values():
            if set(windows) != {'corrected', 'undivided'} or any(len(i) != ID for lines in windows.values() for i in lines):
                raise ValueError(KEY + f': owner_split takes, by company, the {ID} first characters of the ids of the corrected and undivided lines')
        if float(agreement['tolerance_units']) < 0 or not 0 <= float(agreement['tolerance_relative']) < 1:
            raise ValueError(KEY + ': invalid tolerance of the agreement')
    return out


def _agree(a, b, agreement):
    """Whether two routes gave the same number, within the tolerance of the agreement."""
    difference = abs(a - b)
    return (difference <= Decimal(str(agreement['tolerance_units']))
            or difference <= Decimal(str(agreement['tolerance_relative'])) * max(abs(a), abs(b)))


def _own_routes_agree(row, route, options, agreement):
    """Whether the accumulated candidate and every other valid candidate of the account equal its published value."""
    if route is None or 'A' not in options or len(options) < 2:
        return False
    published = profit_identity._decimal(row)
    return published is not None and all(_agree(value, published, agreement) for value, _ in options.values())


def _keep(row, info):
    row['calculation_warnings'] = sorted(set(row.get('calculation_warnings') or []) | {KEPT})
    calculation = profit_identity._calculation(row)
    calculation[KEY] = info
    row['calculation_json'] = json.dumps(calculation, ensure_ascii=False)


def _candidates(row, end):
    return profit_identity.candidates(row, end)


def _empty(row, cause, info):
    row.update(value=None, value_decimal=None, status='unavailable', reasons=sorted(set(row.get('reasons') or []) | {cause}))
    calculation = profit_identity._calculation(row)
    calculation[KEY] = info
    row['calculation_json'] = json.dumps(calculation, ensure_ascii=False)


def _switch(row, value, origins, route, donor, info):
    kept = profit_identity._calculation(row).get(profit_identity.KEY)
    profit_identity._switch(row, value, origins, route, donor or {}, info)
    calculation = profit_identity._calculation(row)
    calculation[KEY] = calculation.pop(profit_identity.KEY)
    if kept is not None:
        calculation[profit_identity.KEY] = kept
    row['calculation_json'] = json.dumps(calculation, ensure_ascii=False)
    row['calculation_warnings'] = sorted((set(row.get('calculation_warnings') or []) - {profit_identity.WARNING}) | {WARNING})
    if route == 'S':
        _accepted_metadata(row, calculation)


def _accepted_metadata(row, calculation):
    """The documents and the evidence of the cell's own accepted quarters, as the accepted-quarter pass writes them when it selects the sum."""
    candidate = calculation.get('accepted_quarters_candidate') or {}
    parts = candidate.get('components') or []
    if not parts:
        return  # a cell already published on S is never switched; without components the sibling's metadata stays
    row.update(evidence_class='accepted_vintages_continuity_hypothesis', hypothesis_dependent=True,
               component_documents=sorted({x for p in parts for x in p.get('component_documents') or []}))
    cutoff = candidate.get('cutoff')
    known = [p.get('result_available_from') or p.get('knowledge_date') for p in parts]
    if candidate.get('mode') == 'accepted_series_complete' and cutoff and all(known):
        row.update(result_available_from=max(known), result_known_at_observation_cutoff=max(known) <= cutoff,
                   accepted_series_source_scopes=sorted({str(p.get('consolidated')) for p in parts}))
    row['hypotheses_json'] = json.dumps([{'hypothesis': 'accepted_quarters_comparable_across_observation_vintages',
                                          'contract_version': candidate.get('version'), 'cutoff': cutoff,
                                          'not_performed': ['new_documentary_review_of_cross_vintage_continuity']}], ensure_ascii=False)
    row['pending_checks'] = sorted(set(row.get('pending_checks') or []) | {'new_documentary_review_of_cross_vintage_continuity'})


def _kept_accounts(rows, current, options, fixed, with_value, settings):
    """The accounts that stay as published without a common route: their own routes give the same number (key ``agreement``)."""
    agreement = settings.get('agreement')
    if not agreement:
        return set()
    kept = {n for n in with_value if _own_routes_agree(rows[n], current[n], options[n], agreement)}
    ni, pbt, tax, disc = settings['identity']
    if {ni, pbt, tax} <= kept | fixed and all(rows[n].get('value') is not None for n in (ni, pbt, tax)):
        # an empty companion counts as zero, one that is about to be emptied does not: the identity needs its value
        terms = [profit_identity._decimal(rows[n]) for n in (ni, pbt, tax, disc)]
        if not profit_identity.closes(terms, settings):
            kept -= {ni, pbt, tax, disc}
    return kept


def _mixes_split(company, origins, agreement):
    """Whether a route of the owners' profit reads a window with the corrected split and one with the whole profit given to the owners."""
    windows = agreement.get('owner_split', {}).get(company)
    read = {i[:ID] for i in origins}
    return bool(windows) and bool(read & set(windows['corrected'])) and bool(read & set(windows['undivided']))


def _agreeing_route(company, row, leader, end, leader_options, settings):
    """The first route, in the order of the rule, with a valid value of the follower where the leader's candidate equals its published value."""
    published = profit_identity._decimal(leader)
    if published is None:
        return None
    own, now = _candidates(row, end), profit_identity.current_route(row, end)
    for route in settings['routes']:
        if route not in own or route not in leader_options or (route != 'S' and (route != now or row.get('value') is None)):
            continue
        if _agree(leader_options[route][0], published, settings['agreement']) and not _mixes_split(company, own[route][1], settings['agreement']):
            return route
    return None


def apply(company, end, group, settings, contract_version):
    """The rule on one observation's rows (``group``: variable -> row, changed in place); returns the change records."""
    settings = validate(settings)
    if not settings:
        return []
    names = list(settings['accounts']) + list(settings['companions'])
    absent = [n for n in names + list(settings['followers']) if n not in group]
    if absent:
        raise ValueError(KEY + ': variable absent from schema: ' + ', '.join(absent))
    rows = {n: group[n] for n in names}
    current = {n: profit_identity.current_route(r, end) for n, r in rows.items()}
    options = {n: _candidates(r, end) for n, r in rows.items()}
    # a value from none of the four routes (a value a person proved) stays and does not restrict
    fixed = {n for n, r in rows.items() if r.get('value') is not None and current[n] is None}
    fixed |= {n for n, r in rows.items() if r.get('value') is None and PERSON_EMPTY & set(r.get('reasons') or [])}
    # a value the presentation-break rule or the conflict rule put on the accumulated route stays there, marked, and does not restrict either
    by_rule = {n for n, r in rows.items() if r.get('value') is not None and r.get('formula') in profit_identity.ACCUMULATED_FORMULAS}
    for name in sorted(by_rule):
        rows[name]['calculation_warnings'] = sorted(set(rows[name].get('calculation_warnings') or []) | {EXCEPTION})
    by_sum = {n for n, r in rows.items() if profit_identity.by_next_document(r)}
    for name in sorted(by_sum):
        rows[name]['calculation_warnings'] = sorted(set(rows[name].get('calculation_warnings') or []) | {EXCEPTION_SUM})
    fixed |= by_rule | by_sum
    empty = [n for n in settings['accounts'] if n not in fixed and not options[n] and rows[n].get('value') is not None]
    binding = [n for n in names if n not in fixed and options[n]]
    with_value = [n for n in names if n not in fixed and rows[n].get('value') is not None]
    changes = []

    def record(row, previous):
        if previous != row.get('value'):
            changes.append({'company_id': company, 'reference_date': end, 'variable': row['variable'], 'previous_value': previous,
                            'value': row['value'], 'contract_version': contract_version})

    def value_on(name, route):
        """The value the account has on the route: its published one when it is already there, else the candidate's."""
        if current[name] == route and rows[name].get('value') is not None:
            return profit_identity._decimal(rows[name])
        return options[name][route][0]

    tried, chosen = [], None
    for route in settings['routes'] if binding else []:
        if any(route not in options[n] for n in binding):
            tried.append({'route': route, 'outcome': 'not_valid_for_every_account'})
            continue
        ni, pbt, tax, disc = settings['identity']
        if all(n in binding for n in (ni, pbt, tax)):
            terms = [value_on(n, route) for n in (ni, pbt, tax)] + [
                value_on(disc, route) if disc in binding else profit_identity._decimal(rows[disc]) if disc in fixed else None]
            if not profit_identity.closes(terms, settings):
                tried.append({'route': route, 'outcome': 'does_not_close', 'values': [str(v) if v is not None else None for v in terms]})
                continue
        donors = [rows[n] for n in binding if current[n] == route and rows[n].get('value') is not None]
        if not donors and route != 'S' and any(current[n] != route for n in binding):
            tried.append({'route': route, 'outcome': 'no_member_on_route_documents_unknown'})
            continue
        chosen = (route, donors[0] if donors else None)
        break
    info = {'version': settings['version'], 'previous_values': {n: rows[n].get('value_decimal') or (None if rows[n].get('value') is None
                                                                                                 else str(rows[n]['value'])) for n in names},
            'previous_routes': current, 'tried': tried, 'fixed': sorted(fixed), 'without_valid_route': empty}
    for name in empty:
        previous = rows[name].get('value')
        _empty(rows[name], CAUSE_EMPTY, {**info, 'decision': 'account_without_valid_route_na'})
        record(rows[name], previous)
    leader_route = {}
    if chosen is None:
        if binding and with_value:
            info['decision'] = 'no_common_route_na'
            kept = _kept_accounts(rows, current, options, fixed, with_value, settings)
            for name in with_value:
                if name in empty:
                    continue
                if name in kept:
                    leader_route[name] = current[name]
                    _keep(rows[name], {**info, 'decision': 'no_common_route_own_routes_agree', 'route': current[name]})
                    continue
                previous = rows[name].get('value')
                _empty(rows[name], CAUSE_NO_ROUTE, info)
                record(rows[name], previous)
    else:
        route, donor = chosen
        info.update(decision='common_route', route=route)
        for name in binding:
            leader_route[name] = route
            if current[name] == route and rows[name].get('value') is not None:
                continue
            previous = rows[name].get('value')
            _switch(rows[name], options[name][route][0], options[name][route][1], route, donor, info)
            record(rows[name], previous)
    for follower, leader in settings['followers'].items():
        row = group[follower]
        if leader in fixed - by_rule - by_sum:
            continue  # the leader's value is a person's: the follower is not on a route of the rule
        route = 'A' if leader in by_rule else 'S' if leader in by_sum else leader_route.get(leader)
        if route is not None and profit_identity.current_route(row, end) == route and row.get('value') is not None:
            continue
        own = _candidates(row, end).get(route) if route is not None else None
        previous = row.get('value')
        if own is None and route is not None and settings.get('agreement'):
            other = _agreeing_route(company, row, rows[leader], end, options[leader], settings)
            if other is not None:
                note = {**info, 'follower': 'other_route_where_the_leader_has_the_same_value', 'follower_route': other}
                if profit_identity.current_route(row, end) != other or previous is None:
                    value, origins = _candidates(row, end)[other]
                    _switch(row, value, origins, other, None, note)
                _keep(row, note)
                record(row, previous)
                continue
        if own is not None:
            _switch(row, own[0], own[1], route, (chosen[1] if chosen and leader not in by_rule | by_sum else None) or (rows[leader] if route != 'S' else None), info)
        elif previous is not None:
            _empty(row, CAUSE_FOLLOWER, {**info, 'follower': 'no_valid_value_on_leader_route' if route is not None else 'leader_without_route'})
        record(row, previous)
    return changes
