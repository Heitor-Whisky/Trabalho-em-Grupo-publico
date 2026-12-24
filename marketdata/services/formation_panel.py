"""Common formation dates for the estimation sample.

One row per (company, formation date): the latest statement the CVM had received by
that date, carrying every panel column, plus the return over the following calendar
quarter computed from daily provider prices. Only information dated on or before the
formation date is used; the return window starts on the next trading day. Optional
``inputs.return_corrections`` replaces audited windows by the B3 total return; with a
``correction_type`` column (v11) it also suspends windows or replaces them by a documented
reconstruction (``apply_return_corrections``). Optional ``inputs.liquidity_volumes`` (v11)
measures the liquidity filter (presence and mean volume) on the B3 trades of each candidate
instead of the provider volume (``b3_liquidity_prices``); prices and returns are unchanged.
Optional v11.1 keys, absent by default: ``inputs.liquidity_successions`` (documented code
successions of the same company measured across the change, ``liquidity_successions``) and
``liquidity_volume_basis_label`` (labels volume_basis by the B3 volume actually used).
Optional v12.2 keys, absent by default: ``market_signals.event_corrections`` with ``inputs.signal_reference_series`` (list of B3
series files, each symbol in one file only since v16): the return corrections and the B3 monthly returns enter momentum and betas
(marketdata.services.market_signals).

Optional v12.4 key, absent by default: ``endpoint_b3_trades`` (with ``inputs.liquidity_volumes``): an end of the return window also
counts as traded when the B3 records a trade of the same symbol that session (build_returns); new columns entry/exit_traded_b3_3m.

Optional v15 key, absent by default: ``endpoint_roll_sessions`` (integer): an end of the return window without a trade moves to the
nearest traded session within that many sessions, entry forward and exit backward (``_roll_endpoints``); columns entry/exit_roll_sessions_3m.

Optional v12 block, absent by default: ``market_signals`` (with ``inputs.market_factors``, the NEFIN daily factors, and
``inputs.market_capitalization``, the frozen documental capitalization) adds momentum 12-1, CAPM and Fama-French 3 betas, the
market value of the formation month and the factor-adjusted returns of the 3-month window (marketdata.services.market_signals).

Optional v17 keys, absent by default (revision of 30/10/2026):
- ``liquidity_successions_cross_issuer``: rows of ``inputs.liquidity_successions`` may name, in a ``predecessor_company_id`` column, the
  issuer of the predecessor symbol (a share exchange between issuers, ``liquidity_successions``);
- ``return_to_last_trade``: columns return_to_last_trade_3m and last_trade_date_3m on the rows ``adjusted_close_missing_at_endpoint``
  (``last_trade_returns``), for the delisting scenario; the return of the row stays null;
- ``benchmark_asof_days`` (integer): an end without an index close takes the last close within that many days before it; column
  benchmark_filled_3m (``build_returns``).
"""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path

import polars as pl

from marketdata.services.b3_total_return import fill_calendar
from marketdata.services.liquidity import year_before
from marketdata.utils.code_identity import code_identity
from marketdata.utils.config_files import load_config_file
from marketdata.utils.paths import localizar
from marketdata.utils.dates import calendar_quarter_end, calendar_quarter_ends
from marketdata.utils.files import begin_output, compute_file_sha256, publish_output
from marketdata.utils.paths import portable

KEY = ["company_id", "formation_date"]
# Instrument and liquidity attributes of a panel observation (measured before its filing).
MARKET = ["instrument_id", "ticker", "isin", "provider_symbol", "selection_status", "presence", "calculable",
          "coverage_fraction", "full_history", "mean_daily_volume", "liquidity_95", "window_start", "window_end",
          "expected_sessions", "covered_sessions", "traded_sessions", "occurrence_start", "occurrence_end"]
SUFFIXES = ("_3m", "_6m", "_12m")
MARKET_TYPES = {"instrument_id": pl.String, "ticker": pl.String, "isin": pl.String, "provider_symbol": pl.String, "selection_status": pl.String,
                "presence": pl.Float64, "calculable": pl.Boolean, "coverage_fraction": pl.Float64, "full_history": pl.Boolean,
                "mean_daily_volume": pl.Float64, "liquidity_95": pl.Boolean, "window_start": pl.String, "window_end": pl.String,
                "expected_sessions": pl.Int64, "covered_sessions": pl.Int64, "traded_sessions": pl.Int64,
                "occurrence_start": pl.String, "occurrence_end": pl.String}
DEFAULT_CLASS_PRIORITY = [["ON"], ["PN", "PNA", "PNB", "PNC", "PND"], ["UNT"]]
PRIMARY_SOURCE = "yahoo_chart_adjusted_close"
B3_SOURCE = "b3_cotahist_total_return"
DOCUMENTAL_SOURCE = "documental_reconstruction"
OPA_SOURCE = "opa_cash_exit"
SUCCESSION_SOURCE = "documental_code_succession"
EXCHANGE_SOURCE = "documental_share_exchange"  # decision B1 of 08/12/2026: delisting by share exchange
LAST_TRADE_SOURCE = "last_trade_marked"  # decision B1 of 08/12/2026: delisting without a documented value, at the last trade
CORRECTION_COLUMNS = ["return_original", "entry_adjusted_original", "exit_adjusted_original", "return_correction", "return_correction_evidence"]
# Only with a ``correction_type`` column in the corrections (v11); earlier corrections keep the columns above.
TYPED_CORRECTION_COLUMNS = ["return_correction_type", "return_suspension"]
CORRECTION_TYPES = {"b3_series": B3_SOURCE, "documental": DOCUMENTAL_SOURCE, "opa_cash_exit": OPA_SOURCE, "suspend": None,
                    "succession_documental": SUCCESSION_SOURCE,  # v11.1: window crossing a documented code succession
                    "succession_documental_rights": SUCCESSION_SOURCE,  # v12.1: the same, with subscription rights in the exit value
                    "delisting_exchange": EXCHANGE_SOURCE, "delisting_last_trade": LAST_TRADE_SOURCE}  # decision B1 of 08/12/2026
SUSPENDED_STATUS = "suspended_by_review"
REASONS = ["on_selected", "pn_fallback", "unit_fallback", "below_threshold", "history_incomplete", "no_yahoo_series", "no_listed_candidate"]


quarter_end = calendar_quarter_end  # v15.5: one implementation in marketdata.utils.dates


def formation_dates(start, end):
    return calendar_quarter_ends(start, end)


def select_statements(panel, dates, maximum_age_days):
    """Latest statement known at each formation date, per company.

    Ordered by reference date first, so a refiled older quarter never beats a
    newer quarter received earlier; ties by filing date, version and document.
    Instrument and liquidity attributes are carried from the company's latest
    selected observation when the chosen statement has none (flagged). Only the
    MARKET columns the panel has are carried: live releases after the capitalização
    única drop the panel's ``ticker`` (PENDENCIAS_PROXIMA_VERSAO.md, 0i).
    """
    market = [c for c in MARKET if c in panel.columns]
    if any(c in panel.columns for c in KEY[1:]):
        raise ValueError("Panel already has formation columns")
    base = panel.drop([c for c in panel.columns if c.endswith(SUFFIXES)]).with_columns(
        pl.col("knowledge_date").cast(pl.String).str.slice(0, 10).str.to_date().alias("_known"),
        pl.col("reference_date").cast(pl.String).str.to_date().alias("_reference"))
    selected = base.filter(pl.col("selection_status") == "selected").select(
        ["company_id", "_known", "_reference"] + market).rename({c: c + "_carried" for c in market})
    frames = []
    for day in dates:
        candidates = base.filter((pl.col("_known") <= day) & ((pl.lit(day) - pl.col("_reference")).dt.total_days() <= maximum_age_days))
        chosen = (candidates.sort(["company_id", "_reference", "_known", "filing_version", "observation_document"])
                  .group_by("company_id", maintain_order=True).last())
        carry = (selected.filter(pl.col("_known") <= day).sort(["company_id", "_known", "_reference"])
                 .group_by("company_id", maintain_order=True).last()
                 .select(["company_id", pl.col("_reference").cast(pl.String).alias("instrument_carried_from")] + [c + "_carried" for c in market]))
        chosen = chosen.join(carry, on="company_id", how="left")
        needs = (pl.col("selection_status") != "selected").fill_null(True) & pl.col("instrument_id_carried").is_not_null()
        chosen = chosen.with_columns(
            [pl.when(needs).then(pl.col(c + "_carried")).otherwise(pl.col(c)).alias(c) for c in market]
            + [pl.when(needs).then(pl.col("instrument_carried_from")).otherwise(None).alias("instrument_carried_from"),
               pl.lit(day).alias("formation_date"), pl.lit(quarter_end(day, 1)).alias("next_formation_date")])
        frames.append(chosen.drop([c + "_carried" for c in market]))
    out = pl.concat(frames, how="vertical").drop(["_known", "_reference"])
    if out.select(KEY).is_duplicated().any():
        raise ValueError("Duplicate company/formation keys")
    return out


def select_previous_statements(panel, chosen, maximum_age_days):
    """For each chosen (company, formation date), the latest statement with an older reference date that was
    also known by that date and within the age limit (v11, ``statement_fallback``): the candidate for the
    fallback rules R1/R2 of the preparation. Statement columns only (no instrument or market attributes)."""
    base = panel.drop([c for c in panel.columns if c.endswith(SUFFIXES)]).with_columns(
        pl.col("knowledge_date").cast(pl.String).str.slice(0, 10).str.to_date().alias("_known"),
        pl.col("reference_date").cast(pl.String).str.to_date().alias("_reference"))
    keep = [c for c in panel.columns if not c.endswith(SUFFIXES) and c not in MARKET and c != "instrument_carried_from"]
    picked = chosen.select("company_id", "formation_date", pl.col("reference_date").cast(pl.String).str.to_date().alias("_chosen"))
    frames = []
    for day in picked["formation_date"].unique().sort().to_list():
        candidates = base.filter((pl.col("_known") <= day) & ((pl.lit(day) - pl.col("_reference")).dt.total_days() <= maximum_age_days))
        older = candidates.join(picked.filter(pl.col("formation_date") == day), on="company_id").filter(pl.col("_reference") < pl.col("_chosen"))
        frames.append(older.sort(["company_id", "_reference", "_known", "filing_version", "observation_document"])
                      .group_by("company_id", maintain_order=True).last().select(["formation_date"] + keep))
    out = pl.concat(frames, how="vertical") if frames else pl.DataFrame()
    if out.height and out.select(KEY).is_duplicated().any():
        raise ValueError("Duplicate company/formation keys in previous statements")
    return out.sort(KEY) if out.height else out


def market_calendar(prices, minimum_symbols):
    """Trading days observed in the provider data: dates on which at least
    ``minimum_symbols`` symbols show positive volume and an adjusted close."""
    traded = prices.filter((pl.col("volume") > 0) & pl.col("adjusted_close").is_not_null())
    return (traded.group_by("date").agg(pl.col("provider_symbol").n_unique().alias("symbols_traded"))
            .filter(pl.col("symbols_traded") >= minimum_symbols).sort("date"))


def _asof_forward(frame, column, calendar, name):
    """First calendar date on or after ``frame[column]``, stored as ``name``."""
    right = calendar.select(pl.col("date").alias("_key"), pl.col("date").alias(name)).sort("_key")
    out = frame.with_row_index("_row").sort(column).join_asof(right, left_on=column, right_on="_key", strategy="forward")
    return out.sort("_row").drop("_row")


def risk_free_between(frame, rates, start, end, name):
    """Compounded risk-free return over [start, end): each daily rate (percent per day) accrues
    from its date to the next business day, so the window from the entry close to the exit
    close earns the rates dated from the entry up to the day before the exit."""
    r = rates.select("date", "rate").sort("date").with_columns((pl.col("rate") / 100).log1p().cum_sum().alias("_cum"))
    first = r["date"].min()
    lookup = r.select((pl.col("date") + pl.duration(days=1)).alias("_rf_key"), "_cum").sort("_rf_key")
    out = frame.with_row_index("_r")
    for side in [start, end]:
        out = out.sort(side).join_asof(lookup.rename({"_cum": "_cum_" + side}), left_on=side, right_on="_rf_key", strategy="backward").drop("_rf_key", strict=False)
        out = out.with_columns(pl.when(pl.col(side).is_not_null() & (pl.col(side) <= first)).then(0.0).otherwise(pl.col("_cum_" + side)).alias("_cum_" + side))
    last = r["date"].max()
    ok = pl.col(start).is_not_null() & pl.col(end).is_not_null() & (pl.col(start) >= first) & (pl.col(end) <= last + pl.duration(days=1))
    out = out.with_columns(pl.when(ok).then((pl.col("_cum_" + end) - pl.col("_cum_" + start)).exp() - 1).alias(name))
    return out.sort("_r").drop("_r", "_cum_" + start, "_cum_" + end)


