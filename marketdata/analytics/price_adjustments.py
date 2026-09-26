"""Backward ex-date adjustments, preserving original prices and event provenance.

Cash adjustment is a gross ex-theoretical price series, not a reinvested wealth
index. Coverage is explicitly limited to the registered events.
"""

from datetime import date
import json
import math
import numpy as np
import polars as pl

BASES = {
    "raw_unadjusted": "Original B3 (sem ajuste)",
    "split_adjusted": "Ajustado por desdobramentos, grupamentos e bonificações",
    "cash_adjusted": "Ajustado também por dividendos e JCP brutos",
}


def adjust_prices(prices: pl.DataFrame, events: pl.DataFrame, basis: str,
                  anchor: str | None = None) -> pl.DataFrame:
    """Use events with price_date < ex_date <= anchor, matched by security ID.

    No row-by-row Python price loop. Events on a date are combined before a
    reverse cumulative product. Cash amounts are per OLD share, gross BRL.
    Unsupported events and ambiguous identities fail closed.
    """
    if basis not in BASES:
        raise ValueError("Base de preço inválida")
    if prices.is_empty():
        return prices
    if basis == "raw_unadjusted":
        return prices.with_columns(pl.lit(basis).alias("price_basis"))
    if "security_id" not in prices or prices["security_id"].null_count():
        raise ValueError("Ajuste exige security_id identificado em todas as cotações")
    anchor = str(anchor or prices["date"].max())
    date.fromisoformat(anchor)
    outputs = []
    for group in prices.partition_by("security_id"):
        group = group.sort("date")
        if "currency" in group and group.filter(~pl.col("currency").is_in(["R$", "BRL"]) | pl.col("currency").is_null()).height:
            raise ValueError("Ajuste disponível apenas para cotações em reais")
        sid = group["security_id"][0]
        dates = np.array(group["date"].cast(pl.String).to_list())
        if dates[-1] > anchor or len(set(dates)) != len(dates):
            raise ValueError("Datas duplicadas ou posteriores à data-base do ajuste")
        selected = events.filter(
            (pl.col("security_id") == sid) &
            (pl.col("ex_date") > dates[0]) & (pl.col("ex_date") <= anchor)
        ) if not events.is_empty() else events
        factors = np.ones(len(group) + 1)
        share_factors = np.ones(len(group) + 1)
        refs = []
        seen = set()
        by_date = {}
        for event in selected.to_dicts():
            if not event.get("source_reference"):
                raise ValueError("Evento sem referência documental; ajuste bloqueado")
            key = (event["ex_date"], event["event_type"], event.get("payment_date"))
            if key in seen:
                raise ValueError("Eventos duplicados/ambíguos; reconcilie a fonte antes do ajuste")
            seen.add(key)
            by_date.setdefault(event["ex_date"], []).append(event)
        quote_factors = group["quote_factor"].to_numpy() if "quote_factor" in group else np.ones(len(group))
        if not np.isfinite(quote_factors).all() or (quote_factors <= 0).any():
            raise ValueError("Fator de cotação inválido; ajuste exige preço por ação")
        closes = group["close_raw"].to_numpy() / quote_factors
        for ex_date, daily_events in sorted(by_date.items()):
            if sum(e["event_type"] in {"SPLIT", "REVERSE_SPLIT", "BONUS"} for e in daily_events) > 1:
                raise ValueError("Múltiplos eventos de ações na mesma data exigem fator combinado reconciliado")
            ratio, cash = 1.0, 0.0
            for event in daily_events:
                kind = event["event_type"]
                if kind in {"SPLIT", "REVERSE_SPLIT", "BONUS"}:
                    value = event.get("adjustment_factor")
                    if value is None or not math.isfinite(value) or value <= 0:
                        raise ValueError("Fator de ações inválido")
                    ratio *= value
                elif kind in {"DIVIDEND", "JCP"}:
                    if basis == "split_adjusted":
                        continue
                    value = event.get("cash_value")
                    if value is None or not math.isfinite(value) or value < 0:
                        raise ValueError("Provento bruto inválido")
                    cash += value
                else:
                    raise ValueError(f"Evento {kind} exige metodologia específica; ajuste bloqueado")
                refs.append({k: event.get(k) for k in (
                    "ex_date", "event_type", "cash_value", "adjustment_factor",
                    "payment_date", "source", "source_reference")})
            idx = int(np.searchsorted(dates, ex_date, side="left"))
            close = closes[idx - 1]
            if cash and (date.fromisoformat(ex_date) - date.fromisoformat(str(dates[idx - 1]))).days > 7:
                raise ValueError("Cotação anterior muito distante da data-ex; falta histórico para ajustar")
            for event in daily_events:
                if cash and event.get("record_date") and event["record_date"] != dates[idx - 1]:
                    raise ValueError("Falta cotação da data com direito ao provento")
            if cash and (not math.isfinite(close) or close <= cash):
                raise ValueError("Fechamento anterior insuficiente para ajustar o provento")
            factor = (1 - cash / close) / ratio if cash else 1 / ratio
            factors[idx] *= factor
            share_factors[idx] *= ratio
        cumulative = np.cumprod(factors[::-1])[::-1][1:]
        quantities = np.cumprod(share_factors[::-1])[::-1][1:]
        if not np.isfinite(cumulative).all() or (cumulative <= 0).any() or not np.isfinite(quantities).all():
            raise ValueError("Fatores acumulados fora da faixa numérica válida")
        exprs = [
            pl.Series("adjustment_factor", cumulative / quote_factors),
            pl.Series("share_adjustment_factor", quantities),
            pl.lit(anchor).alias("adjustment_anchor"),
            pl.lit(basis).alias("price_basis"),
            pl.lit("BRL_per_share").alias("adjusted_price_unit"),
            pl.lit("registered_events_only" if refs else "no_registered_events").alias("adjustment_coverage"),
            pl.lit(len(refs)).alias("adjustment_event_count"),
            pl.lit(json.dumps(refs, ensure_ascii=False)).alias("adjustment_sources"),
        ]
        group = group.with_columns(exprs)
        group = group.with_columns([
            (pl.col(c) * pl.col("adjustment_factor") if refs else pl.lit(None, dtype=pl.Float64)).alias(
                "close_adjusted" if c == "close_raw" else c + "_adjusted")
            for c in ["open", "high", "low", "close_raw"] if c in group
        ])
        if "quantity" in group:
            group = group.with_columns(
                (pl.col("quantity") * pl.col("share_adjustment_factor") if refs else pl.lit(None, dtype=pl.Float64)).alias("quantity_adjusted"))
        if not refs:
            group = group.with_columns(pl.lit(None, dtype=pl.Float64).alias("adjustment_factor"),
                                       pl.lit(None, dtype=pl.Float64).alias("share_adjustment_factor"))
        outputs.append(group)
    return pl.concat(outputs, how="diagonal_relaxed").sort(["ticker", "date"])
