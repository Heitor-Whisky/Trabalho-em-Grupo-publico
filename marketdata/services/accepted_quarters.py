"""Opt-in rolling flows using quarters accepted at their own observation cuts.

This is an explicit vintage convention, not evidence that all filings have the
same accounting basis. Existing usable TTM routes keep priority. Known conflicts
and future information cannot be bypassed. Ratios and stocks are not additive.
"""
from datetime import date, timedelta
from decimal import Decimal
import hashlib
import json


SOFT_REASONS = {'missing_or_restricted_component', 'account_period_not_available', 'account_period_not_available_at_cutoff',
                'accounting_basis_context_insufficient', 'accounting_basis_unproven_after_restatement'}
HARD_DECISIONS = {'operand_period_restated', 'scoped_documentary_issue',
                  'scoped_issue_cannot_be_bypassed_by_alternative_route',
                  'restricted_overlapping_context', 'reported_period_reconciliation_conflict'}
HARD_STATUSES = {'incompatible_comparative_accounting_basis', 'conflict'}
# v17 settings key basis_status_evidence ({'version': ...}): the statuses AccountingBasis really writes for a conflict. It writes neither of the
# literals above as a status, so a conflict nested in a route did not count as hard evidence.
BASIS_HARD_STATUSES = {'conflicting_overlapping_periods', 'incompatible_dimensions'}
# a quarter that marketdata/analytics/advanced_indicators.py (UNPROVED_LINE) left empty: a line of another accumulation and no proof of either reading
UNPROVED_LINE = 'line_only_in_another_accumulation_without_proof'
PRESENTATION_BREAK = 'accepted_quarters_presentation_break'
BREAK_ROUTE = 'accumulated_route_across_presentation_break'
_BREAKS = {}
_REREAD_CHECKED = {}
# a quarter read from a document that a later version superseded on or before the cell's cutoff (marketdata/live/superseded.py, 09/12/2026):
# a hard blocker, also in the complete mode. The known number at the cutoff is the later version's, which this sum does not have.
SUPERSEDED = 'accepted_quarter_document_superseded_before_final_cutoff'
# settings key accumulated_contradiction_guard (marketdata/live/accumulated.py, decision of 09/12/2026): the year to date of an ITR with the
# opposite sign, or about a thousand times apart, of the prior ITR's year to date plus its own quarter alone is contradicted by its own
# document. The contradiction does not say which of the two rows is wrong (second decision of 09/12/2026): until the next ITR is filed neither
# is read by a route; from then on the row the next ITR confirms (its year to date minus its quarter alone) is read and the other is not.
CONTRADICTED = 'accumulated_route_year_to_date_contradicted_by_own_document'
QUARTER_CONTRADICTED = 'quarter_sum_reads_row_contradicted_by_own_document'
CONFIRMED_ROUTE = 'accumulated_route_where_quarter_sums_read_contradicted_row'
ACCUMULATED_NAME = 'prior_annual_plus_current_ytd_minus_prior_ytd'
QUARTER_SUM_NAME = 'sum_four_consecutive_quarters_at_current_cutoff'
ACCUMULATED_WRONG, ALONE_WRONG, UNDECIDED = 'accumulated_wrong', 'quarter_alone_wrong', 'undecided'
# section first_quarter of the same guard (decision of 09/12/2026, card K): the first quarter of the exercise has no prior year to date, so only
# the next ITR checks it (its year to date minus its quarter alone). When that contradicts the first quarter filed, from the filing of the next
# ITR on no route reads the first-quarter row nor the two rows of the next ITR, until the ITR of the third quarter says which side is wrong.
FIRST_CONTRADICTED = 'accumulated_route_reads_row_of_first_quarter_contradicted_by_next_itr'
FIRST_QUARTER_CONTRADICTED = 'quarter_sum_reads_row_of_first_quarter_contradicted_by_next_itr'
FIRST_WRONG, NEXT_WRONG = 'first_quarter_wrong', 'next_document_wrong'
ACCUMULATED_CAUSES, QUARTER_CAUSES = {CONTRADICTED, FIRST_CONTRADICTED}, {QUARTER_CONTRADICTED, FIRST_QUARTER_CONTRADICTED}
# decision of 09/12/2026, 17:06 UTC (card "Trocar pelo implícito, com marca"): with the verdict first_quarter_wrong, the quarterly cell of the
# first quarter itself, known on or after the filing of the document that gave the verdict, takes what the next ITR implies (its year to date
# minus its quarter alone), with this mark; the cell that cannot be computed again keeps the number filed, with the warning and its cause
FIRST_IMPLIED = 'first_quarter_implied_by_next_itr_after_contradiction'
FIRST_NOT_IMPLIED = 'first_quarter_proven_wrong_by_next_itr_not_implied'
_FIRST_ENDS = {}


def quarter_ends(end, fiscal_calendar=None):
    d = date.fromisoformat(end)
    if (d.month, d.day) not in {(3, 31), (6, 30), (9, 30), (12, 31)}:
        # Opt-in: four consecutive fiscal month-ends for fiscal years not ending in December.
        from marketdata.analytics.knowledge_quarters import quarter_end
        if fiscal_calendar == 'document_derived' and quarter_end(end) == end:
            return [quarter_end(end, -i) for i in (3, 2, 1, 0)]
        return []
    q = d.year * 4 + (d.month - 1) // 3
    return [f'{i // 4:04d}-{("03-31", "06-30", "09-30", "12-31")[i % 4]}'
            for i in range(q - 3, q + 1)]


def _hard_evidence(value, start, end, statuses=HARD_STATUSES):
    """Inspect active/alternative conflicts, never their unrelated prose."""
    if isinstance(value, dict):
        decision = value.get('continuity_not_applied')
        if decision == 'operand_period_restated':
            revisions = value.get('operand_revisions', [])
            if not revisions or any(r['period'][0] <= end and r['period'][1] >= start for r in revisions):return True
        elif decision in HARD_DECISIONS:
            return True
        if value.get('status') in statuses:
            return True
        return any(_hard_evidence(v, start, end, statuses) for v in value.values())
    return isinstance(value, list) and any(_hard_evidence(v, start, end, statuses) for v in value)


def _dfc_methods_differ(parts, guard):
    """v17 settings key dfc_method_guard: quarters of a scope excluded from the DFC method invariance, read from both DFC methods.

    The parts carry no statement, so ``guard`` brings it: ``exclude`` is the list of method_invariant_cash_flow_totals (company_id,
    consolidated) and ``origin_methods`` maps the canonical_id of the DFC rows of those scopes to DFC_MI or DFC_MD. Another flow has no origin
    in the map. Only the scope of the parts counts: Energisa's sums are consolidated, its excluded scope is the individual one.
    """
    excluded = {(e['company_id'], e['consolidated']) for e in guard['exclude']}
    if not any((p.get('company_id'), p.get('consolidated')) in excluded for p in parts):
        return False
    methods = guard['origin_methods']
    return len({methods[o] for p in parts for o in p.get('canonical_components') or [] if o in methods}) > 1


def _presentation_breaks(guard):
    """Settings key presentation_break_guard (plan of 28/11/2026, step 5a): quarters whose own document reports the quarter apart from the
    difference of its year to date and the prior one, by quarterly variable. A sum of four quarters that holds one of them adds quarters of two
    presentations (Hapvida 2024: first and second quarters net of the insurance expense, third quarter and year gross)."""
    key = id(guard)
    if key not in _BREAKS or _BREAKS[key][0] is not guard:
        overrides = {(o['company_id'], bool(o['consolidated']), o['reference_date'][:10]): o for o in guard.get('overrides') or []}
        _BREAKS[key] = (guard, {(b['quarter'], b['company_id'], bool(b['consolidated']), b['reference_date'][:10]) for b in guard['breaks']}, overrides)
    return _BREAKS[key][1], _BREAKS[key][2]


def _withdrawn_by_person(target, company, end, quarter, guard):
    """The value withdrawn from one TTM cell, or None. An ``empty`` exception with ``withdraw`` (26/12/2026) holds also over the value the engine
    already had: a person read that no document gives the four quarters in one presentation, and the engine's own sum mixes them (026077 in
    2025-06). Without ``withdraw`` (the other view of an exception for one view only) a value the engine has stands."""
    breaks, overrides = _presentation_breaks(guard)
    if target.get('value') is None or quarter not in set(guard.get('quarters') or {b[0] for b in breaks}):
        return None
    override = overrides.get((company, bool(target.get('consolidated')), end)) or {}
    if override.get('action') != 'empty' or not override.get('withdraw'):
        return None
    withdrawn = target['value']
    calculation = json.loads(target.get('calculation_json') or '{}')
    calculation['withdrawn_by_person'] = {'value_decimal': str(target.get('value_decimal') or withdrawn), 'formula': target.get('formula'), 'proof': override['proof']}
    target.update(value=None, value_decimal=None, status='unavailable', reasons=[PRESENTATION_BREAK, OVERRIDE_EMPTY],
                  calculation_json=json.dumps(calculation, ensure_ascii=False))
    return withdrawn


