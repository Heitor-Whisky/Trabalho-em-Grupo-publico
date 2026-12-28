"""Market inputs of the live formation by splice (Block 8, step 8.1): the frozen file of v17 comes first and unchanged, then the rows
after its last bar, built from a newer vintage of the same sources by the rule of the recipe that made the file.

The frozen files end on 01/10/2026. Their old rows never change here: a later vintage that revises the past (a re-adjusted Yahoo
history, a corrected COTAHIST line, a B3 event published late) is measured and listed, not applied (see ``extend_b3_series`` reports).

- COTAHIST: ``parse_cotahist_vista`` writes one official yearly ZIP in the format of data/research/cotahist_vista_v11_20261004/anos (spot
  market 010, every ticker, unadjusted, with the file line and sha256); ``vista_quotes`` applies an extraction policy (BDI codes, one line
  per ticker and session: the first of the file), the rule of every series and volume recipe.
- B3 total-return series: ``extend_b3_series`` runs ``services.b3_total_return.total_return``, unchanged, over the last frozen bars of
  each live symbol (the context: previous close, distribution number, ticker) and the new bars of its last ticker, and puts the tail on
  the level of the frozen file (the adjusted close is anchored backwards, so a longer series moves the whole level; ratios do not).
- liquidity volumes: ``extend_volumes`` (COTAHIST bars of the last ticker of each live symbol).
- Yahoo: ``extend_yahoo`` reads one newer capture (chart.json) per symbol; its adjusted close after the last frozen bar is multiplied by
  frozen / new at that bar, so every ratio across the cut is the capture's own ratio.
- ``splice``: the frozen rows, then the tail, with the frozen schema.
- candidates: ``add_candidates`` (new instruments, with ``candidate_instrument_id``).
- configurations: ``derive_configuration`` writes a formation or base configuration from a v17 one, changing only the inputs and the
  dates given, with the same bytes when nothing changes.

Outside the import closure of the runs: it calls the services, never the reverse.
"""
import io
import json
import os
import zipfile
from datetime import date, timedelta
from itertools import islice
from pathlib import Path
from typing import Iterable, Optional

import polars as pl

from marketdata.services.b3_total_return import cash_events, gross_return, stock_events, total_return
from marketdata.services.instrument_candidates import candidate_instrument_id
from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.sources.yahoo import normalize_chart
from marketdata.utils.files import compute_file_sha256

BDI_V1 = ("02", "05", "06", "07", "08")  # round5 price policy: the 277 of v8 and the companies added in v11 and v12
BDI_V2 = ("02", "05", "06", "07", "08", "58")  # recovered companies (58 with an alert) and the liquidity volumes
STALE_DAYS = 366
SAME_EVENT_DAYS = 30  # com dates of one stock event in two sources; the nearest true pair (company 015423, two reverse splits of 2016) is 53 days apart
JUNCTION = 0.3  # |log gross return| at a lineage junction above this breaks the series (every B3 series recipe)
B3_PRICE_SOURCE = "b3_cotahist_total_return"
YAHOO_COLUMNS = ["provider_symbol", "isin", "date", "open", "high", "low", "close", "adjusted_close", "adjusted_close_returned", "volume",
                 "currency", "timezone"]
VOLUME_COLUMNS = ["provider_symbol", "date", "financial_volume", "quantity", "trades", "source_ticker", "bdi_code"]
# Columns of the last frozen bar recomputed with the next bars in view: a difference is a revision at the splice, reported, not applied.
SPLICE_CHECK = ["close", "isin", "dist_number", "cash_per_share", "share_ratio", "events", "ex_marks", "break_reason"]


# COTAHIST

