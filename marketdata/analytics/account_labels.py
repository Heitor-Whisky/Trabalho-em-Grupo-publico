"""Opt-in orthographic equivalence, never fuzzy/semantic account matching."""
from functools import lru_cache
import unicodedata

MODE = 'nfc_lower_whitespace_v1'
ACCENT_MODE = 'nfd_lower_accent_whitespace_v2'


def normalized_label(value, mode=MODE):
    if mode not in (MODE, ACCENT_MODE):
        raise ValueError('Unsupported description normalization')
    return _normalized(value, mode)


@lru_cache(maxsize=None)
def _normalized(value, mode):
    # Pure function of (text, mode), called tens of millions of times per company over
    # a few thousand distinct labels: memoized per process.
    text = unicodedata.normalize('NFC', value).lower()
    if mode == ACCENT_MODE:
        text = ''.join(c for c in unicodedata.normalize('NFD', text)
                       if unicodedata.category(c) != 'Mn')
    return ' '.join(text.split())


@lru_cache(maxsize=None)
def _normalized_set(labels, mode):
    return frozenset(normalized_label(s, mode) for s in labels)


def enabled(mapping):
    mode = mapping.get('description_normalization')
    if mode not in (None, MODE, ACCENT_MODE):raise ValueError('Unsupported description normalization')
    return mode in (MODE, ACCENT_MODE)


def label_matches(value, labels, mapping):
    mode = mapping.get('description_normalization')
    return normalized_label(value, mode) in _normalized_set(frozenset(labels), mode) if enabled(mapping) else value in labels


def scope_account_names(mapping, consolidated=True):
    """Same CVM totals in individual presentation; never attribution or capital.

    Share the existing reported-selector contract with projection and basis
    checks. This does not equate consolidated and individual measurements.
    """
    labels=set(mapping['names'])
    if consolidated is False and any('Consolidado' in n for n in labels):
        if mapping.get('code')=='3.11':
            labels.update(['Lucro/Prejuízo do Período','Lucro ou Prejuízo Líquido do Período','Lucro Líquido do Período'])
        elif mapping.get('code')=='2.03':
            labels.add('Patrimônio Líquido')
    return labels


def normalized_label_expression(expression, mode=MODE):
    """Same opt-in transformation in cache projection and row-level matching."""
    if mode not in (MODE, ACCENT_MODE):
        raise ValueError('Unsupported description normalization')
    result = expression.str.normalize('NFC').str.to_lowercase()
    if mode == ACCENT_MODE:
        result = result.str.normalize('NFD').str.replace_all(r'\p{M}+', '')
    return result.str.replace_all(r'\s+', ' ').str.strip_chars()
