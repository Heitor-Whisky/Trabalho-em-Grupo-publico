"""Company identity over time: from a ticker, a CVM code, a CNPJ or a name to company_id, and from a company at a date to its tickers.

The panel's ticker column is not usable: releases only carry it forward, and it is null in every row after 2025-09-30. This module reads the dated intervals of the instrument selection instead.
A symbol can belong to two companies at different dates (RUMO3, AMBV3): without a date that is an error, never a guess. The successions between issuers are data, not an identity: a series only
crosses one when asked to.
"""
import re
import unicodedata
from typing import Optional

import polars as pl

from marketdata.fundamentals.release import Release

CLASS_ORDER = {"ON": 0, "UNT": 1, "PN": 2, "PNA": 3, "PNB": 4, "PNC": 5}
INTERVAL_COLUMNS = ["company_id", "ticker", "share_class", "valid_from", "valid_to"]


class IdentifierError(ValueError):
    """The identifier matches no company or more than one."""


def plain(text: str) -> str:
    """Upper case without accents or punctuation, to compare names."""
    folded = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"[^A-Z0-9 ]+", " ", folded.upper()).strip()


def clean_symbol(text: str) -> str:
    return re.sub(r"\.(SA|B3)$", "", str(text).strip().upper())


class Instruments:
    def __init__(self, release: Release):
        self.release = release
        self.companies = pl.read_parquet(release.path("companies"))
        candidates = pl.read_csv(release.path("instruments"), infer_schema_length=0)
        windows = pl.read_csv(release.path("ticker_windows"), infer_schema_length=0).with_columns(pl.lit(None, pl.String).alias("share_class"))
        predecessors = candidates.filter(pl.col("predecessor_ticker").is_not_null()).select(
            "company_id", pl.col("predecessor_ticker").alias("ticker"), "share_class", pl.lit(None, pl.String).alias("valid_from"), pl.col("valid_from").alias("valid_to"))
        self.intervals = pl.concat([candidates.select(INTERVAL_COLUMNS), windows.select(INTERVAL_COLUMNS), predecessors]).unique()

    def tickers_at(self, company_id: str, on: str) -> list:
        """The company's tickers listed on the date, the main class first."""
        rows = self.intervals.filter((pl.col("company_id") == company_id) & (pl.col("valid_from").is_null() | (pl.col("valid_from") <= on)) & (pl.col("valid_to").is_null() | (pl.col("valid_to") >= on)))
        ranked = sorted(rows.select("ticker", "share_class").unique().iter_rows(), key=lambda r: (CLASS_ORDER.get(r[1], 9), r[0]))
        return list(dict.fromkeys(r[0] for r in ranked))

    def ticker_at(self, company_id: str, on: str) -> Optional[str]:
        found = self.tickers_at(company_id, on)
        return found[0] if found else None

    def _by_symbol(self, symbol: str, on: Optional[str]) -> list:
        rows = self.intervals.filter(pl.col("ticker") == symbol)
        if on:
            dated = rows.filter((pl.col("valid_from").is_null() | (pl.col("valid_from") <= on)) & (pl.col("valid_to").is_null() | (pl.col("valid_to") >= on)))
            if dated.height:
                return sorted(dated["company_id"].unique().to_list())
        found = set(rows["company_id"].to_list())
        listed = self.companies.filter(pl.col("ticker").str.split(", ").list.contains(symbol))
        return sorted(found | set(listed["company_id"].to_list()))

    def _by_name(self, text: str) -> list:
        wanted = plain(text)
        names = self.companies.select("company_id", "name").with_columns(pl.col("name").map_elements(plain, return_dtype=pl.String).alias("plain"))
        exact = names.filter(pl.col("plain") == wanted)
        return exact["company_id"].to_list() if exact.height else names.filter(pl.col("plain").str.contains(wanted, literal=True))["company_id"].to_list()

    def resolve(self, identifier: str, on: Optional[str] = None) -> str:
        """company_id of a company_id, CVM code, CNPJ, ticker or name. Pass ``on`` for a symbol that changed hands."""
        text = str(identifier).strip()
        if self.companies.filter(pl.col("company_id") == text).height:
            return text
        digits = re.sub(r"\D", "", text)
        if digits and digits == text.replace(".", "").replace("/", "").replace("-", ""):
            by_code = self.companies.filter((pl.col("codigo_cvm").str.strip_chars_start("0") == digits.lstrip("0")) | (pl.col("cnpj").str.replace_all(r"\D", "") == digits))
            if by_code.height == 1:
                return by_code["company_id"].item()
        found = self._by_symbol(clean_symbol(text), on) or self._by_name(text)
        if len(found) == 1:
            return found[0]
        if not found:
            raise IdentifierError(f"nenhuma companhia para {text!r}")
        names = dict(self.companies.select("company_id", "name").iter_rows())
        options = "; ".join(f"{c} ({names.get(c, '?')})" for c in found[:8])
        raise IdentifierError(f"{text!r} é ambíguo: {options}. Informe a data (on=...) ou o company_id")