def _roll_endpoints(f, bars, calendar, trades, roll):
    """v15 ``endpoint_roll_sessions`` (B2 of the v14.1 review): an end without a trade moves to the nearest traded session within ``roll``
    sessions, the entry forward (first trade on or after the entry session) and the exit backward (last trade on or before the exit
    session, after the entry), so consecutive windows never overlap. A traded session has a positive adjusted close and a positive
    provider volume or a B3 trade of the symbol. Columns entry_roll_sessions / exit_roll_sessions count the sessions moved."""
    idx = calendar.select("date").sort("date").with_row_index("_idx").with_columns(pl.col("_idx").cast(pl.Int64))
    ok = (pl.col("adjusted_close") > 0) & pl.col("adjusted_close").is_finite()
    traded = bars.filter(ok).with_columns((pl.col("volume") > 0).fill_null(False).alias("_trd")).select("provider_symbol", "date", "_trd")
    if trades is not None:
        b3 = trades.select("provider_symbol", "date").unique().with_columns(pl.lit(True).alias("_b3"))
        traded = traded.join(b3, on=["provider_symbol", "date"], how="left").with_columns((pl.col("_trd") | pl.col("_b3").fill_null(False)).alias("_trd"))
    traded = traded.filter(pl.col("_trd")).join(idx, on="date", how="inner").select("provider_symbol", "date", "_idx").sort("date")
    f = f.with_row_index("_rr").join(idx.rename({"date": "entry", "_idx": "_ientry"}), on="entry", how="left").join(
        idx.rename({"date": "exit", "_idx": "_iexit"}), on="exit", how="left")
    fwd = traded.rename({"date": "_entry_t", "_idx": "_ientry_t"})
    f = f.sort("entry").join_asof(fwd.sort("_entry_t"), left_on="entry", right_on="_entry_t", by="provider_symbol", strategy="forward")
    bwd = traded.rename({"date": "_exit_t", "_idx": "_iexit_t"})
    f = f.sort("exit").join_asof(bwd.sort("_exit_t"), left_on="exit", right_on="_exit_t", by="provider_symbol", strategy="backward").sort("_rr")
    entry_moves = pl.col("_ientry_t") - pl.col("_ientry")
    exit_moves = pl.col("_iexit") - pl.col("_iexit_t")
    entry_ok = pl.col("_entry_t").is_not_null() & (entry_moves <= roll)
    f = f.with_columns(pl.when(entry_ok).then(entry_moves).otherwise(0).fill_null(0).alias("entry_roll_sessions"),
                       pl.when(entry_ok).then(pl.col("_entry_t")).otherwise(pl.col("entry")).alias("entry"))
    exit_ok = pl.col("_exit_t").is_not_null() & (exit_moves <= roll) & (pl.col("_exit_t") > pl.col("entry"))
    f = f.with_columns(pl.when(exit_ok).then(exit_moves).otherwise(0).fill_null(0).alias("exit_roll_sessions"),
                       pl.when(exit_ok).then(pl.col("_exit_t")).otherwise(pl.col("exit")).alias("exit"))
    return f.drop("_rr", "_ientry", "_iexit", "_entry_t", "_ientry_t", "_exit_t", "_iexit_t")


def rolled_b3_corrections(rolled, corrections):
    """Whether each row of ``rolled`` (windows after ``_roll_endpoints``) has a ``b3_series`` correction measured on its own rolled dates (researcher's
    decision of 24/12/2026, "B3, nas datas roladas"): that window keeps the roll. Any other corrected window goes back to the scheduled sessions, so a
    correction with neither pair of dates still stops in ``apply_return_corrections``. Without ``correction_type`` every correction is of the B3 series."""
    c = corrections.filter(pl.col("correction_type") == "b3_series") if "correction_type" in corrections.columns else corrections
    c = c.select(KEY + [pl.col("entry").alias("_c_entry"), pl.col("exit").alias("_c_exit")]).unique(KEY)
    own = rolled.select(KEY + ["entry", "exit"]).join(c, on=KEY, how="left", maintain_order="left")
    return own.select(((pl.col("_c_entry") == pl.col("entry")) & (pl.col("_c_exit") == pl.col("exit"))).fill_null(False).alias("_own"))["_own"]


def _benchmark_asof(f, index, end, days):
    """v17 ``benchmark_asof_days``: ``benchmark_<end>_adjusted`` from the last positive index close on or before ``end``, within ``days``;
    ``_bdate_<end>`` is that close's date."""
    closes = index.filter((pl.col("adjusted_close") > 0) & pl.col("adjusted_close").is_finite()).sort("date").select(
        pl.col("date").alias("_bdate_" + end), pl.col("adjusted_close").alias(f"benchmark_{end}_adjusted"))
    return (f.with_row_index("_bf").sort(end).join_asof(closes, left_on=end, right_on="_bdate_" + end, strategy="backward", tolerance=timedelta(days=days))
            .sort("_bf").drop("_bf"))


def build_returns(formation, prices, calendar, sources=None, label="3m", months=3, benchmark=None, risk_free=None, trades=None, roll=0,
                  fixed=None, benchmark_asof_days=0):
    """Quarter-ahead returns: entry on the first trading day after formation, exit on
    the first trading day on or after the next formation date. Both ends need an
    adjusted close and positive provider volume; otherwise the return is unavailable.

    ``benchmark`` (daily bars of one index) adds its return over the same entry and exit
    dates and the excess return; the index needs adjusted closes, not volume.

    Prices with ``price_source`` and ``adjustment_segment`` columns (supplementary series)
    carry each symbol's source into the endpoint price sources, and a return whose ends lie
    in different adjustment segments is unavailable (``adjustment_break_in_window``).

    ``trades`` (v12.4, key ``endpoint_b3_trades``): sessions with a B3 trade of the symbol (provider_symbol, date), from the COTAHIST
    volumes of the candidate's lineage. An end then counts as traded when the provider volume is positive or the B3 has a trade of the
    same symbol that session (``entry_traded_b3``/``exit_traded_b3``: the end has no positive provider volume and the B3 proves the trade): a provider volume of zero is not a
    proof of no trading (Yahoo divides old volumes by later reverse-split factors and rounds them to zero). Prices are unchanged.

    ``roll`` (v15, key ``endpoint_roll_sessions``): an end without a trade moves to the nearest traded session within that many sessions
    (``_roll_endpoints``); 0 keeps the exact sessions. ``fixed`` (KEY rows): windows with a reviewed return correction, priced on the
    scheduled sessions, keep them (the correction checks its own entry and exit dates). With the dates of the correction (``entry``, ``exit`` and
    ``correction_type``), a ``b3_series`` one measured on the rolled dates keeps the roll (``rolled_b3_corrections``).

    ``benchmark_asof_days`` (v17): the provider has no ^BVSP close on 2012-01-02 (an empty bar), so every window starting that session lost its
    benchmark; an end without a close takes the last one within that many days before it, and ``benchmark_filled`` marks the windows."""
    segmented = "adjustment_segment" in prices.columns
    bars = prices.select("provider_symbol", "date", "adjusted_close", "close", "volume", *(["adjustment_segment"] if segmented else []))
    f = formation.select(KEY + ["next_formation_date", "instrument_id", "provider_symbol"]).with_columns(
        (pl.col("formation_date") + pl.duration(days=1)).alias("_after"))
    f = _asof_forward(f, "_after", calendar, "entry")
    f = _asof_forward(f, "next_formation_date", calendar, "exit")
    if roll:
        scheduled = f.select(KEY + [pl.col("entry").alias("_entry0"), pl.col("exit").alias("_exit0")])
        f = _roll_endpoints(f, bars, calendar, trades, roll)
        if fixed is not None and fixed.height:
            keep = (f.join(fixed.select(KEY).unique().with_columns(pl.lit(True).alias("_fixed")), on=KEY, how="left")
                    .join(scheduled, on=KEY, how="left"))
            hold = pl.col("_fixed").fill_null(False)
            if {"entry", "exit"} <= set(fixed.columns):
                hold &= ~rolled_b3_corrections(keep, fixed)
            f = keep.with_columns(pl.when(hold).then(pl.col("_entry0")).otherwise(pl.col("entry")).alias("entry"),
                                  pl.when(hold).then(pl.col("_exit0")).otherwise(pl.col("exit")).alias("exit"),
                                  pl.when(hold).then(0).otherwise(pl.col("entry_roll_sessions")).alias("entry_roll_sessions"),
                                  pl.when(hold).then(0).otherwise(pl.col("exit_roll_sessions")).alias("exit_roll_sessions")).drop(
                                      "_fixed", "_entry0", "_exit0")
    for end in ["entry", "exit"]:
        f = f.join(bars.rename({"date": end, "adjusted_close": end + "_adjusted", "close": end + "_close", "volume": end + "_volume",
                                **({"adjustment_segment": end + "_segment"} if segmented else {})}),
                   on=["provider_symbol", end], how="left")
    if trades is not None:
        t = trades.select("provider_symbol", "date").unique().with_columns(pl.lit(True).alias("_b3"))
        for end in ["entry", "exit"]:
            f = f.join(t.rename({"date": end, "_b3": end + "_traded_b3"}), on=["provider_symbol", end], how="left").with_columns(
                pl.col(end + "_traded_b3").fill_null(False))
    provider_traded = lambda end: (pl.col(end + "_volume") > 0).fill_null(False)
    traded = (lambda end: provider_traded(end) | pl.col(end + "_traded_b3")) if trades is not None else provider_traded
    if trades is not None:  # entry/exit_traded_b3: the end is proven only by the B3 (no positive provider volume)
        f = f.with_columns(*[(pl.col(e + "_traded_b3") & ~provider_traded(e)).alias(e + "_proved_b3") for e in ["entry", "exit"]])
    adjusted_ok = (pl.col("entry_adjusted") > 0) & (pl.col("exit_adjusted") > 0) & pl.col("entry_adjusted").is_finite() & pl.col("exit_adjusted").is_finite()
    same_segment = (pl.col("entry_segment") == pl.col("exit_segment")).fill_null(False) if segmented else pl.lit(True)
    f = f.with_columns(
        pl.col("next_formation_date").alias("target"),
        traded("entry").alias("entry_traded"),
        traded("exit").alias("exit_traded"),
        *([pl.col("entry_proved_b3").alias("entry_traded_b3"), pl.col("exit_proved_b3").alias("exit_traded_b3")] if trades is not None else []),
        adjusted_ok.fill_null(False).alias("_adjusted_ok"),
        (adjusted_ok & same_segment).fill_null(False).alias("technical_available"))
    f = f.with_columns(
        pl.when(pl.col("technical_available")).then(pl.col("exit_adjusted") / pl.col("entry_adjusted") - 1).alias("return_yahoo_adj"),
        pl.when(pl.col("provider_symbol").is_null()).then(pl.lit("no_instrument"))
        .when(pl.col("exit").is_null() | pl.col("entry").is_null()).then(pl.lit("window_not_complete_in_calendar"))
        .when(~pl.col("_adjusted_ok")).then(pl.lit("adjusted_close_missing_at_endpoint"))
        .when(~pl.col("technical_available")).then(pl.lit("adjustment_break_in_window"))
        .when(~(pl.col("entry_traded") & pl.col("exit_traded"))).then(pl.lit("observed_without_volume_at_endpoint"))
        .otherwise(pl.lit("observed")).alias("return_status"),
        pl.lit(months).alias("horizon_months"),
        pl.lit(PRIMARY_SOURCE).alias("entry_price_source"),
        pl.lit(PRIMARY_SOURCE).alias("exit_price_source")).drop("_after", "entry_volume", "exit_volume", "_adjusted_ok", "entry_proved_b3", "exit_proved_b3", strict=False)
    if "price_source" in prices.columns:
        source = prices.select("provider_symbol", "price_source").unique()
        if source["provider_symbol"].is_duplicated().any():
            raise ValueError("Symbol with more than one price source")
        f = f.drop("entry_price_source", "exit_price_source").join(source, on="provider_symbol", how="left").with_columns(
            pl.col("price_source").alias("entry_price_source"), pl.col("price_source").alias("exit_price_source")).drop("price_source")
    if segmented:
        f = f.drop("entry_segment", "exit_segment")
    if sources is not None:
        s = sources.select("provider_symbol", pl.col("snapshot").alias("entry_snapshot"), pl.col("chart_sha256").alias("entry_chart_sha256"))
        f = f.join(s, on="provider_symbol", how="left").with_columns(
            pl.col("entry_snapshot").alias("exit_snapshot"), pl.col("entry_chart_sha256").alias("exit_chart_sha256"))
    names = ["entry", "target", "exit", "return_yahoo_adj", "entry_adjusted", "exit_adjusted", "entry_close", "exit_close",
             "technical_available", "entry_traded", "exit_traded", "return_status"]
    if trades is not None:
        names += ["entry_traded_b3", "exit_traded_b3"]
    if roll:
        names += ["entry_roll_sessions", "exit_roll_sessions"]
    if "price_source" in prices.columns:
        names += ["entry_price_source"]
    if benchmark is not None:
        symbol = benchmark["provider_symbol"].unique().to_list()
        if len(symbol) != 1:
            raise ValueError("Benchmark must be one symbol")
        index = benchmark.select("date", "adjusted_close")
        for end in ["entry", "exit"]:
            if benchmark_asof_days:
                f = _benchmark_asof(f, index, end, benchmark_asof_days)
            else:
                f = f.join(index.rename({"date": end, "adjusted_close": f"benchmark_{end}_adjusted"}), on=end, how="left")
        ok = ((pl.col("benchmark_entry_adjusted") > 0) & (pl.col("benchmark_exit_adjusted") > 0)
              & pl.col("benchmark_entry_adjusted").is_finite() & pl.col("benchmark_exit_adjusted").is_finite()).fill_null(False)
        f = f.with_columns(pl.lit(symbol[0]).alias("benchmark_symbol"), ok.alias("benchmark_available")).with_columns(
            pl.when(pl.col("benchmark_available")).then(pl.col("benchmark_exit_adjusted") / pl.col("benchmark_entry_adjusted") - 1).alias("benchmark_return")
        ).with_columns((pl.col("return_yahoo_adj") - pl.col("benchmark_return")).alias("excess_return"))
        names += ["benchmark_entry_adjusted", "benchmark_exit_adjusted", "benchmark_available", "benchmark_return", "excess_return"]
        if benchmark_asof_days:
            f = f.with_columns(((pl.col("_bdate_entry") != pl.col("entry")).fill_null(False) | (pl.col("_bdate_exit") != pl.col("exit")).fill_null(False))
                               .alias("benchmark_filled")).drop("_bdate_entry", "_bdate_exit")
            names += ["benchmark_filled"]
    if risk_free is not None:
        f = risk_free_between(f, risk_free, "entry", "exit", "risk_free_return").with_columns(
            (pl.col("return_yahoo_adj") - pl.col("risk_free_return")).alias("excess_rf_return"))
        names += ["risk_free_return", "excess_rf_return"]
    return f, {n: f"{n}_{label}" for n in names}


