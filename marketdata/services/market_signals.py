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
"""
import numpy as np
import polars as pl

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


def monthly_prices(prices, symbols):
    """Last traded bar of each calendar month per symbol: provider_symbol, month (first day), date, adjusted_close, segment."""
    p = prices.filter(pl.col("provider_symbol").is_in(sorted(symbols)) & (pl.col("volume") > 0) & pl.col("adjusted_close").is_not_null()
                      & (pl.col("adjusted_close") > 0))
    seg = pl.col("adjustment_segment") if "adjustment_segment" in p.columns else pl.lit(0)
    p = p.select("provider_symbol", "date", "adjusted_close", seg.cast(pl.Int64).alias("segment"))
    return (p.with_columns(pl.col("date").dt.truncate("1mo").alias("month")).sort("provider_symbol", "date")
            .group_by("provider_symbol", "month", maintain_order=True).last())


def _index(column):
    return pl.col(column).dt.year() * 12 + pl.col(column).dt.month() - 1


def momentum_and_beta(formation, monthly, factors, min_months=24, max_months=60):
    """mom_12_1 and the betas of each (company, formation date) on its selected symbol (formation month m; prices up to m-1)."""
    m = monthly.with_columns(_index("month").alias("_i"))
    r = (m.sort("provider_symbol", "month").with_columns(
            *[pl.col(c).shift(1).over("provider_symbol").alias("prev_" + c) for c in ["date", "adjusted_close", "segment", "_i"]])
         .filter((pl.col("prev__i") == pl.col("_i") - 1) & (pl.col("prev_segment") == pl.col("segment")))
         .with_columns((pl.col("adjusted_close") / pl.col("prev_adjusted_close") - 1).alias("ret")))
    r = factor_span(r, factors, "prev_date", "date", "f_", exact=False).drop_nulls(["ret", "f_rf", "f_mkt", "f_smb", "f_hml"])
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
        h = rets.get(symbol)
        if h is not None:
            h = h.filter((pl.col("_i") <= i - 1) & (pl.col("_i") > i - 1 - max_months))
            if start is not None:
                h = h.filter(pl.col("prev_date") >= start)
            out["beta_months"] = h.height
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
    return pl.DataFrame(rows, schema=schema)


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


def add_market_signals(merged, prices, factors, capitalization, options=None):
    """The signals above joined to the formation panel (one row per KEY, nothing else changes)."""
    options = options or {}
    symbols = set(merged["provider_symbol"].drop_nulls().to_list())
    monthly = monthly_prices(prices, symbols)
    betas = momentum_and_beta(merged.select(KEY + ["provider_symbol", "occurrence_start"]), monthly, factors,
                              options.get("beta_min_months", 24), options.get("beta_max_months", 60))
    value = market_value(merged, capitalization)
    adjusted = factor_adjusted(merged, betas, factors)
    signals = betas.join(value, on=KEY, how="left", validate="1:1").join(adjusted, on=KEY, how="left", validate="1:1")
    clash = [c for c in COLUMNS if c in merged.columns]
    if clash:
        raise ValueError("Colunas de sinais de mercado já existem no painel de formação: " + ", ".join(clash))
    out = merged.join(signals.select(KEY + COLUMNS), on=KEY, how="left", validate="1:1")
    if out.height != merged.height:
        raise ValueError("Sinais de mercado mudaram o número de linhas")
    return out
