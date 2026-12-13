"""Prior-year stock of a vehicle company, in the integration contract (A1 of the stress battery of 08/12/2026).

In a reorganization the new company (the vehicle) is a shell until it absorbs the operating business. Twelve months later its
balance of a year before is still the shell's: the mean of the current and the prior-year stock falls to about half of the current one,
and every ratio over a mean stock about doubles (Ambev 2014-06: ROA 35.9%; Smiles Fidelidade 2018-06: ROA 70%).

The researcher's rule (08/12/2026, three cards), equal for every company:
- detector: the prior-year ``assets`` known at the cutoff is positive and below 1/``ratio`` of the current ``assets`` (``ratio`` 20);
  with ``detector.prior_zero`` (decision of 13/12/2026, card after finding 7 of the audit of 08/12/2026) a prior-year ``assets`` of zero
  fires too: zero is the shell at its extreme (020540 2011-12: 6.5 billion against zero). With ``detector.oldest_in_window`` (decision of
  13/12/2026, second card, after the independent review of PR 88), an observation without the prior-year ``assets`` compares the current one
  with the company's own oldest balance inside the twelve-month window known at the cutoff (``knowledge_date`` on or before the current
  one's): a shell that received the business in the middle of the window is still a shell at its start (026441 2022-03: R$ 10 thousand
  at 30/06/2021, 12 billion at 31/12/2021), and the rule needs no fiscal calendar (a fiscal year ending outside December is covered).
  The first card (12:30) said the end of the previous fiscal year; the second replaced it. The evidence of the cell says which balance
  fired (``basis``, ``prior_observation``) and the scope of both observations. Without either balance nothing changes. With
  ``detector.zero_confirmed`` (decision of 13/12/2026, card "Só zero confirmado conta", after the document check of the zeros), a prior-year
  ``assets`` of zero counts only when the company's own balance at the prior-year quarter end, from its own document known at the cutoff,
  is also zero or does not exist: in the CVM open data a zero alone does not tell a real zero from a comparative column left blank (020540
  2011-12: zero in the comparative of the DFP 2011, R$ 1.5 billion in the DFP 2010). When that own balance is positive it replaces the
  zero (``basis`` ``own_prior_year_balance_over_zero``) and the ratio decides; when it is absent (the panel starts in 2011, a company
  without the filing) the zero is not confirmed either, and, with ``oldest_in_window``, the oldest own balance of the window decides as for
  an absent prior-year balance (``oldest_balance_in_window_over_unconfirmed_zero``: 020540 2011-12, R$ 1.5 billion at 31/03/2011); with
  neither, the zero fires;
- when it fires, every mean stock of the observation (``stocks``: assets, equity, invested capital) is NA with the cause
  ``prior_year_stock_of_vehicle_company``, and so is every variable read from them (``dependents``: ROA, ROE, turnover, CFO/assets, ROIC);
- with a documented succession (``successions``: successor, predecessor, accounting effective date and the evidence file with its sha256)
  whose effective date is on or before the first day of the twelve-month window, the predecessor's stock at the prior-year quarter end
  replaces the shell's, labeled with the hypothesis ``prior_year_stock_of_documented_predecessor``. Only then the flows of the
  twelve months and both stocks describe the same business. The predecessor's row must be known at the successor's cutoff
  (knowledge_date), else the cell is NA with the cause ``predecessor_stock_not_known_at_cutoff``; a predecessor row that is absent or
  not positive gives ``predecessor_stock_unavailable``. A dependent that is not an output of a contract recipe cannot be recomputed here
  and is NA with ``vehicle_predecessor_dependent_not_recomputed``.

Twelve-month flows (fourth card of 08/12/2026, optional keys ``flows`` and ``growth``, fnmatch patterns): when the detector fires and no documented
succession has its effective date on or before the first day of the twelve-month window, the twelve months still add quarters of the shell
(AES Brasil 2021-03: revenue TTM zero). The observation's variables matching ``flows`` are NA with ``twelve_month_flow_of_vehicle_company``,
and, at the observation four quarters later, the growth over that base (``growth``) is NA with ``growth_base_of_vehicle_company``. The cross-row
growth of the next year reads the TTM of the vehicle observation, now NA, and the gap diagnostics follow its cause.

Any observation variable ending in ``_average`` that is not listed in ``stocks`` stops the pass: a new mean stock has to be classified
before it can escape the rule. Off when the contract has no ``vehicle_prior_year_stock`` key, so earlier contracts give the same output.
"""
from datetime import date, timedelta
from decimal import Decimal
from fnmatch import fnmatchcase
import hashlib
import json
from pathlib import Path