NEGATIVE_ACCUMULATED = 'accepted_quarters_presentation_break_negative_accumulated_route'
OVERRIDE_EMPTY = 'accepted_quarters_presentation_break_route_contradicted_by_documents'
OVERRIDE_SUM = 'accepted_quarters_presentation_break_sum_proven_by_documents'
OVERRIDE_VALUE = 'accepted_quarters_presentation_break_value_proven_by_documents'
OVERRIDE_LATE = 'accepted_quarters_presentation_break_proof_filed_after_cutoff'
PROVEN_ROUTE = 'documented_value_across_presentation_break'
# settings key route_conflict_accumulated (decision of 08/12/2026): a TTM the engine left empty because its accumulated route and its sum of
# the four quarters at the current cutoff disagree takes the accumulated route, marked, instead of the sum of the accepted quarters
CONFLICT_ROUTE = 'accumulated_route_preferred_over_disagreeing_quarter_sum'
# settings key route_conflict_next_document (marketdata/live/next_document.py, decision of 13/12/2026, card "O documento seguinte desempata"),
# written only to the contract of the restated view: in such a conflict, the side an independent later document confirms within the tolerance
# holds. When it confirms only the quarter sum, the sum of the accepted quarters takes the cell, with this mark; otherwise the rule above stands
NEXT_DOCUMENT_SUM = 'quarter_sum_confirmed_by_next_document_over_accumulated_route'
NEXT_DOCUMENT_DECISION = 'route_conflict_quarter_sum_confirmed_by_next_document'
_NEXT_CHECKED = {}
OVERRIDE_ACTIONS = {'keep_sum', 'empty', 'proven_value'}
PROVEN_FIELDS = {'value', 'documents', 'accounts', 'known_at'}


def _proven_value_ok(o):
    """A proven_value override carries the value a person built from the documents (the engine's unit), the documents and accounts it used and
    the date the last of them was filed; a value that is not a finite number, or empty lists, are refused."""
    if not PROVEN_FIELDS <= set(o) or not o['documents'] or not o['accounts'] or not str(o['known_at'] or '')[:10]:
        return False
    try:
        return Decimal(str(o['value'])).is_finite()
    except ArithmeticError:
        return False


def _ttm_selection(calculation, end):
    """The engine's TTM selection of the cell ending at ``end`` (reported, quarter-sum and accumulated routes), wherever a later step wrapped it:
    the accepted-quarters pass puts it under ``original_route``, and the trail of a run keeps it under ``inputs`` (vivo_bloco7_1:
    ``original_route.inputs[0]``). Only those two keys are walked, so an operand's own routes are never taken for the cell's."""
    stack = [calculation]
    while stack:
        node = stack.pop(0)
        if not isinstance(node, dict):
            continue
        if 'accumulated_route' in node and str(node.get('period_end') or '')[:10] == end:
            return node
        stack += [node.get('original_route')] + list(node.get('inputs') or [])
    return None


def _accumulated_route(calculation, end):
    """(route, cause): the engine's own prior annual + current year to date - prior year to date of a TTM cell, when it has a value of its own.

    The researcher's rule of 29/11/2026 (step 5a): a sum of four quarters that holds a presentation break gives way to this route, marked; without
    it the cell stays empty. Its two years to date come from the documents known at the cutoff, so only the annual can be in the other
    presentation, and the error left is the change, from one year to the next, of what was reclassified. A negative result for a revenue is not
    taken (two cells in the simulation of 30/11/2026): it stays empty with its own cause."""
    selection = _ttm_selection(calculation, end)
    route = selection.get('accumulated_route') if selection else None
    if not isinstance(route, dict) or route.get('value') is None or route.get('reasons'):
        return None, None
    value = Decimal(str(route['value']))
    if not value.is_finite():
        return None, None
    if value < 0:
        return None, NEGATIVE_ACCUMULATED
    return route, None


def _contradicted_rows(guard, cutoff):
    """Settings key accumulated_contradiction_guard: {canonical_id: evidence} of the rows no route may read at ``cutoff``.

    Each entry of the guard is a year-to-date row and the quarter alone of the same ITR that contradicts it, with the verdicts of the versions of
    the next ITR by filing date. The verdict in force is the last one filed on or before the cutoff: ``accumulated_wrong`` bars the year to
    date, ``quarter_alone_wrong`` bars the quarter alone, and without a verdict, or with an inconclusive one, both are barred.

    Each entry of the section ``first_quarter`` is a first-quarter row and the two rows of one version of the next ITR (its year to date and its
    quarter alone) that contradict it. Before ``since`` (the filing of the next ITR) nothing is barred: at that date nothing contradicted the
    first quarter. From then on the three rows are barred until a verdict: ``first_quarter_wrong`` bars only the first-quarter row (the
    cells then take the accumulated route, which reads the year to date of the next ITR), ``next_document_wrong`` bars only the two rows of the
    next ITR. Verdicts that name both sides by the cutoff (the ITR of the third quarter and a restated row that disagree) prove nothing."""
    cutoff, out = str(cutoff or '')[:10], {}
    for entry in guard.get('first_quarter') or []:
        if not cutoff or cutoff < entry['since']:
            continue
        state, known = _first_quarter_state(entry, cutoff)
        evidence = {'first_quarter': entry['first_quarter'], 'case': entry['case'], 'document_key': entry['document_key'], 'next_itr': entry['next_itr'],
                    'since': entry['since'], 'state': state, 'next_document': known[-1][2] if known else None}
        if state != NEXT_WRONG:
            out.update({row: evidence for row in [entry['first_quarter'], *(entry.get('same_first_quarter') or [])]})
        if state != FIRST_WRONG:
            out.update({row: evidence for row in [entry['year_to_date'], entry['quarter_alone'], *(entry.get('same_year_to_date') or []),
                                                  *(entry.get('same_quarter_alone') or [])]})
    for year_to_date, entry in guard['contradicted'].items():
        known = sorted(v for v in entry['verdicts'] if cutoff and v[0] <= cutoff)
        state = known[-1][1] if known else UNDECIDED
        evidence = {'year_to_date': year_to_date, 'case': entry['case'], 'document_key': entry['document_key'], 'state': state,
                    'next_document': known[-1][2] if known else None}
        # the same wrong number in other rows (the comparative column of the next year's ITR; conference of 09/12/2026, part I) follows the row
        if state != ALONE_WRONG:
            out.update({row: evidence for row in [year_to_date, *(entry.get('same_year_to_date') or [])]})
        if state != ACCUMULATED_WRONG:
            out.update({row: evidence for row in [entry['quarter_alone'], *(entry.get('same_quarter_alone') or [])]})
    return out


def _first_quarter_state(entry, cutoff):
    """(state, verdicts known) of one pair of the section ``first_quarter`` at ``cutoff``, on or after its ``since``."""
    known = sorted(v for v in entry['verdicts'] if v[0] <= cutoff)
    sides = [v[1] for v in known if v[1] in (FIRST_WRONG, NEXT_WRONG)]  # an inconclusive verdict does not erase an earlier proof
    state = UNDECIDED if not known else 'inconclusive' if not sides or len(set(sides)) > 1 else sides[-1]
    # decision of 11/12/2026 (card "DVA do mesmo ITR desempata"): the value-added statement of the first-quarter document decides a pair that the
    # later documents leave without a side; a later document that proves a side wins over it
    dva = entry.get('dva_verdict')
    if state not in (FIRST_WRONG, NEXT_WRONG) and dva and dva[0] <= cutoff:
        return dva[1], known + [dva]
    return state, known


def _implied_row(origin, known, guard, cutoff, used, trace):
    """The change of one row of a quarter's calculation (the ``row`` of version_in_force.reread): a row that brings the first quarter proven
    wrong goes from its value to what the next ITR implies. Its value must be recorded in the calculation and equal to the accounts table's,
    so a value the controls rewrote is never traded."""
    from marketdata.services.version_in_force import NotReread
    entry = guard['rows'].get(origin)
    if entry is None:
        return Decimal(0), origin
    if known is None:
        raise NotReread('accepted_value_of_changed_row_not_recorded')
    if Decimal(entry['value']) != known:
        raise NotReread('row_value_differs_from_the_accounts_table')
    used.add(origin)
    trace['changed'].append(entry['proven'][0])
    return Decimal(entry['implied']) - known, origin


