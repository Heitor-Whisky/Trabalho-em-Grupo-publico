"""Daily total-return series from B3 COTAHIST bars and B3 corporate events.

Cash events (B3 GetListedCashDividends): the value is per ``quotedPerShares`` shares and
unadjusted (B3's closing price before the ex date equals the raw COTAHIST close), so the
cash per share is valueCash / quotedPerShares. Stock events (B3 GetListedSupplementCompany,
bound by ISIN): DESDOBRAMENTO and BONIFICACAO multiply the share count by 1 + factor/100,
GRUPAMENTO by factor; events with the same last "com" date compound. A bonus, split or reverse
split delivering another security (assetIssued different from the event's ISIN) has no ratio in
this series either. Any other stock label
(spin-off with capital reduction, capital restitution in shares, merger, redemption) has no
share ratio usable on this series alone: it opens a new adjustment segment, and a return
whose ends fall in different segments is unavailable.

An event applies to the first bar after its last "com" date. Daily gross return, the same
convention as Yahoo's adjusted close:

    g_k = P_k * ratio_k / (P_{k-1} - D_k)

with P the unadjusted close per share, D_k the cash per old share and ratio_k the new shares
per old share of the events whose last "com" date is in [d_{k-1}, d_k).

Optional ``cash_formula="canonical"`` (decision of 08/12/2026, second stress battery B4), the textbook
total return with the cash received on the ex day:

    g_k = (P_k * ratio_k + D_k) / P_{k-1}

The default (``"reinvest"``) keeps the formula above, which reinvests the cash at the ex-day close and
overstates the return of a large distribution (SYNE3 2021-09: 48.9% instead of 32.6%). Both formulas break
the series where the cash is not below the previous close. When a bar (after days
without trades) carries both a share-ratio event and a cash event with a later "com" date, that
cash was declared per new share and is converted to old shares by the ratio. The adjusted close is
anchored backwards: the last bar of each segment equals its unadjusted close.

B3 does not record every stock event. Optional rules use COTAHIST itself (bars with
``dist_number``, ``share_spec`` and ``source_ticker``): a bar where the distribution number
changes and the ex marker (ESPECI token E + letters) shows a bonus (B) or reverse split (G)
with no recorded share-ratio event bound to it (the B or G mark may appear on that bar or on
the next one), or a spin-off (C) or subscription (S), opens a new segment, and so does a cash ex
mark (D, J or R) with no cash event bound to the bar (an unrecorded distribution: its amount is
unknown, not zero); so does the first bar of a new ticker in a lineage whose |log gross return|
exceeds a threshold (a share exchange, not a rename).

B3 keeps the ex letters on the paper for some days after the ex day. With ``carried_marks`` (24/12/2026), on a bar
with a recorded event, letters equal to those of the bar before are the ones of the earlier event, and the change of
the number, when it rises by exactly one, is the recorded one: the cash letters do not break the series on a bar with a recorded share-ratio event,
nor the spin-off or subscription letters on a bar with a recorded cash or share-ratio event. Without it (default,
v17), a bonus a few days after a dividend read as an unrecorded distribution, and a dividend a few days after a
spin-off as another spin-off.
"""
import polars as pl

CASH_ACTIONS = ("DIVIDENDO", "JRS CAP PROPRIO", "RENDIMENTO", "REST CAP DIN")
SHARE_RATIO = {"DESDOBRAMENTO": "one_plus_percent", "BONIFICACAO": "one_plus_percent", "GRUPAMENTO": "factor"}
CASH_FIELDS = ["typeStock", "corporateAction", "lastDatePriorEx", "valueCash", "quotedPerShares", "dateApproval"]
REPEAT_KEY = ["company_id"] + CASH_FIELDS
REPEAT_UNREAD = ("pendente", "yahoo_uma")  # count once and wait for the notice to be read
CASH_ACT = ["code", "typeStock", "corporateAction", "lastDatePriorEx", "dateApproval"]
STOCK_FIELDS = ["isinCode", "label", "factor", "lastDatePrior", "approvedOn", "assetIssued"]
STOCK_ACT = ["code", "isinCode", "label", "lastDatePrior", "approvedOn"]
RATIO_MARKS, BREAK_MARKS = "BG", "CS"
BREAK_REASONS = ("recorded_event_without_ratio", "cash_not_below_previous_close", "unrecorded_stock_event", "spinoff_or_subscription",
                 "lineage_exchange", "unrecorded_cash_event")