def parse_cotahist_vista(source: Path, target: Path) -> dict:
    """One yearly COTAHIST ZIP, spot market (010), every ticker, as data/research/cotahist_vista_v11_20261004/extrair.py wrote it.
    A detail line of another market reaches the parser blank (its number kept): the parser checks the length of every detail line
    before it selects the market, and B3 has published a line of another market one character too long (COTAHIST_A2026 of 26/11/2026,
    line 1,957,539: FR0T5L, market 017, a UTF-8 "Â" in a latin1 file). A spot-market line of another length still stops the read.
    The blanked lines of a wrong length are returned."""
    source, target = Path(source), Path(target)
    if target.exists():
        raise FileExistsError(f"já existe: {target}")
    digest = compute_file_sha256(source)
    parser, parts, offset, odd = CotahistParser(), [], 0, []
    with zipfile.ZipFile(source) as archive:
        (name,) = [n for n in archive.namelist() if n.lower().endswith(".txt")]
        with io.TextIOWrapper(archive.open(name), encoding="latin1") as stream:
            while lines := list(islice(stream, 100_000)):
                other = [i for i, line in enumerate(lines) if line.startswith("01") and line[24:27] != "010"]
                odd += [{"linha": offset + i + 1, "mercado": lines[i][24:27], "ticker": lines[i][12:24].strip(), "pregao": lines[i][2:10],
                         "tamanho": len(lines[i].rstrip("\r\n"))} for i in other if len(lines[i].rstrip("\r\n")) != 245]
                for i in other:
                    lines[i] = ""
                frame = parser.parse_lines(lines, market_types={"010"}, source_file=source.name)
                if not frame.is_empty():
                    parts.append(frame.with_columns((pl.col("source_line") + offset).alias("source_line")).drop("ingestion_timestamp"))
                offset += len(lines)
    target.parent.mkdir(parents=True, exist_ok=True)
    out = pl.concat(parts).with_columns(pl.lit(digest).alias("source_sha256"))
    out.write_parquet(target, compression="zstd")
    return {"source": str(source), "source_sha256": digest, "rows": out.height, "first": out["date"].min(), "last": out["date"].max(),
            "target_sha256": compute_file_sha256(target), "other_market_lines_of_wrong_length": odd}


VISTA_COLUMNS = ["ticker", "date", "source_line", "close_per_unit", "quantity", "volume", "trades_count", "isin", "share_spec", "dist_number", "close_raw",
                 "bdi_code"]


def vista_quotes(paths: Iterable[Path], tickers: Iterable[str], bdi: Iterable[str], alert_bdi: Iterable[str] = (),
                 start: Optional[date] = None, end: Optional[date] = None) -> pl.DataFrame:
    """Bars of ``tickers`` in the vista files: market 010, BDI in ``bdi`` or ``alert_bdi`` (``bdi_alert`` true for the latter), one line
    per ticker and session (the first of the file), between ``start`` and ``end`` inclusive. Columns of the series recipes."""
    allowed, alert = sorted(set(bdi) | set(alert_bdi)), sorted(set(alert_bdi))
    wanted = (pl.col("ticker").is_in(sorted(set(tickers))) & (pl.col("market_type_code") == "010") & pl.col("bdi_code").cast(pl.String).is_in(allowed))
    if start is not None:
        wanted &= pl.col("date") >= start.isoformat()
    if end is not None:
        wanted &= pl.col("date") <= end.isoformat()
    # só as colunas usadas, e um arquivo por vez: a safra inteira com todas as colunas passava de 4 GB
    q = (pl.concat([pl.scan_parquet(str(p)).filter(wanted).select(VISTA_COLUMNS).collect() for p in paths])
         .sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True))
    return q.select("ticker", pl.col("date").str.to_date(), pl.col("close_per_unit").alias("close"), pl.col("quantity").alias("volume"),
                    pl.col("volume").cast(pl.Float64).alias("financial_volume"), pl.col("trades_count").alias("trades"), "isin", "share_spec",
                    "dist_number", "close_raw", pl.col("bdi_code").cast(pl.String), pl.col("bdi_code").cast(pl.String).is_in(alert).alias("bdi_alert"))


# B3 events

