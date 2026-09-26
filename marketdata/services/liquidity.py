"""Instrument-occurrence liquidity, with explicit calendar/source coverage.

Never joins instruments or uses dates on/after the information cutoff.
"""
from bisect import bisect_left
from datetime import date, timedelta
import calendar as cal
import numpy as np
import polars as pl


def year_before(day):
    d = date.fromisoformat(str(day))
    return d.replace(year=d.year-1, day=min(d.day, cal.monthrange(d.year-1,d.month)[1])).isoformat()


def passes(row, policy):
    if not row.get("calculable"):
        return False
    return (row["presence"] >= policy.get("minimum_presence", 0)
        and row["coverage_fraction"] >= policy.get("minimum_coverage", 1)
        and row["mean_daily_volume"] >= policy.get("minimum_daily_volume", 0)
        and row["effective_calendar_days"] >= policy.get("minimum_history_days", 365)
        and (policy.get("maximum_no_trade_run") is None or row["max_no_trade_run"] <= policy["maximum_no_trade_run"]))


class LiquidityService:
    def __init__(self, quotes, instruments, sessions, coverage_start, coverage_end, allowed_bdi, market="010"):
        self.instruments = instruments
        if instruments['instrument_id'].n_unique() != instruments.height:
            raise ValueError("Identificador de ocorrência duplicado")
        if sessions.group_by('date').agg(pl.col('source_complete').n_unique().alias('n')).filter(pl.col('n') > 1).height:
            raise ValueError("Cobertura contraditória no calendário")
        self.start, self.end = str(coverage_start), str(coverage_end)
        self.dates = sorted(set(sessions["date"].cast(pl.String)))
        self.covered = np.array([bool(x) for x in sessions.unique("date").sort("date")["source_complete"]])
        if len(self.dates) != len(self.covered):
            raise ValueError("Calendário ambíguo")
        q = quotes.with_columns(pl.col("date").cast(pl.String))
        q = q.filter(pl.col("bdi_code").is_in(allowed_bdi) & (pl.col("market_type_code").cast(pl.String).str.zfill(3) == market))
        # Repeated exports of one source record are idempotent. Distinct source
        # records for the same occurrence/day remain ambiguous, never summed.
        source_key = [c for c in ["instrument_id", "source_sha256", "source_line"] if c in q.columns]
        if len(source_key) == 3:
            q = q.unique()  # Only identical rows; a conflicting repeated key stays ambiguous.
        self.daily = q.group_by("instrument_id", "date").agg(pl.len().alias("records"),
            pl.col("volume").first(), pl.col("trades_count").first(),
            pl.col("volume").is_null().any().alias("null_volume"), pl.col("trades_count").is_null().any().alias("null_trades"))
        self.arrays = {}
        for group in self.daily.partition_by("instrument_id"):
            sid = group["instrument_id"][0]
            v, t = np.zeros(len(self.dates)), np.zeros(len(self.dates))
            bad = ~self.covered.copy()
            for r in group.iter_rows(named=True):
                i = bisect_left(self.dates, r["date"])
                if i == len(self.dates) or self.dates[i] != r["date"]:
                    raise ValueError("Cotação fora do calendário do mercado")
                if r["records"] != 1 or r["null_volume"] or r["null_trades"] or r["volume"] < 0 or r["trades_count"] < 0:
                    bad[i] = True
                else:
                    v[i], t[i] = r["volume"], r["trades_count"]
                    # A valid observed daily record is positive evidence even if
                    # the source's absent-record census could not be certified.
                    bad[i] = False
            self.arrays[sid] = (v, t, bad)

    def measure(self, instrument, cutoff, allow_partial=False):
        start, end = year_before(cutoff), (date.fromisoformat(cutoff)-timedelta(days=1)).isoformat()
        valid_from, valid_to = instrument["valid_from"], instrument["valid_to"]
        known_at_cutoff = valid_from is not None and valid_to is not None and valid_from <= cutoff <= valid_to
        lo, hi = max(start, valid_from or start), min(end, valid_to or end)
        i, j = bisect_left(self.dates, lo), bisect_left(self.dates, (date.fromisoformat(hi)+timedelta(days=1)).isoformat()) if lo <= hi else 0
        n = max(0, j-i)
        complete_calendar = start >= self.start and end <= self.end
        complete_life = valid_from is not None and valid_from <= start and valid_to is not None and valid_to >= cutoff
        arrays = self.arrays.get(instrument["instrument_id"])
        if arrays is None:
            arrays = (np.zeros(len(self.dates)), np.zeros(len(self.dates)), ~self.covered.copy())
        v, t, bad = (x[i:j] for x in arrays)
        covered = int((~bad).sum())
        comparable = known_at_cutoff and complete_calendar and (complete_life or allow_partial) and n > 0 and covered == n and instrument.get("association_status") == "validated"
        trade = (t > 0) & ~bad
        zero = (~trade) & ~bad
        edges = np.flatnonzero(np.r_[False, zero, False][1:] != np.r_[False, zero, False][:-1])
        max_run = int(max(edges[1::2]-edges[::2], default=0)) if not bad.any() else None
        hits = np.flatnonzero(trade)
        reasons = []
        if not known_at_cutoff: reasons.append("not_known_valid_at_cutoff")
        if not complete_calendar: reasons.append("calendar_or_source_window_incomplete")
        if not complete_life: reasons.append("partial_known_instrument_history")
        if instrument.get("association_status") != "validated": reasons.append("uncertain_association")
        if covered != n: reasons.append("missing_source_or_ambiguous_daily_records")
        return {"instrument_id": instrument["instrument_id"], "company_id": instrument["company_id"], "ticker": instrument["ticker"], "isin": instrument["isin"],
            "cutoff": cutoff, "window_start": start, "window_end": end, "effective_start": self.dates[i] if n else None,
            "effective_end": self.dates[j-1] if n else None, "effective_calendar_days": (date.fromisoformat(hi)-date.fromisoformat(lo)).days+1 if n else 0,
            "expected_sessions": n if complete_calendar and (complete_life or allow_partial) else None,
            "sessions_in_observed_intersection": n, "covered_sessions": covered, "traded_sessions": int(trade.sum()),
            "coverage_fraction": covered/n if n and complete_calendar and (complete_life or allow_partial) else None,
            "presence": float(trade.sum()/n) if comparable else None,
            "total_volume": float(v.sum()) if comparable else None, "mean_daily_volume": float(v.mean()) if comparable else None,
            "median_daily_volume": float(np.median(v)) if comparable else None, "total_trades": int(t.sum()) if comparable else None,
            "mean_daily_trades": float(t.mean()) if comparable else None, "max_no_trade_run": max_run if comparable else None,
            "sessions_since_last_trade": int(n-1-hits[-1]) if comparable and len(hits) else None,
            "calculable": comparable, "full_history": complete_life, "status": "complete" if comparable and complete_life else "partial_or_unavailable",
            "reasons": reasons, "calendar_basis": "exchange_market_sessions_not_single_security"}

    def daily_status(self, instrument):
        """Evidence states before any research filter, including legitimate zeros."""
        v,t,bad=self.arrays.get(instrument['instrument_id'],(np.zeros(len(self.dates)),np.zeros(len(self.dates)),~self.covered.copy()))
        dates=np.array(self.dates)
        inside=(dates>=(instrument.get('valid_from') or '9999')) & (dates<=(instrument.get('valid_to') or '0000'))
        known=inside & ~bad & (instrument.get('association_status')=='validated')
        status=np.where(~inside,'outside_known_interval',np.where(~known,'source_or_association_or_grain_unknown',np.where(t>0,'traded','no_trade_source_covered')))
        frame=pl.DataFrame(dict(date=self.dates,status=status.tolist(),volume=v,trades_count=t,known=known))
        return frame.with_columns(pl.lit(instrument['instrument_id']).alias('instrument_id'),pl.lit(instrument['company_id']).alias('company_id'),
            pl.when(pl.col('known')).then('volume').otherwise(None).alias('volume'),
            pl.when(pl.col('known')).then('trades_count').otherwise(None).alias('trades_count')).drop('known')

    def select(self, observations, policy, allow_partial=False):
        for field in ('minimum_presence','minimum_coverage'):
            if not 0 <= policy.get(field,0) <= 1:raise ValueError('Percentual fora de [0,1]')
        if policy.get('minimum_daily_volume',0)<0 or policy.get('minimum_history_days',365)<1:
            raise ValueError('Limite de volume/histórico inválido')
        if policy.get('maximum_no_trade_run') is not None and policy['maximum_no_trade_run']<0:
            raise ValueError('Sequência sem negociação inválida')
        by_company = {}
        for r in self.instruments.to_dicts(): by_company.setdefault(r["company_id"], []).append(r)
        candidates, choices = [], []
        cache = {}
        for o in observations.to_dicts():
            cutoff = o["knowledge_date"]
            rows = []
            for inst in by_company.get(o["company_id"], []):
                if not cutoff: continue
                # Export rejected intervals as well; no extrapolation beyond validity.
                key = (inst["instrument_id"], cutoff, allow_partial)
                if key not in cache: cache[key] = self.measure(inst, cutoff, allow_partial)
                row = cache[key] | {"reference_date": o["reference_date"]}
                row["passes_policy"] = passes(row, policy)
                rows.append(row)
            candidates.extend(rows)
            eligible = [r for r in rows if r["passes_policy"]]
            eligible.sort(key=lambda r: (-r["total_volume"], -r["total_trades"], -r["traded_sessions"], r["instrument_id"]))
            winner = eligible[0] if eligible else None
            choices.append({"company_id": o["company_id"], "reference_date": o["reference_date"], "knowledge_date": cutoff,
                "instrument_id": winner["instrument_id"] if winner else None, "ticker": winner["ticker"] if winner else None,
                "isin": winner["isin"] if winner else None, "status": "selected" if winner else "unavailable",
                "reason": "volume_then_trades_then_presence_then_stable_id" if winner else "no_comparable_candidate_passing_policy",
                "calculable_candidates": sum(r["calculable"] for r in rows), "candidate_count": len(rows)})
        return pl.DataFrame(candidates, infer_schema_length=None), pl.DataFrame(choices, infer_schema_length=None)
