"""Twelve months that add quarters of two accounting bases within the fiscal year (researcher's decision of 29/12/2026).

When a company changes a criterion during the year, its next ITR publishes the year to date on the new basis, and the quarters it published before stay on the old
one. The sum of the quarters accepted at their own cutoffs (route S of ``profit_identity``) then adds the two. The same document gives it away: the year to date it
publishes differs from the sum of the quarters of that fiscal year. The year to date does not repair the cell, because the last quarters of the prior year stay on
the old basis: the cell is left empty or marked.

The rule, equal for every company, after the route of each cell is final and before the recipes, so EBITDA, free cash flow, margins and returns follow:
- it reads only cells on route S whose accepted quarters cover at least two quarters of the fiscal year of the document, and the year to date that the
  observation's own document publishes (``<flow>_ytd_same_doc``, whose window gives the start of the fiscal year);
- the quarters are those the sum used: one read again in the version in force at the cutoff counts by that number;
- the difference is measured against the twelve months. Above ``limit`` (5%) a variable listed in ``empty`` (EBIT, net income, operating cash flow) is NA, with
  ``CAUSE``; from ``mark_from`` (0.1%) to the limit it keeps the number, with ``WARNING``. The others (revenue) only get the warning: the presentation-break rule
  of 29/11/2026 decides them;
- a difference up to ``tolerance_units`` is rounding;
- ``followers`` ({follower: leader}: net income of the owners, the round-7 copies) on route S take what happens to the leader;
- ``exceptions`` keep the sum of a cell whose documents a person read and that they support, with ``PROVEN``.

The restated view has no year to date of the same document, so the rule does nothing there. Off without the accepted-quarter key ``mixed_basis_guard``.
"""
from datetime import date
from decimal import Decimal
import json

from marketdata.services import profit_identity

KEY = 'mixed_basis_guard'
CAUSE = 'accepted_quarters_mix_accounting_bases_within_fiscal_year'
WARNING = 'accepted_quarters_differ_from_own_year_to_date'
PROVEN = 'accepted_quarters_mixed_basis_sum_proven_by_documents'
SUFFIX = '_ttm'


def validate(settings):
    """Refuses settings the rule cannot apply."""
    number = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool)
    if not isinstance(settings, dict) or not settings.get('version'):
        raise ValueError(KEY + ' requires a version')
    if not all(number(settings.get(k)) for k in ('limit', 'mark_from', 'tolerance_units')) or not 0 < settings['mark_from'] < settings['limit'] < 1:
        raise ValueError(KEY + ' requires tolerance_units and 0 < mark_from < limit < 1')
    names, empty, followers = settings.get('variables'), settings.get('empty'), settings.get('followers')
    if (not isinstance(names, list) or not names or not all(isinstance(n, str) and n.endswith(SUFFIX) for n in names)
            or not isinstance(empty, list) or not set(empty) <= set(names)
            or not isinstance(followers, dict) or not set(followers.values()) <= set(names) or set(followers) & set(names)):
        raise ValueError(KEY + ' requires variables (*_ttm), empty (some of them) and followers (follower to leader)')
    for e in settings.get('exceptions') or []:
        if not {'company_id', 'consolidated', 'reference_date', 'variable', 'proof'} <= set(e) or e['variable'] not in names or not e['proof']:
            raise ValueError(KEY + ' exceptions require company_id, consolidated, reference_date, variable and proof')


def _window(calculation):
    """The window of the year to date (``same_document``), wherever a later step wrapped the calculation; None without one."""
    stack = [calculation]
    while stack:
        node = stack.pop(0)
        if isinstance(node, dict):
            if node.get('method') == 'same_document_exact_window':
                return node.get('window')
            stack += [node.get('original_route'), *(node.get('inputs') or [])]
    return None


def _decimal(row):
    return Decimal(str(row['value_decimal'] if row.get('value_decimal') is not None else row['value']))


def _months(start, end):
    a, b = date.fromisoformat(start[:10]), date.fromisoformat(end[:10])
    return (b.year - a.year) * 12 + b.month - a.month + 1