def company_codes(*series: pl.DataFrame) -> pl.DataFrame:
    """Four-letter codes of each company: those of every ticker of its symbols in the series (cash events are bound by code)."""
    return (pl.concat([s.select("company_id", pl.col("source_ticker").str.slice(0, 4).alias("code")) for s in series])
            .unique().sort("company_id", "code"))


def b3_events(cash_raw: pl.DataFrame, stock_raw: pl.DataFrame, codes: pl.DataFrame, extra_cash=(), extra_stock=(), installments=None):
    """Cash and stock events of the B3 responses (eventos_dinheiro / eventos_acoes) of the companies in ``codes``, plus records already
    in the response format (documented events), through ``cash_events`` and ``stock_events``. ``installments``: the table of equal
    installments (``cash_events``). Stops when a documented stock event is also in the responses under another date, label or ratio
    (``counted_twice``)."""
    cash = cash_raw.join(codes, on="code", how="inner").to_dicts() + list(extra_cash)
    stock = stock_raw.join(codes, on="code", how="inner").to_dicts() + list(extra_stock)
    if twice := counted_twice(stock_events(list(extra_stock)), stock_events(stock)) if extra_stock else []:
        raise SystemExit(f"evento em ações documentado e também na B3, as razões se multiplicariam: {twice}; tirar a linha documentada ou corrigi-la")
    return cash_events(cash, installments), stock_events(stock)


def counted_twice(documented: pl.DataFrame, events: pl.DataFrame, days: int = SAME_EVENT_DAYS) -> list:
    """Pairs of a documented stock event and another event of ``events`` for the same share (company and class of the ISIN) with com dates up
    to ``days`` apart, both changing the quantity. The exact copy of an event is one row of ``stock_events`` and binds once."""
    def changes(e):
        return e.filter(pl.col("share_ratio").is_not_null() & ((pl.col("share_ratio") - 1).abs() > 1e-12)).select(
            "company_id", pl.col("isin").str.slice(6, 5).alias("share"), "com_date", "label", "share_ratio").unique()
    pairs = changes(documented).join(changes(events), on=["company_id", "share"], suffix="_b3").filter(
        ((pl.col("com_date") - pl.col("com_date_b3")).dt.total_days().abs() <= days)
        & pl.any_horizontal(pl.col(c) != pl.col(f"{c}_b3") for c in ("com_date", "label", "share_ratio")))
    return [" ".join(str(v) for v in r) for r in pairs.sort("company_id", "share", "com_date").rows()]


def documented_records(events_csv: Path, series: pl.DataFrame):
    """The documented events (versionado/research/eventos_documentados_v15_20261024) as B3 response records, the rule of
    serie_b3_v15_20261024/construir.py: a stock event takes the ISIN of the symbol's last bar on or before its com date and is left out
    when the symbol has no such bar in ``series``."""
    def br(d):
        return f"{d[8:10]}/{d[5:7]}/{d[:4]}"
    e = pl.read_csv(events_csv, infer_schema_length=0)
    cash, stock = [], []
    for r in e.iter_rows(named=True):
        if r["kind"] == "cash":
            cash.append({"company_id": r["company_id"], "typeStock": r["share_type"], "corporateAction": r["action"], "lastDatePriorEx": br(r["com_date"]),
                         "valueCash": r["value"].replace(".", ","), "quotedPerShares": "1", "dateApproval": br(r["approved_on"])})
            continue
        bars = series.filter((pl.col("provider_symbol") == r["provider_symbol"]) & (pl.col("date") <= pl.lit(r["com_date"]).str.to_date()))
        if bars.height == 0:
            continue
        isin = bars.sort("date")["isin"][-1]
        stock.append({"company_id": r["company_id"], "isinCode": isin, "label": r["action"], "factor": r["value"].replace(".", ","),
                      "lastDatePrior": br(r["com_date"]), "approvedOn": br(r["approved_on"]), "assetIssued": isin})
    return cash, stock


# Series

def _until(end: Optional[date]) -> pl.Expr:
    return pl.lit(True) if end is None else (pl.col("date") <= end)


