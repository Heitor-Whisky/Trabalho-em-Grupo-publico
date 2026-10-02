"""Common formation dates for the estimation sample.

One row per (company, formation date): the latest statement the CVM had received by
that date, carrying every panel column, plus the return over the following calendar
quarter computed from daily provider prices. Only information dated on or before the
formation date is used; the return window starts on the next trading day.
"""
import argparse
from datetime import date, timedelta
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

KEY = ["company_id", "formation_date"]
# Instrument and liquidity attributes of a panel observation (measured before its filing).
MARKET = ["instrument_id", "ticker", "isin", "provider_symbol", "selection_status", "presence", "calculable",
          "coverage_fraction", "full_history", "mean_daily_volume", "liquidity_95", "window_start", "window_end",
          "expected_sessions", "covered_sessions", "traded_sessions", "occurrence_start", "occurrence_end"]
SUFFIXES = ("_3m", "_6m", "_12m")


def quarter_end(day, offset=0):
    """Last day of the calendar quarter containing ``day``, shifted by ``offset`` quarters."""
    index = day.year * 4 + (day.month - 1) // 3 + offset
    year, quarter = divmod(index, 4)
    month = quarter * 3 + 3
    first_next = date(year + (month == 12), month % 12 + 1, 1)
    return first_next - timedelta(days=1)


def formation_dates(start, end):
    dates, day = [], quarter_end(start)
    while day <= end:
        dates.append(day)
        day = quarter_end(day, 1)
    return dates


def select_statements(panel, dates, maximum_age_days):
    """Latest statement known at each formation date, per company.

    Ordered by reference date first, so a refiled older quarter never beats a
    newer quarter received earlier; ties by filing date, version and document.
    Instrument and liquidity attributes are carried from the company's latest
    selected observation when the chosen statement has none (flagged).
    """
    if any(c in panel.columns for c in KEY[1:]):
        raise ValueError("Panel already has formation columns")
    base = panel.drop([c for c in panel.columns if c.endswith(SUFFIXES)]).with_columns(
        pl.col("knowledge_date").cast(pl.String).str.slice(0, 10).str.to_date().alias("_known"),
        pl.col("reference_date").cast(pl.String).str.to_date().alias("_reference"))
    selected = base.filter(pl.col("selection_status") == "selected").select(
        ["company_id", "_known", "_reference"] + MARKET).rename({c: c + "_carried" for c in MARKET})
    frames = []
    for day in dates:
        candidates = base.filter((pl.col("_known") <= day) & ((pl.lit(day) - pl.col("_reference")).dt.total_days() <= maximum_age_days))
        chosen = (candidates.sort(["company_id", "_reference", "_known", "filing_version", "observation_document"])
                  .group_by("company_id", maintain_order=True).last())
        carry = (selected.filter(pl.col("_known") <= day).sort(["company_id", "_known", "_reference"])
                 .group_by("company_id", maintain_order=True).last()
                 .select(["company_id", pl.col("_reference").cast(pl.String).alias("instrument_carried_from")] + [c + "_carried" for c in MARKET]))
        chosen = chosen.join(carry, on="company_id", how="left")
        needs = (pl.col("selection_status") != "selected").fill_null(True) & pl.col("instrument_id_carried").is_not_null()
        chosen = chosen.with_columns(
            [pl.when(needs).then(pl.col(c + "_carried")).otherwise(pl.col(c)).alias(c) for c in MARKET]
            + [pl.when(needs).then(pl.col("instrument_carried_from")).otherwise(None).alias("instrument_carried_from"),
               pl.lit(day).alias("formation_date"), pl.lit(quarter_end(day, 1)).alias("next_formation_date")])
        frames.append(chosen.drop([c + "_carried" for c in MARKET]))
    out = pl.concat(frames, how="vertical").drop(["_known", "_reference"])
    if out.select(KEY).is_duplicated().any():
        raise ValueError("Duplicate company/formation keys")
    return out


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


