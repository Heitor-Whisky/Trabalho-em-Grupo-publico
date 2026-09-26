"""Compare declared analytical units without confusing them with print scale.

No values are changed. Unknown or inconsistent normalization retains the strict
original dimension. A common analytical unit is not evidence of comparability
of definitions, periods, scope or documents.
"""
from collections import defaultdict
from decimal import Decimal, InvalidOperation


def comparison_scale(row):
    return row.get('comparison_scale') or row.get('analytical_scale') or row.get('scale')


def normalize_dimension_rows(rows):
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
    result = []
    for row in rows:
        r = row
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
