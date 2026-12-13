"""Company identity over time: from a ticker, a CVM code, a CNPJ or a name to company_id, and from a company at a date to its tickers.

The panel's ticker column cannot be read directly: releases only carry it forward, and it is null in every row after 2025-09-30. The instrument candidates are intervals of a spliced series, not of a
symbol: ELET6 and its successor AXIA6 share one row that starts in 2011. And the panel's labels stop when the panel changes class, not when a symbol changes. Only a trade proves a symbol existed, so
each symbol is dated by its first and last trading session on COTAHIST (tickers_b3_v17.csv), and the candidate's window bounds it only when two companies used the symbol. The end of the data says
nothing about delisting: a symbol traded in its last CENSORED_DAYS stays open, because an illiquid share can go weeks without a trade.

A symbol can belong to two companies at different dates (RUMO3, AMBV3): without a date that is an error, never a guess.
"""
import re
import unicodedata
from datetime import date, timedelta
from typing import Optional

import polars as pl

from marketdata.fundamentals.release import Release, iso_day

CLASS_ORDER = {"ON": 0, "UNT": 1, "PN": 2, "PNA": 3, "PNB": 4, "PNC": 5}
INTERVAL_COLUMNS = ["company_id", "ticker", "share_class", "valid_from", "valid_to"]
CVM_CODE = re.compile(r"^\d{1,6}$")
CNPJ = re.compile(r"^(\d{14}|\d{2}\.\d{3}\.\d{3}/\d{4}-\d{2})$")
NUMBER_LIKE = re.compile(r"^[\d.,/\- ]+$")
CENSORED_DAYS = 90


class IdentifierError(ValueError):
    """The identifier matches no company or more than one."""


def plain(text: str) -> str:
    """Upper case without accents or punctuation, to compare names."""
    folded = unicodedata.normalize("NFKD", str(text)).encode("ascii", "ignore").decode()
    return re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 ]+", " ", folded.upper())).strip()


def clean_symbol(text: str) -> str:
    return re.sub(r"\.(SA|B3)$", "", str(text).strip().upper())


def _symbol_intervals(sources: list, trades: dict, never: Optional[set] = None) -> list:
    """One interval per (company, share class, symbol chain, window) of ``sources``, oldest symbol first, dated by trades. An old symbol holds until the day before the next one's first trade: a rename
    over a weekend must not leave the company without a ticker. Two cases have trades that are not the source's own, so its window bounds them and a source with no window is left out: a symbol of two
    companies, and a retired symbol the company took back later (CTAX3 gave way to LIQO3 in 2018 and returned in 2025). A bounded symbol whose trades all fall outside the window gets no interval,
    and ``never`` (when given) collects its (company, symbol): the symbol was never the company's, so a label elsewhere does not make it hers (13/12/2026)."""
    end_of_data = max((last for _, last in trades.values()), default=None)
    censored = (date.fromisoformat(end_of_data) - timedelta(days=CENSORED_DAYS)).isoformat() if end_of_data else None
    owners, retired = {}, set()
    for s in sources:
        for symbol in s["chain"]:
            owners.setdefault(symbol, set()).add(s["company_id"])
        retired |= {(s["company_id"], symbol) for symbol in s["chain"][:-1]}
    rows = []
    for s in sources:
        following = s["chain"][1:] + [None]
        for symbol, successor in zip(s["chain"], following):
            first, last = trades.get(symbol, (None, None))
            start = trades.get(successor, (None, None))[0]
            end = (date.fromisoformat(start) - timedelta(days=1)).isoformat() if start else (None if last and last >= censored else last)
            if len(owners[symbol]) > 1 or (successor is None and (s["company_id"], symbol) in retired):
                if not s["valid_from"]:
                    continue
                first = max(first, s["valid_from"]) if first else None
                end = min(d for d in (end, s["valid_to"]) if d) if end or s["valid_to"] else None
                if first and end and first > end:  # the source's window ends before the symbol's trades: it was never the company's (BRST3 of the Brisanet holding, 026085)
                    if never is not None:
                        never.add((s["company_id"], symbol))
                    continue
            rows.append({"company_id": s["company_id"], "ticker": symbol, "share_class": s["share_class"], "valid_from": first, "valid_to": end})
    return rows