from marketdata.analytics.knowledge_quarters import quarter_end
from marketdata.utils.paths import localizar

KEY = 'vehicle_prior_year_stock'
NA_REASON = 'prior_year_stock_of_vehicle_company'
NOT_KNOWN = 'predecessor_stock_not_known_at_cutoff'
UNAVAILABLE = 'predecessor_stock_unavailable'
NOT_RECOMPUTED = 'vehicle_predecessor_dependent_not_recomputed'
FLOW_REASON = 'twelve_month_flow_of_vehicle_company'
GROWTH_REASON = 'growth_base_of_vehicle_company'
OLDEST_IN_WINDOW = '__oldest_in_window__'  # key namespace of the own-company oldest balance of the window in the predecessor index
OWN_PRIOR_YEAR = '__own_prior_year__'  # key namespace of the own-company balance at the prior-year quarter end, from its own document
REASONS = (NA_REASON, NOT_KNOWN, UNAVAILABLE, NOT_RECOMPUTED, FLOW_REASON, GROWTH_REASON)
HYPOTHESIS = 'prior_year_stock_of_documented_predecessor'
STOCK_FIELDS = ('average', 'current', 'prior')
SUCCESSION_FIELDS = ('company_id', 'predecessor_company_id', 'effective_date', 'evidence', 'evidence_sha256')


def validate(settings, check_evidence=True):
    """The checked settings, or None when the key is absent. Raises on a malformed rule or an evidence file whose sha256 differs."""
    if not settings:
        return None
    for field in ('version', 'ratio', 'detector', 'stocks', 'dependents'):
        if settings.get(field) in (None, '', []):
            raise ValueError(f'{KEY}: falta {field}')
    if not float(settings['ratio']) > 1:
        raise ValueError(f'{KEY}: ratio deve ser maior que 1')
    detector = settings['detector']
    if not detector.get('current') or not detector.get('prior'):
        raise ValueError(f'{KEY}: detector requer current e prior')
    for flag in ('prior_zero', 'oldest_in_window', 'zero_confirmed'):
        if flag in detector and not isinstance(detector[flag], bool):
            raise ValueError(f'{KEY}: detector.{flag} tem de ser true ou false')
    averages = set()
    for stock in settings['stocks']:
        if not stock.get('average') or not stock.get('current') or set(stock) - set(STOCK_FIELDS):
            raise ValueError(f'{KEY}: estoque mal formado: {stock}')
        if stock['average'] in averages:
            raise ValueError(f'{KEY}: estoque repetido: {stock["average"]}')
        averages.add(stock['average'])
    if set(settings['dependents']) & averages:
        raise ValueError(f'{KEY}: dependente listado também como estoque')
    for field in ('flows', 'growth'):
        patterns = settings.get(field)
        if patterns is not None and (not isinstance(patterns, list) or not patterns or not all(isinstance(x, str) and x for x in patterns)):
            raise ValueError(f'{KEY}: {field} tem de ser uma lista de padrões')
    seen = set()
    for entry in settings.get('successions') or []:
        missing = [f for f in SUCCESSION_FIELDS if not entry.get(f)]
        if missing:
            raise ValueError(f'{KEY}: sucessão {entry.get("company_id")}: faltam {missing}')
        date.fromisoformat(entry['effective_date'])
        if (entry['company_id'], entry['effective_date']) in seen or entry['company_id'] == entry['predecessor_company_id']:
            raise ValueError(f'{KEY}: sucessão repetida ou circular: {entry["company_id"]}')
        seen.add((entry['company_id'], entry['effective_date']))
        if check_evidence:
            path = localizar(entry['evidence'])
            if not path.is_file() or hashlib.sha256(path.read_bytes()).hexdigest() != entry['evidence_sha256']:
                raise ValueError(f'{KEY}: evidência ausente ou com sha256 diferente: {entry["evidence"]}')
    return settings