def live_symbols(frozen: pl.DataFrame, cut: date, stale_days: int = STALE_DAYS) -> pl.DataFrame:
    """Last frozen row of each symbol whose last bar is within ``stale_days`` of ``cut``. A thinly traded share goes weeks or months
    without a trade (MSPA4: from 16/01 to July 2026); a symbol silent for more than a year is not continued, because its code may
    belong to another security by now."""
    last = frozen.filter(pl.col("date") <= cut).sort("provider_symbol", "date").group_by("provider_symbol", maintain_order=True).last()
    return last.filter(pl.col("date") >= cut - timedelta(days=stale_days))


def quotes_start(frozen: pl.DataFrame, cut: date, context: int = 2, stale_days: int = STALE_DAYS) -> date:
    """First date the quotes of a tail must cover: the oldest of the last ``context`` frozen bars of the live symbols (extend_b3_series
    recomputes them). A thin share's context can be older than its last bar by months (EQPA6: 18/07/2025 before a cut of 01/10/2026)."""
    live = set(live_symbols(frozen, cut, stale_days)["provider_symbol"])
    bars = frozen.filter(pl.col("provider_symbol").is_in(sorted(live)) & (pl.col("date") <= cut)).sort("provider_symbol", "date")
    return bars.group_by("provider_symbol", maintain_order=True).tail(context)["date"].min() if bars.height else cut


def lineage_tickers(live: pl.DataFrame) -> list:
    """Tickers whose bars the tail may read: the last ticker of each live symbol and the symbol's own ticker."""
    return sorted(set(live["source_ticker"]) | set(live["provider_symbol"].str.split(".").list.first()))


def _new_bars(last: pl.DataFrame, quotes: pl.DataFrame, cut: date, end: Optional[date]):
    """Bars after each symbol's last frozen bar (``_last``): those of the symbol's own ticker (the code before the suffix) and, before
    its first bar, those of the last frozen ticker; the lineage rule of series_bars and montar_volumes (old code until the new one
    trades), for a code change after the cut (ECOM3, July 2026).

    Returns (bars after ``cut``, disagreements). A symbol with source bars between its last frozen bar and ``cut`` is not continued:
    the frozen file and the source disagree about the past (a new code that traded before the cut while the frozen series stopped at
    the old one: GUAR3 > RIAA3 in February 2026, ODPV3 > SAUD3 in May 2026, each with a new ISIN). It goes to the curation queue."""
    own = last.with_columns(pl.col("provider_symbol").str.split(".").list.first().alias("ticker"), pl.lit(0).alias("_rank"))
    chain = pl.concat([last.with_columns(pl.lit(1).alias("_rank")), own]).unique(["provider_symbol", "ticker"], keep="first", maintain_order=True)
    bars = chain.join(quotes, on="ticker", how="inner").filter((pl.col("date") > pl.col("_last")) & _until(end))
    first_own = bars.filter(pl.col("_rank") == 0).group_by("provider_symbol").agg(pl.col("date").min().alias("_later"))
    bars = (bars.join(first_own, on="provider_symbol", how="left")
            .filter((pl.col("_rank") == 0) | pl.col("_later").is_null() | (pl.col("date") < pl.col("_later"))).drop("_rank", "_later"))
    past = bars.filter(pl.col("date") <= cut)
    disagree = past.group_by("provider_symbol").agg(
        pl.col("_last").first().cast(pl.String).alias("ultima_congelada"), pl.col("ticker").unique().sort().alias("codigos"),
        pl.col("isin").unique().sort().alias("isin"), pl.len().alias("pregoes_antes_do_corte"), pl.col("date").min().cast(pl.String).alias("desde")
    ).sort("provider_symbol")
    return bars.join(disagree.select("provider_symbol"), on="provider_symbol", how="anti"), disagree.to_dicts()


