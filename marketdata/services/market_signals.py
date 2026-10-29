"""Market signals of the formation (v12, ``market_signals`` block of the formation configuration; absent by default).

All measured on the formation's selected instrument (``provider_symbol``) with information dated on or before the formation
date, and the factor-adjusted returns over the formation's own 3-month window:

- monthly prices: the last traded bar (volume > 0) of each calendar month of the formation prices (provider bars plus the
  supplementary B3 series), with its adjustment segment; a month without a traded bar has no price. Only bars on or after the
  instrument's ``occurrence_start`` count (another issuer's history under the same symbol is never used);
- momentum ``mom_12_1``: P(m-1) / P(m-12) - 1, where m is the formation month (the month before it is skipped); both prices in the
  same adjustment segment, else null;
- betas: monthly excess returns of the instrument (P(m)/P(m-1) - 1, consecutive months, same segment) over the months ending in
  m-1, at most ``beta_max_months`` (60) and at least ``beta_min_months`` (24), on the NEFIN factors compounded between the same two
  bar dates: CAPM (Rm - Rf) and Fama-French 3 (Rm - Rf, SMB, HML), by ordinary least squares with intercept;
- market value ``market_value``: ``me_documental`` of the company in the formation month (frozen documental capitalization of the
  FF3 project, ``finalidade`` mensal), with the month's last trading date; B/M is a ratio built later with the line's equity;
- factor-adjusted returns of the 3-month window: ``ret_capm_3m`` = R - Rf_w - beta * MKT_w and ``ret_ff3_3m`` = R - Rf_w - (b_mkt *
  MKT_w + b_smb * SMB_w + b_hml * HML_w), with R the formation return after corrections and each factor compounded from the daily
  NEFIN series between the entry and exit dates (both on the factor calendar). ``factor_status_3m`` says why a value is missing:
  sem_retorno, sem_beta or nefin_sem_cobertura (exit after the last NEFIN day).

Optional v12.2 option, absent by default: ``event_corrections`` ({"divergence": 0.05, "material_log": 0.01}) carries the formation's
return corrections, and the B3 series of ``reference`` (inputs.signal_reference_series), into the monthly series of momentum and
betas, which otherwise read the provider bars as they are (the audit of v12.1 found the GPA spin-off of March 2021 in them):
- reconstruction: a month of a Yahoo symbol whose B3 series (<ticker>.B3) has the same two bar dates in one adjustment segment takes
  the B3 monthly return when the two differ by more than ``divergence`` (5 pp), and also when the month lies only in windows that the
  formation corrected to the B3 series (``b3_series``: the correction is that same series);
- restriction: any other month of a window of the same symbol that the formation corrected or suspended (documental, succession, tender
  offer, suspension), with |ln k| > ``material_log`` or k unknown (k = (1 + corrected) / (1 + provider) over the window), leaves the beta
  regression, whatever the B3 series says (the correction exists because the series missed the event); momentum is multiplied by k when
  the whole window lies inside [m-12, m-1] and k is known, else it is null.
Optional v12.3 key of the same block, false by default: ``provider_return_from_series``. The supplementary B3 series (<ticker>.B3) is its
own provider, so its corrected windows have no provider return and k was always unknown (momentum null over them); with the key, k uses
the symbol's own return between the window's two bars (same adjustment segment; still unknown without both bars).
Optional v12.4 key of the same block, false by default: ``known_at_formation``. The window diagnostics (k and materiality) use the
window's whole return, known only at its exit; with the key, a formation uses only the windows that ended on or before its date.
Optional v12.4 key of the market_signals block, false by default: ``signal_successions`` (with the formation's
``inputs.liquidity_successions``): the predecessor's monthly returns enter the successor's betas before the succession (splice_successions);
column ``beta_months_predecessor``. Momentum is unchanged (it would need a price bridge across the conversion). v15 key
``signal_successions_by_date``: the predecessor is the instrument up to the succession date (see ``splice_successions``). v15.5 key
``signal_successions_single_month`` (with ``signal_successions_by_date``; review of 28/10/2026): the successor's own month across the
succession date leaves the series too, so an already listed successor that traded in the month before the succession (ELPL4 > ELPL3 on
27/11/2017) does not count the succession month twice. v15 key
``signal_previous_selection`` (B6 of the v15 plan): the months before the selected instrument's occurrence start come from the instruments
the company had selected at its earlier formations (a class switch such as SAPR4 > SAPR3, a code change, a change of price source), each
inside its own occurrence; the month across the change has no return. Column ``beta_months_previous_selection``.
Optional v13 key of the market_signals block, false by default: ``signal_b3_trades`` (with the formation's ``inputs.liquidity_volumes``):
a bar counts as traded with positive provider volume or a B3 trade of the same symbol in the session (COTAHIST quantity > 0), as the
ends of the return window with ``endpoint_b3_trades``. The provider's volume, adjusted for later reverse splits, rounds to zero in whole
years of some symbols (PDG Realty 2011-2016), which left their monthly series empty; the price is still the provider's adjusted close.
Optional v15 keys of the ``event_corrections`` block, false by default:
- ``event_dates_in_span``: a corrected or suspended window cut by the momentum span (it starts before m-12 or ends after m-1) was always
  restricting the momentum. The window's evidence text names the dates of its events (ex-dates, record dates, notices). With the key,
  when every date of the evidence inside the window falls outside the span, the window cannot move the span's price ratio and is
  ignored (``mom_adjustment`` evento_fora_do_periodo); when every such date falls inside the span and k is known, momentum is
  multiplied by k as for a window wholly inside; otherwise (no date, dates on both sides, or k unknown) it stays restricted. The v14.1
  review found 39-45 restricted momenta whose window only reached the span by the one session of a quarter-end exit rolled forward;
- ``known_at_rolled_exit``: with ``known_at_formation``, the window of the previous quarter's formation is also known when it closed on
  the first session after this formation date (the formation date was not a session). Before, the same window was used when the date was
  a session and ignored when it was not, so the momentum was restricted in one case and uncorrected in the other.
- ``chain_documented_segments`` (B7): a momentum null only because its two bars lie in adjacent adjustment segments is chained across the
  break through the one documented corrected window that covers it (``chained_momentum``), labeled segmentos_encadeados.
- ``chain_same_bar_rules`` (v15.5, review of 28/10/2026): the chained momentum uses the same month-end bars as the momentum itself (B3
  trades with ``signal_b3_trades``) and the same occurrence start (the start bar on or after it).
Columns added only with the option: ``mom_adjustment`` (b3_mensal, janela_corrigida, evento_fora_do_periodo, segmentos_encadeados, restrito or null), ``beta_months_replaced``,
``beta_months_excluded`` and ``signal_adjusted`` (any of the above). The factor-adjusted returns follow the new betas.
"""
import re
from datetime import date

