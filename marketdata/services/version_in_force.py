"""An accepted quarter read again in the version of its documents in force at a later cutoff (decision of 09/12/2026).

The sum of the accepted quarters takes each quarter as it was observed at its own cutoff. When a document of a quarter was superseded on or
before the cutoff of the twelve-month cell, the number known at that cutoff is the later version's, and the guard of
marketdata/live/superseded.py blocks the sum. The researcher's rule ("Recuperar com a versão nova", 09/12/2026), equal for every company: the
quarter is computed again by the same calculation, from the same rows, each row read in the last version of its document filed on or before
the cell's cutoff. A fourth quarter is the annual statement minus the nine months of the third-quarter ITR of the same year, both in the
version in force (014346, 2024-09: 1,076,689 - 742,276 = 334,413 thousand, where the first version of the annual gave 1,411,102 thousand).

``reread`` walks the quarter's own calculation (the engine's lineage) and never guesses a weight or a sign. It adds to the accepted value the
change of each row, by the weights the calculation records:
- a ``reported`` leaf is the value of its rows; the change of a row is its value in the version in force minus its value in the accepted
  version (``rows`` of the guard; a row that is not listed has the same value in every later version of its document, because the
  preparation lists every row of every account table the engine reads that changes or goes missing);
- a weighted node (``weights`` and ``inputs``: the engine's ``combine`` and the indicators' ``arithmetic``, such as ``mapped:ebit``) changes by
  the sum of its operands' changes times their weights; where it records its operands' values (``operand_status``) they must reproduce the
  recorded value;
- a selection between a reported quarter and its difference keeps the route the engine selected.
A difference of two periods (``DIFFERENCES``: the annual minus the nine months, a year to date minus the prior one) mixes two documents. When
the version in force changes the rows of one side only, the other side may be in the presentation the new version left: on the rodada4 trail
the annual of 015539 refiled with intangible investment moved to another line, minus the nine months of the ITR that was not refiled, gave a
fourth quarter of -2,148,915 thousand of intangible capex. The researcher's rule ("Só com prova dos nove meses", 09/12/2026), equal for every
company: such a quarter is only read again when a document filed after the version in force of the side that changed, and on or before the
cutoff, repeats the value of the side that did not change (``proofs`` of the guard: the rows of the same account, by section of the code and
name, and window, by filing date; the latest one counts). Without that row, or when it brings another value, the quarter stays blocked. When
no side changes there is nothing to prove.
When both sides change (the annual and the third-quarter ITR were both refiled) the two versions in force can still be of two presentations,
because each document is refiled on its own date. The researcher's rule ("Barrar se houver linha diferente", 09/12/2026, measurement L of the
conference), equal for every company and on when the guard carries ``block_both_sides_when_later_differs``: the quarter is read again, unless
the latest row of the same account and window (the same ``proofs``) filed after the later of the two versions in force, and on or before the
cutoff, brings a value that differs from the value in force of one of the sides; then it stays blocked. Without a later row, with one that
repeats the value or with an ambiguous one, the quarter is read again (022187 in 2020-09: 301,344 - 136,680 = 164,664 thousand of income tax,
the nine months repeated by the ITR of the next year).

A row that changes must have its accepted value recorded in the calculation and equal to the accounts table's, so a value the controls
rewrote is never mixed with a raw one. Anything else (a node this module does not know, a row that the version in force does not have, rows
of one leaf that stop agreeing, a recorded value the operands do not reproduce, a document with an undated later version) raises
``NotReread`` with its cause, and the quarter stays blocked: "valor sem documento não entra".
"""
from decimal import Decimal
import json

WARNING = 'accepted_quarter_reread_in_version_in_force_at_cutoff'
# the engine's differences of two periods (marketdata/analytics/knowledge_quarters.py): each side is the reported row of a window
DIFFERENCES = {'annual_minus_nine_months', 'compatible_ytd_difference', 'compatible_fiscal_ytd_difference', 'fiscal_ytd_difference_noncalendar',
               'fiscal_annual_minus_nine_months_noncalendar'}


