"""An accepted quarter read again in the version of its documents in force at a later cutoff (decision of 09/12/2026).

The sum of the accepted quarters takes each quarter as it was observed at its own cutoff. When a document of a quarter was superseded on or
before the cutoff of the twelve-month cell, the number known at that cutoff is the later version's, and the guard of
marketdata/live/superseded.py blocks the sum. The researcher's rule ("Recuperar com a versão nova", 09/12/2026), equal for every company: the
quarter is computed again by the same calculation, from the same rows, each row read in the last version of its document filed on or before
the cell's cutoff. A fourth quarter is the annual statement minus the nine months of the third-quarter ITR of the same year, both in the
version in force (014346, 2024-09: 1,076,689 - 742,276 = 334,413 thousand, where the first version of the annual gave 1,411,102 thousand).

``reread`` walks the quarter's own calculation (the engine's lineage) and never guesses a weight or a sign:
- a ``reported`` leaf is the value of its rows; each row is replaced by its row in the version in force (``rows`` of the guard; a row that is
  not listed has the same value in every later version);
- a weighted combination is the sum of its operands by its recorded weights, and must reproduce the recorded value with the original rows;
- a selection between a reported quarter and its difference keeps the route the engine selected.
Anything else (a node this module does not know, a row that the version in force does not have, rows of one leaf that stop agreeing, a
recorded value that the original rows do not reproduce, a document with an undated later version) raises ``NotReread`` with its cause, and
the quarter stays blocked: "valor sem documento não entra".
"""
from decimal import Decimal
import json

WARNING = 'accepted_quarter_reread_in_version_in_force_at_cutoff'


class NotReread(Exception):
    """The quarter cannot be computed again in the version in force; ``args[0]`` is the cause."""


def _number(text):
    return None if text is None else Decimal(str(text))


def _row(origin, known, guard, cutoff, used):
    """The value of one row in the version in force at ``cutoff`` and the canonical_id it is read from."""
    entry = guard['rows'].get(origin)
    if entry is None:
        return known, origin  # same value in every later version, or a document that was not superseded
    if _number(entry['value']) != known:
        raise NotReread('row_value_differs_from_the_accounts_table')
    versions = guard['versions'][entry['document_key']]
    current = None
    for (filed, _), later in zip(versions, entry['later']):
        if filed <= cutoff:
            current = later
    if current is None:
        return known, origin  # no later version by the cutoff: the row's own version is in force
    if current[0] is None:
        raise NotReread('row_absent_or_unavailable_in_version_in_force')
    used.add(origin)
    return _number(current[0]), current[1]


def _walk(node, known, guard, cutoff, used, origins):
    if not isinstance(node, dict):
        raise NotReread('calculation_node_unknown')
    if node.get('method') == 'reported' and isinstance(node.get('equivalent_candidates'), list):
        if known is None or not node['equivalent_candidates']:
            raise NotReread('reported_value_not_recorded')
        values = set()
        for origin in node['equivalent_candidates']:
            value, new = _row(origin, known, guard, cutoff, used)
            values.add(value)
            origins.add(new)
        if len(values) != 1:
            raise NotReread('rows_of_one_window_disagree_in_version_in_force')
        return values.pop()
    if isinstance(node.get('weights'), list) and isinstance(node.get('inputs'), list) and isinstance(node.get('operand_status'), list):
        weights, inputs, status = node['weights'], node['inputs'], node['operand_status']
        if not len(weights) == len(inputs) == len(status):
            raise NotReread('calculation_node_unknown')
        active = [(Decimal(str(w)), i, s) for w, i, s in zip(weights, inputs, status) if w != 0]
        if any(s.get('value') is None for _, _, s in active):
            raise NotReread('operand_value_not_recorded')
        if known is not None and sum((w * _number(s['value']) for w, _, s in active), Decimal(0)) != known:
            raise NotReread('recorded_value_not_reproduced_by_its_operands')
        return sum((w * _walk(i, _number(s['value']), guard, cutoff, used, origins) for w, i, s in active), Decimal(0))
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
    value = _walk(json.loads(calculation_text), known, guard, cutoff, used, origins)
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