def imply_first_quarters(company, end, group, settings):
    """Settings key accumulated_contradiction_guard, section ``first_quarter``: the quarterly cells of one observation whose first quarter was
    proven wrong take what the next ITR implies; returns the change records. ``group``: the rows of the observation, by variable.

    The researcher's rule of 09/12/2026, 17:06 UTC (card "Trocar pelo implícito, com marca"), equal for every company. A declared quarterly
    flow of the observation that ends with the first quarter and reads a row with its wrong number (the first-quarter row, or one that
    repeats it) is computed again, by its own calculation (version_in_force.reread, so no weight or sign is guessed), with that row at the
    year to date of the next ITR minus its quarter alone. Only where the verdict ``first_quarter_wrong`` was filed on or before the cell's
    own knowledge date, for every version of the next ITR that contradicts the row by then: a cell known before keeps the number filed (no
    information from the future). With ``next_document_wrong`` the first quarter filed stands; undecided or inconclusive, the cell is left
    as the engine wrote it. The row stays among the cell's components, so the sums of quarters that read the cell still give way to the
    accumulated route, which already holds the implied first quarter: the twelve months are not corrected twice.

    Called after the accepted quarters read their parts and before the recipes, which then recompute what depends on the cell."""
    guard = (settings or {}).get('accumulated_contradiction_guard') or {}
    if not guard.get('first_quarter'):
        return []
    if id(guard) not in _FIRST_ENDS or _FIRST_ENDS[id(guard)][0] is not guard:
        ends = {}
        for entry in guard['first_quarter']:
            if entry.get('implied') is not None:
                ends.setdefault(entry['end_date'], []).append(entry)
        _FIRST_ENDS.clear()
        _FIRST_ENDS[id(guard)] = (guard, ends)
    entries = _FIRST_ENDS[id(guard)][1].get(str(end)[:10])
    if not entries:
        return []
    from marketdata.services import version_in_force
    changes = []
    for name in dict.fromkeys(r['quarter'] for r in settings['flows']):
        cell = group.get(name)
        cutoff = str((cell or {}).get('knowledge_date') or '')[:10]
        if (cell is None or cell.get('value') is None or cell.get('reasons') or not cutoff
                or cell.get('calculation_route') == 'integrated_explicit_dependency_recipe'):  # a recipe's cell follows its components
            continue
        pairs = {}
        for entry in entries:
            if cutoff >= entry['since']:
                state, known = _first_quarter_state(entry, cutoff)
                for row in entry['first_quarter_values']:
                    pairs.setdefault(row, []).append((entry['since'], entry['next_itr'], state, known, entry))
        # every version of the next ITR that contradicts the row by the cutoff must be proven right; the last one filed gives the number
        rows = {}
        for row, listed in pairs.items():
            if all(p[2] == FIRST_WRONG for p in listed):
                _, _, _, known, entry = max(listed, key=lambda p: p[:2])
                rows[row] = {'value': entry['first_quarter_values'][row], 'implied': entry['implied'], 'proven': known[-1], 'entry': entry}
        text = cell.get('calculation_json')
        calculation = json.loads(text or '{}')
        if not set(cell.get('canonical_components') or []) & set(rows) or calculation.get('method') == FIRST_IMPLIED:
            continue  # nothing proven wrong is read, or an earlier pass of the contract already traded the number
        try:
            value, _, _, used, _ = version_in_force.reread(cell, text, {'rows': rows, 'undated': [], 'versions': {}, 'proofs': {'of': {}, 'lists': []}},
                                                           cutoff, _implied_row)
            if not used:
                raise version_in_force.NotReread('first_quarter_row_not_read_by_the_calculation')
        except version_in_force.NotReread as failure:
            cell['calculation_warnings'] = sorted(set(cell.get('calculation_warnings') or []) | {FIRST_NOT_IMPLIED, FIRST_NOT_IMPLIED + ':' + failure.args[0]})
            continue
        proof = {row: {k: rows[row]['entry'][k] for k in ('first_quarter', 'case', 'document_key', 'next_itr', 'since', 'year_to_date', 'quarter_alone')}
                 | {'filed_value_decimal': rows[row]['value'], 'implied_value_decimal': rows[row]['implied'], 'proven_by': rows[row]['proven']} for row in used}
        previous, filed = cell['value'], str(cell.get('value_decimal') if cell.get('value_decimal') is not None else cell['value'])
        cell.update(value=float(value), value_decimal=str(value), formula=FIRST_IMPLIED, calculation_route=FIRST_IMPLIED,
                    evidence_class='first_quarter_implied_by_next_itr', hypothesis_dependent=True,
                    canonical_components=sorted(set(cell['canonical_components']) | {p[k] for p in proof.values() for k in ('year_to_date', 'quarter_alone')}),
                    component_documents=sorted(set(cell.get('component_documents') or []) | {p['next_itr'] for p in proof.values()}))
        cell['calculation_warnings'] = sorted(set(cell.get('calculation_warnings') or []) | {FIRST_IMPLIED})
        cell['hypotheses_json'] = json.dumps(json.loads(cell.get('hypotheses_json') or '[]') + [{
            'hypothesis': FIRST_IMPLIED, 'contract_version': settings['version'], 'guard_version': guard['version'], 'cutoff': cutoff}], ensure_ascii=False)
        cell['calculation_json'] = json.dumps({'method': FIRST_IMPLIED, 'formula': 'year_to_date_of_next_itr_minus_its_quarter_alone',
            'accumulated_contradiction_guard': guard['version'], 'cutoff': cutoff, 'filed_value_decimal': filed, 'value_decimal': str(value),
            'first_quarter_rows': proof, 'original_route': calculation}, ensure_ascii=False)
        changes.append({'company_id': company, 'reference_date': end, 'variable': name, 'previous_value': previous, 'value': float(value),
                        'contract_version': settings['version']})
    return changes


def _contradicted_routes(target, end, guard):
    """Settings key accumulated_contradiction_guard: marks the engine's accumulated route and its sum of the four quarters of one TTM cell when
    they read a row its own document contradicts and the next ITR has not confirmed at the cell's cutoff, so that no later rule takes them
    (presentation break, route conflict, one route for the income statement), and withdraws the value that came from one of them.

    Returns (reasons of the marked routes by route key, the value withdrawn or None, the accumulated route when it is valid and reads no barred
    row, else None). The cell whose sums read a barred row takes that accumulated route, the engine's next one (the year to date the next ITR
    confirmed, or a later cell whose accumulated route reads other rows); else the sum of the accepted quarters when nothing blocks it, else
    empty with the cause."""
    calculation = json.loads(target.get('calculation_json') or '{}')
    selection = _ttm_selection(calculation, end)
    if not selection:
        return {}, None, None
    barred = _contradicted_rows(guard, target.get('knowledge_date'))
    marked = {}
    for key, reason, first in (('accumulated_route', CONTRADICTED, FIRST_CONTRADICTED), ('quarter_sum_route', QUARTER_CONTRADICTED, FIRST_QUARTER_CONTRADICTED)):
        route = selection.get(key)
        hits = sorted(set(route.get('origins') or []) & set(barred)) if isinstance(route, dict) else []
        if not hits:
            continue
        # the cause says which contradiction bars the route: the one of the document itself, or the one of the first quarter with the next ITR
        reason = marked[key] = reason if any('first_quarter' not in barred[o] for o in hits) else first
        route['reasons'] = sorted(set(route.get('reasons') or []) | {reason})
        route['contradicted_rows'] = {o: barred[o] for o in hits}
        route['accumulated_contradiction_guard'] = guard['version']
    accumulated = selection.get('accumulated_route')
    confirmed = None
    if (isinstance(accumulated, dict) and 'accumulated_route' not in marked and accumulated.get('value') is not None and not accumulated.get('reasons')
            and Decimal(str(accumulated['value'])).is_finite()):
        proof = {o: {'case': guard['contradicted'][o]['case'], 'document_key': guard['contradicted'][o]['document_key'], 'state': ALONE_WRONG,
                     'next_document': barred[guard['contradicted'][o]['quarter_alone']]['next_document']}
                 for o in sorted(set(accumulated.get('origins') or []) & set(guard['contradicted']))}
        confirmed = accumulated
        if proof:  # every contradicted year to date it reads was confirmed, or the route would be marked
            accumulated['confirmed_year_to_date'] = proof
            accumulated['accumulated_contradiction_guard'] = guard['version']
    if not marked:
        if confirmed is not None and confirmed.get('confirmed_year_to_date'):
            target['calculation_json'] = json.dumps(calculation, ensure_ascii=False)
        return {}, None, confirmed
    source = None
    if target.get('formula') in (BREAK_ROUTE, CONFLICT_ROUTE, CONFIRMED_ROUTE):
        source = 'accumulated_route'
    elif target.get('formula') not in ('sum_four_accepted_observation_quarters', PROVEN_ROUTE):
        source = {ACCUMULATED_NAME: 'accumulated_route', QUARTER_SUM_NAME: 'quarter_sum_route'}.get(selection.get('selected_route'))
    withdrawn = None
    if target.get('value') is not None and source in marked:
        withdrawn = target['value']
        selection[source]['withdrawn_value'] = str(target.get('value_decimal') or target['value'])
        target.update(value=None, value_decimal=None, status='unavailable', reasons=[marked[source]])
    elif target.get('value') is None:
        target['reasons'] = sorted(set(target.get('reasons') or []) | {r for k, r in marked.items() if selection[k].get('value') is not None})
    if marked:
        target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) | set(marked.values()))
    target['calculation_json'] = json.dumps(calculation, ensure_ascii=False)
    return marked, withdrawn, confirmed