LAST_TRADE_STATUS = "adjusted_close_missing_at_endpoint"
LAST_TRADE_COLUMNS = ["return_to_last_trade", "last_trade_date"]


def last_trade_returns(returns, prices, trades=None):
    """v17 ``return_to_last_trade`` (delisting scenario): for a window that lost its exit (``adjusted_close_missing_at_endpoint`` after the
    corrections, entry traded), the return from the entry to the last traded bar in (entry, exit], in the entry's adjustment segment:
    ``return_to_last_trade`` and ``last_trade_date``. Traded as in ``build_returns``: positive provider volume or a B3 trade, because a filled
    B3 series repeats its last close with volume 0. Null without such a bar. ``return_yahoo_adj`` and ``return_status`` do not change."""
    segment = pl.col("adjustment_segment") if "adjustment_segment" in prices.columns else pl.lit(0)
    bars = prices.filter((pl.col("adjusted_close") > 0) & pl.col("adjusted_close").is_finite()).select(
        "provider_symbol", "date", "adjusted_close", segment.cast(pl.Int64).alias("_seg"), (pl.col("volume") > 0).fill_null(False).alias("_trd"))
    w = returns.filter((pl.col("return_status") == LAST_TRADE_STATUS) & pl.col("entry_adjusted").is_not_null() & pl.col("entry_traded")
                       & pl.col("exit").is_not_null()).select(KEY + ["provider_symbol", "entry", "exit", "entry_adjusted"])
    w = w.join(bars.select("provider_symbol", pl.col("date").alias("entry"), pl.col("_seg").alias("_entry_seg")), on=["provider_symbol", "entry"], how="left")
    if trades is not None:
        t = trades.select("provider_symbol", pl.col("date").cast(bars.schema["date"])).unique().with_columns(pl.lit(True).alias("_b3"))
        bars = bars.join(t, on=["provider_symbol", "date"], how="left").with_columns((pl.col("_trd") | pl.col("_b3").fill_null(False)).alias("_trd"))
    last = bars.filter(pl.col("_trd")).select("provider_symbol", pl.col("date").alias("last_trade_date"), pl.col("adjusted_close").alias("_last"), pl.col("_seg")).sort("last_trade_date")
    w = w.sort("exit").join_asof(last, left_on="exit", right_on="last_trade_date", by="provider_symbol", strategy="backward")
    ok = (pl.col("last_trade_date") > pl.col("entry")) & (pl.col("_seg") == pl.col("_entry_seg"))
    found = w.filter(ok.fill_null(False)).select(KEY + [(pl.col("_last") / pl.col("entry_adjusted") - 1).alias("return_to_last_trade"), "last_trade_date"])
    return returns.join(found, on=KEY, how="left", validate="1:1")


CORRECTION_INPUT = ["company_id", "formation_date", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume",
                    "entry_segment", "exit_segment", "evidence"]


def load_return_corrections(path):
    """Return corrections (CSV or Parquet) with typed dates; see ``apply_return_corrections``."""
    path = Path(path)
    c = pl.read_csv(path, infer_schema_length=None) if path.suffix.lower() == ".csv" else pl.read_parquet(path)
    return c.with_columns([pl.col(k).cast(pl.String).str.slice(0, 10).str.to_date() for k in ["formation_date", "entry", "exit"] if k in c.columns])


def apply_return_corrections(returns, corrections, source=None, strict=True):
    """Corrections keyed by (company, formation date); see ``_apply_b3_series`` and ``_apply_typed``.

    Without a ``correction_type`` column every row is a B3 total-return replacement (v9 behaviour, unchanged).
    With it (v11), ``b3_series`` rows follow that path and the others the typed one; the output then also
    carries ``return_correction_type`` and ``return_suspension``.
    """
    if "correction_type" not in corrections.columns:
        return _apply_b3_series(returns, corrections, source, strict)
    unknown = set(corrections["correction_type"].drop_nulls().unique().to_list()) - set(CORRECTION_TYPES)
    if unknown or corrections["correction_type"].null_count():
        raise ValueError("Tipo de correção de retorno desconhecido ou ausente: " + ", ".join(sorted(map(str, unknown))))
    b3 = corrections.filter(pl.col("correction_type") == "b3_series")
    typed = corrections.filter(pl.col("correction_type") != "b3_series")
    if b3.height:
        out = _apply_b3_series(returns, b3.drop("correction_type"), source, strict)
    else:
        out = returns.with_columns([pl.lit(None, pl.Float64).alias(c) for c in CORRECTION_COLUMNS[:-1]]
                                   + [pl.lit(None, pl.String).alias("return_correction_evidence")])
    out = out.with_columns(pl.when(pl.col("return_correction_evidence").is_not_null()).then(pl.lit("b3_series")).alias("return_correction_type"),
                           pl.lit(None, pl.String).alias("return_suspension"))
    return _apply_typed(out, typed, source, strict) if typed.height else out


TYPED_INPUT = ["company_id", "formation_date", "entry", "exit", "evidence", "correction_type"]
PRICED_INPUT = ["entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume"]


def _apply_typed(returns, corrections, source=None, strict=True):
    """Suspensions and documented reconstructions of quarter-ahead returns (v11).

    ``suspend``: the window keeps its dates, provider prices and original return (``return_original``) but
    its return becomes unavailable (``return_status`` = ``suspended_by_review``, ``technical_available``
    false); ``return_suspension`` carries the evidence. ``documental``: the return is the ratio of the given
    adjusted entry and exit values, built outside from documented events (a reverse split the provider
    ignored, the observed price of an asset distributed in a spin-off, the observed price of subscription
    rights), with B3 volume at both ends. ``opa_cash_exit``: the exit value is the cash paid in a tender
    offer for the delisted share (held until the window's exit); B3 volume is required at entry only.
    ``succession_documental`` (v11.1): a window whose instrument code is succeeded inside it (documented
    conversion of the same company's share); entry on the old code, exit on the new one times the documented
    ratio, cash events added, B3 volume at both ends. ``succession_documental_rights`` (v12.1): the same window with subscription
    rights distributed inside it, valued in the exit at their observed price (e.g. Contax 31/12/2019, LIQO3 > ATMP3 and LIQO1); same
    source and checks as ``succession_documental``, its own type label.
    Delisting exits (decision B1 of 08/12/2026, PENDENCIAS 0q; built by ``return_rules.delisting_corrections``):
    ``delisting_exchange``: the share leaves the exchange for shares of another company; the exit value is the documented exchange ratio
    times the acquirer's value at the window exit (its total return from the last session of the delisted share), B3 volume at both ends
    (the acquirer's at the exit). ``delisting_last_trade``: an exit without a documented value (bankruptcy, liquidation, cancellation
    without an offer); the exit value is the last trade, held to the window's exit, B3 volume at entry only; the base marks these rows
    and its delisting scenario gives them the assumed returns. A delisting without a document is a ``suspend`` row (NA with the cause).
    Every typed row must carry the window's own entry and exit dates and its evidence; the provider return
    need not exist. Replaced rows take the type's price source and are marked traded and observed.
    """
    missing = [c for c in TYPED_INPUT if c not in corrections.columns]
    priced = corrections.filter(pl.col("correction_type") != "suspend")
    if priced.height:
        missing += [c for c in PRICED_INPUT if c not in corrections.columns]
    if missing:
        raise ValueError("Correções tipadas sem as colunas: " + ", ".join(dict.fromkeys(missing)))
    extra = [x for x in ["return", "provider_symbol"] if x in corrections.columns]
    c = corrections.select(TYPED_INPUT + [x for x in PRICED_INPUT if x in corrections.columns] + extra)
    if c.select(KEY).is_duplicated().any():
        raise ValueError("Correção de retorno repetida para a mesma companhia e data")
    already = returns.filter(pl.col("return_correction_evidence").is_not_null()).select(KEY).join(c.select(KEY), on=KEY, how="inner")
    if already.height:
        raise ValueError(f"Janela com correção B3 e correção tipada: {already.head(5).rows()}")
    c = c.rename({k: "_c_" + k for k in c.columns if k not in KEY})
    c = c.with_columns([pl.col("_c_" + k).cast(pl.Float64) for k in PRICED_INPUT if "_c_" + k in c.columns])
    rows = returns.select(KEY + ["provider_symbol", "entry", "exit"]).join(c, on=KEY, how="inner")
    if "_c_provider_symbol" in rows.columns:
        same = (pl.col("_c_provider_symbol") == pl.col("provider_symbol")).fill_null(False)
        if strict and not rows.select(same.all()).item():
            raise ValueError("Correção de retorno para outro símbolo que o da janela")
        rows = rows.filter(same)
    if strict and rows.height != c.height:
        lost = c.join(rows.select(KEY), on=KEY, how="anti").select(KEY).head(5).rows()
        raise ValueError(f"Correção de retorno sem janela correspondente: {lost}")
    kind = pl.col("_c_correction_type")
    replace = kind != "suspend"
    checks = {"datas de entrada e saída": (pl.col("_c_entry") == pl.col("entry")) & (pl.col("_c_exit") == pl.col("exit")),
              "evidência": pl.col("_c_evidence").cast(pl.String).str.strip_chars().str.len_chars() > 0}
    if priced.height:
        positive = pl.all_horizontal([p.is_finite() & (p > 0) for p in [pl.col("_c_entry_adjusted"), pl.col("_c_exit_adjusted")]])
        checks |= {"preços positivos": ~replace | positive,
                   "volume B3 na entrada": ~replace | (pl.col("_c_entry_volume") > 0),
                   "volume B3 na saída": ~kind.is_in(["documental", "succession_documental", "succession_documental_rights", "delisting_exchange"])
                   | (pl.col("_c_exit_volume") > 0)}
        if "_c_return" in rows.columns:
            ratio = pl.col("_c_exit_adjusted") / pl.col("_c_entry_adjusted") - 1
            checks["retorno igual à razão dos valores"] = ~replace | ((pl.col("_c_return") - ratio).abs() <= 1e-9 * (1 + ratio.abs()))
    for label, ok in checks.items():
        bad = rows.filter(~ok.fill_null(False))
        if bad.height:
            raise ValueError(f"Correção de retorno reprovada ({label}): {bad.select(KEY).head(5).rows()}")
    values = [pl.col(f"_c_{k}_adjusted").alias(f"_{k}") if priced.height else pl.lit(None, pl.Float64).alias(f"_{k}") for k in ["entry", "exit"]]
    new = rows.select(KEY + values + [pl.col("_c_evidence").cast(pl.String).alias("_evidence"), kind.alias("_type")])
    out = returns.join(new, on=KEY, how="left")
    hit, suspended = pl.col("_type").is_not_null(), pl.col("_type") == "suspend"
    repl = hit & ~suspended
    corrected = pl.col("_exit") / pl.col("_entry") - 1
    out = out.with_columns(
        pl.when(hit).then(pl.col("return_yahoo_adj")).otherwise(pl.col("return_original")).alias("return_original"),
        pl.when(hit).then(pl.col("entry_adjusted")).otherwise(pl.col("entry_adjusted_original")).alias("entry_adjusted_original"),
        pl.when(hit).then(pl.col("exit_adjusted")).otherwise(pl.col("exit_adjusted_original")).alias("exit_adjusted_original"),
        pl.when(repl).then(corrected - pl.col("return_yahoo_adj")).when(hit).then(None).otherwise(pl.col("return_correction")).alias("return_correction"),
        pl.when(hit).then(pl.col("_evidence")).otherwise(pl.col("return_correction_evidence")).alias("return_correction_evidence"),
        pl.when(hit).then(pl.col("_type")).otherwise(pl.col("return_correction_type")).alias("return_correction_type"),
        pl.when(suspended.fill_null(False)).then(pl.col("_evidence")).otherwise(pl.col("return_suspension")).alias("return_suspension"))
    source_of = pl.col("_type").replace_strict({k: v for k, v in CORRECTION_TYPES.items() if v}, default=None)
    out = out.with_columns(
        pl.when(repl).then(corrected).when(hit).then(None).otherwise(pl.col("return_yahoo_adj")).alias("return_yahoo_adj"),
        pl.when(repl).then(pl.col("_entry")).otherwise(pl.col("entry_adjusted")).alias("entry_adjusted"),
        pl.when(repl).then(pl.col("_exit")).otherwise(pl.col("exit_adjusted")).alias("exit_adjusted"),
        *[pl.when(repl).then(source_of).otherwise(pl.col(c)).alias(c) for c in ["entry_price_source", "exit_price_source"] if c in out.columns])
    out = out.with_columns(*[pl.when(repl).then(True).otherwise(pl.col(c)).alias(c) for c in ["entry_traded", "exit_traded"] if c in out.columns])
    if "technical_available" in out.columns:
        out = out.with_columns(pl.when(repl).then(True).when(hit).then(False).otherwise(pl.col("technical_available")).alias("technical_available"))
    if "return_status" in out.columns:
        out = out.with_columns(pl.when(repl).then(pl.lit("observed")).when(hit).then(pl.lit(SUSPENDED_STATUS)).otherwise(pl.col("return_status")).alias("return_status"))
    for excess, base in [("excess_return", "benchmark_return"), ("excess_rf_return", "risk_free_return")]:
        if excess in out.columns:
            out = out.with_columns(pl.when(hit).then(pl.col("return_yahoo_adj") - pl.col(base)).otherwise(pl.col(excess)).alias(excess))
    if source is not None and "entry_snapshot" in out.columns:
        out = out.with_columns(*[pl.when(repl).then(pl.lit(source[k])).otherwise(pl.col(f"{end}_{k}")).alias(f"{end}_{k}")
                                 for end in ["entry", "exit"] for k in ["snapshot", "chart_sha256"]])
    return out.drop("_entry", "_exit", "_evidence", "_type")