class NotReread(Exception):
    """The quarter cannot be computed again in the version in force; ``args[0]`` is the cause."""


def _number(text):
    return None if text is None else Decimal(str(text))


def _row(origin, known, guard, cutoff, used, trace):
    """The change of one row from its accepted version to the version in force at ``cutoff``, and the canonical_id it is then read from."""
    entry = guard['rows'].get(origin)
    if entry is None:
        return Decimal(0), origin  # same value in every later version, or a document that was not superseded
    current = since = None
    for (filed, _), later in zip(guard['versions'][entry['document_key']], entry['later']):
        if filed <= cutoff:
            current, since = later, filed
    if current is None:
        return Decimal(0), origin  # no later version by the cutoff: the row's own version is in force
    if current[0] is None:
        raise NotReread('row_absent_or_unavailable_in_version_in_force')
    if known is None:
        raise NotReread('accepted_value_of_changed_row_not_recorded')
    if _number(entry['value']) != known:
        raise NotReread('row_value_differs_from_the_accounts_table')
    used.add(origin)
    if _number(current[0]) != known:
        trace['changed'].append(since)  # the filing date of the version in force of a row whose value really changes
    return _number(current[0]) - known, current[1]


def _proof(side, guard, after, cutoff, proofs):
    """The side of a difference that did not change, proven by the latest row of the same account and window filed after ``after`` (the version
    in force of the side that changed) and on or before the cutoff. Raises when there is no such row or it brings another value."""
    if len(side['leaves']) != 1 or side['leaves'][0][1] is None:
        raise NotReread('unchanged_side_of_difference_is_not_one_recorded_row')
    candidates, known, _ = side['leaves'][0]
    listed = [guard['proofs']['lists'][guard['proofs']['of'][c]] for c in candidates if c in guard['proofs']['of']]
    if not listed:
        raise NotReread('unchanged_side_of_difference_without_later_row_at_cutoff')
    for rows in listed:
        dated = [r for r in rows if after < r[0] <= cutoff]
        if not dated:
            raise NotReread('unchanged_side_of_difference_without_later_row_at_cutoff')
        filed, value, row = max(dated, key=lambda r: r[0])
        if value is None:
            raise NotReread('unchanged_side_of_difference_later_row_ambiguous')
        if _number(value) != known:
            raise NotReread('unchanged_side_of_difference_differs_in_later_document')
        proofs.append({'rows': sorted(candidates), 'proven_by': row, 'filed': filed, 'after': after})


def _later_differs(side, guard, after, cutoff):
    """Both sides of a difference changed: raises when the latest row of the same account and window as ``side``, filed after ``after`` (the
    later of the two versions in force) and on or before the cutoff, brings another value than the side's value in force. No such row, an
    ambiguous one or a side that is not one row: nothing contradicts the side. When the equivalent rows of the side have more than one list,
    one list that differs is enough to block."""
    if len(side['leaves']) != 1 or side['leaves'][0][1] is None:
        return
    candidates, known, change = side['leaves'][0]
    for i in sorted({guard['proofs']['of'][c] for c in candidates if c in guard['proofs']['of']}):
        dated = [r for r in guard['proofs']['lists'][i] if after < r[0] <= cutoff]
        value = max(dated, key=lambda r: r[0])[1] if dated else None
        if value is not None and _number(value) != known + change:
            raise NotReread('both_sides_restated_later_document_differs')