def next_document_near(witness, side, tolerance):
    """The witness confirms the side: within ``tolerance`` of it, ``max(|side|, 1)`` (conference M1b of 13/12/2026)."""
    return abs(witness - side) <= Decimal(str(tolerance)) * max(abs(side), Decimal(1))


def _next_document_leg(row, side_a, side_q, documents_of_sum, cutoff, guard):
    """The verdict of the later document on one leg: ``row`` is the canonical_id of the leg's row in the accumulated route."""
    entry = guard['rows'].get(row)
    if entry is None:
        return {'verdict': 'no_disagreeing_witness'}
    value, document, index = entry
    if abs(Decimal(value) - side_a) > Decimal('1e-6') * max(abs(side_a), Decimal(1)):
        return {'verdict': 'row_not_comparable', 'row_value': value}
    known = [w for w in guard['lists'][index] if cutoff and w[0] <= str(cutoff)[:10]]
    if not known:
        return {'verdict': 'no_witness_at_cutoff'}
    filed, witness, source = known[-1]
    info = {'witness_value': witness, 'witness_document': source, 'witness_filed': filed}
    # the same document in another version is the same document (review of PR 91, A3): compared by company, type and reference date
    same = guard.get('documents') or {}
    if same.get(source, source) == same.get(document, document):
        return {**info, 'verdict': 'same_document_as_accumulated'}
    if same.get(source, source) in {same.get(d, d) for d in documents_of_sum}:
        return {**info, 'verdict': 'same_document_as_quarter_sum'}
    a = next_document_near(Decimal(witness), side_a, guard['confirm_tolerance'])
    q = next_document_near(Decimal(witness), side_q, guard['confirm_tolerance'])
    return {**info, 'verdict': 'both' if a and q else 'accumulated' if a else 'quarter_sum' if q else 'neither'}


_ORIGINAL = {}


def _original_annual(guard):
    if _ORIGINAL.get('list') is not guard['original_annual']:
        _ORIGINAL.update(list=guard['original_annual'], set=set(guard['original_annual']))
    return _ORIGINAL['set']


def next_document_verdict(accumulated, parts, values, cutoff, guard):
    """The verdict of the later document on a cell whose accumulated route and quarter sum disagree (settings key route_conflict_next_document).

    ``accumulated``: the engine's accumulated route (its calculation has component_periods, component_origins and component_values: prior
    annual, current year to date, prior year to date); ``parts``/``values``: the four accepted quarters and their values; ``cutoff``: the cell's.
    The leg with the larger difference is checked (current: the current year to date against the sum of the current-year quarters; prior: the
    prior year to date against the prior annual minus the sum of the prior-year quarters). Its row's witness is the last version filed on or
    before the cutoff; a witness from the document of the row, or from a document of the sum, in any version, decides nothing. The sum takes
    the whole cell, so the other leg must agree within the tolerance or have its own witness for the sum (review of PR 91, A2). Returns a dict
    whose ``verdict`` is ``quarter_sum`` (the sum holds), or one that keeps the accumulated route: ``accumulated``, ``both``, ``neither``,
    ``other_leg_unconfirmed``, ``annual_restated`` (with ``original_annual`` in the guard: the prior annual of the accumulated route is not the
    original DFP's), ``no_disagreeing_witness``, ``no_witness_at_cutoff``, ``same_document_as_accumulated``,
    ``same_document_as_quarter_sum``, ``row_not_comparable`` (the guard's row is not the value the route read) or ``no_decomposition``."""
    calc = (accumulated or {}).get('calculation') or {}
    periods, origins, components = calc.get('component_periods'), calc.get('component_origins'), calc.get('component_values')
    if (not isinstance(periods, list) or not isinstance(origins, list) or not isinstance(components, list)
            or not len(periods) == len(origins) == len(components) == 3 or any(v is None for v in components)):
        return {'verdict': 'no_decomposition'}
    annual, current, prior = (Decimal(str(v)) for v in components)
    fiscal_start = str(periods[1][0])[:10]
    in_current = [str(p.get('reference_date'))[:10] >= fiscal_start for p in parts]
    sum_current = sum((v for v, c in zip(values, in_current) if c), Decimal(0))
    sum_prior = sum((v for v, c in zip(values, in_current) if not c), Decimal(0))
    legs = {'current': (1, current, sum_current), 'prior': (2, prior, annual - sum_prior)}
    leg = 'current' if abs(current - sum_current) >= abs((annual - prior) - sum_prior) else 'prior'
    other = 'prior' if leg == 'current' else 'current'
    i, side_a, side_q = legs[leg]
    info = {'leg': leg, 'accumulated_side': str(side_a), 'quarter_sum_side': str(side_q)}
    if any(len(origins[k] or []) != 1 for k in (1, 2)):
        return {**info, 'verdict': 'no_decomposition'}
    documents_of_sum = {d for p in parts for d in p.get('component_documents') or []}
    info['row'] = origins[i][0]
    found = {**info, **_next_document_leg(origins[i][0], side_a, side_q, documents_of_sum, cutoff, guard)}
    if found['verdict'] != 'quarter_sum':
        return found
    if 'original_annual' in guard and (len(origins[0] or []) != 1 or origins[0][0] not in _original_annual(guard)):
        # the researcher's decision on Q1 (13/12/2026): the sum wins only where the accumulated route mixes the original annual with a
        # restated year to date; an accumulated route read wholly in the restated documents is the newest number, and it stays
        found['verdict'] = 'annual_restated'
        return found
    j, other_a, other_q = legs[other]
    found.update(other_leg=other, other_accumulated_side=str(other_a), other_quarter_sum_side=str(other_q))
    if next_document_near(other_q, other_a, guard['confirm_tolerance']):
        return found
    second = _next_document_leg(origins[j][0], other_a, other_q, documents_of_sum, cutoff, guard)
    found['other_leg_verdict'] = second['verdict']
    if second['verdict'] != 'quarter_sum':
        found['verdict'] = 'other_leg_unconfirmed'
    return found


def _missing_scope_validator(calculation, reason):
    """A missing TTM validator is redundant when all four scoped quarters passed.

    A numeric failed validator remains a conflict, not a missing bridge.
    """
    if calculation.get('restriction') == reason:
        inputs = calculation.get('inputs', [])
        return len(inputs) >= 2 and inputs[1].get('value') is None
    return False


def _implied_ok(entry):
    """A pair that carries what the next ITR implies also carries the end of the first quarter and the value of each row with the wrong number."""
    values = entry.get('first_quarter_values')
    if (not isinstance(entry.get('end_date'), str) or len(entry['end_date']) != 10 or not isinstance(values, dict) or entry['first_quarter'] not in values
            or any(not isinstance(k, str) or not isinstance(v, str) for k, v in values.items())):
        return False
    try:
        return isinstance(entry['implied'], str) and all(Decimal(v).is_finite() for v in [entry['implied'], *values.values()])
    except ArithmeticError:
        return False