import numpy as np
import polars as pl

from marketdata.utils.identifiers import b3_symbol, b3_symbol_expr

KEY = ["company_id", "formation_date"]
FACTORS = ["Rm_minus_Rf", "SMB", "HML", "Risk_Free"]
COLUMNS = ["mom_12_1", "mom_start_date", "mom_end_date", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "beta_months",
           "market_value", "market_value_date", "ret_capm_3m", "ret_ff3_3m", "factor_rf_3m", "factor_mkt_3m", "factor_smb_3m",
           "factor_hml_3m", "factor_status_3m"]


def load_factors(path):
    """NEFIN daily factors (Date, Rm_minus_Rf, SMB, HML, Risk_Free; daily simple returns) with cumulative log sums."""
    f = pl.read_csv(path).select(pl.col("Date").str.to_date().alias("date"), *[pl.col(c).cast(pl.Float64) for c in FACTORS]).sort("date")
    if f["date"].is_duplicated().any():
        raise ValueError("Fator do NEFIN repetido no mesmo dia")
    f = f.with_columns((pl.col("Rm_minus_Rf") + pl.col("Risk_Free")).alias("Rm"))
    return f.with_columns(*[(1 + pl.col(c)).log().cum_sum().alias("_c_" + c) for c in ["Rm", "Risk_Free", "SMB", "HML"]])


def factor_span(frame, factors, start, end, prefix, exact=True):
    """Compounded factor returns between two dates of ``frame`` (from the close of ``start`` to the close of ``end``): Rf, MKT = Rm - Rf,
    SMB and HML, as ``<prefix>rf`` etc. With ``exact`` both dates must be NEFIN days; otherwise the last NEFIN day on or before each."""
    cum = factors.select("date", *[c for c in factors.columns if c.startswith("_c_")])
    out = frame.with_row_index("_r")
    for side in (start, end):
        out = (out.sort(side).join_asof(cum.rename({"date": "_d_" + side, **{c: c + "_" + side for c in cum.columns if c != "date"}}),
                                        left_on=side, right_on="_d_" + side, strategy="backward"))
    last = factors["date"].max()
    ok = pl.col(start).is_not_null() & pl.col(end).is_not_null() & (pl.col(end) <= last) & pl.col("_d_" + start).is_not_null()
    if exact:
        ok = ok & (pl.col("_d_" + start) == pl.col(start)) & (pl.col("_d_" + end) == pl.col(end))
    span = lambda c: pl.when(ok).then((pl.col(f"_c_{c}_{end}") - pl.col(f"_c_{c}_{start}")).exp() - 1)
    out = out.with_columns(span("Rm").alias("_rm"), span("Risk_Free").alias(prefix + "rf"), span("SMB").alias(prefix + "smb"),
                           span("HML").alias(prefix + "hml"))
    out = out.with_columns((pl.col("_rm") - pl.col(prefix + "rf")).alias(prefix + "mkt"))
    return out.sort("_r").drop([c for c in out.columns if c.startswith("_c_") or c.startswith("_d_")] + ["_r", "_rm"])


def monthly_prices(prices, symbols, trades=None):
    """Last traded bar of each calendar month per symbol: provider_symbol, month (first day), date, adjusted_close, segment.
    ``trades`` (v13 signal_b3_trades): sessions with a B3 trade of the symbol (provider_symbol, date), also counted as traded."""
    p = prices.filter(pl.col("provider_symbol").is_in(sorted(symbols)))
    traded = pl.col("volume") > 0
    if trades is not None:
        t = trades.select("provider_symbol", pl.col("date").cast(p.schema["date"])).unique().with_columns(pl.lit(True).alias("_b3_trade"))
        p = p.join(t, on=["provider_symbol", "date"], how="left")
        traded = traded.fill_null(False) | pl.col("_b3_trade").fill_null(False)
    p = p.filter(traded & pl.col("adjusted_close").is_not_null() & (pl.col("adjusted_close") > 0))
    seg = pl.col("adjustment_segment") if "adjustment_segment" in p.columns else pl.lit(0)
    p = p.select("provider_symbol", "date", "adjusted_close", seg.cast(pl.Int64).alias("segment"))
    return (p.with_columns(pl.col("date").dt.truncate("1mo").alias("month")).sort("provider_symbol", "date")
            .group_by("provider_symbol", "month", maintain_order=True).last())


def _index(column):
    return pl.col(column).dt.year() * 12 + pl.col(column).dt.month() - 1


