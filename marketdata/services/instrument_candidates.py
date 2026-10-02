"""Candidate instruments per company from the B3/CVM reference workbook.

Share class, listing validity, validated ticker lineages (renames) and stable
identifiers. No provider access here; the sheet is the only source.
"""
from datetime import date, timedelta
import hashlib

import polars as pl

from marketdata.utils.identifiers import extract_share_class

CLASSES = {"ON", "PN", "PNA", "PNB", "PNC", "PND", "UNT"}
ISIN_PRODUCTS = {"ACNO": "ON", "ACNP": "PN", "CDAM": "UNT"}  # characters 7-10 of a B3 ISIN
COLUMNS = ["company_id", "ticker", "isin", "share_class", "valid_from", "valid_to", "left_censored", "provider_symbol",
           "predecessor_ticker", "issuer_name"]


def share_class_of(ticker, especi):
    """Class from the COTAHIST spec's first token (ON, PN, PNA, UNT...), ticker suffix as fallback."""
    token = (especi or "").split()[0] if especi and especi.split() else None
    return extract_share_class(ticker, token)


def _date(column):
    return pl.col(column).cast(pl.String).str.slice(0, 10).str.to_date(strict=False)


def normalize_candidates(sheet, companies, coverage_start=date(2011, 1, 3), coverage_end=date(2025, 12, 30), listed_tolerance_days=5):
    """One row per listing interval of an ordinary, preferred or unit share of ``companies``.

    Receipts, BDRs and rows whose ISIN product disagrees with the share class are
    returned separately with a reason. ``valid_to`` is open (null) when the ticker
    was still listed at the end of the B3 coverage; ``left_censored`` marks tickers
    whose first B3 session is the first covered session.
    """
    rows = sheet.select(
        ("BR_CVM_" + pl.col("codigo_cvm").cast(pl.String).str.zfill(6)).alias("company_id"),
        pl.col("ticker").cast(pl.String).str.strip_chars().str.to_uppercase().alias("ticker"),
        pl.col("isin").cast(pl.String).str.strip_chars().str.to_uppercase().alias("isin"),
        pl.col("classe_b3").cast(pl.String).alias("especi"),
        _date("primeiro_pregao").alias("valid_from"), _date("ultimo_pregao").alias("last_session"),
        pl.col("nome_emissor_b3").cast(pl.String).alias("issuer_name") if "nome_emissor_b3" in sheet.columns else pl.lit(None, pl.String).alias("issuer_name"),
    ).filter(pl.col("company_id").is_in(sorted(companies)))
    classes = [share_class_of(t, e) for t, e in zip(rows["ticker"], rows["especi"])]
    rows = rows.with_columns(pl.Series("share_class", classes, dtype=pl.String), pl.col("isin").str.slice(6, 4).alias("isin_product"))
    product_class = pl.col("isin_product").replace_strict(ISIN_PRODUCTS, default=None)
    reason = (pl.when(pl.col("valid_from").is_null() | pl.col("last_session").is_null()).then(pl.lit("sem_datas_de_pregao"))
              .when(product_class.is_null()).then(pl.lit("isin_nao_e_acao_ou_unit"))
              .when(~pl.col("share_class").is_in(sorted(CLASSES))).then(pl.lit("classe_nao_reconhecida"))
              .when((product_class == "UNT") != (pl.col("share_class") == "UNT")).then(pl.lit("classe_isin_divergente"))
              .when((product_class == "ON") != (pl.col("share_class") == "ON")).then(pl.lit("classe_isin_divergente")))
    rows = rows.with_columns(reason.alias("discard_reason"))
    discarded = rows.filter(pl.col("discard_reason").is_not_null()).drop("isin_product")
    keep = rows.filter(pl.col("discard_reason").is_null()).with_columns(
        pl.when(pl.col("last_session") >= coverage_end - timedelta(days=listed_tolerance_days)).then(None).otherwise(pl.col("last_session")).alias("valid_to"),
        (pl.col("valid_from") <= coverage_start).alias("left_censored"),
        (pl.col("ticker") + ".SA").alias("provider_symbol"),
        pl.lit(None, pl.String).alias("predecessor_ticker"))
    candidates = keep.select(COLUMNS).sort(["company_id", "ticker", "valid_from"])
    _check_overlaps(candidates)
    return candidates, discarded