def validate_accepted_settings(settings):
    """Return the declared additive flows, or [] when the route is not configured."""
    if not settings:
        return []
    if (settings.get('mode') not in {'accepted_observation_quarters', 'accepted_series_complete'} or not settings.get('version')
            or settings.get('schema_version') != 1):
        raise ValueError('Invalid accepted-quarter contract')
    rules = settings['flows']
    if any(r.get('kind') != 'additive_flow' or r['quarter'] == r['ttm'] for r in rules):
        raise ValueError('Accepted-quarter recipes require explicitly declared additive flows')
    for name in ('dfc_method_guard', 'basis_status_evidence', 'presentation_break_guard', 'route_conflict_accumulated', 'superseded_version_guard',
                 'accumulated_contradiction_guard', 'route_conflict_next_document'):
        if name in settings and (not isinstance(settings[name], dict) or not settings[name].get('version')):
            raise ValueError(name + ' requires a version')
    superseded = settings.get('superseded_version_guard')
    if superseded and (not isinstance(superseded.get('superseded'), dict)
                       or any(not isinstance(k, str) or not isinstance(v, str) or len(v) != 10 for k, v in superseded['superseded'].items())):
        raise ValueError('superseded_version_guard requires superseded (document key to the filing date of the version that supersedes it)')
    contradicted = settings.get('accumulated_contradiction_guard')
    if contradicted and (not isinstance(contradicted.get('contradicted'), dict)
                         or any(not isinstance(k, str) or not isinstance(v, dict) or not v.get('case') or not v.get('document_key')
                                or not isinstance(v.get('quarter_alone'), str) or not v['quarter_alone'] or not isinstance(v.get('verdicts'), list)
                                or any(not isinstance(v.get(n, []), list) or any(not isinstance(x, str) for x in v.get(n, []))
                                       for n in ('same_year_to_date', 'same_quarter_alone'))
                                or any(not isinstance(x, list) or len(x) != 3 or not isinstance(x[0], str) or len(x[0]) != 10
                                       or x[1] not in (ACCUMULATED_WRONG, ALONE_WRONG, 'inconclusive') for x in v['verdicts'])
                                for k, v in contradicted['contradicted'].items())):
        raise ValueError('accumulated_contradiction_guard requires contradicted (canonical_id of the year-to-date row to its case, document_key, '
                         'quarter_alone and verdicts [filing date, verdict, document_key] of the next ITR)')
    first = (contradicted or {}).get('first_quarter')
    if first is not None and (not isinstance(first, list) or any(
            not isinstance(e, dict) or any(not isinstance(e.get(n), str) or not e[n] for n in ('case', 'first_quarter', 'document_key', 'next_itr',
                                                                                              'year_to_date', 'quarter_alone'))
            or not isinstance(e.get('since'), str) or len(e['since']) != 10 or not isinstance(e.get('verdicts'), list)
            or any(not isinstance(e.get(n, []), list) or any(not isinstance(x, str) for x in e.get(n, []))
                   for n in ('same_first_quarter', 'same_year_to_date', 'same_quarter_alone'))
            or any(not isinstance(x, list) or len(x) != 3 or not isinstance(x[0], str) or len(x[0]) != 10
                   or x[1] not in (FIRST_WRONG, NEXT_WRONG, 'inconclusive') for x in e['verdicts'])
            or (e.get('dva_verdict') is not None and (not isinstance(e['dva_verdict'], list) or len(e['dva_verdict']) != 3
                                                       or not isinstance(e['dva_verdict'][0], str) or len(e['dva_verdict'][0]) != 10
                                                       or e['dva_verdict'][1] not in (FIRST_WRONG, NEXT_WRONG)))
            or (e.get('implied') is not None and not _implied_ok(e)) for e in first)):
        raise ValueError('accumulated_contradiction_guard first_quarter requires a list of pairs: case, first_quarter, document_key, next_itr, since '
                         '(the filing date of the next ITR), year_to_date, quarter_alone and verdicts [filing date, verdict, document_key]; '
                         'with implied, also end_date and first_quarter_values (canonical_id to value)')
    following = settings.get('route_conflict_next_document')
    if following and _NEXT_CHECKED.get(id(following)) is not following:
        lists = following.get('lists')
        if (not settings.get('route_conflict_accumulated') or not isinstance(following.get('rows'), dict) or not isinstance(lists, list)
                or isinstance(following.get('confirm_tolerance'), bool) or not isinstance(following.get('confirm_tolerance'), (int, float))
                or not 0 < following['confirm_tolerance'] < 0.5
                or any(not isinstance(e, list) or len(e) != 3 or not isinstance(e[0], str) or not isinstance(e[1], str) or not isinstance(e[2], int)
                       or not 0 <= e[2] < len(lists) for e in following['rows'].values())
                or any(not isinstance(w, list) or len(w) != 3 or not isinstance(w[0], str) or len(w[0]) != 10 or not isinstance(w[1], str)
                       or not isinstance(w[2], str) for ws in lists for w in ws)
                or not isinstance(following.get('documents'), dict)
                or not isinstance(following.get('original_annual', []), list)
                or any(not isinstance(k, str) or not isinstance(v, str) for k, v in following['documents'].items())):
            raise ValueError('route_conflict_next_document requires route_conflict_accumulated, confirm_tolerance between 0 and 0.5, rows '
                             '(canonical_id to [value, document_key, index of its list]), lists ([filing date, implied value, document_key] by date) and documents '
                             '(document_key to the document it is a version of)')
        _NEXT_CHECKED.clear()
        _NEXT_CHECKED[id(following)] = following
    reread = (superseded or {}).get('reread_in_force')
    if reread is not None and _REREAD_CHECKED.get(id(reread)) is not reread and (not isinstance(reread, dict) or any(not isinstance(reread.get(k), t) for k, t in (('versions', dict), ('rows', dict), ('undated', list)))
                               or any(not isinstance(e, dict) or e.get('document_key') not in reread['versions']
                                      or len(e.get('later') or []) != len(reread['versions'][e['document_key']]) for e in reread['rows'].values())
                               or not isinstance(reread.get('block_both_sides_when_later_differs', False), bool)
                               or not isinstance(reread.get('proofs'), dict) or not isinstance(reread['proofs'].get('of'), dict)
                               or not isinstance(reread['proofs'].get('lists'), list)
                               or any(not isinstance(i, int) or not 0 <= i < len(reread['proofs']['lists']) for i in reread['proofs']['of'].values())
                               or any(not isinstance(r, list) or len(r) != 3 or not isinstance(r[0], str) or len(r[0]) != 10
                                      for rows in reread['proofs']['lists'] for r in rows)):
        raise ValueError('superseded_version_guard reread_in_force requires versions, rows (one later entry per version of the document), undated '
                         'and proofs (of: canonical_id to the index of its list; lists: [filing date, value, canonical_id] of the rows of the same account and window); '
                         'block_both_sides_when_later_differs, when present, is true or false')
    if reread is not None:
        _REREAD_CHECKED.clear()  # checked once per list, not on every observation (7,290 rows in the conference of 09/12/2026)
        _REREAD_CHECKED[id(reread)] = reread
    guard = settings.get('dfc_method_guard')
    if guard and (not isinstance(guard.get('exclude'), list) or not isinstance(guard.get('origin_methods'), dict)
                  or set(guard['origin_methods'].values()) - {'DFC_MI', 'DFC_MD'}):
        raise ValueError('dfc_method_guard requires exclude and origin_methods (canonical_id to DFC_MI or DFC_MD)')
    breaks = settings.get('presentation_break_guard')
    if breaks and (not isinstance(breaks.get('breaks'), list) or any(not {'quarter', 'company_id', 'consolidated', 'reference_date'} <= set(b) for b in breaks['breaks'])
                   or {b['quarter'] for b in breaks['breaks']} - {r['quarter'] for r in rules}):
        raise ValueError('presentation_break_guard requires breaks with quarter (a declared flow), company_id, consolidated and reference_date')
    if breaks and set(breaks.get('quarters') or []) - {r['quarter'] for r in rules}:
        raise ValueError('presentation_break_guard quarters must be declared flows')
    if breaks and any(not {'company_id', 'consolidated', 'reference_date', 'action', 'proof'} <= set(o) or o['action'] not in OVERRIDE_ACTIONS
                      or (o['action'] == 'proven_value' and not _proven_value_ok(o)) for o in breaks.get('overrides') or []):
        raise ValueError('presentation_break_guard overrides require company_id, consolidated, reference_date, proof and action keep_sum, empty or '
                         'proven_value (with value, documents, accounts and known_at)')
    if settings.get('profit_identity_family'):
        from marketdata.services import profit_identity
        profit_identity.validate(settings['profit_identity_family'])
    if settings.get('dre_single_route'):
        from marketdata.services import dre_route
        dre_route.validate(settings['dre_single_route'])
    if settings.get('mixed_basis_guard'):
        from marketdata.services import mixed_basis
        mixed_basis.validate(settings['mixed_basis_guard'])
    return rules


def apply_accepted_quarters(index, settings):
    if not validate_accepted_settings(settings):
        return []
    changes = []
    for (company, end), group in sorted(index.items()):
        changes += accept_key(company, end, group, lambda d, v: index.get((company, d), {}).get(v), settings)
    return changes


def _route_availability(row, cutoff):
    """When a route the engine computed for this cell was known: its cutoff, or the later one a deferred cell was completed at."""
    known_from = max(cutoff or '', row.get('result_available_from') or '') or None
    return {'result_available_from': known_from, 'result_known_at_observation_cutoff': bool(cutoff) and known_from <= cutoff}