def _apply_b3_series(returns, corrections, source=None, strict=True):
    """Replace quarter-ahead returns by corrected B3 total returns, keyed by (company, formation date).

    Runs on the output of ``build_returns`` (unsuffixed columns) and never changes the provider symbol.
    A correction must carry the window's own entry and exit dates (the scheduled sessions, or the rolled ones: ``rolled_b3_corrections``), one B3 adjustment segment over the
    window, B3 volume at both ends, positive prices (and, when given, a ``return`` equal to their ratio)
    and its evidence; the window must have an observed provider return to correct. The provider of a ``.B3`` symbol is the supplementary
    B3 series itself: its correction is the same window on the series rebuilt with the ex-day formula decided on 08/12/2026 (B4). The return, the
    adjusted entry and exit prices and both price sources (``b3_cotahist_total_return``) are replaced,
    and the excess returns over the benchmark and the risk-free rate recomputed. ``return_original``,
    ``entry_adjusted_original`` and ``exit_adjusted_original`` keep the provider values;
    ``return_correction`` (corrected minus original) and ``return_correction_evidence`` record the change.
    ``source`` ({"snapshot", "chart_sha256"}) becomes the provenance of corrected rows. With
    ``strict=False`` (alternative instrument), corrections for another symbol are skipped.
    """
    missing = [c for c in CORRECTION_INPUT if c not in corrections.columns]
    if missing:
        raise ValueError("Correções de retorno sem as colunas: " + ", ".join(missing))
    c = corrections.select(CORRECTION_INPUT + [x for x in ["return", "provider_symbol"] if x in corrections.columns])
    if c.select(KEY).is_duplicated().any():
        raise ValueError("Correção de retorno repetida para a mesma companhia e data")
    c = c.rename({k: "_c_" + k for k in c.columns if k not in KEY}).with_columns(
        [pl.col("_c_" + k).cast(pl.Float64) for k in ["entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume"]])
    rows = returns.select(KEY + ["provider_symbol", "entry", "exit", "technical_available", "entry_price_source"]).join(c, on=KEY, how="inner")
    if "_c_provider_symbol" in rows.columns:
        same = (pl.col("_c_provider_symbol") == pl.col("provider_symbol")).fill_null(False)
        if strict and not rows.select(same.all()).item():
            raise ValueError("Correção de retorno para outro símbolo que o da janela")
        rows = rows.filter(same)
    if strict and rows.height != c.height:
        lost = c.join(rows.select(KEY), on=KEY, how="anti").select(KEY).head(5).rows()
        raise ValueError(f"Correção de retorno sem janela correspondente: {lost}")
    prices = [pl.col("_c_entry_adjusted"), pl.col("_c_exit_adjusted")]
    ratio = pl.col("_c_exit_adjusted") / pl.col("_c_entry_adjusted") - 1
    own_source = pl.when(pl.col("provider_symbol").str.ends_with(".B3")).then(pl.lit(B3_SOURCE)).otherwise(pl.lit(PRIMARY_SOURCE))
    checks = {"datas de entrada e saída": (pl.col("_c_entry") == pl.col("entry")) & (pl.col("_c_exit") == pl.col("exit")),
              "segmento único da série B3": pl.col("_c_entry_segment") == pl.col("_c_exit_segment"),
              "volume B3 nos dois extremos": (pl.col("_c_entry_volume") > 0) & (pl.col("_c_exit_volume") > 0),
              "preços positivos": pl.all_horizontal([p.is_finite() & (p > 0) for p in prices]),
              "evidência": pl.col("_c_evidence").cast(pl.String).str.strip_chars().str.len_chars() > 0,
              "retorno original do provedor": pl.col("technical_available") & (pl.col("entry_price_source") == own_source)}
    if "_c_return" in rows.columns:
        checks["retorno igual à razão dos preços"] = (pl.col("_c_return") - ratio).abs() <= 1e-9 * (1 + ratio.abs())
    for label, ok in checks.items():
        bad = rows.filter(~ok.fill_null(False))
        if bad.height:
            raise ValueError(f"Correção de retorno reprovada ({label}): {bad.select(KEY).head(5).rows()}")
    new = rows.select(KEY + [pl.col("_c_entry_adjusted").alias("_entry"), pl.col("_c_exit_adjusted").alias("_exit"),
                             pl.col("_c_evidence").cast(pl.String).alias("_evidence")])
    hit = pl.col("_entry").is_not_null()
    corrected = pl.col("_exit") / pl.col("_entry") - 1
    out = returns.join(new, on=KEY, how="left").with_columns(
        pl.when(hit).then(pl.col("return_yahoo_adj")).alias("return_original"),
        pl.when(hit).then(pl.col("entry_adjusted")).alias("entry_adjusted_original"),
        pl.when(hit).then(pl.col("exit_adjusted")).alias("exit_adjusted_original"),
        pl.when(hit).then(corrected - pl.col("return_yahoo_adj")).alias("return_correction"),
        pl.col("_evidence").alias("return_correction_evidence"))
    out = out.with_columns(
        pl.when(hit).then(corrected).otherwise(pl.col("return_yahoo_adj")).alias("return_yahoo_adj"),
        pl.when(hit).then(pl.col("_entry")).otherwise(pl.col("entry_adjusted")).alias("entry_adjusted"),
        pl.when(hit).then(pl.col("_exit")).otherwise(pl.col("exit_adjusted")).alias("exit_adjusted"),
        *[pl.when(hit).then(pl.lit(B3_SOURCE)).otherwise(pl.col(c)).alias(c) for c in ["entry_price_source", "exit_price_source"]])
    # The corrected window is priced on the B3 series, whose volume was checked positive at both ends.
    traded = [c for c in ["entry_traded", "exit_traded"] if c in out.columns]
    out = out.with_columns(*[pl.when(hit).then(True).otherwise(pl.col(c)).alias(c) for c in traded])
    if "return_status" in out.columns:
        out = out.with_columns(pl.when(hit).then(pl.lit("observed")).otherwise(pl.col("return_status")).alias("return_status"))
    for excess, base in [("excess_return", "benchmark_return"), ("excess_rf_return", "risk_free_return")]:
        if excess in out.columns:
            out = out.with_columns(pl.when(hit).then(pl.col("return_yahoo_adj") - pl.col(base)).otherwise(pl.col(excess)).alias(excess))
    if source is not None and "entry_snapshot" in out.columns:
        out = out.with_columns(*[pl.when(hit).then(pl.lit(source[k])).otherwise(pl.col(f"{end}_{k}")).alias(f"{end}_{k}")
                                 for end in ["entry", "exit"] for k in ["snapshot", "chart_sha256"]])
    return out.drop("_entry", "_exit", "_evidence")


def load_candidates(path):
    """Candidate instruments (marketdata.services.instrument_candidates output) with typed validity."""
    c = pl.read_csv(path, infer_schema_length=0).with_columns(
        pl.col("valid_from").str.to_date(), pl.col("valid_to").str.to_date(strict=False),
        (pl.col("left_censored").str.to_lowercase() == "true").alias("left_censored"))
    if c["provider_symbol"].null_count() or c["instrument_id"].null_count():
        raise ValueError("Candidate without provider symbol or instrument id")
    if c.select(["company_id", "ticker", "valid_from"]).is_duplicated().any():
        raise ValueError("Duplicate candidate interval")
    return c


