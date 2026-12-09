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
A row that changes must have its accepted value recorded in the calculation and equal to the accounts table's, so a value the controls
rewrote is never mixed with a raw one. Anything else (a node this module does not know, a row that the version in force does not have, rows
of one leaf that stop agreeing, a recorded value the operands do not reproduce, a document with an undated later version) raises
``NotReread`` with its cause, and the quarter stays blocked: "valor sem documento não entra".
"""
from decimal import Decimal
import json

WARNING = 'accepted_quarter_reread_in_version_in_force_at_cutoff'


class NotReread(Exception):
    """The quarter cannot be computed again in the version in force; ``args[0]`` is the cause."""


def _number(text):
    return None if text is None else Decimal(str(text))


def _row(origin, known, guard, cutoff, used):
    """The change of one row from its accepted version to the version in force at ``cutoff``, and the canonical_id it is then read from."""
    entry = guard['rows'].get(origin)
    if entry is None:
        return Decimal(0), origin  # same value in every later version, or a document that was not superseded
    current = None
    for (filed, _), later in zip(guard['versions'][entry['document_key']], entry['later']):
        if filed <= cutoff:
            current = later
    if current is None:
        return Decimal(0), origin  # no later version by the cutoff: the row's own version is in force
    if current[0] is None:
        raise NotReread('row_absent_or_unavailable_in_version_in_force')
    if known is None:
        raise NotReread('accepted_value_of_changed_row_not_recorded')
    if _number(entry['value']) != known:
        raise NotReread('row_value_differs_from_the_accounts_table')
    used.add(origin)
    return _number(current[0]) - known, current[1]


def _walk(node, known, guard, cutoff, used, origins):
    """The change of the value of ``node``; ``known`` is its accepted value where the calculation records it."""
    if not isinstance(node, dict):
        raise NotReread('calculation_node_unknown')
    if node.get('method') == 'reported' and isinstance(node.get('equivalent_candidates'), list):
        if not node['equivalent_candidates']:
            raise NotReread('calculation_node_unknown')
        changes = set()
        for origin in node['equivalent_candidates']:
            change, new = _row(origin, known, guard, cutoff, used)
            changes.add(change)
            origins.add(new)
        if len(changes) != 1:
            raise NotReread('rows_of_one_window_disagree_in_version_in_force')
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
        return sum((w * _walk(i, v, guard, cutoff, used, origins) for (w, i, _), v in zip(active, values)), Decimal(0))
    for selected in ('reported', 'selected'):  # resolve_quarter: the reported quarter kept, the other route rejected
        if isinstance(node.get(selected), dict) and 'method' not in node and 'inputs' not in node:
            return _walk(node[selected], known, guard, cutoff, used, origins)
    raise NotReread('calculation_node_unknown')


def reread(part, calculation_text, guard, cutoff):
    """The quarter ``part`` computed again at ``cutoff``: (value, canonical components, component documents, rows that changed).

    ``guard``: the ``reread_in_force`` of the superseded-version guard; ``calculation_text``: the quarter's calculation_json."""
    cutoff = str(cutoff)[:10]
    documents = list(part.get('component_documents') or [])
    if any(d in guard['undated'] for d in documents):
        raise NotReread('later_version_without_filing_date')
    if not calculation_text:
        raise NotReread('calculation_not_available')
    known = _number(part.get('value_decimal') if part.get('value_decimal') is not None else part.get('value'))
    used, origins = set(), set()
    if known is None:
        raise NotReread('accepted_value_not_recorded')
    value = known + _walk(json.loads(calculation_text), known, guard, cutoff, used, origins)
    if not value.is_finite():
        raise NotReread('value_not_finite')
    in_force = []
    for d in documents:
        current = d
        for filed, later in guard['versions'].get(d, []):
            if filed <= cutoff:
                current = later
        in_force.append(current)
    return value, sorted(origins), sorted(set(in_force)), sorted(used)