def extend_b3_series(frozen: pl.DataFrame, quotes: pl.DataFrame, cash: pl.DataFrame, stock: pl.DataFrame, cut: date, end: Optional[date] = None,
                     junction_break_log: Optional[float] = JUNCTION, marker_breaks: bool = True, context: int = 2, stale_days: int = STALE_DAYS,
                     cash_formula: str = "reinvest"):
    """Rows after ``cut`` of the B3 series in ``frozen`` (a series_b3.parquet), and a report.

    Each live symbol continues with its last ticker, or its own ticker from the first bar of it, unless the source has bars before the
    cut that the frozen file lacks (``_new_bars``). ``total_return`` runs over the last ``context`` frozen bars (taken from ``quotes``, which must cover them, so the share specification is there) and the new bars; the tail keeps the frozen numbering (``bar``,
    ``adjustment_segment``) and, in the segment open at the cut, the level of the frozen adjusted close. A segment opened after the cut is
    anchored at its own last bar, as in the recipe. The last frozen bar recomputed with the new bars in view is compared with the frozen
    one (``SPLICE_CHECK``): a difference is reported, never written."""
    frozen = frozen.filter(pl.col("date") <= cut)
    live = live_symbols(frozen, cut, stale_days)
    ctx = (frozen.join(live.select("provider_symbol"), on="provider_symbol", how="semi").sort("provider_symbol", "date")
           .group_by("provider_symbol", maintain_order=True).tail(context))
    keys = ctx.select("provider_symbol", "company_id", "share_type", pl.col("source_ticker").alias("ticker"), "date")
    old_bars = keys.join(quotes, on=["ticker", "date"], how="left")
    missing = old_bars.filter(pl.col("close").is_null()).select("provider_symbol", "date").to_dicts()
    if missing:
        raise ValueError(f"barras congeladas fora das cotações dadas: {missing[:5]}")
    last = live.select("provider_symbol", "company_id", "share_type", pl.col("source_ticker").alias("ticker"), pl.col("date").alias("_last"),
                       pl.col("isin").alias("_isin"))
    new_bars, disagree = _new_bars(last, quotes, cut, end)
    isin_changed = new_bars.filter(pl.col("isin") != pl.col("_isin")).group_by("provider_symbol").agg(
        pl.col("_isin").first().alias("isin_congelado"), pl.col("isin").unique().sort().alias("isin_novo"), pl.col("date").min().alias("desde"))
    bars = pl.concat([old_bars, new_bars.drop("_last", "_isin").select(old_bars.columns)]).with_columns(
        pl.col("ticker").alias("source_ticker")).sort("provider_symbol", "date")
    extended = live.join(new_bars.select("provider_symbol").unique(), on="provider_symbol", how="semi")
    report = {"cut": cut.isoformat(), "live": live.height, "extended": extended.height, "bars": new_bars.height,
              "isin_changed": isin_changed.with_columns(pl.col("desde").cast(pl.String)).to_dicts(),
              "without_new_bars": sorted(set(live["provider_symbol"]) - set(extended["provider_symbol"]) - {d["provider_symbol"] for d in disagree}),
              "frozen_disagrees": disagree, "splice_revisions": []}
    if not new_bars.height:
        return frozen.head(0), report
    bars = bars.join(extended.select("provider_symbol"), on="provider_symbol", how="semi")
    series, _ = total_return(bars, cash, stock, marker_breaks=marker_breaks, junction_break_log=junction_break_log, cash_formula=cash_formula,
                             carried_marks=cash_formula == "canonical")
    series = series.with_columns(pl.lit(B3_PRICE_SOURCE).alias("price_source"),
                                 gross_return(pl.col("close").shift(1).over("provider_symbol"), cash_formula).log().alias("log_gross"))
    anchor = series.join(last.select("provider_symbol", pl.col("_last").alias("date")), on=["provider_symbol", "date"], how="inner")
    fixed = extended.select("provider_symbol", pl.col("bar").alias("_bar_f"), pl.col("adjustment_segment").alias("_seg_f"),
                            pl.col("adjusted_close").alias("_adj_f"), *[pl.col(c).alias(f"_f_{c}") for c in SPLICE_CHECK])
    anchor = anchor.select("provider_symbol", pl.col("bar").alias("_bar_r"), pl.col("adjustment_segment").alias("_seg_r"),
                           pl.col("adjusted_close").alias("_adj_r"), *SPLICE_CHECK).join(fixed, on="provider_symbol", how="inner")
    for c in SPLICE_CHECK:
        a, b = pl.col(c), pl.col(f"_f_{c}")
        differs = (a != b) if anchor.schema[c] != pl.Float64 else ((a - b).abs() > 1e-9)
        bad = anchor.filter(differs.fill_null(a.is_null() != b.is_null()))
        report["splice_revisions"] += [{"provider_symbol": r["provider_symbol"], "column": c, "frozen": r[f"_f_{c}"], "recomputed": r[c]}
                                       for r in bad.iter_rows(named=True)]
    tail = (series.join(last.select("provider_symbol", "_last"), on="provider_symbol").filter(pl.col("date") > pl.col("_last"))
            .join(anchor.select("provider_symbol", "_bar_r", "_seg_r", "_adj_r", "_bar_f", "_seg_f", "_adj_f"), on="provider_symbol")
            .with_columns(pl.when(pl.col("adjustment_segment") == pl.col("_seg_r")).then(pl.col("adjusted_close") * (pl.col("_adj_f") / pl.col("_adj_r")))
                          .otherwise(pl.col("adjusted_close")).alias("adjusted_close"),
                          (pl.col("bar") - pl.col("_bar_r") + pl.col("_bar_f")).alias("bar"),
                          (pl.col("adjustment_segment") - pl.col("_seg_r") + pl.col("_seg_f")).alias("adjustment_segment")))
    breaks = tail.filter(pl.col("break_reason").is_not_null())
    report["breaks"] = breaks.select("provider_symbol", pl.col("date").cast(pl.String), "break_reason", "events", "ex_marks").to_dicts()
    return tail.select(frozen.columns).cast(frozen.schema).sort("provider_symbol", "date"), report


