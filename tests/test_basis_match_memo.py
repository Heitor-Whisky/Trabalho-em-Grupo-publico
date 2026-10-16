"""Memoized basis matching equals AccountingBasis.matches; label caches equal the plain normalization."""
from copy import copy
from types import SimpleNamespace

from marketdata.analytics import account_labels
from marketdata.analytics.accounting_basis import AccountingBasis, matching_rows


def rows():
    out = []
    for i, (statement, code, name, consolidated) in enumerate([
            ('DRE', '3.01', 'Receita Líquida', True), ('DRE', '3.01', 'RECEITA  LIQUIDA', True),
            ('DRE', '3.11', 'Lucro/Prejuízo Consolidado do Período', False), ('DRE', '3.11', 'Lucro/Prejuízo do Período', False),
            ('BPA', '1.01', 'Ativo Circulante', True), ('DRE', '3.01', 'Receita Líquida', False)]):
        out.append(dict(canonical_id=f'c{i}', company_id='C', consolidated=consolidated, statement_type=statement,
                        account_code=code, account_name=name, end_date='2023-12-31'))
    return out


MAPPINGS = [
    dict(statements=['DRE'], code='3.01', names=['Receita Líquida']),
    dict(statements=['DRE'], code='3.01', names=['Receita Líquida'], description_normalization='nfd_lower_accent_whitespace_v2'),
    dict(statements=['DRE'], code='3.11', names=['Lucro/Prejuízo Consolidado do Período']),
    dict(statements=['DRE', 'BPA'], code='1.01', names=['ativo circulante'], description_normalization='nfc_lower_whitespace_v1'),
]
MEMBERS = [dict(company_id='*', consolidated=True, statement='DRE', code='3.01', description='Receita Líquida',
                start='2020-01-01', end='2030-12-31', status='validated', source='s', justification='j')]


def test_cached_matching_rows_equal_direct_filtering():
    engine = SimpleNamespace(history=rows(), rows=rows()[:4])
    for mapping in MAPPINGS + [dict(semantic_members=MEMBERS, description_normalization='nfd_lower_accent_whitespace_v2'),
                               dict(semantic_members=[])]:
        for attribute in ('history', 'rows'):
            expected = [r for r in getattr(engine, attribute) if AccountingBasis.matches(r, mapping)]
            assert matching_rows(engine, attribute, dict(mapping)) == expected  # fresh mapping objects, as callers build them
            assert matching_rows(engine, attribute, dict(mapping)) == expected


def test_scoped_copy_with_new_rows_is_not_served_from_the_cache():
    engine = SimpleNamespace(history=rows(), rows=rows())
    full = matching_rows(engine, 'rows', MAPPINGS[0])
    scoped = copy(engine)
    scoped.rows = [r for r in engine.rows if r['canonical_id'] == 'c0']
    assert [r['canonical_id'] for r in full] == ['c0', 'c5']
    assert matching_rows(scoped, 'rows', MAPPINGS[0]) == scoped.rows  # only c0, not the full engine's two
    assert matching_rows(scoped, 'history', MAPPINGS[0]) == matching_rows(engine, 'history', MAPPINGS[0])
    assert matching_rows(engine, 'rows', MAPPINGS[0]) == full


def test_label_caches_equal_plain_normalization():
    import unicodedata
    def plain(value, mode):
        text = unicodedata.normalize('NFC', value).lower()
        if mode == account_labels.ACCENT_MODE:
            text = ''.join(c for c in unicodedata.normalize('NFD', text) if unicodedata.category(c) != 'Mn')
        return ' '.join(text.split())
    for value in ['Receita  Líquida', 'LUCRO/PREJUÍZO', 'ação\tç', 'Ativo Circulante ']:
        for mode in (account_labels.MODE, account_labels.ACCENT_MODE):
            assert account_labels.normalized_label(value, mode) == plain(value, mode)
            assert account_labels.normalized_label(value, mode) == plain(value, mode)  # cached
    mapping = dict(description_normalization=account_labels.ACCENT_MODE)
    assert account_labels.label_matches('RECEITA LIQUIDA', ['Receita Líquida', 'Outra'], mapping)
    assert account_labels.label_matches('RECEITA LIQUIDA', {'Receita Líquida'}, mapping)
    assert not account_labels.label_matches('RECEITA LIQUIDA', ['Receita Líquida'], {})
    import pytest
    with pytest.raises(ValueError):
        account_labels.normalized_label('x', 'unknown_mode')
