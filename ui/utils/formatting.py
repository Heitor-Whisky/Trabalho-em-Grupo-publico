"""Centralized Brazilian financial formatting utilities for UI presentation."""

import math
from typing import Any, Optional, Union
import numpy as np
import pandas as pd


def is_null_or_nan(val: Any) -> bool:
    """Check if value is null, NaN, or infinite."""
    if val is None:
        return True
    if isinstance(val, (float, np.floating)):
        return math.isnan(val) or math.isinf(val)
    if isinstance(val, (int, np.integer)):
        return False
    if pd.isna(val):
        return True
    return False


def format_brazilian_number(
    val: float,
    decimals: int = 2,
    show_sign: bool = False,
    parens_for_negative: bool = False,
) -> str:
    """Format floating point number into Brazilian convention (1.234.567,89)."""
    if is_null_or_nan(val):
        return "N/D"

    val_float = float(val)
    is_negative = val_float < 0
    abs_val = abs(val_float)

    # Format with standard US comma and period, then swap
    formatted = f"{abs_val:,.{decimals}f}"
    # Replace , with X, . with ,, X with .
    formatted = formatted.replace(",", "X").replace(".", ",").replace("X", ".")

    if is_negative:
        if parens_for_negative:
            return f"({formatted})"
        return f"-{formatted}"
    elif show_sign and val_float > 0:
        return f"+{formatted}"
    return formatted


def format_currency(
    value: Any,
    decimals: int = 2,
    scale_label: Optional[str] = None,
    parens_for_negative: bool = False,
    symbol: str = "R$",
) -> str:
    """Format monetary value with Brazilian currency symbol."""
    if is_null_or_nan(value):
        return "N/D"

    num_str = format_brazilian_number(
        value, decimals=decimals, parens_for_negative=parens_for_negative
    )
    if num_str == "N/D":
        return "N/D"

    if parens_for_negative and num_str.startswith("(") and num_str.endswith(")"):
        inner = num_str[1:-1]
        base = f"({symbol} {inner})"
    elif num_str.startswith("-"):
        inner = num_str[1:]
        base = f"-{symbol} {inner}"
    else:
        base = f"{symbol} {num_str}"

    if scale_label:
        return f"{base} {scale_label}"
    return base


def format_percent(
    value: Any,
    decimals: int = 2,
    is_fraction: bool = False,
    show_sign: bool = True,
) -> str:
    """Format percentage value (e.g. 15.42% or +15,42%)."""
    if is_null_or_nan(value):
        return "N/D"

    val_float = float(value)
    if is_fraction:
        val_float *= 100.0

    num_str = format_brazilian_number(val_float, decimals=decimals, show_sign=show_sign)
    if num_str == "N/D":
        return "N/D"
    return f"{num_str}%"


def format_multiple(value: Any, decimals: int = 2) -> str:
    """Format valuation or financial ratio multiples (e.g. 8,45x)."""
    if is_null_or_nan(value):
        return "N/D"

    num_str = format_brazilian_number(value, decimals=decimals)
    if num_str == "N/D":
        return "N/D"
    return f"{num_str}x"


def format_cnpj(cnpj: Optional[str]) -> str:
    """Format clean 14-digit CNPJ into XX.XXX.XXX/XXXX-XX."""
    if not cnpj:
        return "N/D"
    digits = "".join(filter(str.isdigit, str(cnpj)))
    if len(digits) == 14:
        return (
            f"{digits[:2]}.{digits[2:5]}.{digits[5:8]}/{digits[8:12]}-{digits[12:14]}"
        )
    return str(cnpj)