def yahoo_liquidity(candidates, prices, calendar, dates, policy, volume_basis="yahoo_close_times_shares"):
    """Liquidity of every candidate valid at each formation date, from provider bars.

    Window: one year before the formation date up to the day before it (``year_before``),
    clipped to the candidate's listing validity. Sessions are the market calendar's days;
    covered = with an adjusted close, traded = covered with positive volume. Presence =
    traded / expected; coverage = covered / expected; full history = validity starts on or
    before the window start (left-censored listings may start at the first provider bar);
    mean daily volume = close x provider volume averaged over expected sessions (R$).
    An optional ``liquidity_from`` column (v11.1, code successions) starts the history earlier
    than the listing validity; ``volume_basis`` only labels the volume measure. Optional
    ``liquidity_alias*`` columns (v11.2, conversions whose successor was already listed) measure the row on
    another symbol's bars from ``liquidity_alias_from`` on, with its own history start and censoring; the
    instrument identity of the row (``provider_symbol``) never changes.
    Optional v14 policy key ``minimum_history_days`` (absent by default: a full year is required): the history is also sufficient
    when the listing (effective_from) started at least that many days before the formation date; presence and coverage are then
    measured on the shorter window that the instrument has (the window is already clipped to the listing). Column ``history_days``.
    Optional v14 fallback tier (``fallback_minimum_presence``, ``fallback_minimum_history_days``, both absent by default): columns
    ``liquidity_fallback`` and ``full_history_fallback`` with the relaxed thresholds; ``select_instruments`` uses them only for a
    company and date where no candidate passes the main rule, so the relaxation adds observations without changing any choice.
    """
    minimum_presence, minimum_coverage = policy.get("minimum_presence", 0.95), policy.get("minimum_coverage", 1.0)
    minimum_history_days = policy.get("minimum_history_days")
    fallback = "fallback_minimum_presence" in policy or "fallback_minimum_history_days" in policy
    days = calendar.select("date").sort("date").with_row_index("idx").with_columns(pl.col("idx").cast(pl.Int64))
    alias = "liquidity_alias" in candidates.columns
    bars = prices.select(pl.col("provider_symbol").alias("_lsym"), "date", "adjusted_close", "close", "volume")
    first_bar = bars.filter(pl.col("adjusted_close").is_not_null()).group_by("_lsym").agg(
        pl.col("date").min().alias("yahoo_first_bar"), pl.col("date").max().alias("yahoo_last_bar"))
    used = candidates.select(pl.col("provider_symbol").alias("_lsym"))
    if alias:
        used = pl.concat([used, candidates.select(pl.col("liquidity_alias").alias("_lsym")).drop_nulls()])
    symbols = used.unique().join(first_bar.select("_lsym"), on="_lsym", how="inner")
    daily = (symbols.join(days, how="cross").join(bars, on=["_lsym", "date"], how="left")
             .with_columns(pl.col("adjusted_close").is_not_null().cast(pl.Int64).alias("_cov"),
                           (pl.col("adjusted_close").is_not_null() & (pl.col("volume") > 0)).fill_null(False).cast(pl.Int64).alias("_trd"),
                           pl.when(pl.col("adjusted_close").is_not_null()).then(pl.col("close") * pl.col("volume")).otherwise(0.0).fill_null(0.0).alias("_fin"))
             .sort("_lsym", "idx")
             .with_columns([pl.col(c).cum_sum().over("_lsym").alias(c) for c in ["_cov", "_trd", "_fin"]])
             .select("_lsym", "idx", "_cov", "_trd", "_fin"))
    windows = pl.DataFrame({"formation_date": dates}).with_columns(
        pl.Series("window_start", [date.fromisoformat(year_before(d)) for d in dates]),
        (pl.col("formation_date") - pl.duration(days=1)).alias("window_end"))
    rows = (candidates.join(windows, how="cross")
            .filter((pl.col("valid_from") <= pl.col("formation_date")) & (pl.col("valid_to").is_null() | (pl.col("valid_to") >= pl.col("formation_date")))))
    start = pl.coalesce("liquidity_from", "valid_from") if "liquidity_from" in rows.columns else pl.col("valid_from")
    censored = pl.col("left_censored")
    lsym = pl.col("provider_symbol")
    if alias:
        switched = pl.col("liquidity_alias_from").is_not_null() & (pl.col("formation_date") >= pl.col("liquidity_alias_from"))
        lsym = pl.when(switched).then(pl.col("liquidity_alias")).otherwise(pl.col("provider_symbol"))
        start = pl.when(switched).then(pl.coalesce("liquidity_alias_start", "valid_from")).otherwise(start)
        censored = pl.when(switched).then(pl.coalesce("liquidity_alias_censored", "left_censored")).otherwise(censored)
    rows = rows.with_columns(lsym.alias("_lsym"), start.alias("_start"), censored.alias("_censored")).join(first_bar, on="_lsym", how="left")
    use_first = bool(policy.get("left_censored_uses_yahoo_first_bar", True))
    rows = rows.with_columns(
        pl.when(pl.lit(use_first) & pl.col("_censored") & pl.col("yahoo_first_bar").is_not_null())
        .then(pl.min_horizontal("_start", "yahoo_first_bar")).otherwise(pl.col("_start")).alias("effective_from"))
    rows = rows.with_columns(pl.max_horizontal("window_start", "effective_from").alias("_lo"),
                             pl.when(pl.col("valid_to").is_null()).then(pl.col("window_end")).otherwise(pl.min_horizontal("window_end", "valid_to")).alias("_hi"))
    lookup = days.select(pl.col("date").alias("_key"), "idx").sort("_key")
    rows = rows.with_row_index("_row").sort("_lo").join_asof(lookup.rename({"idx": "_ilo"}), left_on="_lo", right_on="_key", strategy="forward").drop("_key")
    rows = rows.sort("_hi").join_asof(lookup.rename({"idx": "_ihi"}), left_on="_hi", right_on="_key", strategy="backward").drop("_key").sort("_row")
    rows = rows.with_columns((pl.col("_ilo") - 1).alias("_ilo1"))
    at_hi = daily.rename({"idx": "_ihi", "_cov": "_cov_hi", "_trd": "_trd_hi", "_fin": "_fin_hi"})
    at_lo = daily.rename({"idx": "_ilo1", "_cov": "_cov_lo", "_trd": "_trd_lo", "_fin": "_fin_lo"})
    rows = rows.join(at_hi, on=["_lsym", "_ihi"], how="left").join(at_lo, on=["_lsym", "_ilo1"], how="left")
    span = pl.col("_ilo").is_not_null() & pl.col("_ihi").is_not_null() & (pl.col("_ihi") >= pl.col("_ilo"))
    rows = rows.with_columns(pl.when(span).then(pl.col("_ihi") - pl.col("_ilo") + 1).otherwise(0).cast(pl.Int64).alias("expected_sessions"))
    measured = pl.col("yahoo_first_bar").is_not_null() & (pl.col("expected_sessions") > 0)
    rows = rows.with_columns(
        pl.when(measured).then(pl.col("_cov_hi").fill_null(0) - pl.col("_cov_lo").fill_null(0)).otherwise(0).cast(pl.Int64).alias("covered_sessions"),
        pl.when(measured).then(pl.col("_trd_hi").fill_null(0) - pl.col("_trd_lo").fill_null(0)).otherwise(0).cast(pl.Int64).alias("traded_sessions"),
        pl.when(measured).then(pl.col("_fin_hi").fill_null(0.0) - pl.col("_fin_lo").fill_null(0.0)).otherwise(0.0).alias("_fin_sum"))
    calendar_start = days["date"].min()
    rows = rows.with_columns(
        pl.when(pl.col("expected_sessions") > 0).then(pl.col("traded_sessions") / pl.col("expected_sessions")).alias("presence"),
        pl.when(pl.col("expected_sessions") > 0).then(pl.col("covered_sessions") / pl.col("expected_sessions")).alias("coverage_fraction"),
        pl.when(pl.col("expected_sessions") > 0).then(pl.col("_fin_sum") / pl.col("expected_sessions")).alias("mean_daily_volume"),
        ((pl.col("effective_from") <= pl.col("window_start"))
         | (pl.lit(minimum_history_days is not None)
            & ((pl.col("formation_date") - pl.col("effective_from")).dt.total_days() >= (minimum_history_days or 0)))).alias("full_history"),
        (pl.col("formation_date") - pl.col("effective_from")).dt.total_days().alias("history_days"),
        (measured & (pl.col("window_start") >= pl.lit(calendar_start))).alias("calculable"))
    rows = rows.with_columns(
        (pl.col("calculable") & pl.col("full_history") & (pl.col("presence") >= minimum_presence)
         & (pl.col("coverage_fraction") >= minimum_coverage)).fill_null(False).alias("liquidity_95"),
        *([(pl.col("full_history") | (pl.col("history_days") >= policy.get("fallback_minimum_history_days", 366))).fill_null(False)
           .alias("full_history_fallback")] if fallback else []),
        pl.lit(volume_basis).alias("volume_basis"),
        pl.col("effective_from").cast(pl.String).alias("occurrence_start"),
        pl.when(pl.col("valid_to").is_null()).then(pl.col("yahoo_last_bar")).otherwise(pl.col("valid_to")).cast(pl.String).alias("occurrence_end"),
        pl.col("window_start").cast(pl.String), pl.col("window_end").cast(pl.String))
    if fallback:
        rows = rows.with_columns(
            (pl.col("calculable") & pl.col("full_history_fallback") & (pl.col("presence") >= policy.get("fallback_minimum_presence", minimum_presence))
             & (pl.col("coverage_fraction") >= minimum_coverage)).fill_null(False).alias("liquidity_fallback"))
    alias_columns = [c for c in ("liquidity_alias", "liquidity_alias_from", "liquidity_alias_start", "liquidity_alias_censored") if c in rows.columns]
    return rows.drop([c for c in rows.columns if c.startswith("_")] + alias_columns).sort(["company_id", "formation_date", "ticker"])


def _class_rank(share_class, priority):
    for i, group in enumerate(priority):
        if share_class in group:
            return i
    return len(priority)


def select_instruments(measures, keys, policy):
    """One instrument per (company, formation date): the first eligible candidate by class
    priority (default ON, then PN classes, then units), then financial volume, presence and
    ticker. Eligible = liquidity passes at the formation date. Rows without an eligible
    candidate keep the measures of the best listed candidate, with a null identity.
    With the v14 fallback tier (``liquidity_fallback`` in the measures), a company and date with no candidate passing the main rule
    is judged by the relaxed rule (its liquidity_95 and full_history become the fallback ones); column ``selection_tier``
    (main, fallback or null when nothing is selected).
    """
    priority = policy.get("class_priority", DEFAULT_CLASS_PRIORITY)
    pk = ["company_id", "formation_date"]
    tiered = "liquidity_fallback" in measures.columns
    if tiered:
        main = pl.col("liquidity_95").any().over(pk)
        measures = measures.with_columns(
            pl.when(main).then(pl.lit("main")).otherwise(pl.lit("fallback")).alias("_tier"),
            pl.when(main).then(pl.col("liquidity_95")).otherwise(pl.col("liquidity_fallback")).alias("liquidity_95"),
            pl.when(main).then(pl.col("full_history")).otherwise(pl.col("full_history_fallback")).alias("full_history"))
    m = measures.with_columns(pl.col("share_class").map_elements(lambda c: _class_rank(c, priority), return_dtype=pl.Int64).alias("class_rank"),
                              (~pl.col("liquidity_95")).alias("_not_eligible"), (-pl.col("mean_daily_volume").fill_null(-1.0)).alias("_volume"),
                              (-pl.col("presence").fill_null(-1.0)).alias("_presence"))
    best = m.sort(pk + ["_not_eligible", "class_rank", "_volume", "_presence", "ticker"]).group_by(pk, maintain_order=True).first()
    counts = m.group_by(pk).agg(pl.len().cast(pl.Int64).alias("candidate_count"), pl.col("liquidity_95").sum().cast(pl.Int64).alias("eligible_count"),
                                pl.col("calculable").any().alias("_any_series"), pl.col("full_history").any().alias("_any_history"))
    eligible = m.filter(pl.col("liquidity_95")).select(pk + ["class_rank", "ticker", "mean_daily_volume"])
    other = (best.filter(pl.col("liquidity_95")).select(pk + [pl.col("class_rank").alias("_chosen_rank"), pl.col("mean_daily_volume").alias("_chosen_volume")])
             .join(eligible, on=pk).filter(pl.col("class_rank") != pl.col("_chosen_rank"))
             .sort(pk + ["mean_daily_volume"], descending=[False, False, True]).group_by(pk, maintain_order=True).first()
             .select(pk + [pl.col("ticker").alias("best_other_class_ticker"),
                           (pl.col("mean_daily_volume") / pl.col("_chosen_volume")).alias("best_other_class_volume_ratio")]))
    reason = (pl.when(pl.col("liquidity_95") & (pl.col("class_rank") == 0)).then(pl.lit("on_selected"))
              .when(pl.col("liquidity_95") & (pl.col("class_rank") == 1)).then(pl.lit("pn_fallback"))
              .when(pl.col("liquidity_95")).then(pl.lit("unit_fallback"))
              .when(~pl.col("_any_series")).then(pl.lit("no_yahoo_series"))
              .when(~pl.col("_any_history")).then(pl.lit("history_incomplete"))
              .otherwise(pl.lit("below_threshold")))
    chosen = best.join(counts, on=pk).join(other, on=pk, how="left").with_columns(
        reason.alias("selection_reason"), pl.when(pl.col("liquidity_95")).then(pl.lit("selected")).otherwise(pl.lit("unavailable")).alias("selection_status"))
    identity = ["instrument_id", "ticker", "isin", "provider_symbol", "share_class"]
    chosen = chosen.with_columns([pl.col(c).alias("candidate_" + c) for c in identity]).with_columns(
        [pl.when(pl.col("liquidity_95")).then(pl.col(c)).otherwise(None).alias(c) for c in identity + ["predecessor_ticker"]])
    extras = ["share_class", "class_rank", "predecessor_ticker", "selection_reason", "candidate_count", "eligible_count", "best_other_class_ticker",
              "best_other_class_volume_ratio", "volume_basis", "yahoo_first_bar", "yahoo_last_bar", "candidate_ticker", "candidate_share_class",
              "candidate_provider_symbol"]
    if tiered:
        chosen = chosen.with_columns(pl.when(pl.col("liquidity_95")).then(pl.col("_tier")).otherwise(None).alias("selection_tier"))
        extras = extras + ["selection_tier"]
    out = keys.select(KEY).join(chosen.select(KEY + [c for c in MARKET_TYPES if c != "selection_status"] + ["selection_status"] + extras), on=KEY, how="left")
    out = out.with_columns(pl.col("selection_reason").fill_null("no_listed_candidate"), pl.col("selection_status").fill_null("unavailable"),
                           pl.col("candidate_count").fill_null(0), pl.col("eligible_count").fill_null(0))
    return out.with_columns([pl.col(c).cast(t) for c, t in MARKET_TYPES.items()]).sort(KEY)