def _walk(node, known, guard, cutoff, used, origins, trace, row=_row):
    """The change of the value of ``node``; ``known`` is its accepted value where the calculation records it. ``row`` gives the change of one row."""
    if not isinstance(node, dict):
        raise NotReread('calculation_node_unknown')
    if node.get('method') == 'reported' and isinstance(node.get('equivalent_candidates'), list):
        if not node['equivalent_candidates']:
            raise NotReread('calculation_node_unknown')
        changes = set()
        for origin in node['equivalent_candidates']:
            change, new = row(origin, known, guard, cutoff, used, trace)
            changes.add(change)
            origins.add(new)
        if len(changes) != 1:
            raise NotReread('rows_of_one_window_disagree_in_version_in_force')
        trace['leaves'].append((list(node['equivalent_candidates']), known, next(iter(changes))))
        return changes.pop()
    if isinstance(node.get('weights'), list) and isinstance(node.get('inputs'), list):
        weights, inputs, status = node['weights'], node['inputs'], node.get('operand_status')
        if len(weights) != len(inputs) or (status is not None and (not isinstance(status, list) or len(status) != len(inputs))):
            raise NotReread('calculation_node_unknown')
        active = [(Decimal(str(w)), inputs[i], status[i] if status is not None else None) for i, w in enumerate(weights) if w != 0]
        if status is not None:
            if any(s.get('value') is None for _, _, s in active):
                raise NotReread('operand_value_not_recorded')
            values = [_number(s['value']) for _, _, s in active]
            if known is not None and sum((w * v for (w, _, _), v in zip(active, values)), Decimal(0)) != known:
                raise NotReread('recorded_value_not_reproduced_by_its_operands')
        elif len(active) == 1 and known is not None and abs(active[0][0]) == 1:
            values = [known * active[0][0]]  # one operand with weight 1 or -1: its value is the node's
        else:
            values = [None] * len(active)
        sides = [{'changed': [], 'leaves': [], 'proofs': trace['proofs']} for _ in active]
        total = sum((w * _walk(i, v, guard, cutoff, used, origins, side, row) for (w, i, _), v, side in zip(active, values, sides)), Decimal(0))
        moved = [d for side in sides for d in side['changed']]
        if node.get('method') in DIFFERENCES and moved and any(not side['changed'] for side in sides):
            for side in sides:
                if not side['changed']:
                    _proof(side, guard, max(moved), cutoff, trace['proofs'])
        elif node.get('method') in DIFFERENCES and moved and guard.get('block_both_sides_when_later_differs'):
            for side in sides:
                _later_differs(side, guard, max(moved), cutoff)
        trace['changed'] += moved
        for side in sides:
            trace['leaves'] += side['leaves']
        return total
    for selected in ('reported', 'selected'):  # resolve_quarter: the reported quarter kept, the other route rejected
        if isinstance(node.get(selected), dict) and 'method' not in node and 'inputs' not in node:
            return _walk(node[selected], known, guard, cutoff, used, origins, trace, row)
    raise NotReread('calculation_node_unknown')


def reread(part, calculation_text, guard, cutoff, row=_row):
    """The quarter ``part`` computed again at ``cutoff``: (value, canonical components, component documents, rows that changed, proofs of the
    sides of a difference that did not change).

    ``guard``: the ``reread_in_force`` of the superseded-version guard; ``calculation_text``: the quarter's calculation_json. ``row``: what gives
    the change of one row and the canonical_id it is then read from (the version in force; the accepted quarters pass their own for the first
    quarter the next ITR implies, with a guard of the same shape)."""
    cutoff = str(cutoff)[:10]
    documents = list(part.get('component_documents') or [])
    if any(d in guard['undated'] for d in documents):
        raise NotReread('later_version_without_filing_date')
    if not calculation_text:
        raise NotReread('calculation_not_available')
    known = _number(part.get('value_decimal') if part.get('value_decimal') is not None else part.get('value'))
    used, origins, trace = set(), set(), {'changed': [], 'leaves': [], 'proofs': []}
    if known is None:
        raise NotReread('accepted_value_not_recorded')
    value = known + _walk(json.loads(calculation_text), known, guard, cutoff, used, origins, trace, row)
    if not value.is_finite():
        raise NotReread('value_not_finite')
    in_force = []
    for d in documents:
        current = d
        for filed, later in guard['versions'].get(d, []):
            if filed <= cutoff:
                current = later
        in_force.append(current)
    return value, sorted(origins), sorted(set(in_force)), sorted(used), trace['proofs']
