"""Compare declared analytical units without confusing them with print scale.

No values are changed. Unknown or inconsistent normalization retains the strict
original dimension. A common analytical unit is not evidence of comparability
of definitions, periods, scope or documents.

v17 policy key declared_scale_guard ({'version': ...}, D14; absent by default): a declared scale that another document contradicts is not
normalized; see ``declared_scale_suspects``.
"""
from collections import defaultdict
from decimal import Decimal, InvalidOperation

# Near 1000x, as in AccountingControls.scale_alerts. One account is enough, unlike there: the same window leaves no growth to explain the
# ratio, and Springer's ITR 1T20 has a single independent account in common with the DFP 2019 among the candidate accounts of the current stage.
SCALE_GUARD_DEFAULTS = {'ratio_min': 500, 'ratio_max': 2000, 'min_accounts': 1}
SCALE_CONTRADICTED = 'declared_scale_contradicted'


def comparison_scale(row):
    return row.get('comparison_scale') or row.get('analytical_scale') or row.get('scale')


def _independent(accounts):
    """Accounts without those whose parent is also listed."""
    roots = []
    for statement, code in sorted(accounts, key=lambda a: (len(a[1]), a)):
        if not any(statement == s and code.startswith(c + '.') for s, c in roots):
            roots.append((statement, code))
    return roots


def declared_scale_suspects(rows, settings=None):
    """{document_key: evidence} of the documents whose declared scale is contradicted, among rows of one company, scope and currency.

    Two documents contradict each other when, under different scale labels, they publish the same account and window with values about
    1000x apart (ratio between ratio_min and ratio_max, either way) in at least min_accounts independent accounts, and in more of them than
    the accounts on which the two agree: with agreement, the labels hold and the jump is in those accounts (Azevedo & Travassos: two DVA
    lines against the DRE and the DFC of the same pair). That is the jump against the neighbours with the sharpest evidence: a same-window
    comparative has no growth in it (Springer ITR 1T20: 37.102 UNIDADE for 2019-12-31 against 37.102.000 MIL in the DFP 2019), and the document
    is suspect as a whole, because its current column has no twin yet.
    The labels and values are those after the control rules, so a document corrected by a rule contradicts nothing.
    The jump does not say which side is wrong, and rules of both directions exist. The suspect is the side of the label with fewer
    periods among these rows, both on a tie. Labels and periods cannot tell a lone wrong document (Springer 1T20) from a lone right one after
    a wrong run (IGB 1T12 and 2T12, restricted at their own cutoffs), so this is a safety net: a correction rule removes the contradiction,
    and with it the block. Only rows known at the caller's cutoff should be given: a mislabelled run with no document of the other label
    yet known (IGB 1T11 at its own cutoff) is not detectable here, and also needs a correction rule.
    """
    limits = {**SCALE_GUARD_DEFAULTS, **(settings or {})}
    low, high = Decimal(str(limits['ratio_min'])), Decimal(str(limits['ratio_max']))
    windows = defaultdict(list)
    periods = defaultdict(set)
    for r in rows:
        label = r.get('analytical_scale') or r.get('scale')
        periods[label].add((r.get('document_type'), r.get('reference_date')))
        if r.get('quality_status') == 'available' and r.get('analytic_value') not in (None, 0):
            windows[(r.get('statement_type'), r.get('account_code'), r.get('start_date'), r.get('end_date'), r.get('equity_column') or '')].append((label, r))
    pairs, agreeing = defaultdict(set), defaultdict(set)
    for (statement, code, *_), found in windows.items():
        if len({label for label, _ in found}) < 2:
            continue
        for i, (label, a) in enumerate(found):
            for other, b in found[i + 1:]:
                ratio = abs(Decimal(str(a['analytic_value'])) / Decimal(str(b['analytic_value'])))
                pair = tuple(sorted([(label, a['document_key']), (other, b['document_key'])]))
                if other != label and (low <= ratio <= high or low <= 1 / ratio <= high):
                    pairs[pair].add((statement, code))
                elif other != label and abs(ratio - 1) <= Decimal('0.01'):
                    agreeing[pair].add((statement, code))
    pairs = {k: v for k, v in pairs.items() if len(_independent(v)) >= limits['min_accounts']
             and len(_independent(v)) > len(_independent(agreeing[k]))}
    if not pairs:
        return {}
    labels = {label for pair in pairs for label, _ in pair}
    fewest = min(len(periods[label]) for label in labels)
    output = defaultdict(lambda: {'status': SCALE_CONTRADICTED, 'version': limits.get('version'), 'contradicted_by': []})
    for pair, accounts in sorted(pairs.items()):
        for (label, document), (other, opposite) in (pair, pair[::-1]):
            if len(periods[label]) == fewest:
                output[document]['declared_scale'] = label
                output[document]['contradicted_by'].append({'document': opposite, 'declared_scale': other, 'accounts': len(_independent(accounts))})
    return dict(output)


def normalize_dimension_rows(rows, scale_guard=None):
    groups = defaultdict(set)
    def key(r):
        # Normalized units are shared by components of ratios and compositions.
        # Activating conversion only for one concept would incorrectly compare
        # its BRL unit to the print scale of another already-normalized concept.
        # Concept/statement/period remain separate in the consumers' signatures.
        return tuple(r.get(k) for k in ('company_id', 'consolidated', 'currency'))
    for row in rows:
        groups[key(row)].add(row.get('analytical_scale') or row.get('scale'))
    mixed = {k for k, scales in groups.items() if len(scales) > 1}
    if not mixed:
        return rows
    factors = {'UNIDADE': Decimal(1), 'MIL': Decimal(1000), 'MILHAO': Decimal(1000000)}
    suspects = {}
    if scale_guard:
        by_group = defaultdict(list)
        for row in rows:
            if key(row) in mixed:
                by_group[key(row)].append(row)
        suspects = {(group, document): evidence for group, found in by_group.items()
                    for document, evidence in declared_scale_suspects(found, scale_guard).items()}
    result = []
    for row in rows:
        r = row
        evidence = suspects.get((key(r), r.get('document_key'))) if suspects else None
        if evidence and r.get('quality_status') == 'available' and not r.get('applied_rule_ids'):
            # Restricted like a control restriction: the value stays in the row and in the lineage, and reaches no result.
            result.append(dict(row, quality_status=SCALE_CONTRADICTED, declared_scale_contradiction=evidence))
            continue
        if key(r) in mixed and r.get('analytic_unit') == 'BRL' and r.get('currency') in ('REAL', 'BRL'):
            original = r.get('value_original_canonical')
            # A corrected amount may legitimately differ from the raw amount;
            # its own restrictions still apply. Verify the original conversion.
            normalized = r.get('raw_analytic_value')
            if normalized is None:
                normalized = r.get('analytic_value')
            factor = factors.get(r.get('scale'))
            try:
                valid = (factor is not None and original is not None and normalized is not None
                         and Decimal(str(original)).is_finite() and Decimal(str(normalized)).is_finite()
                         and Decimal(str(original)) * factor == Decimal(str(normalized)))
            except (InvalidOperation, ValueError):
                valid = False
            if valid:
                r = dict(row, comparison_scale='NORMALIZED_BRL',
                         dimension_normalization_evidence={'original_scale': row['scale'],
                             'factor': str(factor), 'analytical_unit': 'BRL',
                             'original_conversion_verified': True})
        result.append(r)
    return result