def difference(row, own, end):
    """{year_to_date, sum_of_quarters, difference, quarters, window} of one TTM cell on route S; None when the document does not let it be measured."""
    if own is None or own.get('value') is None or own.get('reasons') or own.get('consolidated') != row.get('consolidated'):
        return None
    window = _window(json.loads(own.get('calculation_json') or '{}'))
    if not window or window[1][:10] != end or _months(*window) not in (6, 9, 12):
        return None
    candidate = json.loads(row.get('calculation_json') or '{}').get('accepted_quarters_candidate') or {}
    reread = {str(q['reference_date'])[:10]: q['value_decimal'] for q in candidate.get('reread_in_version_in_force') or []}
    quarters = {str(c['reference_date'])[:10]: reread.get(str(c['reference_date'])[:10], c['value_decimal'] if c.get('value_decimal') is not None else c['value'])
                for c in candidate.get('components') or [] if str(c['reference_date'])[:10] > window[0][:10]}
    if len(quarters) * 3 != _months(*window):
        return None
    published, total = _decimal(own), sum(Decimal(str(v)) for v in quarters.values())
    return {'year_to_date': str(published), 'sum_of_quarters': str(total), 'difference': str(published - total), 'quarters': sorted(quarters), 'window': list(window)}


def _note(row, info):
    calculation = json.loads(row.get('calculation_json') or '{}')
    calculation[KEY] = info
    row['calculation_json'] = json.dumps(calculation, ensure_ascii=False)


def apply(company, end, group, settings, contract_version):
    """Empties or marks the cells of one observation; returns the change records of the emptied ones."""
    exceptions = {(e['company_id'], bool(e['consolidated']), e['reference_date'][:10], e['variable']): e for e in settings.get('exceptions') or []}
    changes = []

    def on_sum(row):
        return row is not None and row.get('value') is not None and profit_identity.current_route(row, end) == 'S'

    for name in [*settings['empty'], *(f for f, leader in settings['followers'].items() if leader in settings['empty'])]:
        # an earlier pass of the contract emptied the cell and this one found no sum to take: what depends on it is computed again all the same
        row = group.get(name)
        if row is not None and row.get('value') is None and CAUSE in (row.get('reasons') or []):
            changes.append({'company_id': company, 'reference_date': end, 'variable': name, 'previous_value': None, 'value': None,
                            'contract_version': contract_version})
    for name in settings['variables']:
        row = group.get(name)
        if not on_sum(row):
            continue
        found = difference(row, group.get(name[:-len(SUFFIX)] + '_ytd_same_doc'), end)
        if found is None:
            continue
        size, twelve = abs(Decimal(found['difference'])), abs(_decimal(row))
        if size <= Decimal(str(settings['tolerance_units'])) or size <= Decimal(str(settings['mark_from'])) * twelve:
            continue
        above = size > Decimal(str(settings['limit'])) * twelve
        proven = exceptions.get((company, bool(row.get('consolidated')), end, name))
        info = {'version': settings['version'], **found, 'relative_to_twelve_months': float(size / twelve) if twelve else None, 'above_limit': above}
        rows = [(name, row)] + [(f, group.get(f)) for f, leader in settings['followers'].items() if leader == name and on_sum(group.get(f))]
        for variable, cell in rows:
            note = info if variable == name else {**info, 'follows': name}
            if above and name in settings['empty'] and proven is None:
                previous = cell['value']
                _note(cell, {**note, 'withdrawn_value_decimal': str(_decimal(cell))})
                cell.update(value=None, value_decimal=None, status='unavailable', reasons=[CAUSE])
                changes.append({'company_id': company, 'reference_date': end, 'variable': variable, 'previous_value': previous, 'value': None,
                                'contract_version': contract_version})
            else:
                _note(cell, {**note, 'proof': proven['proof']} if proven else note)
                cell['calculation_warnings'] = sorted(set(cell.get('calculation_warnings') or []) | {WARNING} | ({PROVEN} if proven else set()))
    return changes
