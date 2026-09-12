"""Encoding and number format utilities for Brazilian financial data."""

from typing import Optional, Union


def decode_bytes(data: bytes, encodings: Optional[list] = None) -> str:
    """Safely decode bytes trying Latin-1, Windows-1252, UTF-8 with fallback."""
    if encodings is None:
        encodings = ["utf-8", "latin1", "cp1252", "iso-8859-1"]

    for enc in encodings:
        try:
            return data.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return data.decode("utf-8", errors="replace")


def parse_brazilian_float(val: Optional[Union[str, float, int]]) -> Optional[float]:
    """Parse Brazilian number strings with comma decimals (e.g. '1.234,56' or '1234.56') to float."""
    if val is None:
        return None
    if isinstance(val, (float, int)):
        return float(val)

    s = str(val).strip()
    if not s or s.lower() in ["", "nan", "null", "none", "-", "nd"]:
        return None

    # If format is 1.234,56
    if "," in s and "." in s:
        # Check if dot is thousands separator (before comma)
        if s.rfind(".") < s.rfind(","):
            s = s.replace(".", "").replace(",", ".")
        else:
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".")

    try:
        return float(s)
    except ValueError:
        return None
