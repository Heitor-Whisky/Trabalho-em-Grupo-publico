"""Which filed versions of an ITR/DFP may be the information of a formation (v15.1, answering the independent audit of the v15).

The RAD versions (v15) let the point-in-time engine know a period at its first delivery. A version is information only for the
formations that happen while it is the latest one filed; two rules take out the versions that never are, or that the company's own
figures prove wrong:

- ``superseded_before_first_formation``: a version replaced by a later version of the same document (company, type, reference date)
  filed on or before the first formation date on or after its own filing. No formation ever saw it as the latest one, so the later
  version enters the same formation (the Iochpe-Maxion ITR 1T23 v1 of 08/05/2023, replaced the same day; the Coelce ITR 3T21 v1,
  replaced on 04/11/2021, before the formation of 31/12/2021);
- ``self_evident_quarter_errors``: among the versions that remain and have a later version, a version whose quarter does not close
  with its own year to date minus the previous year to date known at its filing, in a line the later version corrects so that it closes,
  with the same year to date (a wrong quarter, not a restatement of the basis). The later version of a restatement differs in the year
  to date too and is a legitimate revision: the earlier version stays the information of the formations it served.
Both return one row per version taken out, with the evidence; nothing here changes a value.
"""
from __future__ import annotations

from datetime import date

import polars as pl

KEY = ["company_id", "document_type", "reference_date"]
RELATIVE, UNITS = 0.005, 4  # the v12 tolerance: 0.5% or 4 units of the document's scale


def formation_calendar(start: str, end: str) -> list[str]:
    """Quarter ends from start to end (ISO dates), the formation dates of the study."""
    s, e = date.fromisoformat(start), date.fromisoformat(end)
    out, y, m = [], s.year, s.month
    while True:
        last = date(y + (m == 12), m % 12 + 1, 1).toordinal() - 1
        d = date.fromordinal(last)
        if d > e:
            return out
        if d >= s:
            out.append(d.isoformat())
        m += 3
        if m > 12:
            m, y = m - 12, y + 1


def _first_formation(filing: str, calendar: list[str]):
    return next((c for c in calendar if c >= filing[:10]), None)


def superseded_before_first_formation(documents: pl.DataFrame, calendar: list[str]) -> pl.DataFrame:
    """documents: document_key, company_id, document_type, reference_date, filing_version, filing_date (one row per version)."""
    d = documents.select("document_key", *KEY, "filing_version", pl.col("filing_date").cast(pl.String).str.slice(0, 10))
    d = d.with_columns(pl.col("filing_date").map_elements(lambda f: _first_formation(f, calendar), return_dtype=pl.String).alias("first_formation"))
    later = d.join(d.select(*KEY, pl.col("filing_version").alias("_v"), pl.col("document_key").alias("successor"),
                            pl.col("filing_date").alias("successor_filing_date")), on=KEY)
    later = later.filter((pl.col("_v") > pl.col("filing_version")) & pl.col("first_formation").is_not_null()
                         & (pl.col("successor_filing_date") <= pl.col("first_formation")))
    return (later.sort("_v").group_by("document_key", maintain_order=True)
            .agg(pl.col("successor").last(), pl.col("successor_filing_date").last(), pl.col("filing_date").first(), pl.col("first_formation").first())
            .sort("document_key"))


def _equal(a: float, b: float, unit: float) -> bool:
    return abs(a - b) <= max(RELATIVE * max(abs(a), abs(b)), UNITS * unit)


def self_evident_quarter_errors(documents: pl.DataFrame, lines: pl.DataFrame, candidates: list[str]) -> pl.DataFrame:
    """documents as above; lines: document_key, consolidated, account_code, start_date, end_date, value, unit (the quarter and year to
    date lines of the income statement, exercise ÚLTIMO); candidates: the versions to test (each with a later version of the same
    document). Only calendar-year ITRs of the second and third quarters: the first quarter's quarter is its year to date."""
    d = documents.select("document_key", *KEY, "filing_version", pl.col("filing_date").cast(pl.String).str.slice(0, 10))
    by_key = {r["document_key"]: r for r in d.iter_rows(named=True)}
    index = {}
    for r in lines.iter_rows(named=True):
        index.setdefault(r["document_key"], {})[(r["consolidated"], r["account_code"], str(r["start_date"])[:10], str(r["end_date"])[:10])] = (r["value"], r["unit"])
    versions = d.sort(*KEY, "filing_version")
    out = []
    for key in candidates:
        r = by_key.get(key)
        if r is None or r["document_type"] != "ITR" or r["reference_date"][5:10] not in ("06-30", "09-30"):
            continue
        same = versions.filter((pl.col("company_id") == r["company_id"]) & (pl.col("document_type") == "ITR")
                               & (pl.col("reference_date") == r["reference_date"]) & (pl.col("filing_version") > r["filing_version"]))
        if not same.height:
            continue
        successor = same["document_key"][0]
        ref, year = r["reference_date"][:10], r["reference_date"][:4]
        q_start = f"{year}-04-01" if ref.endswith("06-30") else f"{year}-07-01"
        prev_end = f"{year}-03-31" if ref.endswith("06-30") else f"{year}-06-30"
        prev = versions.filter((pl.col("company_id") == r["company_id"]) & (pl.col("document_type") == "ITR")
                               & (pl.col("reference_date").str.slice(0, 10) == prev_end) & (pl.col("filing_date") <= r["filing_date"]))
        if not prev.height:
            continue
        a, b, p = index.get(key, {}), index.get(successor, {}), index.get(prev["document_key"][-1], {})
        for cons, code in sorted({(k[0], k[1]) for k in a}):
            q, ytd = a.get((cons, code, q_start, ref)), a.get((cons, code, f"{year}-01-01", ref))
            q2, ytd2 = b.get((cons, code, q_start, ref)), b.get((cons, code, f"{year}-01-01", ref))
            py = p.get((cons, code, f"{year}-01-01", prev_end))
            if None in (q, ytd, q2, ytd2, py):
                continue
            unit = q[1]
            if (not _equal(q[0], ytd[0] - py[0], unit) and _equal(q2[0], ytd2[0] - py[0], unit) and _equal(ytd[0], ytd2[0], unit)
                    and not _equal(q[0], q2[0], unit)):
                out.append(dict(document_key=key, successor=successor, consolidated=cons, account_code=code, quarter=q[0], year_to_date=ytd[0],
                                previous_year_to_date=py[0], previous_document=prev["document_key"][-1], successor_quarter=q2[0]))
    schema = {"document_key": pl.String, "successor": pl.String, "consolidated": pl.Boolean, "account_code": pl.String, "quarter": pl.Float64,
              "year_to_date": pl.Float64, "previous_year_to_date": pl.Float64, "previous_document": pl.String, "successor_quarter": pl.Float64}
    return pl.DataFrame(out, schema=schema)