ALTERNATIVE = ["instrument_id", "ticker", "provider_symbol", "share_class", "selection_reason"]
ALTERNATIVE_RETURNS = ["return_yahoo_adj", "return_status", "technical_available", "entry_traded", "exit_traded", "entry_adjusted", "exit_adjusted"]


def beyond_panel_horizon(formation, panel):
    """True when the quarter that ended before the formation date is later than the panel's
    last reference date: its statements are not in the panel, so the latest statement known
    at that date in the panel is older than what the market already had."""
    last = panel.select(pl.col("reference_date").cast(pl.String).str.to_date().max()).item()
    dates = formation["formation_date"].unique().to_list()
    flag = {d: quarter_end(d, -1) > last for d in dates}
    return formation.with_columns(pl.col("formation_date").replace_strict(flag, return_dtype=pl.Boolean).alias("beyond_panel_reference_horizon"))


SUPPLEMENTARY = ["provider_symbol", "date", "close", "adjusted_close", "volume", "price_source", "adjustment_segment"]


def with_supplementary(prices, supplementary, calendar):
    """Provider prices plus supplementary daily series (e.g. B3 total-return series for
    instruments without a provider series), filled to the market calendar; the calendar
    itself comes from the provider prices only. Symbols must not overlap."""
    overlap = set(prices["provider_symbol"].unique().to_list()) & set(supplementary["provider_symbol"].unique().to_list())
    if overlap:
        raise ValueError("Supplementary symbols already in provider prices: " + ", ".join(sorted(overlap)[:5]))
    extra = fill_calendar(supplementary.select(SUPPLEMENTARY), calendar, outside="drop").select(SUPPLEMENTARY)
    primary = prices.with_columns(pl.lit(PRIMARY_SOURCE).alias("price_source"), pl.lit(0, pl.Int64).alias("adjustment_segment"))
    return pl.concat([primary, extra.with_columns(pl.col("adjustment_segment").cast(pl.Int64), pl.col("volume").cast(primary.schema["volume"]))],
                     how="diagonal_relaxed")


def b3_liquidity_prices(prices, volumes, b3_sessions=False):
    """Prices for the liquidity measures only (v11, inputs.liquidity_volumes): each symbol's B3 financial volume of the session
    (COTAHIST of the candidate's lineage) as volume and close = 1, so that close x volume is the R$ traded on the B3; a session
    without a B3 trade has volume 0 (not traded) whatever the provider reports. The adjusted close (coverage) is the provider's;
    prices, endpoints and returns of the formation are not touched.

    ``b3_sessions`` (v15, instrument_policy ``presence_sessions: "provider_or_b3_trade"``): a session with a B3 trade (COTAHIST
    quantity > 0) also counts as covered and traded when the provider has no bar for it. The COTAHIST is the complete record of the
    B3 trades; without this, the provider's missing bars cut the presence and the coverage of instruments that did trade (Natura 2019,
    22 missing Yahoo bars on days with R$ 37-443 million traded; IPOs whose first Yahoo bar comes 1-24 days after the first B3 trade)."""
    traded = pl.col("quantity") > 0 if "quantity" in volumes.columns else pl.col("financial_volume") > 0
    v = volumes.select("provider_symbol", "date", pl.col("financial_volume").cast(pl.Float64).alias("_v"), traded.fill_null(False).alias("_traded"))
    if v.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("Volume da B3 repetido para o mesmo símbolo e pregão")
    out = (prices.join(v.drop("_traded"), on=["provider_symbol", "date"], how="left")
           .with_columns(pl.col("_v").fill_null(0.0).cast(prices.schema["volume"]).alias("volume"), pl.lit(1.0).cast(prices.schema["close"]).alias("close"))
           .drop("_v"))
    if not b3_sessions:
        return out
    symbols = prices.select("provider_symbol").unique()
    missing = (v.filter(pl.col("_traded")).join(symbols, on="provider_symbol", how="semi")
               .join(prices.select("provider_symbol", "date"), on=["provider_symbol", "date"], how="anti"))
    extra = missing.select("provider_symbol", "date", pl.col("_v").cast(prices.schema["volume"]).alias("volume"),
                           pl.lit(1.0).cast(prices.schema["close"]).alias("close"),
                           pl.lit(1.0).cast(prices.schema["adjusted_close"]).alias("adjusted_close"))
    return pl.concat([out, extra], how="diagonal_relaxed").sort("provider_symbol", "date")


SUCCESSION_COLUMNS = ["company_id", "provider_symbol", "predecessor_symbol", "succession_date"]
PREDECESSOR_COMPANY = "predecessor_company_id"


def _predecessor_companies(successions, cross_issuer):
    """v17: the optional ``predecessor_company_id`` of the successions, an empty field meaning the successor's own company, or None when the
    rows stay inside one company. The column filled without the key raises: the pair would run, or fail, on another rule than the file says."""
    if PREDECESSOR_COMPANY not in successions.columns:
        return None
    named = pl.col(PREDECESSOR_COMPANY).cast(pl.String).replace("", None)
    if not cross_issuer:
        if successions.select(named.is_not_null().any()).item():
            raise ValueError("Sucessão com predecessor_company_id requer liquidity_successions_cross_issuer")
        return None
    return successions.select(pl.coalesce(named, pl.col("company_id")).alias(PREDECESSOR_COMPANY))[PREDECESSOR_COMPANY]


def liquidity_successions(candidates, prices, successions, cross_issuer=False):
    """Same-company code successions without a session between the codes (v11.1, inputs.liquidity_successions), for the
    liquidity measures only. Before the succession date the successor symbol is measured on its predecessor's sessions
    (coverage, B3 volume), whatever the successor's own earlier bars, and its history starts at the predecessor's validity
    (``liquidity_from``, left censoring of the predecessor). The listing validity that selects the instrument, the prices,
    endpoints and returns are not touched. Returns the candidates and the liquidity prices.

    Rows marked ``successor_listed_before`` (v11.2) are conversions whose successor class already traded, thinly, before the
    date: the successor keeps its own sessions until the date (so the earlier formations measure it as listed) and only from the
    date on is measured on an alias symbol made of the predecessor's sessions before the date and its own from the date on.

    ``cross_issuer`` (v17 ``liquidity_successions_cross_issuer``): a share exchange between issuers (TIMP3 > TIMS3): the rows may name the
    predecessor's issuer in ``predecessor_company_id`` and its candidates are looked up there; the successor stays in its own company. The
    candidates are matched by company too, and a successor symbol held by another company raises, since the bars are per symbol."""
    predecessor_company = _predecessor_companies(successions, cross_issuer)
    s_all = successions.select(SUCCESSION_COLUMNS + [c for c in ("successor_listed_before",) if c in successions.columns]).with_columns(
        pl.col("succession_date").cast(pl.String).str.to_date())
    if predecessor_company is not None:
        s_all = s_all.with_columns(predecessor_company)
    if cross_issuer:
        shared = candidates.join(s_all.select("provider_symbol", pl.col("company_id").alias("_own")), on="provider_symbol").filter(pl.col("company_id") != pl.col("_own"))
        if shared.height:
            raise ValueError("Sucessor em mais de uma companhia: " + ", ".join(sorted(set(shared["provider_symbol"].to_list()))))
    if "successor_listed_before" in s_all.columns:
        s_all = s_all.with_columns(pl.col("successor_listed_before").cast(pl.String).str.to_lowercase().eq("true").fill_null(False))
    else:
        s_all = s_all.with_columns(pl.lit(False).alias("successor_listed_before"))
    listed = s_all.filter(pl.col("successor_listed_before")).drop("successor_listed_before")
    s = s_all.filter(~pl.col("successor_listed_before")).drop("successor_listed_before")
    # A chain is allowed only from a plain succession into a later listed one (the predecessor of the listed conversion is the successor of
    # an earlier plain succession, e.g. PCAR5 > PCAR4 in 2011 and PCAR4 > PCAR3 in 2020): the alias bars come from the original prices and
    # the two dates differ. Any other repetition or chain raises.
    chained = (set(s["provider_symbol"]) & set(s["predecessor_symbol"])) | (set(listed["provider_symbol"]) & set(listed["predecessor_symbol"]))         | (set(listed["provider_symbol"]) & set(s["predecessor_symbol"])) | (set(listed["provider_symbol"]) & set(s["provider_symbol"]))
    if s_all.select("provider_symbol").is_duplicated().any() or chained:
        raise ValueError("Sucessão repetida ou encadeada para o mesmo símbolo")
    if listed.height and s.height:
        clash = listed.join(s, left_on="predecessor_symbol", right_on="provider_symbol", how="inner", suffix="_plain").filter(
            pl.col("succession_date_plain") >= pl.col("succession_date"))
        if clash.height:
            raise ValueError("Sucessão repetida ou encadeada para o mesmo símbolo")
    if listed.height:
        out, out_prices = _liquidity_successions_plain(candidates, prices, s) if s.height else (candidates, prices)
        return _liquidity_successions_listed(out, out_prices, prices, listed)
    return _liquidity_successions_plain(candidates, prices, s)


def _liquidity_successions_listed(candidates, prices, original_prices, listed):
    """Successors that were already listed (see ``liquidity_successions``); the alias bars come from the original prices."""
    start_rows, alias_bars = [], []
    for r in listed.iter_rows(named=True):
        d = r["succession_date"]
        new = candidates.filter((pl.col("company_id") == r["company_id"]) & (pl.col("provider_symbol") == r["provider_symbol"]))
        containing = new.filter((pl.col("valid_from") < d) & (pl.col("valid_to").is_null() | (pl.col("valid_to") >= d)))
        if containing.height != 1:
            raise ValueError("Sucessor já listado sem um candidato da mesma companhia que atravesse a data da sucessão")
        old = candidates.filter((pl.col("company_id") == r.get(PREDECESSOR_COMPANY, r["company_id"])) & (pl.col("provider_symbol") == r["predecessor_symbol"])
                                & (pl.col("valid_from") < d))
        if old.height == 0 or (old["valid_to"].is_null() | (old["valid_to"] >= d)).any():
            raise ValueError("Antecessor sem candidato da mesma companhia encerrado antes da sucessão")
        before = original_prices.filter((pl.col("provider_symbol") == r["predecessor_symbol"]) & (pl.col("date") < d) & pl.col("adjusted_close").is_not_null())
        if before.height == 0:
            raise ValueError("Sucessão sem pregões do antecessor antes da data da sucessão")
        alias = f"{r['provider_symbol']}|{d.isoformat()}"
        after = original_prices.filter((pl.col("provider_symbol") == r["provider_symbol"]) & (pl.col("date") >= d))
        alias_bars.append(pl.concat([before, after]).with_columns(pl.lit(alias).alias("provider_symbol")).select(original_prices.columns))
        first = old.sort("valid_from").row(0, named=True)
        start_rows.append(dict(company_id=r["company_id"], provider_symbol=r["provider_symbol"], liquidity_alias=alias, liquidity_alias_from=d,
                               liquidity_alias_start=first["valid_from"], liquidity_alias_censored=bool(first["left_censored"])))
    extra = pl.DataFrame(start_rows, schema={"company_id": pl.String, "provider_symbol": pl.String, "liquidity_alias": pl.String, "liquidity_alias_from": pl.Date,
                                              "liquidity_alias_start": pl.Date, "liquidity_alias_censored": pl.Boolean})
    out = candidates.join(extra, on=["company_id", "provider_symbol"], how="left")
    return out, pl.concat([prices] + alias_bars)