def monthly_returns(monthly):
    """Consecutive-month returns in one adjustment segment: P(m) / P(m-1) - 1, with both bar dates."""
    m = monthly.with_columns(_index("month").alias("_i"))
    return (m.sort("provider_symbol", "month").with_columns(
            *[pl.col(c).shift(1).over("provider_symbol").alias("prev_" + c) for c in ["date", "adjusted_close", "segment", "_i"]])
            .filter((pl.col("prev__i") == pl.col("_i") - 1) & (pl.col("prev_segment") == pl.col("segment")))
            .with_columns((pl.col("adjusted_close") / pl.col("prev_adjusted_close") - 1).alias("ret")))


def series_returns(prices, windows):
    """Return of each window on the symbol's own bars (v12.3): adjusted close at ``w_exit`` over the one at ``w_entry``, both bars in the
    same adjustment segment; null otherwise."""
    seg = pl.col("adjustment_segment") if "adjustment_segment" in prices.columns else pl.lit(0)
    bars = prices.filter(pl.col("adjusted_close").is_not_null() & (pl.col("adjusted_close") > 0)).select(
        "provider_symbol", "date", "adjusted_close", seg.cast(pl.Int64).alias("segment"))
    if bars.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("Pregão repetido na série de preços do papel")
    side = lambda name: bars.rename({"date": "w_" + name, "adjusted_close": "_p_" + name, "segment": "_s_" + name})
    w = windows.join(side("entry"), on=["provider_symbol", "w_entry"], how="left").join(side("exit"), on=["provider_symbol", "w_exit"], how="left")
    return w.with_columns(pl.when(pl.col("_s_entry") == pl.col("_s_exit")).then(pl.col("_p_exit") / pl.col("_p_entry") - 1).alias("w_series_return")).drop(
        "_p_entry", "_s_entry", "_p_exit", "_s_exit")


def correction_windows(formation, material_log=0.01, prices=None):
    """Windows of the formation's selected symbols that the formation corrected or suspended (v12.2): provider_symbol, w_entry, w_exit,
    w_k = (1 + corrected) / (1 + provider) over the window (null when unknown: suspensions, missing provider return) and ``w_material``
    (k unknown or |ln k| > material_log). With ``prices`` (v12.3, ``event_corrections.provider_return_from_series``), a corrected window
    without the provider return (the supplementary B3 series, whose provider is the series itself) takes it from the symbol's own bars
    (``series_returns``); ``w_k_source`` says where k came from (formacao, serie_do_papel or null)."""
    extra = [pl.col("return_correction_evidence_3m").alias("w_evidence")] if "return_correction_evidence_3m" in formation.columns else []
    extra += [pl.col("formation_date").alias("w_formation")] if "formation_date" in formation.columns else []
    w = formation.filter(pl.col("return_correction_type_3m").is_not_null() & pl.col("provider_symbol").is_not_null()).select(
        "provider_symbol", pl.col("entry_3m").alias("w_entry"), pl.col("exit_3m").alias("w_exit"), pl.col("return_correction_type_3m").alias("w_type"),
        "return_yahoo_adj_3m", "return_original_3m", *extra)
    original = pl.col("return_original_3m")
    source = pl.when(original.is_not_null()).then(pl.lit("formacao"))
    if prices is not None:
        w = series_returns(prices, w)
        source = source.when(pl.col("w_series_return").is_not_null()).then(pl.lit("serie_do_papel"))
        original = pl.coalesce(original, pl.col("w_series_return"))
    w = w.with_columns(pl.when(pl.col("w_type") != "suspend").then((1 + pl.col("return_yahoo_adj_3m")) / (1 + original)).alias("w_k"),
                       pl.when(pl.col("w_type") != "suspend").then(source).alias("w_k_source"),
                       pl.when(pl.col("w_type") != "suspend").then(pl.col("return_yahoo_adj_3m")).alias("w_return"))
    w = w.drop([c for c in ["return_yahoo_adj_3m", "return_original_3m", "w_series_return"] if c in w.columns])
    w = w.with_columns(pl.when(pl.col("w_k").is_finite() & (pl.col("w_k") > 0)).then(pl.col("w_k")).alias("w_k"))
    return w.with_columns((pl.col("w_k").is_null() | (pl.col("w_k").log().abs() > material_log)).alias("w_material")).filter(
        pl.col("w_entry").is_not_null() & pl.col("w_exit").is_not_null())


def corrected_returns(r, reference, windows, divergence=0.05):
    """Monthly returns of ``r`` with the v12.2 reconstruction and restriction (see the module text): adds ``ret_used`` (null when the month
    leaves the beta regression), ``replaced`` (B3 month used) and ``excluded``."""
    out = r.with_columns(b3_symbol_expr().alias("_b3"))
    if reference is not None:
        ref = monthly_returns(reference).select(pl.col("provider_symbol").alias("_b3"), "month", pl.col("date").alias("_b3_date"),
                                                pl.col("prev_date").alias("_b3_prev"), pl.col("ret").alias("ret_b3"))
        out = out.join(ref, on=["_b3", "month"], how="left").with_columns(
            pl.when((pl.col("_b3_date") == pl.col("date")) & (pl.col("_b3_prev") == pl.col("prev_date"))).then(pl.col("ret_b3")).alias("ret_b3"))
        out = out.drop("_b3_date", "_b3_prev")
    else:
        out = out.with_columns(pl.lit(None, pl.Float64).alias("ret_b3"))
    mat = windows.filter(pl.col("w_material")).select("provider_symbol", "w_entry", "w_exit", (pl.col("w_type") == "b3_series").alias("_b3_type"))
    hit = (out.select("provider_symbol", "date", "prev_date").join(mat, on="provider_symbol", how="inner")
           .filter((pl.col("w_entry") < pl.col("date")) & (pl.col("prev_date") < pl.col("w_exit")))
           .group_by("provider_symbol", "date").agg(pl.col("_b3_type").all().alias("_b3_only")).with_columns(pl.lit(True).alias("_in_window")))
    out = out.join(hit, on=["provider_symbol", "date"], how="left").with_columns(pl.col("_in_window").fill_null(False), pl.col("_b3_only").fill_null(False))
    comparable = pl.col("ret_b3").is_not_null()
    by_b3 = pl.col("_in_window") & pl.col("_b3_only") & comparable
    replaced = (comparable & ~pl.col("_in_window") & ((pl.col("ret") - pl.col("ret_b3")).abs() > divergence)) | by_b3
    excluded = pl.col("_in_window") & ~by_b3
    return out.with_columns(replaced.alias("replaced"), excluded.alias("excluded")).with_columns(
        pl.when(pl.col("excluded")).then(None).when(pl.col("replaced")).then(pl.col("ret_b3")).otherwise(pl.col("ret")).alias("ret_used")
    ).drop("_b3", "_in_window", "_b3_only")