def project_series(series: pl.DataFrame, target: pl.DataFrame) -> pl.DataFrame:
    """The rows of ``series`` for the symbols of ``target``, in ``target``'s columns and types (supplementary prices are reference
    series under fewer columns)."""
    return series.join(target.select("provider_symbol").unique(), on="provider_symbol", how="semi").select(target.columns).cast(target.schema)


def extend_volumes(frozen: pl.DataFrame, quotes: pl.DataFrame, cut: date, end: Optional[date] = None, stale_days: int = STALE_DAYS):
    """Rows after ``cut`` of the liquidity volumes (montar_volumes.py): the bars of each live symbol in ``quotes`` (BDI v2), by the
    lineage rule of ``_new_bars``. Returns the tail and a report."""
    frozen = frozen.filter(pl.col("date") <= cut)
    live = live_symbols(frozen, cut, stale_days).select("provider_symbol", pl.col("source_ticker").alias("ticker"), pl.col("date").alias("_last"))
    bars, disagree = _new_bars(live, quotes, cut, end)
    tail = (bars
            .select("provider_symbol", "date", "financial_volume", pl.col("volume").alias("quantity"), "trades", pl.col("ticker").alias("source_ticker"),
                    "bdi_code"))
    report = {"cut": cut.isoformat(), "live": live.height, "extended": tail["provider_symbol"].n_unique(), "bars": tail.height,
              "without_new_bars": sorted(set(live["provider_symbol"]) - set(tail["provider_symbol"]) - {d["provider_symbol"] for d in disagree}),
              "frozen_disagrees": disagree}
    return tail.select(frozen.columns).cast(frozen.schema).sort("provider_symbol", "date"), report