def flow_keys(settings, rows):
    """The (company_id, reference_date) whose twelve-month flows still hold the shell: the detector fires and no documented succession has its
    effective date on or before the first day of the window. ``rows``: dicts with company_id, reference_date, variable, value (and value_decimal)."""
    if not settings or not settings.get('flows'):
        return set()
    wanted = {settings['detector']['current'], settings['detector']['prior']}
    groups = {}
    for r in rows:
        if r['variable'] in wanted:
            groups.setdefault((r['company_id'], r['reference_date']), {})[r['variable']] = r
    oldest = oldest_in_window_index(settings, rows)
    return {key for key, group in groups.items()
            if detect(settings, group, oldest.get((OLDEST_IN_WINDOW, *key)), oldest.get((OWN_PRIOR_YEAR, *key))) is not None
            and _succession(settings, *key) is None}


def oldest_in_window_index(settings, rows):
    """{(OLDEST_IN_WINDOW, company_id, reference_date): row of the detector's current variable at the company's oldest balance inside the
    twelve-month window (after the prior-year quarter end, before the observation) with a value, known at the observation's cutoff}
    (``detector.oldest_in_window``). ``rows``: dicts with company_id, reference_date, variable, value (value_decimal) and knowledge_date.
    A row without knowledge_date is never taken: the rule fails on the safe side. With ``detector.zero_confirmed`` the index also holds
    {(OWN_PRIOR_YEAR, company_id, reference_date): the company's own row at the prior-year quarter end, known at the observation's cutoff}."""
    if not settings or not (settings['detector'].get('oldest_in_window') or settings['detector'].get('zero_confirmed')):
        return {}
    current = settings['detector']['current']
    own = {}
    for r in rows:
        if r['variable'] == current and _decimal(r) is not None:
            own.setdefault(r['company_id'], []).append((str(r['reference_date'])[:10], r))
    index = {}
    for company, items in own.items():
        items.sort(key=lambda x: x[0])
        for end, r in items:
            cutoff, start = str(r.get('knowledge_date') or '')[:10], _window_start(end)
            if not cutoff:
                continue
            inside = [(d, x) for d, x in items if start <= d < end and str(x.get('knowledge_date') or '')[:10] and str(x['knowledge_date'])[:10] <= cutoff]
            if inside and settings['detector'].get('oldest_in_window'):
                index[(OLDEST_IN_WINDOW, company, r['reference_date'])] = dict(inside[0][1])
            prior_end = quarter_end(end, -4)
            own_prior = [x for d, x in items if d == prior_end and str(x.get('knowledge_date') or '')[:10]
                         and str(x['knowledge_date'])[:10] <= cutoff]
            if own_prior and settings['detector'].get('zero_confirmed'):
                index[(OWN_PRIOR_YEAR, company, r['reference_date'])] = dict(own_prior[-1])
    return index


def _matching(group, patterns):
    return sorted(v for v in group if any(fnmatchcase(v, p) for p in patterns or []))


def predecessor_companies(settings, companies):
    """The predecessor issuers the successions of ``companies`` name."""
    if not settings:
        return []
    wanted = set(companies)
    return sorted({e['predecessor_company_id'] for e in settings.get('successions') or [] if e['company_id'] in wanted})


def needed_variables(settings):
    return sorted({s['current'] for s in settings['stocks']})