def previous_selections(formation, predecessors=None):
    """v15 ``signal_previous_selection``: for each (company, formation date), the instruments the company had selected at its earlier
    formations, most recent first, each once and never the current one, with the occurrence start it had when last selected.
    ``predecessors`` (v16, ``signal_previous_selection_predecessors``; phase 1 fix 5): list of {company_id, predecessor}; the successor's
    chain also has the instruments its predecessor issuer selected at formations before the date (a share exchange between issuers:
    ABEV3 after AMBV3, MEAL3 after IMCH3, RAIL3 after RUMO3), merged with its own by the date each was last selected."""
    out = {}
    pairs = validate_predecessors(predecessors)
    f = formation.filter(pl.col("provider_symbol").is_not_null()).with_columns(
        pl.col("occurrence_start").cast(pl.String).str.to_date(strict=False).alias("_start")).sort("company_id", "formation_date")
    history = {c: g.select("formation_date", "provider_symbol", "_start").rows() for (c,), g in f.partition_by("company_id", as_dict=True,
                                                                                                                   maintain_order=True).items()}
    for company, rows in history.items():
        last = {}
        borrowed = [r for p in pairs.get(company, []) for r in history.get(p, [])]
        for fd, symbol, start in rows:
            seen = dict(last)
            for bfd, bsymbol, bstart in borrowed:
                if bfd < fd and (bsymbol not in seen or seen[bsymbol][0] < bfd):
                    seen[bsymbol] = (bfd, bstart)
            chain = [(s, st) for s, (d, st) in sorted(seen.items(), key=lambda x: x[1][0], reverse=True) if s != symbol]
            if chain:
                out[(company, fd)] = chain
            last[symbol] = (fd, start)
    return out


def validate_predecessors(predecessors):
    """{successor: [predecessor, ...]} from a list of {company_id, predecessor}; an issuer is never its own predecessor."""
    pairs = {}
    for p in predecessors or []:
        succ, pred = p.get("company_id"), p.get("predecessor")
        if not succ or not pred or succ == pred:
            raise ValueError(f"signal_previous_selection_predecessors: par inválido {p}")
        if pred in pairs.get(succ, []):
            raise ValueError(f"signal_previous_selection_predecessors: par repetido {p}")
        pairs.setdefault(succ, []).append(pred)
    return pairs


def momentum_and_beta(formation, monthly, factors, min_months=24, max_months=60, corrections=None, successions=None, successions_by_date=False,
                      previous=None, successions_single_month=False):
    """mom_12_1 and betas; with ``corrections["known_at_formation"]`` (v12.4) each formation date sees only the corrected or suspended
    windows already closed on that date (``w_exit <= formation_date``): the diagnostic of a window is known only after its exit, so a
    window still open at the formation cannot replace or exclude months of that formation's series (the earlier rule used every window
    of the symbol, including the one that ends just after the formation). ``previous``: see ``previous_selections``."""
    if corrections is not None and corrections.get("known_at_formation"):
        parts = []
        for (fd,), g in formation.partition_by("formation_date", as_dict=True, maintain_order=True).items():
            symbols = set(g["provider_symbol"].drop_nulls().to_list())
            if successions is not None:
                symbols |= set(successions.filter(pl.col("provider_symbol").is_in(list(symbols)))["predecessor_symbol"].to_list())
            if previous:
                symbols |= {s for c in g["company_id"].to_list() for s, _ in previous.get((c, fd), [])}
            closed = pl.col("w_exit") <= fd
            if corrections.get("known_at_rolled_exit") and "w_formation" in corrections["windows"].columns:
                # the previous quarter's window was due at this formation date and rolled to the next session (v15)
                closed = closed | (pl.col("w_formation").dt.offset_by("3mo").dt.month_end() == pl.lit(fd).cast(pl.Date))
            known = {**corrections, "known_at_formation": False, "windows": corrections["windows"].filter(closed)}
            parts.append(_momentum_and_beta(g, monthly.filter(pl.col("provider_symbol").is_in(list(symbols))), factors, min_months, max_months, known,
                                            successions, successions_by_date, previous, successions_single_month))
        return pl.concat(parts)
    return _momentum_and_beta(formation, monthly, factors, min_months, max_months, corrections, successions, successions_by_date, previous,
                              successions_single_month)