def build_returns(formation, prices, calendar, sources=None, label="3m", months=3):
    """Quarter-ahead returns: entry on the first trading day after formation, exit on
    the first trading day on or after the next formation date. Both ends need an
    adjusted close and positive provider volume; otherwise the return is unavailable."""
    bars = prices.select("provider_symbol", "date", "adjusted_close", "close", "volume")
    f = formation.select(KEY + ["next_formation_date", "instrument_id", "provider_symbol"]).with_columns(
        (pl.col("formation_date") + pl.duration(days=1)).alias("_after"))
    f = _asof_forward(f, "_after", calendar, "entry")
    f = _asof_forward(f, "next_formation_date", calendar, "exit")
    for end in ["entry", "exit"]:
        f = f.join(bars.rename({"date": end, "adjusted_close": end + "_adjusted", "close": end + "_close", "volume": end + "_volume"}),
                   on=["provider_symbol", end], how="left")
    adjusted_ok = (pl.col("entry_adjusted") > 0) & (pl.col("exit_adjusted") > 0) & pl.col("entry_adjusted").is_finite() & pl.col("exit_adjusted").is_finite()
    f = f.with_columns(
        pl.col("next_formation_date").alias("target"),
        (pl.col("entry_volume") > 0).fill_null(False).alias("entry_traded"),
        (pl.col("exit_volume") > 0).fill_null(False).alias("exit_traded"),
        adjusted_ok.fill_null(False).alias("technical_available"))
    f = f.with_columns(
        pl.when(pl.col("technical_available")).then(pl.col("exit_adjusted") / pl.col("entry_adjusted") - 1).alias("return_yahoo_adj"),
        pl.when(pl.col("provider_symbol").is_null()).then(pl.lit("no_instrument"))
        .when(pl.col("exit").is_null() | pl.col("entry").is_null()).then(pl.lit("window_not_complete_in_calendar"))
        .when(~pl.col("technical_available")).then(pl.lit("adjusted_close_missing_at_endpoint"))
        .when(~(pl.col("entry_traded") & pl.col("exit_traded"))).then(pl.lit("observed_without_volume_at_endpoint"))
        .otherwise(pl.lit("observed")).alias("return_status"),
        pl.lit(months).alias("horizon_months"),
        pl.lit("yahoo_chart_adjusted_close").alias("entry_price_source"),
        pl.lit("yahoo_chart_adjusted_close").alias("exit_price_source")).drop("_after", "entry_volume", "exit_volume")
    if sources is not None:
        s = sources.select("provider_symbol", pl.col("snapshot").alias("entry_snapshot"), pl.col("chart_sha256").alias("entry_chart_sha256"))
        f = f.join(s, on="provider_symbol", how="left").with_columns(
            pl.col("entry_snapshot").alias("exit_snapshot"), pl.col("entry_chart_sha256").alias("exit_chart_sha256"))
    names = ["entry", "target", "exit", "return_yahoo_adj", "entry_adjusted", "exit_adjusted", "entry_close", "exit_close",
             "technical_available", "entry_traded", "exit_traded", "return_status"]
    return f, {n: f"{n}_{label}" for n in names}


def assemble(panel, prices, dates, maximum_age_days, minimum_symbols, sources=None):
    formation = select_statements(panel, dates, maximum_age_days)
    calendar = market_calendar(prices, minimum_symbols)
    span = prices.filter(pl.col("adjusted_close").is_not_null()).group_by("provider_symbol").agg(
        pl.col("date").min().cast(pl.String).alias("_first"), pl.col("date").max().cast(pl.String).alias("_last"))
    formation = formation.join(span, on="provider_symbol", how="left").rename(
        {"occurrence_start": "cotahist_occurrence_start", "occurrence_end": "cotahist_occurrence_end"}).rename(
        {"_first": "occurrence_start", "_last": "occurrence_end"})
    returns, renames = build_returns(formation, prices, calendar, sources)
    merged = formation.join(returns.select(KEY + list(renames)).rename(renames), on=KEY, how="left", validate="1:1")
    return merged.sort(KEY), returns.sort(KEY), calendar


def execute(config_path):
    config_path = Path(config_path).resolve()
    cfg = json.loads(config_path.read_text("utf8"))
    resolve = lambda p: (config_path.parent / p).resolve()
    out = resolve(cfg["output"])
    if (out / "manifest.json").exists():
        raise ValueError("Output exists; choose a new directory")
    inputs = {k: resolve(cfg["inputs"][k]) for k in ["panel", "prices", "sources"] if k in cfg["inputs"]}
    panel = pl.read_parquet(inputs["panel"])
    prices = pl.read_parquet(inputs["prices"])
    sources = pl.read_csv(inputs["sources"]) if "sources" in inputs else None
    dates = formation_dates(date.fromisoformat(cfg["formation_start"]), date.fromisoformat(cfg["formation_end"]))
    merged, returns, calendar = assemble(panel, prices, dates, cfg["maximum_statement_age_days"], cfg["minimum_symbols_per_day"], sources)
    out.mkdir(parents=True)
    merged.write_parquet(out / "painel_formacao.parquet", compression="zstd")
    returns.write_parquet(out / "retornos_formacao.parquet", compression="zstd")
    calendar.write_parquet(out / "calendario.parquet")
    by_date = merged.group_by("formation_date").agg(
        pl.len().alias("companies"), (pl.col("return_status_3m") == "observed").sum().alias("returns_observed"),
        pl.col("instrument_carried_from").is_not_null().sum().alias("instrument_carried")).sort("formation_date")
    by_date.write_csv(out / "por_data.csv")
    summary = {"formation_dates": len(dates), "rows": merged.height, "companies": merged["company_id"].n_unique(),
               "statements_serving_two_dates": int(merged.group_by("company_id", "reference_date").len().filter(pl.col("len") > 1).height),
               "instrument_carried_rows": int(merged["instrument_carried_from"].is_not_null().sum()),
               "return_status": merged.group_by("return_status_3m").len().sort("len", descending=True).to_dicts(),
               "calendar_days": calendar.height, "calendar_first": str(calendar["date"].min()), "calendar_last": str(calendar["date"].max()),
               "config": cfg, "inputs": {str(p): compute_file_sha256(p) for p in inputs.values()}, "code": compute_file_sha256(Path(__file__))}
    (out / "manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("config")
    result = execute(parser.parse_args().config)
    print(json.dumps({k: result[k] for k in ["formation_dates", "rows", "companies", "statements_serving_two_dates", "instrument_carried_rows", "return_status"]}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
