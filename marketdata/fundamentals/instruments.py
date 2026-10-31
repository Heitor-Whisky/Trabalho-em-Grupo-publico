"""Company identity over time: from a ticker, a CVM code, a CNPJ or a name to company_id, and from a company at a date to its tickers.

The panel's ticker column cannot be read directly: releases only carry it forward, and it is null in every row after 2025-09-30. The instrument candidates give dated intervals, but those are
intervals of a spliced series, not of a symbol: ELET3 and its successor AXIA3 share one row that starts in 2011. So the panel's labels, where they exist, date the change of symbol: an old symbol
holds until its last label, and the new one starts after it.

A symbol can belong to two companies at different dates (RUMO3, AMBV3): without a date that is an error, never a guess. The successions between issuers are data, not an identity: a series only
crosses one when asked to.
"""
import re
import unicodedata
from typing import Optional

import polars as pl

from marketdata.fundamentals.release import Release, iso_day

CLASS_ORDER = {"ON": 0, "UNT": 1, "PN": 2, "PNA": 3, "PNB": 4, "PNC": 5}
INTERVAL_COLUMNS = ["company_id", "ticker", "share_class", "valid_from", "valid_to"]
STRING = pl.String


class IdentifierError(ValueError):
    """The identifier matches no company or more than one."""


def plain(text: str) -> str:
    """Upper case without accents or punctuation, to compare names."""
    folded = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 ]+", " ", folded.upper())).strip()


def clean_symbol(text: str) -> str:
    return re.sub(r"\.(SA|B3)$", "", str(text).strip().upper())


def _symbol_intervals(candidates: pl.DataFrame, labels: dict) -> list:
    """One interval per symbol of each candidate, oldest first, split at the last panel label of each old symbol."""
    rows = []
    for r in candidates.iter_rows(named=True):
        chain = [s for s in (r["predecessor_ticker"] or "").split(">") if s] + [r["ticker"]]
        start = r["valid_from"]
        for symbol in chain[:-1]:
            last = labels.get((r["company_id"], symbol))
            rows.append({"company_id": r["company_id"], "ticker": symbol, "share_class": r["share_class"], "valid_from": start, "valid_to": last or start})
            start = min(max(start or "", last), r["valid_to"] or last) if last else start
        rows.append({"company_id": r["company_id"], "ticker": chain[-1], "share_class": r["share_class"], "valid_from": start, "valid_to": r["valid_to"]})
    return rows


class Instruments:
    def __init__(self, release: Release):
        self.release = release
        self.companies = pl.read_parquet(release.path("companies"))
        labels = (pl.scan_parquet(release.path("panel")).select("company_id", "ticker", pl.col("reference_date").str.slice(0, 10)).drop_nulls("ticker").group_by("company_id", "ticker")
                  .agg(pl.col("reference_date").max()).collect())
        last_label = {(c, t): d for c, t, d in labels.iter_rows()}
        candidates = pl.read_csv(release.path("instruments"), infer_schema_length=0)
        windows = pl.read_csv(release.path("ticker_windows"), infer_schema_length=0).with_columns(pl.lit(None, STRING).alias("share_class"))
        rows = _symbol_intervals(candidates, last_label)
        schema = {c: STRING for c in INTERVAL_COLUMNS}
        self.intervals = pl.concat([pl.DataFrame(rows, schema=schema), windows.select(INTERVAL_COLUMNS)]).unique()

    def tickers_at(self, company_id: str, on: str) -> list:
        """The company's tickers listed on the date, the main class first."""
        day = iso_day(on)
        rows = self.intervals.filter((pl.col("company_id") == company_id) & (pl.col("valid_from").is_null() | (pl.col("valid_from") <= day)) & (pl.col("valid_to").is_null() | (pl.col("valid_to") >= day)))
        ranked = sorted(rows.select("ticker", "share_class").unique().iter_rows(), key=lambda r: (CLASS_ORDER.get(r[1], 9), r[0]))
        return list(dict.fromkeys(r[0] for r in ranked))

    def ticker_at(self, company_id: str, on: str) -> Optional[str]:
        found = self.tickers_at(company_id, on)
        return found[0] if found else None

    def tickers_until(self, company_id: str, on: Optional[str]) -> list:
        """Every symbol of the company already in use on the date; all of them without a date."""
        rows = self.intervals.filter(pl.col("company_id") == company_id)
        if on:
            rows = rows.filter(pl.col("valid_from").is_null() | (pl.col("valid_from") <= iso_day(on)))
        return sorted(rows["ticker"].unique().to_list())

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
        """Whole words only: a piece of a word must not find a company by accident."""
        wanted = plain(text)
        if not wanted:
            return []
        pattern = re.compile(rf"(^| ){re.escape(wanted)}( |$)")
        names = {c: plain(n) for c, n in self.companies.select("company_id", "name").iter_rows()}
        exact = [c for c, n in names.items() if n == wanted]
        return exact or [c for c, n in names.items() if pattern.search(n)]

    def resolve(self, identifier: str, on: Optional[str] = None) -> str:
        """company_id of a company_id, CVM code, CNPJ, ticker or name. Pass ``on`` for a symbol that changed hands."""
        day = iso_day(on)
        text = str(identifier).strip()
        if not text:
            raise IdentifierError("identificador vazio")
        if self.companies.filter(pl.col("company_id") == text).height:
            return text
        digits = re.sub(r"\D", "", text)
        if digits and not re.search(r"[A-Za-z]", text):
            by_code = self.companies.filter((pl.col("codigo_cvm").str.strip_chars_start("0") == digits.lstrip("0")) | (pl.col("cnpj").str.replace_all(r"\D", "") == digits))
            if by_code.height == 1:
                return by_code["company_id"].item()
            raise IdentifierError(f"nenhuma companhia com código CVM ou CNPJ {text!r}")
        found = self._by_symbol(clean_symbol(text), day) or self._by_name(text)
        if len(found) == 1:
            return found[0]
        if not found:
            raise IdentifierError(f"nenhuma companhia para {text!r}")
        names = dict(self.companies.select("company_id", "name").iter_rows())
        options = "; ".join(f"{c} ({names.get(c, '?')})" for c in found[:8])
        raise IdentifierError(f"{text!r} é ambíguo: {options}. Informe a data (on=...) ou o company_id")