def splice_successions(r, successions, by_date=False, single_month=False):
    """v12.4 ``signal_successions``: the monthly returns of a documented succession's predecessor (same company, class unification or
    code change with a documented conversion; the formation's liquidity successions) enter the successor's beta series for the months
    before the succession and before the successor's first own monthly return. Each month keeps its own bar dates (so the factors are
    compounded over the same dates); the month across the succession has no return (no price bridge). ``spliced`` marks those months.

    ``by_date`` (v15, ``signal_successions_by_date``): before the succession date the predecessor is the instrument, as in the formation's
    liquidity alias (``_liquidity_successions_listed``): the successor's own months before that date leave the series and the predecessor's
    months take their place. Without it, an already listed successor (PCAR3, which traded thinly before the class unification) kept its own
    sparse months and received the predecessor's only before its first own return (A3 of the v14.1 review).

    ``single_month`` (v15.5, with ``by_date``): the successor's own month whose previous bar is before the succession date also leaves the
    series. Without it, a successor that traded in the month before the succession kept that month next to the predecessor's month of the
    succession (the same month twice) with a return bridged over its thin pre-succession trading."""
    r = r.with_columns(pl.lit(False).alias("spliced"))
    if successions is None or successions.height == 0:
        return r
    extra = []
    for row in successions.iter_rows(named=True):
        own = r.filter(pl.col("provider_symbol") == row["provider_symbol"])
        pred = r.filter((pl.col("provider_symbol") == row["predecessor_symbol"]) & (pl.col("date") < row["succession_date"]))
        if by_date:
            cut = pl.col("prev_date") if single_month else pl.col("date")
            r = r.filter(~((pl.col("provider_symbol") == row["provider_symbol"]) & (cut < row["succession_date"])))
        else:
            first = own["date"].min() if own.height else None
            if first is not None:
                pred = pred.filter(pl.col("date") < first)
        extra.append(pred.with_columns(pl.lit(row["provider_symbol"]).alias("provider_symbol"), pl.lit(True).alias("spliced")))
    return pl.concat([r, *extra], how="vertical_relaxed") if extra else r


def _momentum_and_beta(formation, monthly, factors, min_months=24, max_months=60, corrections=None, successions=None, successions_by_date=False,
                       previous=None, successions_single_month=False):
    """mom_12_1 and the betas of each (company, formation date) on its selected symbol (formation month m; prices up to m-1).
    ``corrections`` (v12.2): {"reference": B3 monthly prices or None, "windows": correction_windows(...), "divergence": 0.05}."""
    m = monthly.with_columns(_index("month").alias("_i"))
    r = monthly_returns(monthly)
    win = {}
    if corrections is not None:
        r = corrected_returns(r, corrections["reference"], corrections["windows"], corrections.get("divergence", 0.05))
        r = r.with_columns(pl.col("ret").alias("ret_provider"), pl.col("ret_used").alias("ret"))
        r = factor_span(r, factors, "prev_date", "date", "f_", exact=False).drop_nulls(["f_rf", "f_mkt", "f_smb", "f_hml"])
        r = r.filter(pl.col("ret").is_not_null() | pl.col("excluded"))
        win = {k[0]: g for k, g in corrections["windows"].filter(pl.col("w_material")).partition_by("provider_symbol", as_dict=True).items()}
    else:
        r = factor_span(r, factors, "prev_date", "date", "f_", exact=False).drop_nulls(["ret", "f_rf", "f_mkt", "f_smb", "f_hml"])
    if successions is not None:
        r = splice_successions(r, successions, by_date=bool(successions_by_date), single_month=bool(successions_single_month))
    bars = {k[0]: g.sort("_i") for k, g in m.partition_by("provider_symbol", as_dict=True).items()}
    rets = {k[0]: g.sort("_i") for k, g in r.partition_by("provider_symbol", as_dict=True).items()}
    rows = []
    for f in formation.with_columns(_index("formation_date").alias("_i"),
                                    pl.col("occurrence_start").cast(pl.String).str.to_date(strict=False).alias("_start")).iter_rows(named=True):
        out = {"company_id": f["company_id"], "formation_date": f["formation_date"]}
        symbol, start, i = f["provider_symbol"], f["_start"], f["_i"]
        g = bars.get(symbol)
        if g is not None:
            end_bar, start_bar = g.filter(pl.col("_i") == i - 1), g.filter(pl.col("_i") == i - 12)
            if (end_bar.height and start_bar.height and end_bar["segment"][0] == start_bar["segment"][0]
                    and (start is None or start_bar["date"][0] >= start)):
                out |= {"mom_12_1": end_bar["adjusted_close"][0] / start_bar["adjusted_close"][0] - 1, "mom_start_date": start_bar["date"][0],
                        "mom_end_date": end_bar["date"][0]}
                if corrections is not None:
                    out |= _corrected_momentum(out, rets.get(symbol), win.get(symbol), corrections.get("event_dates_in_span", False))
        h = rets.get(symbol)
        if h is not None:
            h = h.filter((pl.col("_i") <= i - 1) & (pl.col("_i") > i - 1 - max_months))
            if start is not None:
                h = h.filter(pl.col("prev_date") >= start)
            if previous is not None:
                h, borrowed = _previous_months(h, rets, previous.get((f["company_id"], f["formation_date"]), []), start, i, max_months)
                out["beta_months_previous_selection"] = borrowed
            if corrections is not None:
                out |= {"beta_months_replaced": int(h["replaced"].sum()), "beta_months_excluded": int(h["excluded"].sum())}
                h = h.filter(~pl.col("excluded"))
            if successions_single_month and (not h["_i"].is_unique().all() or h.height > max_months):  # v15.5: each month once
                raise ValueError(f"série do beta com mês repetido ou acima de {max_months} meses: {f['company_id']} {f['formation_date']}")
            out["beta_months"] = h.height
            if successions is not None:
                out["beta_months_predecessor"] = int(h["spliced"].sum())
            if h.height >= min_months:
                y = (h["ret"] - h["f_rf"]).to_numpy()
                x = np.column_stack([np.ones(h.height), h["f_mkt"].to_numpy(), h["f_smb"].to_numpy(), h["f_hml"].to_numpy()])
                b1 = np.linalg.lstsq(x[:, :2], y, rcond=None)[0]
                b3 = np.linalg.lstsq(x, y, rcond=None)[0]
                out |= {"beta_capm": float(b1[1]), "beta_ff3_mkt": float(b3[1]), "beta_ff3_smb": float(b3[2]), "beta_ff3_hml": float(b3[3])}
        elif symbol is not None:
            out["beta_months"] = 0
        rows.append(out)
    schema = {"company_id": pl.String, "formation_date": pl.Date, "mom_12_1": pl.Float64, "mom_start_date": pl.Date, "mom_end_date": pl.Date,
              "beta_capm": pl.Float64, "beta_ff3_mkt": pl.Float64, "beta_ff3_smb": pl.Float64, "beta_ff3_hml": pl.Float64, "beta_months": pl.Int64}
    if corrections is not None:
        schema |= {"mom_adjustment": pl.String, "beta_months_replaced": pl.Int64, "beta_months_excluded": pl.Int64}
    if successions is not None:
        schema |= {"beta_months_predecessor": pl.Int64}
    if previous is not None:
        schema |= {"beta_months_previous_selection": pl.Int64}
    return pl.DataFrame(rows, schema=schema)