def _liquidity_successions_plain(candidates, prices, s):
    """The v11.1 rule (successor listed from the succession date); ``s`` has the SUCCESSION_COLUMNS with a date, and ``predecessor_company_id``
    in the v17 cross-issuer mode (then the join with the candidates also goes by company)."""
    cross = PREDECESSOR_COMPANY in s.columns
    successor = candidates.join(s, on=["company_id", "provider_symbol"], how="inner")
    if successor.select("provider_symbol").n_unique() != s.height or (successor["valid_from"] != successor["succession_date"]).any():
        raise ValueError("Sucessor sem candidato da mesma companhia com validade a partir da data da sucessão")
    predecessor = pl.col(PREDECESSOR_COMPANY).alias("company_id") if cross else pl.col("company_id")
    old = (candidates.join(s.select(predecessor, pl.col("predecessor_symbol").alias("provider_symbol"), "succession_date"), on=["company_id", "provider_symbol"])
           .filter(pl.col("valid_from") < pl.col("succession_date")))
    if old.select("provider_symbol").n_unique() != s.height or (old["valid_to"].is_null() | (old["valid_to"] >= old["succession_date"])).any():
        raise ValueError("Antecessor sem candidato da mesma companhia encerrado antes da sucessão")
    start = old.group_by("provider_symbol").agg(pl.col("valid_from").min().alias("liquidity_from"),
                                                 pl.col("left_censored").sort_by("valid_from").first().alias("_censored"))
    keys = ["company_id", "provider_symbol"] if cross else ["provider_symbol"]
    start = s.join(start.rename({"provider_symbol": "predecessor_symbol"}), on="predecessor_symbol").select(*keys, "liquidity_from", "_censored")
    out = candidates.join(start, on=keys, how="left").with_columns(
        pl.when(pl.col("liquidity_from").is_not_null()).then(pl.col("_censored")).otherwise(pl.col("left_censored")).alias("left_censored")).drop("_censored")
    cut = s.select("provider_symbol", "succession_date")
    own = prices.join(cut, on="provider_symbol", how="left").filter(pl.col("succession_date").is_null() | (pl.col("date") >= pl.col("succession_date")))
    borrowed = (prices.join(cut.join(s.select("provider_symbol", "predecessor_symbol"), on="provider_symbol")
                        .rename({"provider_symbol": "_successor", "predecessor_symbol": "provider_symbol"}), on="provider_symbol")
                .filter(pl.col("date") < pl.col("succession_date")).with_columns(pl.col("_successor").alias("provider_symbol")).drop("_successor"))
    if borrowed.filter(pl.col("adjusted_close").is_not_null()).select("provider_symbol").n_unique() != s.height:
        raise ValueError("Sucessão sem pregões do antecessor antes da data da sucessão")
    return out, pl.concat([own, borrowed.select(own.columns)]).drop("succession_date")


def assemble(panel, prices, dates, maximum_age_days, minimum_symbols, sources=None, candidates=None, policy=None, benchmark_symbol=None, extras=None,
             flag_horizon=False, risk_free=None, supplementary=None, corrections=None, correction_source=None, liquidity_volumes=None,
             successions=None, label_volume_basis=False, endpoint_b3_trades=False, endpoint_roll_sessions=0, cross_issuer_successions=False,
             return_to_last_trade=False, benchmark_asof_days=0):
    benchmark = None
    if benchmark_symbol:
        benchmark = prices.filter(pl.col("provider_symbol") == benchmark_symbol)
        if benchmark.height == 0:
            raise ValueError("Benchmark symbol absent from prices: " + benchmark_symbol)
        prices = prices.filter(pl.col("provider_symbol") != benchmark_symbol)
    formation = select_statements(panel, dates, maximum_age_days)
    if flag_horizon:
        formation = beyond_panel_horizon(formation, panel)
    calendar = market_calendar(prices, minimum_symbols)
    if supplementary is not None:
        prices = with_supplementary(prices, supplementary, calendar)
    if extras is not None:
        extras["prices"] = prices
    alternative = None
    if candidates is not None:
        # Instrument and liquidity measured at the formation date from provider bars; the
        # statement-time attributes of the v10d panel stay under a v10d_ prefix.
        b3_sessions = (policy or {}).get("presence_sessions") == "provider_or_b3_trade"
        if b3_sessions and liquidity_volumes is None:
            raise ValueError("instrument_policy.presence_sessions = provider_or_b3_trade requer inputs.liquidity_volumes")
        liquidity_prices = prices if liquidity_volumes is None else b3_liquidity_prices(prices, liquidity_volumes, b3_sessions)
        liquidity_candidates = candidates
        if successions is not None:
            liquidity_candidates, liquidity_prices = liquidity_successions(candidates, liquidity_prices, successions, cross_issuer=cross_issuer_successions)
            if extras is not None:  # bars borrowed from each predecessor, for the manifest
                listed = (successions["successor_listed_before"].cast(pl.String).str.to_lowercase().eq("true").fill_null(False).to_list()
                          if "successor_listed_before" in successions.columns else [False] * successions.height)
                rows = []
                shown = SUCCESSION_COLUMNS + ([PREDECESSOR_COMPANY] if cross_issuer_successions and PREDECESSOR_COMPANY in successions.columns else [])
                for r, is_listed in zip(successions.select(shown).with_columns(pl.col("succession_date").cast(pl.String)).to_dicts(), listed):
                    d = date.fromisoformat(r["succession_date"])
                    key = f"{r['provider_symbol']}|{d.isoformat()}" if is_listed else r["provider_symbol"]
                    rows.append(dict(r, predecessor_bars=liquidity_prices.filter((pl.col("provider_symbol") == key) & (pl.col("date") < d)).height,
                                     **({"successor_listed_before": True} if is_listed else {})))
                extras["successions"] = rows
        basis = "b3_cotahist_financial_volume" if label_volume_basis and liquidity_volumes is not None else "yahoo_close_times_shares"
        measures = yahoo_liquidity(liquidity_candidates, liquidity_prices, calendar, dates, policy or {}, volume_basis=basis)
        selection = select_instruments(measures, formation.select(KEY), policy or {})
        collide = [c for c in formation.columns if c in set(selection.columns) - set(KEY)] + ["instrument_carried_from"]
        formation = formation.rename({c: "v10d_" + c for c in dict.fromkeys(MARKET + collide) if c in formation.columns}).join(selection, on=KEY, how="left", validate="1:1")
        formation = formation.with_columns(pl.lit(None, pl.String).alias("instrument_carried_from"))
        if (policy or {}).get("alternative_class_priority"):
            # Sensitivity: the same eligible candidates ranked by another class priority
            # (e.g. one group = most traded share); its own instrument and return, alt_ prefix.
            alternative = select_instruments(measures, formation.select(KEY), {**policy, "class_priority": policy["alternative_class_priority"]})
        if extras is not None:
            extras["measures"] = measures
    else:
        span = prices.filter(pl.col("adjusted_close").is_not_null()).group_by("provider_symbol").agg(
            pl.col("date").min().cast(pl.String).alias("_first"), pl.col("date").max().cast(pl.String).alias("_last"))
        formation = formation.join(span, on="provider_symbol", how="left").rename(
            {"occurrence_start": "cotahist_occurrence_start", "occurrence_end": "cotahist_occurrence_end"}).rename(
            {"_first": "occurrence_start", "_last": "occurrence_end"})
    trades = None
    if endpoint_b3_trades:
        if liquidity_volumes is None:
            raise ValueError("endpoint_b3_trades requer inputs.liquidity_volumes")
        trades = liquidity_volumes.filter(pl.col("quantity") > 0).select("provider_symbol", "date")
    fixed = corrections.select(KEY + [n for n in ("entry", "exit", "correction_type") if n in corrections.columns]) if corrections is not None else None
    returns, renames = build_returns(formation, prices, calendar, sources, benchmark=benchmark, risk_free=risk_free, trades=trades,
                                     roll=endpoint_roll_sessions, fixed=fixed, benchmark_asof_days=benchmark_asof_days)
    if corrections is not None:
        returns = apply_return_corrections(returns, corrections, correction_source)
        typed = TYPED_CORRECTION_COLUMNS if "correction_type" in corrections.columns else []
        renames = {**renames, **{n: n + "_3m" for n in ["entry_price_source"] + CORRECTION_COLUMNS + typed}}
    if return_to_last_trade:  # after the corrections: a corrected or suspended window has its own status
        returns = last_trade_returns(returns, prices, trades)
        renames = {**renames, **{n: n + "_3m" for n in LAST_TRADE_COLUMNS}}
    merged = formation.join(returns.select(KEY + list(renames)).rename(renames), on=KEY, how="left", validate="1:1")
    if alternative is not None:
        frame = formation.select(KEY + ["next_formation_date"]).join(alternative.select(KEY + ["instrument_id", "provider_symbol"]), on=KEY, how="left")
        # a correction is of the main symbol: where the alternative is another one, its own window is not corrected and keeps its roll
        same = formation.select(KEY + ["provider_symbol"]).join(frame.select(KEY + [pl.col("provider_symbol").alias("_alt")]), on=KEY).filter(
            pl.col("provider_symbol") == pl.col("_alt")).select(KEY)
        alt_returns, alt_names = build_returns(frame, prices, calendar, benchmark=benchmark, trades=trades, roll=endpoint_roll_sessions,
                                               fixed=fixed.join(same, on=KEY, how="semi") if fixed is not None else None, benchmark_asof_days=benchmark_asof_days)
        if corrections is not None:
            # Same window of the same security: the alternative carries the corrected return too.
            main = formation.select(KEY + [pl.col("provider_symbol").alias("_main")])
            alt_returns = apply_return_corrections(alt_returns, corrections.drop("provider_symbol", strict=False).join(main, on=KEY, how="left")
                                                   .rename({"_main": "provider_symbol"}), strict=False)
        keep = [n for n in ALTERNATIVE_RETURNS + (["excess_return"] if benchmark is not None else []) if n in alt_names]
        merged = (merged.join(alternative.select(KEY + ALTERNATIVE).rename({c: "alt_" + c for c in ALTERNATIVE}), on=KEY, how="left", validate="1:1")
                  .join(alt_returns.select(KEY + keep).rename({n: "alt_" + alt_names[n] for n in keep}), on=KEY, how="left", validate="1:1")
                  .with_columns((pl.col("alt_provider_symbol") != pl.col("provider_symbol")).fill_null(False).alias("alt_differs")))
    return merged.sort(KEY), returns.sort(KEY), calendar


REFERENCE_COLUMNS = ["provider_symbol", "date", "adjusted_close", "volume", "adjustment_segment"]
CAPITALIZATION_COLUMNS = ["company_id", "ano_mes", "d", "finalidade", "me_documental"]


def capitalization_columns(options):
    """Columns of ``inputs.market_capitalization`` the market signals read; v17 ``market_value_reference`` adds the market series."""
    return CAPITALIZATION_COLUMNS + (["mktcap_serie_v2"] if (options or {}).get("market_value_reference") else [])


def load_signal_reference_series(paths):
    """The B3 series of ``inputs.signal_reference_series``, one frame. Each symbol must come from a single file and each bar appear once
    (v16): two files of one symbol may carry different adjustment bases, and the former "first file wins per bar" would mix them."""
    frames, owner = [], {}
    for path in paths:
        f = pl.read_parquet(path, columns=REFERENCE_COLUMNS).with_columns(pl.col("adjustment_segment").cast(pl.Int64), pl.col("volume").cast(pl.Float64))
        if f.select(pl.struct("provider_symbol", "date").is_duplicated().any()).item():
            raise ValueError(f"signal_reference_series: barra repetida (símbolo e data) em {path}")
        for symbol in f["provider_symbol"].unique().sort().to_list():
            if symbol in owner:
                raise ValueError(f"signal_reference_series: o símbolo {symbol} está em dois arquivos ({owner[symbol]} e {path})")
            owner[symbol] = path
        frames.append(f)
    return pl.concat(frames)