def _check_overlaps(candidates):
    """Listing intervals of one (company, ticker) must be disjoint; an open interval must be the last."""
    for (company, ticker), group in candidates.group_by(["company_id", "ticker"], maintain_order=True):
        rows = group.sort("valid_from").to_dicts()
        for previous, current in zip(rows, rows[1:]):
            if previous["valid_to"] is None or current["valid_from"] <= previous["valid_to"]:
                raise ValueError(f"Intervalos sobrepostos para {company} {ticker}")
    return True


def propose_successors(candidates, max_gap_days=10):
    """Contiguous same-class intervals of one company under different tickers (renames already in the sheet)."""
    pairs = []
    for company, group in candidates.group_by("company_id", maintain_order=True):
        rows = group.sort("valid_from").to_dicts()
        for a in rows:
            if a["valid_to"] is None:
                continue
            for b in rows:
                if b["ticker"] != a["ticker"] and b["share_class"] == a["share_class"] and 0 <= (b["valid_from"] - a["valid_to"]).days <= max_gap_days:
                    pairs.append({"company_id": company[0] if isinstance(company, tuple) else company, "old_ticker": a["ticker"], "old_isin": a["isin"],
                                  "new_ticker": b["ticker"], "new_isin": b["isin"], "share_class": a["share_class"],
                                  "gap_days": (b["valid_from"] - a["valid_to"]).days, "new_open": b["valid_to"] is None})
    schema = {"company_id": pl.String, "old_ticker": pl.String, "old_isin": pl.String, "new_ticker": pl.String, "new_isin": pl.String,
              "share_class": pl.String, "gap_days": pl.Int64, "new_open": pl.Boolean}
    return pl.DataFrame(pairs, schema=schema)


def apply_lineages(candidates, validated):
    """Merge each validated rename (old ticker -> new ticker) into one candidate row.

    The merged row carries the new ticker/ISIN, the oldest ``valid_from``, an open
    end unless ``still_listed`` is false, the new provider symbol (Yahoo serves the
    stitched history under it) and ``predecessor_ticker`` for audit. Chains apply
    in row order. The new ticker may be absent from the sheet (a provider-only symbol).
    """
    out = candidates
    for v in _chain_order(validated.to_dicts()):
        company, old, new = v["company_id"], v["old_ticker"].upper(), v["new_ticker"].upper()
        old_rows = out.filter((pl.col("company_id") == company) & (pl.col("ticker") == old))
        new_rows = out.filter((pl.col("company_id") == company) & (pl.col("ticker") == new))
        if old_rows.height == 0:
            raise ValueError(f"Linhagem sem ticker antigo nos candidatos: {company} {old}")
        parts = pl.concat([old_rows, new_rows])
        still_listed = v.get("still_listed")
        still_listed = True if still_listed in (None, "", "sim", "yes", True, "True", "true") else False
        base = new_rows.row(0, named=True) if new_rows.height else old_rows.sort("valid_from").row(-1, named=True)
        merged = {**base, "ticker": new, "isin": (v.get("new_isin") or base["isin"]),
                  "valid_from": parts["valid_from"].min(), "valid_to": None if still_listed else parts["valid_to"].max(),
                  "left_censored": bool(parts["left_censored"].any()),
                  "provider_symbol": v.get("provider_symbol") or new + ".SA",
                  "predecessor_ticker": ">".join([p for p in [old_rows.row(0, named=True)["predecessor_ticker"], old] if p])}
        out = pl.concat([out.filter(~((pl.col("company_id") == company) & pl.col("ticker").is_in([old, new]))),
                         pl.DataFrame([merged], schema=out.schema)]).sort(["company_id", "ticker", "valid_from"])
    return out


def _chain_order(pairs):
    """Order renames so each chain applies from its origin (A>B before B>C), whatever the file order."""
    remaining, ordered = list(pairs), []
    while remaining:
        targets = {(p["company_id"], p["new_ticker"].upper()) for p in remaining}
        roots = [p for p in remaining if (p["company_id"], p["old_ticker"].upper()) not in targets]
        if not roots:
            raise ValueError("Renomeações em ciclo")
        ordered += roots
        remaining = [p for p in remaining if p not in roots]
    return ordered


def candidate_instrument_id(company_id, ticker, isin):
    return hashlib.sha256(f"v6|{company_id}|{ticker}|{isin}".encode()).hexdigest()


def attach_ids(candidates):
    ids = [candidate_instrument_id(c, t, i) for c, t, i in zip(candidates["company_id"], candidates["ticker"], candidates["isin"])]
    return candidates.with_columns(pl.Series("instrument_id", ids, dtype=pl.String))