def _previous_months(h, rets, chain, start, i, max_months):
    """The months before the selected instrument's occurrence start, from the company's earlier selections (``previous_selections``):
    each earlier instrument covers the months ending before the start of the one selected after it, inside its own occurrence and the
    beta window. The month across the change has no return (no price bridge). Returns the series and the number of borrowed months."""
    if start is None or not chain:
        return h, 0
    parts, until = [], start
    for symbol, own_start in chain:
        g = rets.get(symbol)
        if g is not None:
            e = g.filter((pl.col("_i") <= i - 1) & (pl.col("_i") > i - 1 - max_months) & (pl.col("date") < until))
            if own_start is not None:
                e = e.filter(pl.col("prev_date") >= own_start)
            parts.append(e)
        if own_start is None or own_start >= until:
            break  # a chain only goes back in time
        until = own_start
    borrowed = sum(p.height for p in parts)
    if not borrowed:
        return h, 0
    return pl.concat([h, *[p.select(h.columns) for p in parts]], how="vertical_relaxed").sort("_i"), borrowed


DATE_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
DATE_BR = re.compile(r"\b(\d{1,2})/(\d{1,2})(?:/(\d{4}))?\b")


def event_dates(evidence, entry, exit):
    """Dates written in a correction's evidence text that fall inside its window [entry, exit] (v15). Dates without a year (dd/mm)
    take the year that puts them inside the window; dates outside it (notices before the window) are left out."""
    found = set()
    for y, m, d in DATE_ISO.findall(evidence or ""):
        found.add((int(y), int(m), int(d)))
    for d, m, y in DATE_BR.findall(evidence or ""):
        years = [int(y)] if y else sorted({entry.year, exit.year})
        found |= {(year, int(m), int(d)) for year in years}
    out = set()
    for y, m, d in found:
        try:
            value = date(y, m, d)
        except ValueError:
            continue
        if entry <= value <= exit:
            out.add(value)
    return sorted(out)


def _corrected_momentum(out, h, windows, dates_in_span=False):
    """v12.2 momentum: the provider price ratio times, over the months of [mom_start_date, mom_end_date], (1 + B3) / (1 + provider) for
    each reconstructed month and k for each restricted corrected window wholly inside the span; null when such a window is cut by the
    span or has no k."""
    s, e = out["mom_start_date"], out["mom_end_date"]
    factor, label, excluded = 1.0, None, None
    if h is not None:
        span = h.filter((pl.col("prev_date") >= s) & (pl.col("date") <= e))
        for r in span.filter(pl.col("replaced")).iter_rows(named=True):
            factor *= (1 + r["ret"]) / (1 + r["ret_provider"])
            label = "b3_mensal"
        excluded = span.filter(pl.col("excluded"))
    if windows is not None and excluded is not None and excluded.height:
        for w in windows.iter_rows(named=True):
            if not excluded.filter((pl.col("prev_date") < w["w_exit"]) & (pl.col("date") > w["w_entry"])).height:
                continue
            inside = w["w_entry"] > s and w["w_exit"] <= e
            if not inside and dates_in_span:
                dates = event_dates(w.get("w_evidence"), w["w_entry"], w["w_exit"])
                within = [x for x in dates if s < x <= e]
                if dates and not within:  # every event of the window is outside the span: the price ratio is not touched
                    label = label or "evento_fora_do_periodo"
                    continue
                inside = bool(dates) and len(within) == len(dates)
            if w["w_k"] is None or not inside:
                return {"mom_12_1": None, "mom_adjustment": "restrito"}
            factor *= w["w_k"]
            label = "janela_corrigida"
    if label is None:
        return {"mom_adjustment": None}
    if label == "evento_fora_do_periodo":
        return {"mom_adjustment": label}
    return {"mom_12_1": (1 + out["mom_12_1"]) * factor - 1, "mom_adjustment": label}


