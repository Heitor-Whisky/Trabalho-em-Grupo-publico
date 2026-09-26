"""Opt-in orthographic equivalence, never fuzzy/semantic account matching."""
import unicodedata

MODE = 'nfc_lower_whitespace_v1'
ACCENT_MODE = 'nfd_lower_accent_whitespace_v2'


def normalized_label(value, mode=MODE):
    if mode not in (MODE, ACCENT_MODE):
        raise ValueError('Unsupported description normalization')
    text = unicodedata.normalize('NFC', value).lower()
    if mode == ACCENT_MODE:
        text = ''.join(c for c in unicodedata.normalize('NFD', text)
                       if unicodedata.category(c) != 'Mn')
    return ' '.join(text.split())


def enabled(mapping):
    mode = mapping.get('description_normalization')
    if mode not in (None, MODE, ACCENT_MODE):raise ValueError('Unsupported description normalization')
    return mode in (MODE, ACCENT_MODE)


def label_matches(value, labels, mapping):
    mode = mapping.get('description_normalization')
    return normalized_label(value, mode) in {normalized_label(s, mode) for s in labels} if enabled(mapping) else value in labels


def normalized_label_expression(expression, mode=MODE):
    """Same opt-in transformation in cache projection and row-level matching."""
    if mode not in (MODE, ACCENT_MODE):
        raise ValueError('Unsupported description normalization')
    result = expression.str.normalize('NFC').str.to_lowercase()
    if mode == ACCENT_MODE:
        result = result.str.normalize('NFD').str.replace_all(r'\p{M}+', '')
    return result.str.replace_all(r'\s+', ' ').str.strip_chars()