def predecessor_index(settings, rows):
    """{(company_id, reference_date): {variable: row}} of the predecessors' stock rows among ``rows`` (dicts)."""
    if not settings:
        return {}
    predecessors = {e['predecessor_company_id'] for e in settings.get('successions') or []}
    variables = set(needed_variables(settings))
    index = {}
    for r in rows:
        if r['company_id'] in predecessors and r['variable'] in variables:
            index.setdefault((r['company_id'], r['reference_date']), {})[r['variable']] = dict(r)
    return index


def _decimal(row):
    if row is None or row.get('value') is None:
        return None
    return Decimal(str(row['value_decimal'] if row.get('value_decimal') is not None else row['value']))


def _window_start(end):
    return (date.fromisoformat(quarter_end(end, -4)) + timedelta(days=1)).isoformat()


def _succession(settings, company, end):
    start = _window_start(end)
    found = [e for e in settings.get('successions') or [] if e['company_id'] == company and e['effective_date'] <= start]
    return max(found, key=lambda e: e['effective_date']) if found else None


def _set(row, value, reasons, calculation):
    row.update(value=float(value) if value is not None else None, value_decimal=str(value) if value is not None else None,
               reasons=sorted(reasons), status='available' if value is not None else 'unavailable',
               calculation_json=json.dumps(calculation, ensure_ascii=False, sort_keys=True))


def _superseded(row):
    return {'value': row.get('value'), 'formula': row.get('formula'), 'calculation_json': row.get('calculation_json')}


def _add_hypothesis(row, hypothesis):
    if 'hypotheses_json' not in row:
        return
    merged = json.loads(row.get('hypotheses_json') or '[]')
    merged = merged if isinstance(merged, list) else [merged]
    if hypothesis not in merged:
        merged.append(hypothesis)
    row['hypotheses_json'] = json.dumps(merged, ensure_ascii=False)


def detect(settings, group, oldest=None, own_prior=None):
    """(current, prior, basis) when the detector fires on this observation, else None. ``oldest``: the row of the current variable at the
    oldest balance of the window (``oldest_in_window_index``), read only when the prior-year one is absent and ``detector.oldest_in_window``.
    ``own_prior``: the company's own row at the prior-year quarter end (``OWN_PRIOR_YEAR``), read only when the prior-year one is zero and
    ``detector.zero_confirmed``: positive, it replaces the zero; zero or absent, the zero is confirmed."""
    detector = settings['detector']
    current = _decimal(group.get(detector['current']))
    prior, basis = _decimal(group.get(detector['prior'])), 'prior_year_quarter_end'
    if prior is None and detector.get('oldest_in_window') and oldest is not None:
        prior, basis = _decimal(oldest), 'oldest_balance_in_window'
    if current is None or prior is None or current <= 0 or prior < 0:
        return None
    own = _decimal(own_prior)
    if prior == 0 and basis == 'prior_year_quarter_end' and detector.get('zero_confirmed'):
        if own is not None and own > 0:
            prior, basis = own, 'own_prior_year_balance_over_zero'
        elif own is None and detector.get('oldest_in_window') and _decimal(oldest) is not None:
            # without the own prior-year balance the zero is not confirmed: the oldest balance of the window decides, as without a prior
            prior, basis = _decimal(oldest), 'oldest_balance_in_window_over_unconfirmed_zero'
    if prior == 0:
        return (current, prior, basis) if detector.get('prior_zero') else None
    return (current, prior, basis) if prior * Decimal(str(settings['ratio'])) < current else None