def chained_momentum(betas, formation, prices, windows, trades=None, occurrence=False):
    """v15 ``event_corrections.chain_documented_segments`` (B7 of the v15 plan): a momentum left null because its two month-end bars lie in
    adjacent adjustment segments is chained across the break when one documented corrected window of the symbol (not a suspension) covers it:
    its entry bar is in the start segment, its exit bar in the end segment, and it lies inside the span. Then
    mom = P(w_entry) / P(start) x (1 + corrected window return) x P(end) / P(w_exit) - 1 (adjusted closes of the same series), labeled
    segmentos_encadeados. Any other corrected or suspended window overlapping the span leaves the momentum null. ``trades`` and
    ``occurrence`` (v15.5 ``chain_same_bar_rules``): the month-end bars follow ``monthly_prices`` with the B3 trades, and the start bar must
    be on or after the instrument's occurrence start, as in ``_momentum_and_beta``."""
    seg = pl.col("adjustment_segment") if "adjustment_segment" in prices.columns else pl.lit(0)
    daily = prices.filter((pl.col("adjusted_close") > 0) & pl.col("adjusted_close").is_finite()).select(
        "provider_symbol", "date", "adjusted_close", seg.cast(pl.Int64).alias("segment"))
    monthly = monthly_prices(prices, set(formation["provider_symbol"].drop_nulls().to_list()), trades).with_columns(_index("month").alias("_i"))
    todo = (betas.filter(pl.col("mom_12_1").is_null() & pl.col("mom_adjustment").is_null())
            .join(formation.select(KEY + ["provider_symbol"]), on=KEY, how="inner").filter(pl.col("provider_symbol").is_not_null())
            .with_columns(_index("formation_date").alias("_i")))
    if todo.height == 0:
        return betas
    end = monthly.select("provider_symbol", (pl.col("_i") + 1).alias("_i"), pl.col("date").alias("_d_end"), pl.col("adjusted_close").alias("_p_end"),
                         pl.col("segment").alias("_s_end"))
    start = monthly.select("provider_symbol", (pl.col("_i") + 12).alias("_i"), pl.col("date").alias("_d_start"),
                           pl.col("adjusted_close").alias("_p_start"), pl.col("segment").alias("_s_start"))
    todo = todo.join(end, on=["provider_symbol", "_i"], how="inner").join(start, on=["provider_symbol", "_i"], how="inner").filter(
        pl.col("_s_end") == pl.col("_s_start") + 1)
    if occurrence and "occurrence_start" in formation.columns:
        starts = formation.select(KEY + [pl.col("occurrence_start").cast(pl.String).str.to_date(strict=False).alias("_occ")])
        todo = todo.join(starts, on=KEY, how="left").filter(pl.col("_occ").is_null() | (pl.col("_d_start") >= pl.col("_occ")))
    by_symbol = {k[0]: g for k, g in windows.partition_by("provider_symbol", as_dict=True).items()} if windows.height else {}
    bars = {k[0]: g for k, g in daily.partition_by("provider_symbol", as_dict=True).items()}
    found = []
    for r in todo.iter_rows(named=True):
        w = by_symbol.get(r["provider_symbol"])
        if w is None:
            continue
        overlapping = w.filter((pl.col("w_entry") < r["_d_end"]) & (pl.col("w_exit") > r["_d_start"]))
        if overlapping.height != 1:
            continue
        x = overlapping.row(0, named=True)
        if x["w_type"] == "suspend" or x["w_return"] is None or not (r["_d_start"] <= x["w_entry"] and x["w_exit"] <= r["_d_end"]):
            continue
        b = bars.get(r["provider_symbol"])
        at = lambda d: b.filter(pl.col("date") == d)
        pe, px = at(x["w_entry"]), at(x["w_exit"])
        if not pe.height or not px.height or pe["segment"][0] != r["_s_start"] or px["segment"][0] != r["_s_end"]:
            continue
        mom = pe["adjusted_close"][0] / r["_p_start"] * (1 + x["w_return"]) * r["_p_end"] / px["adjusted_close"][0] - 1
        found.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "_mom": mom, "_s": r["_d_start"], "_e": r["_d_end"]})
    if not found:
        return betas
    f = pl.DataFrame(found, schema={"company_id": pl.String, "formation_date": pl.Date, "_mom": pl.Float64, "_s": pl.Date, "_e": pl.Date})
    hit = pl.col("_mom").is_not_null()
    return betas.join(f, on=KEY, how="left").with_columns(
        pl.when(hit).then(pl.col("_mom")).otherwise(pl.col("mom_12_1")).alias("mom_12_1"),
        pl.when(hit).then(pl.col("_s")).otherwise(pl.col("mom_start_date")).alias("mom_start_date"),
        pl.when(hit).then(pl.col("_e")).otherwise(pl.col("mom_end_date")).alias("mom_end_date"),
        pl.when(hit).then(pl.lit("segmentos_encadeados")).otherwise(pl.col("mom_adjustment")).alias("mom_adjustment")).drop("_mom", "_s", "_e")


def market_value(formation, capitalization):
    """me_documental of the company in the formation month (FF3 frozen capitalization, monthly rows) and its date."""
    cap = capitalization.filter(pl.col("finalidade") == "mensal").select(
        "company_id", pl.col("ano_mes").cast(pl.String), pl.col("me_documental").alias("market_value"), pl.col("d").alias("market_value_date"))
    if cap.select("company_id", "ano_mes").is_duplicated().any():
        raise ValueError("Capitalização mensal repetida para a mesma companhia e mês")
    f = formation.select(KEY).with_columns(pl.col("formation_date").dt.strftime("%Y-%m").alias("ano_mes"))
    out = f.join(cap, on=["company_id", "ano_mes"], how="left").drop("ano_mes")
    if out.filter(pl.col("market_value_date") > pl.col("formation_date")).height:
        raise ValueError("Valor de mercado datado depois da formação")
    return out