def yahoo_capture(chart: Path, symbol: str, start: date, end: date, isin: Optional[str]) -> pl.DataFrame:
    """Daily rows of one Yahoo capture (chart.json of a snapshot), in the columns of precos.parquet."""
    prices, _ = normalize_chart(json.loads(Path(chart).read_text(encoding="utf-8")), symbol, start, end, {"isin": isin} if isin else None)
    if prices.is_empty():
        return prices
    return prices.select(YAHOO_COLUMNS)


def extend_yahoo(frozen: pl.DataFrame, captures: dict, cut: date, end: date):
    """Rows after ``cut`` of the Yahoo prices (precos.parquet) from ``captures`` ({symbol: chart.json}). The adjusted close of the tail is
    multiplied by frozen / capture at the symbol's last frozen bar, which the capture must have. Close and volume are the capture's;
    a close that differs at that bar (a split or a revision after the cut) is reported. A capture with bars between the last frozen bar
    and ``cut`` disagrees with the frozen file about the past: the symbol is not continued and is reported. Returns the tail and a report."""
    frozen = frozen.filter(pl.col("date") <= cut)
    last = frozen.sort("provider_symbol", "date").group_by("provider_symbol", maintain_order=True).last()
    by_symbol = {r["provider_symbol"]: r for r in last.iter_rows(named=True)}
    parts, report = [], {"cut": cut.isoformat(), "symbols": len(by_symbol), "extended": 0, "bars": 0, "without_capture": [],
                         "without_history": [], "without_overlap": [], "frozen_disagrees": [], "factor_not_one": [], "close_differs": []}
    report["without_capture"] = sorted(set(by_symbol) - set(captures))
    for symbol in sorted(captures):
        if symbol not in by_symbol:
            report["without_history"].append(symbol)
            continue
        f = by_symbol[symbol]
        rows = yahoo_capture(captures[symbol], symbol, f["date"], end, f["isin"])
        overlap = rows.filter(pl.col("date") == f["date"]) if rows.height else rows
        if not overlap.height or overlap["adjusted_close"][0] is None:
            report["without_overlap"].append({"provider_symbol": symbol, "last_frozen": f["date"].isoformat()})
            continue
        factor = f["adjusted_close"] / overlap["adjusted_close"][0]
        if factor != 1.0:
            report["factor_not_one"].append({"provider_symbol": symbol, "factor": factor})
        if f["close"] != overlap["close"][0]:
            report["close_differs"].append({"provider_symbol": symbol, "frozen": f["close"], "capture": overlap["close"][0]})
        past = rows.filter((pl.col("date") > f["date"]) & (pl.col("date") <= cut))
        if past.height:
            report["frozen_disagrees"].append({"provider_symbol": symbol, "ultima_congelada": f["date"].isoformat(), "barras_antes_do_corte": past.height})
            continue
        tail = rows.filter(pl.col("date") > f["date"])
        if not tail.height:
            continue
        tail = tail.with_columns(pl.col("adjusted_close") * factor if factor != 1.0 else pl.col("adjusted_close"))
        if tail["volume"].dtype != frozen.schema["volume"]:
            volume = tail["volume"].drop_nulls()
            if not (volume.is_finite().all() and (volume == volume.round(0)).all()):
                raise ValueError(f"{symbol}: volume não inteiro na captura")
        parts.append(tail.cast(frozen.schema))
        report["extended"] += 1
        report["bars"] += tail.height
    tail = pl.concat(parts).select(frozen.columns) if parts else frozen.head(0)
    return tail.sort("provider_symbol", "date"), report


def splice(frozen: pl.DataFrame, tail: pl.DataFrame) -> pl.DataFrame:
    """The frozen rows first, unchanged and in their order, then the tail; the tail has the frozen columns and types and only dates after
    each symbol's last frozen bar."""
    tail = tail.select(frozen.columns)
    if tail.schema != frozen.schema:
        raise ValueError(f"esquema da extensão difere: { {c: (str(tail.schema[c]), str(frozen.schema[c])) for c in frozen.columns if tail.schema[c] != frozen.schema[c]} }")
    last = frozen.group_by("provider_symbol").agg(pl.col("date").max().alias("_last"))
    early = tail.join(last, on="provider_symbol", how="inner").filter(pl.col("date") <= pl.col("_last"))
    if early.height:
        raise ValueError(f"extensão com datas já congeladas: {early.head(5).to_dicts()}")
    if tail.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("extensão com barra repetida")
    return pl.concat([frozen, tail], how="vertical")