def execute(config_path):
    config_path = Path(config_path).resolve()
    cfg = load_config_file(config_path)  # resolves "extends" (base configuration plus the keys that change)
    # o arquivo onde ele está: o rastreado foi de data/ para versionado/ (13/12/2026) e o lido de pasta datada para versionado/insumos/ (C1); a
    # configuração gravada continua citando o caminho antigo, e o texto dela (snapshot) segue igual nas saídas
    resolve = lambda p: localizar((config_path.parent / p).resolve())
    out = resolve(cfg["output"])
    if (out / "manifest.json").exists():
        raise ValueError("Output exists; choose a new directory")
    inputs = {k: resolve(cfg["inputs"][k]) for k in ["panel", "prices", "sources", "candidates", "risk_free", "supplementary_prices", "return_corrections",
                                                     "liquidity_volumes", "liquidity_successions", "market_factors", "market_capitalization"]
              if k in cfg["inputs"]}
    panel = pl.read_parquet(inputs["panel"])
    prices = pl.read_parquet(inputs["prices"])
    sources = pl.read_csv(inputs["sources"]) if "sources" in inputs else None
    supplementary = pl.read_parquet(inputs["supplementary_prices"]) if "supplementary_prices" in inputs else None
    if supplementary is not None and sources is not None:
        # Provenance of supplementary symbols: the series file itself.
        rows = supplementary.select("provider_symbol").unique().sort("provider_symbol").with_columns(
            pl.lit("observed").alias("status"), pl.lit(str(Path(cfg["inputs"]["supplementary_prices"]))).alias("snapshot"),
            pl.lit(compute_file_sha256(inputs["supplementary_prices"])).alias("chart_sha256"), pl.lit(None, pl.String).alias("obtained_at"))
        sources = pl.concat([sources, rows.select(sources.columns).cast(sources.schema)])
    dates = formation_dates(date.fromisoformat(cfg["formation_start"]), date.fromisoformat(cfg["formation_end"]))
    policy = cfg.get("instrument_policy")
    candidates = load_candidates(inputs["candidates"]) if policy else None
    extras = {}
    corrections = load_return_corrections(inputs["return_corrections"]) if "return_corrections" in inputs else None
    correction_source = ({"snapshot": str(Path(cfg["inputs"]["return_corrections"])), "chart_sha256": compute_file_sha256(inputs["return_corrections"])}
                         if corrections is not None else None)
    merged, returns, calendar = assemble(panel, prices, dates, cfg["maximum_statement_age_days"], cfg["minimum_symbols_per_day"], sources,
                                         candidates=candidates, policy=policy, benchmark_symbol=cfg.get("benchmark_symbol"), extras=extras,
                                         flag_horizon=bool(cfg.get("flag_beyond_panel_horizon")),
                                         risk_free=(pl.read_parquet(inputs["risk_free"]).rename({cfg["risk_free_rate_column"]: "rate"}) if "risk_free" in inputs else None),
                                         supplementary=supplementary, corrections=corrections, correction_source=correction_source,
                                         liquidity_volumes=pl.read_parquet(inputs["liquidity_volumes"]) if "liquidity_volumes" in inputs else None,
                                         successions=(pl.read_csv(inputs["liquidity_successions"], infer_schema_length=0)
                                                      if "liquidity_successions" in inputs else None),
                                         label_volume_basis=bool(cfg.get("liquidity_volume_basis_label")),
                                         endpoint_b3_trades=bool(cfg.get("endpoint_b3_trades")),
                                         endpoint_roll_sessions=int(cfg.get("endpoint_roll_sessions") or 0),
                                         cross_issuer_successions=bool(cfg.get("liquidity_successions_cross_issuer")),
                                         return_to_last_trade=bool(cfg.get("return_to_last_trade")),
                                         benchmark_asof_days=int(cfg.get("benchmark_asof_days") or 0))
    if cfg.get("market_signals") is not None:
        from marketdata.services.market_signals import add_market_signals, load_factors
        if "market_factors" not in inputs or "market_capitalization" not in inputs:
            raise ValueError("market_signals requer inputs.market_factors e inputs.market_capitalization")
        capitalization = pl.read_parquet(inputs["market_capitalization"], columns=capitalization_columns(cfg["market_signals"]))
        reference = None
        if (cfg["market_signals"] or {}).get("event_corrections") is not None and cfg["inputs"].get("signal_reference_series"):
            # v12.2: B3 total-return series used to reconstruct the monthly series of momentum and betas
            paths = [resolve(x) for x in cfg["inputs"]["signal_reference_series"]]
            reference = load_signal_reference_series(paths)
            inputs |= {f"signal_reference_series_{i}": x for i, x in enumerate(paths)}
        signal_successions = None
        if (cfg["market_signals"] or {}).get("signal_successions"):  # v12.4: predecessor months in the successors' betas
            if "liquidity_successions" not in inputs:
                raise ValueError("market_signals.signal_successions requer inputs.liquidity_successions")
            signal_successions = pl.read_csv(inputs["liquidity_successions"], infer_schema_length=0)
        signal_trades = None
        if (cfg["market_signals"] or {}).get("signal_b3_trades"):  # v13: B3 trades also prove the monthly bars of momentum and betas
            if "liquidity_volumes" not in inputs:
                raise ValueError("market_signals.signal_b3_trades requer inputs.liquidity_volumes")
            signal_trades = pl.read_parquet(inputs["liquidity_volumes"], columns=["provider_symbol", "date", "quantity"]).filter(
                pl.col("quantity") > 0).select("provider_symbol", "date")
        merged = add_market_signals(merged, extras["prices"], load_factors(inputs["market_factors"]), capitalization, cfg["market_signals"],
                                    reference=reference, successions=signal_successions, trades=signal_trades)
    final = out
    out = begin_output(final)  # written in <out>.partial, published at the end (one rerun rule for every command)
    merged.write_parquet(out / "painel_formacao.parquet", compression="zstd")
    if cfg.get("statement_fallback"):
        previous = select_previous_statements(panel, merged.select(KEY + ["reference_date"]), cfg["maximum_statement_age_days"])
        previous.write_parquet(out / "demonstracoes_anteriores.parquet", compression="zstd")
    returns.write_parquet(out / "retornos_formacao.parquet", compression="zstd")
    calendar.write_parquet(out / "calendario.parquet")
    if corrections is not None:
        typed = "correction_type" in corrections.columns
        merged.filter(pl.col("return_correction_evidence_3m" if typed else "return_correction_3m").is_not_null()).select(
            KEY + ["ticker", "provider_symbol", "entry_3m", "exit_3m", "return_original_3m", "return_yahoo_adj_3m", "return_correction_3m",
                   "entry_adjusted_original_3m", "exit_adjusted_original_3m", "entry_adjusted_3m", "exit_adjusted_3m", "return_correction_evidence_3m"]
            + (["return_correction_type_3m", "return_suspension_3m", "return_status_3m"] if typed else [])
        ).write_csv(out / "correcoes_retorno.csv")
    by_date = merged.group_by("formation_date").agg(
        pl.len().alias("companies"), (pl.col("return_status_3m") == "observed").sum().alias("returns_observed"),
        pl.col("instrument_carried_from").is_not_null().sum().alias("instrument_carried")).sort("formation_date")
    if policy:
        by_date = by_date.join(merged.group_by("formation_date").agg(
            *[(pl.col("selection_reason") == r).sum().alias(r) for r in REASONS]), on="formation_date").sort("formation_date")
        extras["measures"].write_parquet(out / "candidatos_liquidez.parquet", compression="zstd")
        merged.select(KEY + ["reference_date", "selection_reason", "share_class", "ticker", "provider_symbol", "predecessor_ticker", "presence",
                             "mean_daily_volume", "candidate_count", "eligible_count", "best_other_class_ticker", "best_other_class_volume_ratio",
                             *[c for c in ["v10d_ticker"] if c in merged.columns], "return_status_3m"]).write_csv(out / "selecao_instrumentos.csv")
        seen = set(extras["prices"]["provider_symbol"].unique().to_list())
        missing = candidates.filter(~pl.col("provider_symbol").is_in(sorted(seen)))
        missing.select("company_id", "ticker", "share_class", "provider_symbol", "valid_from", "valid_to", "predecessor_ticker").write_csv(out / "instrumentos_sem_yahoo.csv")
    by_date.write_csv(out / "por_data.csv")
    summary = {"formation_dates": len(dates), "rows": merged.height, "companies": merged["company_id"].n_unique(),
               "statements_serving_two_dates": int(merged.group_by("company_id", "reference_date").len().filter(pl.col("len") > 1).height),
               "instrument_carried_rows": int(merged["instrument_carried_from"].is_not_null().sum()),
               "return_status": merged.group_by("return_status_3m").len().sort("len", descending=True).to_dicts(),
               "calendar_days": calendar.height, "calendar_first": str(calendar["date"].min()), "calendar_last": str(calendar["date"].max()),
               **({"selection_reason": merged.group_by("selection_reason").len().sort("len", descending=True).to_dicts(),
                   "selected_share_class": merged.filter(pl.col("selection_status") == "selected").group_by("share_class").len().sort("share_class").to_dicts(),
                   "candidates_without_yahoo_series": missing.height} if policy else {}),
               **({"selection_tier": merged.group_by("selection_tier").len().sort("selection_tier").to_dicts()} if "selection_tier" in merged.columns else {}),
               **({"supplementary_symbols": supplementary["provider_symbol"].n_unique(),
                   "selected_rows_by_price_source": merged.filter(pl.col("selection_status") == "selected").group_by("entry_price_source_3m").len().sort("entry_price_source_3m").to_dicts(),
                   "observed_returns_by_price_source": merged.filter(pl.col("return_status_3m") == "observed").group_by("entry_price_source_3m").len().sort("entry_price_source_3m").to_dicts()}
                  if supplementary is not None else {}),
               **({"benchmark_missing_windows": int((~merged["benchmark_available_3m"].fill_null(False)).sum())} if cfg.get("benchmark_symbol") else {}),
               **({"alternative_differs_rows": int(merged["alt_differs"].sum()),
                   "alternative_share_class": merged.filter(pl.col("alt_instrument_id").is_not_null()).group_by("alt_share_class").len().sort("alt_share_class").to_dicts()}
                  if "alt_differs" in merged.columns else {}),
               **({"beyond_panel_reference_horizon_dates": sorted(str(d) for d in merged.filter(pl.col("beyond_panel_reference_horizon"))["formation_date"].unique().to_list())}
                  if cfg.get("flag_beyond_panel_horizon") else {}),
               **({"return_corrections_applied": int(merged["return_correction_3m"].is_not_null().sum())} if corrections is not None else {}),
               **({"liquidity_volume_source": "b3_cotahist_financial_volume (inputs.liquidity_volumes)"} if "liquidity_volumes" in inputs else {}),
               **({"liquidity_successions": extras["successions"]} if "successions" in extras else {}),
               **({"market_signals": {"options": cfg["market_signals"],
                                      "filled": {c: int(merged[c].is_not_null().sum()) for c in ["mom_12_1", "beta_capm", "market_value", "ret_capm_3m", "ret_ff3_3m"]},
                                      "factor_status_3m": merged.filter(pl.col("provider_symbol").is_not_null()).group_by("factor_status_3m").len()
                                      .sort("factor_status_3m").to_dicts()}} if cfg.get("market_signals") is not None else {}),
               **({"return_corrections_by_type": merged.filter(pl.col("return_correction_type_3m").is_not_null()).group_by("return_correction_type_3m").len()
                   .sort("return_correction_type_3m").to_dicts()} if corrections is not None and "correction_type" in corrections.columns else {}),
               "config": cfg, "inputs": {portable(p): compute_file_sha256(p) for p in inputs.values()}, "code": compute_file_sha256(Path(__file__)),
               "code_identity": code_identity("marketdata.services.formation_panel")}
    (out / "manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    publish_output(out, final)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    result = execute(parser.parse_args(argv).config)
    print(json.dumps({k: result[k] for k in ["formation_dates", "rows", "companies", "statements_serving_two_dates", "instrument_carried_rows", "return_status"]}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