def factor_adjusted(formation, betas, factors):
    """ret_capm_3m and ret_ff3_3m over the formation window (entry_3m, exit_3m) with the betas known at formation."""
    f = formation.select(KEY + ["entry_3m", "exit_3m", "return_yahoo_adj_3m"]).join(betas, on=KEY, how="left")
    f = factor_span(f, factors, "entry_3m", "exit_3m", "factor_", exact=True).rename(
        {"factor_rf": "factor_rf_3m", "factor_mkt": "factor_mkt_3m", "factor_smb": "factor_smb_3m", "factor_hml": "factor_hml_3m"})
    last = factors["date"].max()
    r = pl.col("return_yahoo_adj_3m")
    f = f.with_columns(
        (r - pl.col("factor_rf_3m") - pl.col("beta_capm") * pl.col("factor_mkt_3m")).alias("ret_capm_3m"),
        (r - pl.col("factor_rf_3m") - (pl.col("beta_ff3_mkt") * pl.col("factor_mkt_3m") + pl.col("beta_ff3_smb") * pl.col("factor_smb_3m")
                                       + pl.col("beta_ff3_hml") * pl.col("factor_hml_3m"))).alias("ret_ff3_3m"),
        pl.when(r.is_null()).then(pl.lit("sem_retorno")).when(pl.col("beta_capm").is_null()).then(pl.lit("sem_beta"))
        .when(pl.col("exit_3m") > last).then(pl.lit("nefin_sem_cobertura")).when(pl.col("factor_mkt_3m").is_null()).then(pl.lit("fator_sem_data"))
        .otherwise(pl.lit("ok")).alias("factor_status_3m"))
    return f.select(KEY + ["ret_capm_3m", "ret_ff3_3m", "factor_rf_3m", "factor_mkt_3m", "factor_smb_3m", "factor_hml_3m", "factor_status_3m"])


EVENT_COLUMNS = ["mom_adjustment", "beta_months_replaced", "beta_months_excluded", "signal_adjusted"]


def add_market_signals(merged, prices, factors, capitalization, options=None, reference=None, successions=None, trades=None):
    """The signals above joined to the formation panel (one row per KEY, nothing else changes). ``reference`` (v12.2): B3 series prices
    for ``options["event_corrections"]``."""
    options = options or {}
    symbols = set(merged["provider_symbol"].drop_nulls().to_list())
    if options.get("signal_successions") and successions is not None:  # v12.4: predecessor bars for the successors' betas
        successions = successions.select("provider_symbol", "predecessor_symbol", pl.col("succession_date").cast(pl.String).str.to_date())
        symbols |= set(successions["predecessor_symbol"].to_list())
    else:
        successions = None
    if options.get("signal_b3_trades") and trades is None:
        raise ValueError("market_signals.signal_b3_trades requer os negócios da B3 (inputs.liquidity_volumes)")
    monthly = monthly_prices(prices, symbols, trades if options.get("signal_b3_trades") else None)
    event = options.get("event_corrections")
    corrections = None
    if event is not None:
        b3 = {s for s in map(b3_symbol, symbols) if s}
        corrections = {"reference": monthly_prices(reference, b3) if reference is not None else None,
                       "windows": correction_windows(merged, event.get("material_log", 0.01), prices if event.get("provider_return_from_series") else None),
                       "divergence": event.get("divergence", 0.05), "known_at_formation": bool(event.get("known_at_formation")),
                       "known_at_rolled_exit": bool(event.get("known_at_rolled_exit")), "event_dates_in_span": bool(event.get("event_dates_in_span"))}
    if options.get("signal_previous_selection_predecessors") and not options.get("signal_previous_selection"):
        raise ValueError("market_signals.signal_previous_selection_predecessors requer signal_previous_selection")
    previous = (previous_selections(merged.select(KEY + ["provider_symbol", "occurrence_start"]), options.get("signal_previous_selection_predecessors"))
                if options.get("signal_previous_selection") else None)
    betas = momentum_and_beta(merged.select(KEY + ["provider_symbol", "occurrence_start"]), monthly, factors,
                              options.get("beta_min_months", 24), options.get("beta_max_months", 60), corrections=corrections, successions=successions,
                              successions_by_date=bool(options.get("signal_successions_by_date")), previous=previous,
                              successions_single_month=bool(options.get("signal_successions_single_month")))
    columns = list(COLUMNS)
    if event is not None and event.get("chain_documented_segments"):  # v15 B7
        same = bool(event.get("chain_same_bar_rules"))
        betas = chained_momentum(betas, merged, prices, corrections["windows"], trades=trades if same and options.get("signal_b3_trades") else None,
                                 occurrence=same)
    if event is not None:
        betas = betas.with_columns((pl.col("mom_adjustment").is_not_null() | (pl.col("beta_months_replaced").fill_null(0) > 0)
                                    | (pl.col("beta_months_excluded").fill_null(0) > 0)).alias("signal_adjusted"))
        columns += EVENT_COLUMNS
    if successions is not None:
        columns += ["beta_months_predecessor"]
    if previous is not None:
        columns += ["beta_months_previous_selection"]
    value = market_value(merged, capitalization)
    adjusted = factor_adjusted(merged, betas, factors)
    signals = betas.join(value, on=KEY, how="left", validate="1:1").join(adjusted, on=KEY, how="left", validate="1:1")
    clash = [c for c in columns if c in merged.columns]
    if clash:
        raise ValueError("Colunas de sinais de mercado já existem no painel de formação: " + ", ".join(clash))
    out = merged.join(signals.select(KEY + columns), on=KEY, how="left", validate="1:1")
    if out.height != merged.height:
        raise ValueError("Sinais de mercado mudaram o número de linhas")
    return out