# Candidates and configurations

def add_candidates(candidates: pl.DataFrame, rows: list) -> pl.DataFrame:
    """``candidates`` (all strings, as read with infer_schema_length=0) plus ``rows`` (dicts with the candidate columns except
    instrument_id), each with its ``candidate_instrument_id``; a company and ticker already present raises."""
    known = set(zip(candidates["company_id"], candidates["ticker"]))
    new = []
    for r in rows:
        if (r["company_id"], r["ticker"]) in known:
            raise ValueError(f"candidato já presente: {r['company_id']} {r['ticker']}")
        new.append(r | {"instrument_id": candidate_instrument_id(r["company_id"], r["ticker"], r["isin"])})
    return pl.concat([candidates, pl.DataFrame(new).select(candidates.columns).cast(pl.String)])


def _relative(path: str, frm: Path, to: Path, absolute_paths: bool = False) -> str:
    """``path`` (relative to ``frm`` or absolute) relative to ``to``, by path arithmetic only (junctions are never followed); absolute
    with ``absolute_paths`` or when the two are on different drives."""
    absolute = os.path.normpath(os.path.join(str(frm), path))
    if absolute_paths:
        return absolute.replace("\\", "/")
    try:
        return os.path.relpath(absolute, str(to)).replace("\\", "/")
    except ValueError:
        return absolute.replace("\\", "/")


def derive_configuration(source: Path, target: Path, inputs: Optional[dict] = None, values: Optional[dict] = None, output: Optional[str] = None,
                         absolute_paths: bool = False) -> bytes:
    """Bytes of a configuration for ``target`` derived from ``source`` (a v17 formation or base configuration).

    Paths in ``inputs`` and ``output`` stay relative to the configuration's folder: the kept ones are rebased from ``source``'s folder to
    ``target``'s; ``inputs`` replaces keys of ``inputs`` (absolute paths, or lists of them) and ``values`` top-level keys, both only keys
    that exist. With ``absolute_paths`` every path is written absolute (a run folder outside the project). The text keeps the source's layout (indent 2, line ends, ASCII escaping, final line end), which must reproduce the
    source exactly when nothing changes."""
    source, target = Path(source), Path(target)
    raw = source.read_bytes()
    cfg = json.loads(raw)
    newline, final = ("\r\n" if b"\r\n" in raw else "\n"), raw.endswith(b"\n")

    def text(d, ascii_):
        s = json.dumps(d, indent=2, ensure_ascii=ascii_).replace("\n", newline)
        return (s + newline if final else s).encode("utf8")
    layouts = [a for a in (False, True) if text(cfg, a) == raw]
    if not layouts:
        raise ValueError(f"{source}: o texto não sai de json.dumps(indent=2); a configuração derivada não teria o mesmo formato")
    frm, to = source.parent, target.parent
    def rebase(v, base):
        return [_relative(str(x), base, to, absolute_paths) for x in v] if isinstance(v, list) else _relative(str(v), base, to, absolute_paths)
    cfg["inputs"] = {k: rebase(v, frm) for k, v in cfg["inputs"].items()}
    if "output" in cfg:
        cfg["output"] = rebase(cfg["output"], frm)
    for k, v in (inputs or {}).items():
        if k not in cfg["inputs"]:
            raise KeyError(f"insumo inexistente na configuração: {k}")
        cfg["inputs"][k] = rebase(v, to)
    if output is not None:
        cfg["output"] = rebase(output, to)
    for k, v in (values or {}).items():
        if k not in cfg:
            raise KeyError(f"chave inexistente na configuração: {k}")
        cfg[k] = v
    return text(cfg, layouts[0])