def before_recipes(key, group, changed, settings, predecessors, recipe_outputs, flows=frozenset()):
    """Apply the rule to one observation before its recipes. ``flows``: flow_keys of the company. Returns (state for after_recipe, change records)."""
    if not settings:
        return None, []
    unknown = sorted(v for v in group if v.endswith('_average') and v not in {s['average'] for s in settings['stocks']})
    if unknown:
        raise ValueError(f'{KEY}: médias de estoque fora da regra: {unknown}')
    company, end = key
    changes = []
    nulled = {}
    for active, field, reason in ((key in flows, 'flows', FLOW_REASON), ((company, quarter_end(end, -4)) in flows, 'growth', GROWTH_REASON)):
        if not active:
            continue
        for name in _matching(group, settings.get(field)):
            row = group[name]
            previous = row['value']
            _set(row, None, set(row.get('reasons') or []) | {reason},
                 {'method': 'vehicle_twelve_month_flow_na', 'rule': settings['version'], 'reason': reason,
                  'vehicle_observation': end if field == 'flows' else quarter_end(end, -4), 'superseded': _superseded(row)})
            nulled[name] = reason
            if previous is not None:
                changed.add((*key, name))
            changes.append({'company_id': company, 'reference_date': end, 'variable': name, 'previous_value': previous,
                            'value': None, 'contract_version': settings['version']})
    oldest = predecessors.get((OLDEST_IN_WINDOW, company, end))
    own_prior = predecessors.get((OWN_PRIOR_YEAR, company, end))
    found = detect(settings, group, oldest, own_prior)
    if found is None:
        return ({'branch': 'flows', 'nulled': nulled, 'averages': set()} if nulled else None), changes
    current, prior, basis = found
    evidence = {'rule': settings['version'], 'detector': settings['detector'], 'ratio': str(settings['ratio']),
                'current': str(current), 'prior': str(prior)}
    if basis != 'prior_year_quarter_end':  # the old cells keep current, prior and ratio; evidence.detector carries the new flags in every cell
        observed = own_prior if basis == 'own_prior_year_balance_over_zero' else oldest
        evidence.update(basis=basis, prior_observation={k: observed.get(k) for k in ('reference_date', 'knowledge_date', 'observation_document', 'consolidated')},
                        current_consolidated=group[settings['detector']['current']].get('consolidated'))
    elif prior == 0 and settings['detector'].get('zero_confirmed'):  # the zero fired: say what confirmed it
        evidence.update(zero_confirmed_by=({k: own_prior.get(k) for k in ('reference_date', 'knowledge_date', 'observation_document', 'consolidated')}
                                           if own_prior is not None and _decimal(own_prior) is not None else 'no_own_prior_year_balance_known_at_cutoff'))
    succession = _succession(settings, company, end)
    state = {'branch': 'na', 'reason': NA_REASON, 'evidence': evidence, 'averages': {s['average'] for s in settings['stocks']}, 'nulled': nulled}
    replacements = {}
    if succession is not None:
        state['evidence'] = evidence = {**evidence, 'succession': succession, 'window_start': _window_start(end)}
        pred_end = quarter_end(end, -4)
        pred_group = predecessors.get((succession['predecessor_company_id'], pred_end))
        if pred_group is None:
            state['reason'] = UNAVAILABLE
        else:
            cutoff = group[settings['detector']['current']].get('knowledge_date')
            late = [r for r in pred_group.values() if not r.get('knowledge_date') or not cutoff or r['knowledge_date'] > cutoff]
            if late:
                state['reason'] = NOT_KNOWN
            else:
                state.update(branch='predecessor', pred_group=pred_group, pred_end=pred_end)

    def record(name, previous):
        row = group[name]
        if previous != row['value']:
            changed.add((*key, name))
        changes.append({'company_id': company, 'reference_date': end, 'variable': name, 'previous_value': previous,
                        'value': row['value'], 'contract_version': settings['version']})

    if state['branch'] == 'na':
        for name in [s['average'] for s in settings['stocks']] + list(settings['dependents']):
            row = group.get(name)
            if row is None:
                continue  # a mean-stock recipe that runs is set NA again after it (after_recipe); one skipped keeps this NA
            previous = row['value']
            _set(row, None, set(row.get('reasons') or []) | {state['reason']},
                 {'method': 'vehicle_prior_year_stock_na', 'vehicle': evidence, 'superseded': _superseded(row)})
            record(name, previous)
        return state, changes
    # Documented predecessor: its stock at the prior-year quarter end, known at the cutoff, replaces the shell's.
    pred_group = state['pred_group']
    hypothesis = {'hypothesis': HYPOTHESIS, 'rule': settings['version'], 'predecessor_company_id': succession['predecessor_company_id'],
                  'effective_date': succession['effective_date'], 'period_end': state['pred_end'], 'evidence': succession['evidence'],
                  'not_performed': ['proof_that_the_predecessor_perimeter_equals_the_successor_perimeter']}
    for stock in settings['stocks']:
        pred = pred_group.get(stock['current'])
        value = _decimal(pred)
        replacements[stock['average']] = (pred, value)
        if stock.get('prior') and stock['prior'] in group:
            row = group[stock['prior']]
            previous = row['value']
            reasons = set(pred.get('reasons') or []) if pred is not None else {UNAVAILABLE}
            _set(row, value, reasons if value is not None else reasons | {UNAVAILABLE},
                 {'method': 'predecessor_prior_year_stock', 'vehicle': evidence,
                  'predecessor': {k: pred.get(k) for k in ('company_id', 'reference_date', 'knowledge_date', 'observation_document', 'variable')}
                  if pred is not None else None,
                  'predecessor_calculation_json_sha256': hashlib.sha256((pred.get('calculation_json') or '{}').encode()).hexdigest()
                  if pred is not None else None,
                  'superseded': _superseded(row)})
            if pred is not None:
                row['canonical_components'] = sorted(set(pred.get('canonical_components') or []))
                row['component_documents'] = sorted(set(pred.get('component_documents') or []))
            _add_hypothesis(row, hypothesis)
            record(stock['prior'], previous)
    for stock in settings['stocks']:
        name = stock['average']
        row = group.get(name)
        if row is None or name in recipe_outputs:
            continue
        previous = row['value']
        pred, pred_value = replacements[name]
        own = _decimal(group.get(stock['current']))
        reasons = set(group[stock['current']].get('reasons') or []) if stock['current'] in group else {'missing_or_restricted_component'}
        if 'external_accounting_break_crossed' in set(row.get('reasons') or []):
            reasons.add('external_accounting_break_crossed')
        if pred_value is None or pred_value <= 0:
            reasons.add(UNAVAILABLE)
        if own is None:
            reasons.add('missing_or_restricted_component')
        elif own <= 0:
            reasons.add('nonpositive_stock_endpoint')
        value = None if reasons else (own + pred_value) / Decimal(2)
        _set(row, value, reasons, {'method': 'mean_current_and_predecessor_prior_year_stock', 'vehicle': evidence,
                                   'current_calculation_json_sha256': hashlib.sha256((group[stock['current']].get('calculation_json') or '{}').encode()).hexdigest()
                                   if stock['current'] in group else None,
                                   'predecessor_value': str(pred_value) if pred_value is not None else None, 'superseded': _superseded(row)})
        _add_hypothesis(row, hypothesis)
        record(name, previous)
    for name in settings['dependents']:
        row = group.get(name)
        if row is None or name in recipe_outputs:
            continue
        previous = row['value']
        _set(row, None, set(row.get('reasons') or []) | {NOT_RECOMPUTED},
             {'method': 'vehicle_prior_year_stock_na', 'vehicle': evidence, 'superseded': _superseded(row)})
        record(name, previous)
    return state, changes


def after_recipe(name, row, state):
    """A recipe output this rule set NA is set NA again after its recipe: a mean-stock recipe of a vehicle observation without a usable
    predecessor (it recomputes the shell's mean), and any flow or growth variable of the flow rule."""
    if state is None:
        return
    if name in state.get('nulled', {}):
        _set(row, None, set(row.get('reasons') or []) | {state['nulled'][name]},
             {'method': 'vehicle_twelve_month_flow_na', 'reason': state['nulled'][name], 'superseded': _superseded(row)})
        return
    if state['branch'] != 'na' or name not in state['averages']:
        return
    _set(row, None, set(row.get('reasons') or []) | {state['reason']},
         {'method': 'vehicle_prior_year_stock_na', 'vehicle': state['evidence'], 'superseded': _superseded(row)})