CASH_MARKS = "DJR"
CASH_FORMULAS = ("reinvest", "canonical")


def _number(column):
    return pl.col(column).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)


def _date(column):
    return pl.col(column).str.to_date("%d/%m/%Y", strict=False)


def union_records(*collections, act=CASH_ACT):
    """Several B3 collections of one kind as one, oldest first. An act (``act``: CASH_ACT or STOCK_ACT) is read whole from the newest collection
    that has it, with its repeats and its revised value; an older collection only supplies the acts the newer ones lost. A plain concatenation
    would turn every shared record into a repeat, and a revised value into a second payment."""
    out = collections[-1]
    for older in reversed(collections[:-1]):
        out = pl.concat([out, older.join(out.select(act).unique(), on=act, how="anti", nulls_equal=True)], how="diagonal_relaxed")
    return out


def fewer_records(*collections, act=CASH_ACT):
    """The acts ``union_records`` reads from a collection that has fewer records of them than an older one: an installment may have been lost."""
    counts = [c.group_by(act).len() for c in collections]
    pairs = [new.join(old, on=act, nulls_equal=True, suffix="_before") for i, new in enumerate(counts) for old in counts[:i]]
    return pl.concat([p.filter(pl.col("len") < pl.col("len_before")) for p in pairs]).unique(act).sort(act) if pairs else counts[0].clear()


def cash_events(records, installments=None):
    """One row per distinct cash event: company_id, share_type, action, com_date,
    value_per_share; exact repeats in the source are counted, not added.

    ``installments`` (decision of 23/12/2026): B3 writes a distribution paid in two equal installments as two identical records. The table
    (versionado/live/parcelas_b3/parcelas_iguais.csv: ``REPEAT_KEY``, ``n``, ``conta``, ``prova``) says how many times each repeated record
    counts, proven by a document or by Yahoo's adjustment; ``value_per_share`` is then the sum. A repeat the table does not decide
    (``prova`` pendente or yahoo_uma, absent, or repeated a different number of times) counts once and has ``repeat_pending`` true, to be read."""
    raw = pl.DataFrame(records, infer_schema_length=None)
    if installments is not None and "code" in raw.columns:
        # B3 answers with the same list under each code of a company that changed ticker: a repeat is one inside the same code
        raw = raw.with_columns(pl.int_range(pl.len()).over(["code"] + REPEAT_KEY).alias("_time")).unique(REPEAT_KEY + ["_time"], maintain_order=True)
    raw = raw.select(REPEAT_KEY)
    unknown = sorted(set(raw["corporateAction"].unique().to_list()) - set(CASH_ACTIONS))
    if unknown:
        raise ValueError("Unknown cash action: " + ", ".join(map(str, unknown)))
    events = raw.group_by(["company_id"] + CASH_FIELDS).agg(pl.len().alias("source_repeats"))
    events = events.with_columns(
        pl.col("typeStock").alias("share_type"), pl.col("corporateAction").alias("action"), _date("lastDatePriorEx").alias("com_date"),
        _date("dateApproval").alias("approved_on"), pl.col("quotedPerShares").cast(pl.Int64).alias("quoted_per_shares"),
        (_number("valueCash") / pl.col("quotedPerShares").cast(pl.Float64)).alias("value_per_share"))
    if events["com_date"].null_count():
        raise ValueError("Cash event without a last com date")
    columns = ["company_id", "share_type", "action", "com_date", "approved_on", "value_per_share", "quoted_per_shares", "source_repeats"]
    if installments is not None:
        table = installments.select(REPEAT_KEY + [pl.col("n").cast(pl.Int64), pl.col("conta").cast(pl.Int64), "prova"])
        if table.filter(~pl.col("conta").is_between(1, pl.col("n"))).height:
            raise ValueError("Installment count outside 1..n")
        events = events.join(table, on=REPEAT_KEY, how="left", validate="m:1", nulls_equal=True)
        decided = (pl.col("n") == pl.col("source_repeats")).fill_null(False) & (~pl.col("prova").is_in(REPEAT_UNREAD)).fill_null(False)
        events = events.with_columns(pl.when(decided).then(pl.col("conta")).otherwise(1).alias("counted"),
                                     ((pl.col("source_repeats") > 1) & ~decided).alias("repeat_pending"))
        events = events.with_columns(pl.col("value_per_share") * pl.col("counted"))
        columns += ["counted", "repeat_pending"]
    return events.select(columns).sort("company_id", "share_type", "com_date", "action", "value_per_share")


