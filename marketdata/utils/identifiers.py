"""Utility functions for corporate identifiers, CNPJ, CVM code, tickers and ISIN."""

import re
from typing import Optional


def clean_cnpj(cnpj: Optional[str]) -> str:
    """Strip punctuation and return 14-digit CNPJ string, zero-padded."""
    if not cnpj:
        return ""
    digits = re.sub(r"\D", "", str(cnpj))
    if not digits:
        return ""
    return digits.zfill(14)


def format_cnpj(cnpj: Optional[str]) -> str:
    """Format a 14-digit CNPJ string into standard XX.XXX.XXX/XXXX-XX."""
    cleaned = clean_cnpj(cnpj)
    if len(cleaned) != 14:
        return cleaned
    return (
        f"{cleaned[:2]}.{cleaned[2:5]}.{cleaned[5:8]}/{cleaned[8:12]}-{cleaned[12:14]}"
    )


def clean_cvm_code(code: Optional[str]) -> str:
    """Strip whitespace and pad CVM code to 6 digits."""
    if not code:
        return ""
    digits = re.sub(r"\D", "", str(code))
    if not digits:
        return ""
    return digits.zfill(6)


def build_company_id(cvm_code: Optional[str], cnpj: Optional[str] = None) -> str:
    """Generate permanent canonical company identifier."""
    cleaned_cvm = clean_cvm_code(cvm_code)
    if cleaned_cvm:
        return f"BR_CVM_{cleaned_cvm}"
    cleaned_cnpj = clean_cnpj(cnpj)
    if cleaned_cnpj:
        return f"BR_CNPJ_{cleaned_cnpj}"
    return "UNKNOWN_COMPANY"


def clean_ticker(ticker: Optional[str]) -> str:
    """Normalize ticker symbol: stripped, uppercase."""
    if not ticker:
        return ""
    return str(ticker).strip().upper()


YAHOO_SUFFIX, B3_SUFFIX = ".SA", ".B3"


def b3_symbol(provider_symbol: Optional[str]) -> Optional[str]:
    """Symbol of the B3 series for a Yahoo symbol (``XXXX3.SA`` -> ``XXXX3.B3``); None for any other symbol (v16: the one place)."""
    if provider_symbol and provider_symbol.endswith(YAHOO_SUFFIX):
        return provider_symbol.removesuffix(YAHOO_SUFFIX) + B3_SUFFIX
    return None


def b3_symbol_expr(column: str = "provider_symbol"):
    """Polars expression of :func:`b3_symbol` over ``column`` (null for symbols that are not Yahoo's)."""
    import polars as pl
    c = pl.col(column)
    return pl.when(c.str.ends_with(YAHOO_SUFFIX)).then(c.str.strip_suffix(YAHOO_SUFFIX) + B3_SUFFIX)


def clean_isin(isin: Optional[str]) -> str:
    """Normalize ISIN code: stripped, uppercase."""
    if not isin:
        return ""
    return str(isin).strip().upper()


def build_security_id(ticker: str, isin: Optional[str] = None) -> str:
    """Use an ISIN identity when known; ticker-only IDs are provisional aliases."""
    t = clean_ticker(ticker)
    code = clean_isin(isin)
    return f"ISIN_{code}" if code else f"B3_{t}"


def extract_share_class(ticker: str, especi: Optional[str] = None) -> str:
    """Determine share class (ON, PN, PNA, PNB, UNT, BDR, etc.) from ticker and spec."""
    t = clean_ticker(ticker)
    esp = (especi or "").strip().upper()

    if esp in ["ON", "ORD"]:
        return "ON"
    if esp in ["PN", "PRE"]:
        return "PN"
    if esp in ["PNA", "PNB", "PNC", "PND"]:
        return esp
    if "UNT" in esp or "UNIT" in esp:
        return "UNT"

    # Infer from trailing ticker number
    m = re.search(r"(\d+)$", t)
    if m:
        num = m.group(1)
        if num == "3":
            return "ON"
        if num == "4":
            return "PN"
        if num in ["5", "6", "7", "8"]:
            return f"PN{chr(ord('A') + int(num) - 5)}"  # 5->PNA, 6->PNB
        if num == "11":
            return "UNT"
        if num in ["32", "33", "34", "35"]:
            return "BDR"

    return "OTHER"