class Instruments:
    def __init__(self, release: Release):
        self.release = release
        self.companies = pl.read_parquet(release.path("companies"))
        trades = {r["ticker"]: (r["first_trade"], r["last_trade"]) for r in pl.read_csv(release.path("symbol_dates"), infer_schema_length=0).iter_rows(named=True)}
        sources = [{**r, "chain": [s for s in (r["predecessor_ticker"] or "").split(">") if s] + [r["ticker"]]} for r in pl.read_csv(release.path("instruments"), infer_schema_length=0).iter_rows(named=True)]
        sources += [{**r, "chain": [r["ticker"]], "share_class": None} for r in pl.read_csv(release.path("ticker_windows"), infer_schema_length=0).iter_rows(named=True)]
        sources += [{"company_id": c, "chain": [s], "share_class": None, "valid_from": None, "valid_to": None} for c, listed in self.companies.select("company_id", "ticker").iter_rows() for s in (listed or "").split(", ") if s]
        self.never = set()  # (company, symbol) whose trades all fall outside the company's window: the companies table's label does not count
        self.intervals = pl.DataFrame(_symbol_intervals(sources, trades, self.never), schema={c: pl.String for c in INTERVAL_COLUMNS}).unique()

    def _listed(self, day: str) -> pl.Expr:
        return pl.col("valid_from").is_not_null() & (pl.col("valid_from") <= day) & (pl.col("valid_to").is_null() | (pl.col("valid_to") >= day))

    def tickers_at(self, company_id: str, on: str) -> list:
        """The company's tickers traded around the date, the main class first."""
        rows = self.intervals.filter((pl.col("company_id") == company_id) & self._listed(iso_day(on)))
        ranked = sorted(rows.select("ticker", "share_class").unique().iter_rows(), key=lambda r: (CLASS_ORDER.get(r[1], 9), r[0]))
        return list(dict.fromkeys(r[0] for r in ranked))

    def ticker_at(self, company_id: str, on: str) -> Optional[str]:
        found = self.tickers_at(company_id, on)
        return found[0] if found else None

    def tickers_until(self, company_id: str, on: Optional[str]) -> list:
        """Every symbol of the company already traded on the date; all of them without a date."""
        rows = self.intervals.filter(pl.col("company_id") == company_id)
        if on is not None:
            rows = rows.filter(pl.col("valid_from").is_not_null() & (pl.col("valid_from") <= iso_day(on)))
        return sorted(rows["ticker"].unique().to_list())

    def _by_symbol(self, symbol: str, on: Optional[str]) -> list:
        rows = self.intervals.filter(pl.col("ticker") == symbol)
        if on:
            dated = rows.filter(self._listed(on))
            if dated.height:
                return sorted(dated["company_id"].unique().to_list())
        found = set(rows["company_id"].to_list())
        listed = self.companies.filter(pl.col("ticker").str.split(", ").list.contains(symbol))
        return sorted(found | {c for c in listed["company_id"].to_list() if (c, symbol) not in self.never})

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
        """company_id of a company_id, CVM code, CNPJ, ticker or whole words of a name. Pass ``on`` for a symbol that changed hands."""
        day = iso_day(on)
        text = str(identifier).strip()
        if not text:
            raise IdentifierError("identificador vazio")
        if self.companies.filter(pl.col("company_id") == text).height:
            return text
        if NUMBER_LIKE.match(text):
            if not (CVM_CODE.match(text) or CNPJ.match(text)):
                raise IdentifierError(f"{text!r} não é código CVM nem CNPJ")
            digits = re.sub(r"\D", "", text)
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