def stock_events(records):
    """One row per distinct stock event: isin, label, factor, com_date, share_ratio (new
    shares per old share; null for labels without a usable ratio, which break the series)."""
    raw = pl.DataFrame(records, infer_schema_length=None).select(["company_id"] + STOCK_FIELDS)
    events = raw.group_by(["company_id"] + STOCK_FIELDS).agg(pl.len().alias("source_repeats")).with_columns(
        pl.col("isinCode").alias("isin"), _number("factor").alias("factor_value"), _date("lastDatePrior").alias("com_date"),
        _date("approvedOn").alias("approved_on"))
    if events["com_date"].null_count():
        raise ValueError("Stock event without a last com date")
    rule = pl.col("label").replace_strict(SHARE_RATIO, default=None, return_dtype=pl.String)
    other_security = pl.col("assetIssued").fill_null("").ne("") & pl.col("assetIssued").ne(pl.col("isinCode"))
    events = events.with_columns(
        pl.when(other_security).then(None)
        .when(rule == "one_plus_percent").then(1 + pl.col("factor_value") / 100)
        .when(rule == "factor").then(pl.col("factor_value")).cast(pl.Float64).alias("share_ratio"))
    events = events.with_columns(pl.col("share_ratio").is_null().alias("breaks_series"))
    if events.filter(~pl.col("breaks_series") & ~(pl.col("share_ratio") > 0)).height:
        raise ValueError("Stock event with a non-positive share ratio")
    return events.select("company_id", "isin", "label", "factor_value", "com_date", "approved_on", pl.col("assetIssued").alias("asset_issued"),
                         "share_ratio", "breaks_series", "source_repeats").sort("company_id", "isin", "com_date", "label")


def bind_events(bars, cash, stock):
    """Events applied to each bar: cash by company and share type, stock by ISIN of the bar.
    ``bars``: provider_symbol, date, close, company_id, share_type, isin. Returns one row per
    (symbol, bar, event) with the bar index; events before the first bar or after the last
    bar of a symbol do not apply."""
    b = bars.sort("provider_symbol", "date").with_columns(pl.int_range(pl.len()).over("provider_symbol").alias("bar"))
    keys = b.select("provider_symbol", "company_id", "share_type").unique()
    isins = b.select("provider_symbol", "isin").unique()
    c = keys.join(cash, on=["company_id", "share_type"], how="inner").select(
        "provider_symbol", "com_date", pl.lit("cash").alias("kind"), pl.col("action").alias("label"),
        pl.col("value_per_share"), pl.lit(None, pl.Float64).alias("share_ratio"), pl.lit(False).alias("breaks_series"))
    s = isins.join(stock.drop("company_id"), on="isin", how="inner").select(
        "provider_symbol", "com_date", pl.lit("stock").alias("kind"), "label",
        pl.lit(None, pl.Float64).alias("value_per_share"), "share_ratio", "breaks_series").unique()
    events = pl.concat([c, s]).with_columns((pl.col("com_date") + pl.duration(days=1)).alias("_after")).sort("_after")
    target = b.select("provider_symbol", "date", "bar").sort("date")
    bound = events.join_asof(target, left_on="_after", right_on="date", by="provider_symbol", strategy="forward").drop("_after")
    return bound.filter(pl.col("bar").is_not_null() & (pl.col("bar") > 0)).sort("provider_symbol", "bar", "kind", "label")


def ex_marks(share_spec):
    """Letters of the COTAHIST ex marker in the share specification ("ON EDJ NM" -> "DJ")."""
    return (share_spec.str.split(" ").list.eval(pl.element().filter(pl.element().str.contains(r"^\*?E[DJRBGSCX]+$"))
                                                .str.replace(r"^\*", "").str.slice(1)).list.join(""))