def accept_key(company, end, group, part, settings):
    """Accepted-quarter TTMs of one observation; ``part(date, variable)`` returns a quarterly row.

    Parts are read, never written; a precomputed ``__lineage_sha256`` stands in for
    hashing their ``calculation_json`` (so callers need not keep that text).
    """
    rules = validate_accepted_settings(settings)
    changes = []
    complete = settings['mode'] == 'accepted_series_complete'
    dates = quarter_ends(end, settings.get('fiscal_calendar'))
    if not dates:
        return changes
    first = date.fromisoformat(dates[0])
    if first.month in (3, 6, 9, 12):
        start = date(first.year, ((first.month - 1) // 3) * 3 + 1, 1).isoformat()
    else:
        from marketdata.analytics.knowledge_quarters import quarter_start
        start = quarter_start(dates[0])
    for rule in rules:
        target = group.get(rule['ttm'])
        if target is None:
            raise ValueError('TTM output absent from schema: ' + rule['ttm'])
        # before anything reads the engine's routes, and also where the accepted quarters are incomplete
        contradicted, withdrawn, confirmed = (_contradicted_routes(target, end, settings['accumulated_contradiction_guard'])
                                              if settings.get('accumulated_contradiction_guard') else ({}, None, None))
        if withdrawn is not None:  # the dependents are recomputed even where the sum does not take the cell
            changes.append({'company_id': company, 'reference_date': end, 'variable': rule['ttm'],
                'previous_value': withdrawn, 'value': None, 'contract_version': settings['version']})
        if settings.get('presentation_break_guard'):
            decided_empty = _withdrawn_by_person(target, company, end, rule['quarter'], settings['presentation_break_guard'])
            if decided_empty is not None:
                changes.append({'company_id': company, 'reference_date': end, 'variable': rule['ttm'],
                    'previous_value': decided_empty, 'value': None, 'contract_version': settings['version']})
        parts = [part(d, rule['quarter']) for d in dates]
        missing = [p for p in parts if p is None or p.get('value') is None or p.get('reasons')]
        if missing:
            # the sum fails only because of quarters the engine left without proof: the cell says so (review of PR 178, M1)
            if target['value'] is None and all(p is not None and UNPROVED_LINE in (p.get('reasons') or []) for p in missing):
                target['reasons'] = sorted({*(target.get('reasons') or []), *(r for p in missing for r in p['reasons'])})
            continue
        values = [Decimal(str(p.get('value_decimal') or p['value'])) for p in parts]
        original_parts = list(parts)
        if not all(v.is_finite() for v in values):
            continue
        blockers, proven, kept_by_person = [], None, False
        for field in ['company_id', 'consolidated', 'comparability_policy_sha256']:
            vals = {p.get(field) for p in [target, *parts]}
            if len(vals) != 1 or None in vals:
                blockers.append('accepted_quarters_dimension_mismatch:' + field)
        units = {p.get('unit') for p in parts}
        if len(units) != 1 or None in units or (target.get('unit') is not None and target['unit'] not in units):
            blockers.append('accepted_quarters_dimension_mismatch:unit')
        if settings.get('dfc_method_guard') and _dfc_methods_differ(parts, settings['dfc_method_guard']):
            blockers.append('accepted_quarters_dfc_methods_differ_in_excluded_scope')
        if settings.get('presentation_break_guard'):
            breaks, overrides = _presentation_breaks(settings['presentation_break_guard'])
            quarters = set(settings['presentation_break_guard'].get('quarters') or {b[0] for b in breaks})
            override = (overrides.get((company, bool(target.get('consolidated')), end)) or {}) if rule['quarter'] in quarters else {}
            # a cell a person read counts as a break even when the rule does not see it (Hapvida 1T24 and 2T24: the first quarter has no quarter
            # alone to compare, and in the second both years to date changed together)
            if override or any((rule['quarter'], p.get('company_id'), bool(p.get('consolidated')), str(p.get('reference_date'))[:10]) in breaks for p in parts):
                # a person read the documents of this TTM (step 5a, 30/11/2026): the sum stands, neither route does, or the value the documents give
                if override.get('action') == 'keep_sum':
                    kept_by_person = True
                    target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) | {PRESENTATION_BREAK, OVERRIDE_SUM})
                else:
                    blockers.append(PRESENTATION_BREAK)
                    if override.get('action') == 'empty':
                        blockers.append(OVERRIDE_EMPTY)
                    elif override.get('action') == 'proven_value':
                        proven = override
        cutoff = target.get('knowledge_date')
        if not cutoff or any(not p.get('knowledge_date') or p['knowledge_date'] > cutoff for p in parts):
            blockers.append('accepted_quarter_not_available_at_final_cutoff')
        if any(not p.get('canonical_components') or not p.get('component_documents') for p in parts):
            blockers.append('accepted_quarter_source_metadata_missing')
        superseded_documents, reread, reread_failure = {}, None, None
        if settings.get('superseded_version_guard') and cutoff:
            later = settings['superseded_version_guard']['superseded']
            superseded_documents = {d: later[d] for p in parts for d in p.get('component_documents') or [] if d in later and later[d] <= str(cutoff)[:10]}
            if superseded_documents and settings['superseded_version_guard'].get('reread_in_force'):
                # decision of 09/12/2026: each quarter of a superseded document is computed again, by its own calculation, from the same rows read in
                # the version in force at the cell's cutoff (marketdata/services/version_in_force.py); where that is not possible the sum stays blocked
                from marketdata.services import version_in_force
                reread = []
                try:
                    for i, p in enumerate(parts):
                        if any(d in superseded_documents for d in p.get('component_documents') or []):
                            text = p['__calculation_json'] if '__calculation_json' in p else p.get('calculation_json')
                            value, origins, documents, changed, proofs = version_in_force.reread(p, text, settings['superseded_version_guard']['reread_in_force'], cutoff)
                            reread.append({'reference_date': p.get('reference_date'), 'accepted_value_decimal': str(values[i]), 'value_decimal': str(value),
                                           'canonical_components': origins, 'component_documents': documents, 'rows_changed': changed,
                                           **({'unchanged_side_proven': proofs} if proofs else {})})
                            values[i] = value
                            parts[i] = {**p, 'canonical_components': origins, 'component_documents': documents}
                except version_in_force.NotReread as failure:
                    reread, reread_failure = None, {'reference_date': p.get('reference_date'), 'cause': failure.args[0]}
                    values = [Decimal(str(q.get('value_decimal') or q['value'])) for q in original_parts]
                    parts = list(original_parts)
            if superseded_documents and reread is None:
                blockers.append(SUPERSEDED)
        contradicted_parts = {}
        if settings.get('accumulated_contradiction_guard'):
            # the accepted quarters read the same rows: the quarter alone, or the year to date in a quarter derived from it
            barred = _contradicted_rows(settings['accumulated_contradiction_guard'], cutoff)
            contradicted_parts = {o: barred[o] for p in parts for o in p.get('canonical_components') or [] if o in barred}
            if contradicted_parts:
                blockers.append(QUARTER_CONTRADICTED if any('first_quarter' not in e for e in contradicted_parts.values()) else FIRST_QUARTER_CONTRADICTED)
        original_calc = json.loads(target.get('calculation_json') or '{}')
        hard_reasons = set(target.get('reasons') or []) - SOFT_REASONS
        if contradicted or contradicted_parts:
            # a route is out, so its disagreement with the other is not a conflict between two valid routes (09/12/2026)
            hard_reasons -= ACCUMULATED_CAUSES | QUARTER_CAUSES | {'valid_ttm_routes_disagree'}
        if rule['quarter'] == 'dda_income_quarter':
            for reason in ['DVA_structure_not_reconciled','DVA_other_retentions_or_scope_unknown',
                           'continuing_operations_scope_unresolved']:
                if _missing_scope_validator(original_calc, reason):hard_reasons.discard(reason)
        if rule['quarter'] == 'dda_estimated_quarter':
            hard_reasons -= {'estimated_DDA_no_valid_period_candidate'}
            hard_reasons = {r for r in hard_reasons if not r.startswith('mapping_or_source_unavailable:')}
        statuses = HARD_STATUSES | BASIS_HARD_STATUSES if settings.get('basis_status_evidence') else HARD_STATUSES
        if target['value'] is None and (hard_reasons or _hard_evidence(original_calc, start, end, statuses)):
            blockers.append('existing_ttm_scope_or_conflict_requires_resolution')
        # the evidence inside a route the guard barred is that route's (008893 in 2023-09: the rejected derivation of the wrong quarter alone, in
        # the engine's sum); the accumulated route answers only for what is outside it (conference of 09/12/2026, part I2)
        other_hard = bool(hard_reasons)
        if confirmed is not None and target['value'] is None:
            # an inconclusive next ITR closes with neither row, and the accumulated route of the later cells reads that ITR's own year to date:
            # nothing proves it either (010472 in 2015-09; conference of 09/12/2026, part I3). Without a next ITR the route reads other documents
            read = ((_ttm_selection(original_calc, end) or {}).get('quarter_sum_route') or {}).get('contradicted_rows') or {}
            other_hard = other_hard or any(e.get('state') == 'inconclusive' for e in [*read.values(), *contradicted_parts.values()])
        if not other_hard and confirmed is not None and target['value'] is None:
            pruned = json.loads(json.dumps(original_calc))
            (_ttm_selection(pruned, end) or {}).update({key: None for key in contradicted})
            other_hard = _hard_evidence(pruned, start, end, statuses)
        alerts = []
        if complete:
            # The accepted series is authoritative under this explicit
            # convention. Old reconstruction restrictions are alternatives,
            # not quality findings on the four selected quarterly values.
            alerts = [b for b in blockers if b in {
                'accepted_quarters_dimension_mismatch:consolidated',
                'accepted_quarter_not_available_at_final_cutoff',
                'existing_ttm_scope_or_conflict_requires_resolution'}]
            blockers = [b for b in blockers if b not in alerts]
        if proven is not None or kept_by_person:
            # the person read the documents of this very cell: the conflict the engine found is what the reading decided (25/12/2026: the conflict rule
            # took 004448 in 2026-03 back from the sum, and 022179 in 2014-09 lost the proven value)
            decided = [b for b in blockers if b == 'existing_ttm_scope_or_conflict_requires_resolution']
            if proven is not None and SUPERSEDED in blockers and not any(
                    key.rsplit('|', 1)[-1] in proven['documents'] and filed <= str(cutoff)[:10] for key, filed in later.items()):
                # the value comes from the documents of the exception, all in force at the cutoff, and not from the quarters: a superseded document
                # among theirs says nothing of it (26/12/2026: 024392 in 2024, whose fourth quarter of 2023 is from the first DFP, stayed empty)
                decided.append(SUPERSEDED)
            blockers, alerts = [b for b in blockers if b not in decided], alerts + decided
        total = sum(values)
        candidate = {'method': 'sum_four_accepted_observation_quarters', 'version': settings['version'],
                     'window_start': start, 'window_end': end, 'cutoff': cutoff, 'value_decimal': str(total),
                     'blockers': blockers, 'alerts': alerts, 'mode': settings['mode'], 'components': [{k: p.get(k) for k in
                         ['company_id', 'reference_date', 'variable', 'value', 'value_decimal',
                          'knowledge_date', 'observation_document', 'component_documents',
                          'canonical_components', 'consolidated', 'unit', 'evidence_class',
                          'hypothesis_dependent', 'calculation_route']} | {
                              'lineage_sha256': p['__lineage_sha256'] if '__lineage_sha256' in p else
                              hashlib.sha256((p.get('calculation_json') or '{}').encode()).hexdigest()}
                          # a quarter only known after its own cutoff says so; the others keep the same text
                          | ({'result_available_from': p['result_available_from']} if (p.get('result_available_from') or '') > (p.get('knowledge_date') or '9999') else {})
                          for p in original_parts]}
        if contradicted_parts:
            candidate['contradicted_rows'] = dict(sorted(contradicted_parts.items()))
            candidate['accumulated_contradiction_guard'] = settings['accumulated_contradiction_guard']['version']
        if superseded_documents:
            candidate['superseded_documents'] = dict(sorted(superseded_documents.items()))
            candidate['superseded_version_guard'] = settings['superseded_version_guard']['version']
            if reread is not None:
                candidate['reread_in_version_in_force'] = reread
            elif reread_failure is not None:
                candidate['not_reread_in_version_in_force'] = reread_failure
        if proven is not None and (not cutoff or str(proven['known_at'])[:10] > cutoff):
            blockers.append(OVERRIDE_LATE)  # point in time: a value proven by documents filed after the cell's cutoff is not known at it
        accumulated, accumulated_cause = (_accumulated_route(original_calc, end) if PRESENTATION_BREAK in blockers and target['value'] is None
                                          and proven is None else (None, None))
        if accumulated is not None:
            candidate['presentation_break_route'] = {'value_decimal': str(accumulated['value']), 'formula': accumulated.get('formula'),
                                                     'origins': accumulated.get('origins')}
        conflict_route, conflict_quarter_sum = None, None
        if settings.get('route_conflict_accumulated') and target['value'] is None and proven is None and not kept_by_person and accumulated is None:
            selection = _ttm_selection(original_calc, end)
            if selection and selection.get('comparison') == 'conflict':
                a, q = selection.get('accumulated_route') or {}, selection.get('quarter_sum_route') or {}
                if all(isinstance(x, dict) and x.get('value') is not None and not x.get('reasons') for x in (a, q)) and Decimal(str(a['value'])).is_finite():
                    conflict_route, conflict_quarter_sum = a, q['value']
        next_document = None
        if conflict_route is not None and settings.get('route_conflict_next_document'):
            # decision of 13/12/2026 (restated view): the side an independent later document confirms holds; without it, the accumulated route
            next_guard = settings['route_conflict_next_document']
            next_document = next_document_verdict(conflict_route, parts, values, cutoff, next_guard)
            candidate['route_conflict_next_document'] = {**next_document, 'guard_version': next_guard['version']}
            # only the conflict between the two routes is decided: another hard cause of the cell keeps it (review of PR 91, M1)
            pruned = json.loads(json.dumps(original_calc))
            (_ttm_selection(pruned, end) or {}).update(accumulated_route=None, quarter_sum_route=None)
            other_cause = bool(hard_reasons - {'valid_ttm_routes_disagree'}) or _hard_evidence(pruned, start, end, statuses)
            if next_document['verdict'] == 'quarter_sum' and other_cause:
                candidate['route_conflict_next_document']['other_hard_cause'] = True
            if (next_document['verdict'] == 'quarter_sum' and not other_cause
                    and set(blockers) <= {'existing_ttm_scope_or_conflict_requires_resolution'}):
                candidate['route_conflict_next_document']['accumulated_route_value'] = str(conflict_route['value'])
                conflict_route = None
                blockers[:] = []  # the conflict the engine found is the one the later document decided (the candidate keeps this list)
            else:
                next_document = None
        # Keep a valid annual/current-cut route; equality is not proof of basis.
        if target['value'] is not None:
            candidate['decision'] = 'existing_valid_route_preserved'
            candidate['difference_from_selected'] = str(total - Decimal(str(target.get('value_decimal') or target['value'])))
            if Decimal(candidate['difference_from_selected']) != 0:
                target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) |
                    {'accepted_vintages_alternative_differs_from_selected_TTM'})
        elif proven is not None and blockers == [PRESENTATION_BREAK]:
            candidate['decision'] = 'presentation_break_proven_value'
            value = Decimal(str(proven['value']))
            candidate['presentation_break_proven_value'] = {'value_decimal': str(value), 'documents': sorted(proven['documents']),
                                                            'accounts': sorted(proven['accounts']), 'known_at': str(proven['known_at'])[:10], 'proof': proven['proof']}
            target.update(value=float(value), value_decimal=str(value), reasons=[], status='available', unit=next(iter(units)),
                formula=PROVEN_ROUTE, calculation_route=PROVEN_ROUTE, evidence_class='documented_value_read_by_person', hypothesis_dependent=False,
                canonical_components=sorted(proven['accounts']), component_documents=sorted(proven['documents']))
            if complete:
                target.update(result_available_from=cutoff, result_known_at_observation_cutoff=True,
                              accepted_series_source_scopes=sorted({str(target.get('consolidated'))}))
            target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) | set(alerts) | {PRESENTATION_BREAK, OVERRIDE_VALUE})
            changes.append({'company_id': company, 'reference_date': end, 'variable': rule['ttm'],
                'previous_value': None, 'value': float(value), 'contract_version': settings['version']})
        elif accumulated is not None and blockers == [PRESENTATION_BREAK]:
            candidate['decision'] = 'presentation_break_accumulated_route'
            value = Decimal(str(accumulated['value']))
            target.update(value=float(value), value_decimal=str(value), reasons=[], status='available', unit=next(iter(units)),
                formula=BREAK_ROUTE, calculation_route=BREAK_ROUTE, evidence_class='accumulated_route_continuity_hypothesis', hypothesis_dependent=True)
            if accumulated.get('origins'):
                target['canonical_components'] = sorted(accumulated['origins'])
            if complete:
                # the engine computed the route at this cell's cutoff, from documents known by then
                target.update(_route_availability(target, cutoff), accepted_series_source_scopes=sorted({str(target.get('consolidated'))}))
            target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) | set(alerts) | {PRESENTATION_BREAK})
            target['hypotheses_json'] = json.dumps(json.loads(target.get('hypotheses_json') or '[]') + [{
                'hypothesis': 'prior_annual_comparable_to_current_year_to_date_across_presentation_break', 'contract_version': settings['version'],
                'guard_version': settings['presentation_break_guard']['version'], 'cutoff': cutoff}], ensure_ascii=False)
            changes.append({'company_id': company, 'reference_date': end, 'variable': rule['ttm'],
                'previous_value': None, 'value': float(value), 'contract_version': settings['version']})
        elif conflict_route is not None and set(blockers) <= {'existing_ttm_scope_or_conflict_requires_resolution'}:
            # the researcher's rule of 08/12/2026: where the engine's accumulated route and its quarter sum disagree, the accumulated one
            candidate['decision'] = 'route_conflict_accumulated_route'
            value = Decimal(str(conflict_route['value']))
            target.update(value=float(value), value_decimal=str(value), reasons=[], status='available', unit=next(iter(units)),
                formula=CONFLICT_ROUTE, calculation_route=CONFLICT_ROUTE, evidence_class='accumulated_route_continuity_hypothesis', hypothesis_dependent=True)
            if conflict_route.get('origins'):
                target['canonical_components'] = sorted(conflict_route['origins'])
            if complete:
                target.update(_route_availability(target, cutoff), accepted_series_source_scopes=sorted({str(target.get('consolidated'))}))
            target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) | set(alerts) | {CONFLICT_ROUTE})
            target['hypotheses_json'] = json.dumps(json.loads(target.get('hypotheses_json') or '[]') + [{
                'hypothesis': 'accumulated_route_preferred_over_disagreeing_quarter_sum', 'contract_version': settings['version'],
                'rule_version': settings['route_conflict_accumulated']['version'], 'cutoff': cutoff,
                'quarter_sum_value': str(conflict_quarter_sum)}], ensure_ascii=False)
            changes.append({'company_id': company, 'reference_date': end, 'variable': rule['ttm'],
                'previous_value': None, 'value': float(value), 'contract_version': settings['version']})
        elif (confirmed is not None and proven is None and accumulated is None and not other_hard
              and set(blockers) <= QUARTER_CAUSES | {'existing_ttm_scope_or_conflict_requires_resolution'}
              and (QUARTER_CAUSES & set(blockers) or 'quarter_sum_route' in contradicted)):
            # second decision of 09/12/2026: the sums read a barred row (the quarter alone, where the next ITR confirmed the year to date, or
            # either row in a later cell) and the engine's accumulated route reads none: it is the next valid route. The same for the first
            # quarter the ITR of the third quarter proved wrong: the year to date of the next ITR holds the first quarter it implies
            candidate['decision'] = 'accumulated_route_quarter_sums_contradicted'
            value = Decimal(str(confirmed['value']))
            target.update(value=float(value), value_decimal=str(value), reasons=[], status='available', unit=next(iter(units)),
                formula=CONFIRMED_ROUTE, calculation_route=CONFIRMED_ROUTE, evidence_class='accumulated_route_continuity_hypothesis', hypothesis_dependent=True)
            if confirmed.get('origins'):
                target['canonical_components'] = sorted(confirmed['origins'])
            if complete:
                target.update(_route_availability(target, cutoff), accepted_series_source_scopes=sorted({str(target.get('consolidated'))}))
            target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) | set(alerts) | {CONFIRMED_ROUTE})
            target['hypotheses_json'] = json.dumps(json.loads(target.get('hypotheses_json') or '[]') + [{
                'hypothesis': 'accumulated_route_over_quarter_sums_that_read_row_contradicted_by_own_document', 'contract_version': settings['version'],
                'guard_version': settings['accumulated_contradiction_guard']['version'], 'cutoff': cutoff}], ensure_ascii=False)
            changes.append({'company_id': company, 'reference_date': end, 'variable': rule['ttm'],
                'previous_value': None, 'value': float(value), 'contract_version': settings['version']})
        elif blockers:
            candidate['decision'] = 'candidate_restricted'
            if SUPERSEDED in blockers and target['value'] is None:
                target['reasons'] = sorted(set(target.get('reasons') or []) | {SUPERSEDED})
            if target['value'] is None:
                target['reasons'] = sorted(set(target.get('reasons') or []) | set(contradicted.values()) | (QUARTER_CAUSES & set(blockers)))
            if PRESENTATION_BREAK in blockers and target['value'] is None:
                target['reasons'] = sorted(set(target.get('reasons') or []) | {PRESENTATION_BREAK} | ({accumulated_cause} if accumulated_cause else set())
                                           | ({OVERRIDE_EMPTY} if OVERRIDE_EMPTY in blockers else set()) | ({OVERRIDE_LATE} if OVERRIDE_LATE in blockers else set()))
        else:
            candidate['decision'] = 'selected'
            target.update(value=float(total), value_decimal=str(total), reasons=[], status='available',
                unit=next(iter(units)),
                formula='sum_four_accepted_observation_quarters', calculation_route='sum_four_accepted_observation_quarters',
                evidence_class='accepted_vintages_continuity_hypothesis', hypothesis_dependent=True,
                canonical_components=sorted({x for p in parts for x in p['canonical_components']}),
                component_documents=sorted({x for p in parts for x in p['component_documents']}))
            assumptions = [h for p in parts for h in json.loads(p.get('hypotheses_json') or '[]')]
            if reread:
                from marketdata.services.version_in_force import WARNING as REREAD
                target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) | {REREAD})
            assumptions.append({'hypothesis': 'accepted_quarters_comparable_across_observation_vintages',
                'contract_version': settings['version'], 'cutoff': cutoff,
                'not_performed': ['new_documentary_review_of_cross_vintage_continuity']})
            target['hypotheses_json'] = json.dumps(assumptions, ensure_ascii=False)
            target['pending_checks'] = sorted({x for p in parts for x in p.get('pending_checks', [])} |
                {'new_documentary_review_of_cross_vintage_continuity'})
            if complete:
                available = max(p.get('result_available_from') or p['knowledge_date'] for p in parts)
                target.update(result_available_from=available,
                    result_known_at_observation_cutoff=available <= cutoff,
                    accepted_series_source_scopes=sorted({str(p['consolidated']) for p in parts}))
                target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) | set(alerts) |
                    {'accepted_series_not_revalidated_as_uniform_documentary_basis'})
            else:
                from marketdata.services.analytical_contract import inherit_late_availability
                inherit_late_availability(target, parts)
            if next_document is not None:
                candidate['decision'] = NEXT_DOCUMENT_DECISION
                target['calculation_warnings'] = sorted(set(target.get('calculation_warnings') or []) | {NEXT_DOCUMENT_SUM})
                target['hypotheses_json'] = json.dumps(json.loads(target['hypotheses_json']) + [{
                    'hypothesis': NEXT_DOCUMENT_SUM, 'contract_version': settings['version'],
                    'rule_version': settings['route_conflict_next_document']['version'], 'cutoff': cutoff,
                    'accumulated_route_value': candidate['route_conflict_next_document']['accumulated_route_value'],
                    'witness_document': next_document['witness_document'], 'witness_value': next_document['witness_value'],
                    'leg': next_document['leg']}], ensure_ascii=False)
            changes.append({'company_id': company, 'reference_date': end, 'variable': rule['ttm'],
                'previous_value': None, 'value': float(total), 'contract_version': settings['version']})
        if 'route_conflict_next_document' in candidate:
            # what decided the cell, whatever the verdict (review of PR 91, M4: a later branch may still take the accumulated route)
            candidate['route_conflict_next_document']['took_quarter_sum'] = candidate.get('decision') == NEXT_DOCUMENT_DECISION
        # the source of an EBITDA cell stays at the root, where the recipes and the panel read it: below it, the disclosed value of last resort
        # would be taken for a calculated one and erased by the empty D&A
        last_resort = original_calc.get('ebitda_last_resort')
        if original_calc.get('method') == 'accepted_quarters_route_selection':
            original_calc = original_calc['original_route']
        target['calculation_json'] = json.dumps({'method': 'accepted_quarters_route_selection',
            'original_route': original_calc, 'accepted_quarters_candidate': candidate}
            | ({'ebitda_last_resort': last_resort} if isinstance(last_resort, dict) else {}), ensure_ascii=False)
    if settings.get('dre_single_route'):
        # researcher's decisions of 08/12/2026: one route for the whole income statement, which contains the rule of the four profit TTMs
        from marketdata.services import dre_route
        changes += dre_route.apply(company, end, group, settings['dre_single_route'], settings['version'])
    elif settings.get('profit_identity_family'):
        # A3 of the stress battery of 08/12/2026: the four profit TTMs on one route (marketdata/services/profit_identity.py)
        from marketdata.services import profit_identity
        changes += profit_identity.apply(company, end, group, settings['profit_identity_family'], settings['version'])
    if settings.get('mixed_basis_guard'):
        # researcher's decision of 29/12/2026: the sum that adds quarters of two accounting bases of the same fiscal year (marketdata/services/mixed_basis.py)
        from marketdata.services import mixed_basis
        changes += mixed_basis.apply(company, end, group, settings['mixed_basis_guard'], settings['version'])
    return changes