def gross_return(previous, cash_formula="reinvest"):
    """Daily gross return of a bar from its close, share_ratio and cash_per_share and the previous close (module docstring)."""
    if cash_formula not in CASH_FORMULAS:
        raise ValueError(f"cash_formula desconhecida: {cash_formula}")
    if cash_formula == "reinvest":
        return pl.col("close") * pl.col("share_ratio") / (previous - pl.col("cash_per_share"))
    return (pl.col("close") * pl.col("share_ratio") + pl.col("cash_per_share")) / previous


def total_return(bars, cash, stock, marker_breaks=False, junction_break_log=None, cash_formula="reinvest", carried_marks=False):
    """Adjusted close per bar (see module docstring) with the cash per share, share ratio,
    adjustment segment and break reason at each bar; also returns the bound events.
    ``cash_formula``: ``"reinvest"`` (default, v17) or ``"canonical"``; ``carried_marks``: see the module docstring."""
    if cash_formula not in CASH_FORMULAS:
        raise ValueError(f"cash_formula desconhecida: {cash_formula}")
    bound = bind_events(bars, cash, stock).with_row_index("_event")
    # Cash declared after a share-ratio event bound to the same bar is per new share: convert to old shares.
    ratios = bound.filter((pl.col("kind") == "stock") & ~pl.col("breaks_series")).select(
        "provider_symbol", "bar", pl.col("com_date").alias("_ratio_com"), pl.col("share_ratio").alias("_ratio"))
    scale = (bound.filter(pl.col("kind") == "cash").select("_event", "provider_symbol", "bar", "com_date")
             .join(ratios, on=["provider_symbol", "bar"], how="inner").filter(pl.col("_ratio_com") < pl.col("com_date"))
             .group_by("_event").agg(pl.col("_ratio").product().alias("cash_scale")))
    bound = (bound.join(scale, on="_event", how="left").sort("_event")
             .with_columns(pl.when(pl.col("kind") == "cash").then(pl.col("value_per_share") * pl.col("cash_scale").fill_null(1.0))
                           .alias("value_per_old_share")).drop("_event"))
    per_bar = bound.group_by("provider_symbol", "bar").agg(
        # sorted: the parallel sum of the same payments in another order changed the last digit from one run to the next
        pl.col("value_per_old_share").filter(pl.col("kind") == "cash").sort().sum().alias("cash_per_share"),
        pl.col("share_ratio").filter(pl.col("kind") == "stock").product().alias("share_ratio"),
        pl.col("breaks_series").any().alias("event_break"),
        ((pl.col("kind") == "stock") & ~pl.col("breaks_series")).any().alias("ratio_event"),
        (pl.col("kind") == "cash").any().alias("cash_event"),
        pl.col("label").unique().sort().str.join("+").alias("events"))
    b = (bars.sort("provider_symbol", "date").with_columns(pl.int_range(pl.len()).over("provider_symbol").alias("bar"))
         .join(per_bar, on=["provider_symbol", "bar"], how="left").sort("provider_symbol", "date")
         .with_columns(pl.col("cash_per_share").fill_null(0.0), pl.col("share_ratio").fill_null(1.0), pl.col("event_break").fill_null(False),
                       pl.col("ratio_event").fill_null(False), pl.col("cash_event").fill_null(False))
         .with_columns(pl.col("close").shift(1).over("provider_symbol").alias("_previous")))
    denominator = pl.col("_previous") - pl.col("cash_per_share")
    gross = gross_return(pl.col("_previous"), cash_formula)
    reason = (pl.when(pl.col("event_break")).then(pl.lit(BREAK_REASONS[0]))
              .when((pl.col("bar") > 0) & ~(denominator > 0)).then(pl.lit(BREAK_REASONS[1])))
    if marker_breaks or junction_break_log is not None:
        same = (pl.col("source_ticker") == pl.col("source_ticker").shift(1).over("provider_symbol")).fill_null(False)
        b = b.with_columns(ex_marks(pl.col("share_spec")).alias("ex_marks"),
                           (same & (pl.col("dist_number") != pl.col("dist_number").shift(1).over("provider_symbol"))).fill_null(False).alias("distribution_changed"))
        if marker_breaks:
            # The B or G mark sometimes appears only on the bar after the distribution change.
            later = (same.shift(-1).over("provider_symbol").fill_null(False) & ~pl.col("distribution_changed").shift(-1).over("provider_symbol").fill_null(True))
            b = b.with_columns(pl.when(later).then(pl.col("ex_marks").shift(-1).over("provider_symbol")).otherwise(pl.lit("")).alias("_next_marks"))
            ratio_mark = (pl.col("ex_marks") + pl.col("_next_marks")).str.contains(f"[{RATIO_MARKS}]")

            def carried(marks, event):
                """The letters among ``marks`` are those of the bar before, and ``event`` explains the change of the number, which rises by one:
                a larger rise hides an event that is not recorded."""
                letters, number = pl.col("ex_marks").str.replace_all(f"[^{marks}]", ""), pl.col("dist_number").cast(pl.Int64, strict=False)
                before = lambda e: e.shift(1).over("provider_symbol")
                return (pl.lit(carried_marks) & event & (letters == before(letters)) & (number - before(number) == 1)).fill_null(False)

            old_cash = carried(CASH_MARKS, pl.col("ratio_event"))
            old_break = carried(BREAK_MARKS, pl.col("cash_event") | pl.col("ratio_event"))
            reason = (reason.when(pl.col("distribution_changed") & ratio_mark & ~pl.col("ratio_event"))
                      .then(pl.lit(BREAK_REASONS[2]))
                      .when(pl.col("distribution_changed") & pl.col("ex_marks").str.contains(f"[{BREAK_MARKS}]") & ~old_break).then(pl.lit(BREAK_REASONS[3]))
                      .when(pl.col("distribution_changed") & pl.col("ex_marks").str.contains(f"[{CASH_MARKS}]") & ~pl.col("cash_event") & ~old_cash)
                      .then(pl.lit(BREAK_REASONS[5])))
        if junction_break_log is not None:
            jump = gross.log().abs()
            reason = reason.when((pl.col("bar") > 0) & ~same & (jump > junction_break_log)).then(pl.lit(BREAK_REASONS[4]))
    b = b.with_columns(reason.alias("break_reason")).with_columns(pl.col("break_reason").is_not_null().alias("break_here")).with_columns(
        pl.col("break_here").cast(pl.Int64).cum_sum().over("provider_symbol").alias("adjustment_segment"),
        pl.when((pl.col("bar") == 0) | pl.col("break_here")).then(0.0)
        .otherwise(gross.log()).alias("_log"))
    b = b.with_columns(pl.col("_log").cum_sum().over("provider_symbol", "adjustment_segment").alias("_cum"))
    segment = ["provider_symbol", "adjustment_segment"]
    b = b.with_columns((pl.col("close").last().over(segment) * (pl.col("_cum") - pl.col("_cum").last().over(segment)).exp()).alias("adjusted_close"))
    return b.drop("_previous", "_log", "_cum", "break_here", "_next_marks", strict=False), bound


def fill_calendar(series, calendar, carry=("close", "adjusted_close", "adjustment_segment", "price_source"), outside="error"):
    """Bars on every calendar day between each symbol's first and last bar: days without a
    bar repeat the previous ``carry`` columns with volume 0 (as provider series do); other
    columns stay null on those days and ``observed_bar`` is false. Bars on days outside the
    calendar raise, or with ``outside="drop"`` are dropped (their events are already in the
    adjusted closes of the following bars)."""
    days = calendar.select(pl.col("date")).sort("date")
    # The span starts at the first bar on the calendar (nothing earlier to carry) and ends at the last bar.
    first = series.join(days, on="date", how="semi").group_by("provider_symbol").agg(pl.col("date").min().alias("_first"))
    span = series.group_by("provider_symbol").agg(pl.col("date").max().alias("_last")).join(first, on="provider_symbol", how="inner")
    grid = span.join(days, how="cross").filter(pl.col("date").is_between(pl.col("_first"), pl.col("_last"))).select("provider_symbol", "date")
    extra = series.join(grid, on=["provider_symbol", "date"], how="anti")
    if extra.height and outside != "drop":
        raise ValueError(f"{extra.height} bars outside the market calendar")
    filled = grid.join(series, on=["provider_symbol", "date"], how="left").sort("provider_symbol", "date")
    filled = filled.with_columns(pl.col("close").is_not_null().alias("observed_bar"))
    return filled.with_columns(
        pl.when(pl.col("observed_bar")).then(pl.col("volume")).otherwise(0).alias("volume"),
        *[pl.col(c).forward_fill().over("provider_symbol") for c in carry if c in series.columns])
