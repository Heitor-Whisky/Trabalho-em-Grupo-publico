"""Optional Yahoo provider snapshots, via independently maintained yfinance.

The pinned adapter captures chart responses on a per-Ticker data proxy. It does
not patch the shared yfinance transport. Canonical fields come from chart JSON:
in particular, yfinance's fallback Adj Close=Close is never exported as evidence.
"""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
from threading import RLock
import time
from uuid import uuid4
from zoneinfo import ZoneInfo
import polars as pl
from marketdata.utils.files import atomic_write_bytes, compute_file_sha256

# The adapter reads yfinance internals (ticker._data.get/cache_get), so it runs only on the version validated against it. The version is part of
# each snapshot's query: a snapshot taken with another version is another snapshot. 1.8.0 validated on 2026-11-07 against 1.7.0: same requests,
# statuses, close and events; adjusted close differs only by the provider's own noise between two fetches (about 1e-6 relative, also 1.7.0 x 1.7.0).
YFINANCE = "1.8.0"
OPTIONS = dict(interval="1d", auto_adjust=False, back_adjust=False, repair=False,
               actions=True, keepna=True, rounding=False, prepost=False, timeout=20)
SEMANTICS = {
    "source": "Yahoo Finance via independent yfinance; not an official contracted Yahoo API",
    "close": "Yahoo chart Close; provider split treatment, not equivalent to unadjusted COTAHIST",
    "adjusted_close": "Yahoo chart adjusted close, reflecting provider adjustments for splits/distributions; null when absent",
    "volume": "provider share/unit count; not financial turnover or number of trades",
    "events": "only events returned for requested window; no completeness claim, no inferred JCP classification",
    "repair": False, "fill": False, "own_adjustments": False,
    "dates": "inclusive user bounds, exclusive provider end=end+1day; dates in exchange timezone",
}
_LOCK = RLock()  # yfinance's cookie/timezone cache configuration is process-global.


def _valid_cache(file, query):
    try:
        manifest = json.loads(file.read_text(encoding="utf-8"))
        hashes = manifest.get("hashes", {})
        return (manifest.get("status") == "observed" and manifest.get("query") == query
                and "chart.json" in hashes and all(
                    (file.parent / name).resolve().is_relative_to(file.parent.resolve())
                    and compute_file_sha256(file.parent / name) == expected
                    for name, expected in hashes.items()))
    except (OSError, ValueError, TypeError):
        return False


class _Capture:
    def __init__(self, delegate, path):
        self.delegate, self.path, self.responses = delegate, path, []

    def __getattr__(self, name):
        return getattr(self.delegate, name)

    def get(self, *args, **kwargs):
        response = self.delegate.get(*args, **kwargs)
        url = kwargs.get("url", args[0] if args else "")
        if "/finance/chart/" in url:
            file = self.path / f"response_{len(self.responses):02d}.json"
            atomic_write_bytes(file, response.content)
            try:
                body = response.json()
            except ValueError:
                body = {}
            self.responses.append({"body": body, "file": str(file), "sha256": compute_file_sha256(file),
                "url": url.split("?")[0], "status": response.status_code,
                "is_window": "period1" in (kwargs.get("params") or {})})
        return response

    # The application owns immutable history snapshots, avoiding an untracked
    # library memory-cache response when the user explicitly requests refresh.
    cache_get = get


def _is_quote_not_session(row, market_time):
    """The provider's last quote sent as one more bar: its stamp is the quote's (``regularMarketTime``), open, high and low are 0.0 and nothing traded.
    Seen on 29/12/2026 at 08:45, before the opening, in 26 symbols without a trade: 25 also had the bar of the session, at 10:00 with the same close,
    and the repeated date refused the answer; EMAE3, which the provider emptied, had only the quote. A traded session never has a price of zero."""
    return (market_time is not None and row["timestamp_utc"] == market_time and all(row[f] == 0 for f in ("open", "high", "low"))
            and not row["volume"])


def normalize_chart(result, symbol, start, end, binding=None):
    meta = result.get("meta", {})
    tz_name = meta.get("exchangeTimezoneName")
    if not tz_name:
        raise ValueError("Timezone ausente: data local do pregão não verificável")
    tz = ZoneInfo(tz_name)
    returned_symbol = meta.get("symbol")
    if returned_symbol and returned_symbol.upper() != symbol.upper():
        raise ValueError("O provedor retornou outro símbolo; substituição rejeitada")
    binding = binding or {}
    common = {"source": "Yahoo", "provider_symbol": symbol, "currency": meta.get("currency"),
              "timezone": tz_name, "instrument_id": binding.get("instrument_id"), "isin": binding.get("isin"),
              "association_status": "user_supplied_not_independently_verified" if binding else "unlinked_provider_symbol"}
    indicators = result.get("indicators", {})
    quotes = (indicators.get("quote") or [{}])[0]
    adj = (indicators.get("adjclose") or [{}])[0].get("adjclose", [])
    rows = []
    for i, stamp in enumerate(result.get("timestamp") or []):
        local = datetime.fromtimestamp(stamp, timezone.utc).astimezone(tz)
        if not start <= local.date() <= end:
            continue
        row = {**common, "date": local.date(), "timestamp_utc": stamp,
               "adjusted_close": adj[i] if i < len(adj) else None,
               "adjusted_close_returned": i < len(adj), "price_basis": "yahoo_chart_provider"}
        for field in ["open", "high", "low", "close", "volume"]:
            values = quotes.get(field) or []
            row[field] = values[i] if i < len(values) else None
        rows.append(row)
    if rows and _is_quote_not_session(rows[-1], meta.get("regularMarketTime")):
        rows.pop()
    # Preserve anomalous non-finite provider volume for diagnostics, not a cast-to-zero.
    import math
    volume_type = pl.Float64 if any(isinstance(r.get('volume'),float) and (not math.isfinite(r['volume']) or not r['volume'].is_integer()) for r in rows) else pl.Int64
    prices = pl.DataFrame(rows, schema_overrides={**{c: pl.Float64 for c in ["open", "high", "low", "close", "adjusted_close"]}, "volume": volume_type}) if rows else pl.DataFrame(schema={"date": pl.Date, "provider_symbol": pl.String, "close": pl.Float64, "adjusted_close": pl.Float64})
    if prices.height and prices["date"].n_unique() != prices.height:
        raise ValueError("Resposta diária contém datas duplicadas; candidatos preservados no JSON")
    events = []
    for kind, items in (result.get("events") or {}).items():
        for event_id, event in items.items():
            stamp = event.get("date")
            day = datetime.fromtimestamp(stamp, timezone.utc).astimezone(tz).date() if stamp is not None else None
            if day is not None and not start <= day <= end:
                continue
            events.append({**common, "provider_event_id": str(event_id), "event_type": kind, "date": day,
                "amount": event.get("amount"), "numerator": event.get("numerator"), "denominator": event.get("denominator"),
                "split_ratio": event.get("splitRatio"), "original_event_json": json.dumps(event, sort_keys=True),
                "coverage_status": "returned_only_not_certified", "tax_convention": "provider_unspecified"})
    # A split can occur after hundreds of cash events. Do not infer its optional
    # ratio/date fields as Null from only the first 100 event rows.
    return prices, pl.DataFrame(events, schema_overrides={"amount": pl.Float64, "numerator": pl.Float64, "denominator": pl.Float64, "split_ratio": pl.String, "date": pl.Date}) if events else pl.DataFrame(schema={"provider_symbol": pl.String, "event_type": pl.String, "date": pl.Date})


class YahooSource:
    def __init__(self, root, retries=2):
        self.root, self.retries = Path(root), retries

    def fetch(self, request, *, offline=False, refresh=False):
        prices, events, coverage, snapshots = [], [], [], []
        for symbol in request.identifiers:
            query = {"symbol": symbol, "start": str(request.start), "end_inclusive": str(request.end),
                     "options": OPTIONS, "binding": request.bindings.get(symbol, {}), "adapter": 1, "yfinance": YFINANCE}
            key = sha256(json.dumps(query, sort_keys=True).encode()).hexdigest()
            root = self.root / key
            cached = sorted(root.glob("*/manifest.json")) if root.exists() else []
            chosen = None
            if not refresh or offline:
                for file in reversed(cached):
                    if _valid_cache(file, query):
                        chosen = file.parent
                        break
            if chosen is None and not offline:
                chosen = self._download(query, root)
            if chosen is None:
                coverage.append({"provider_symbol": symbol, "status": "missing_locally_download_not_requested", "rows": 0})
                continue
            m = json.loads((chosen / "manifest.json").read_text(encoding="utf-8"))
            snapshots.append({"path": str(chosen), **m})
            if m["status"] == "observed":
                p, e = normalize_chart(json.loads((chosen / "chart.json").read_text(encoding="utf-8")), symbol, request.start, request.end, request.bindings.get(symbol))
                prices.append(p); events.append(e)
                coverage.append({"provider_symbol": symbol, "status": "observed_completeness_unknown",
                    "rows": p.height, "first_observed": str(p["date"].min()) if p.height else None,
                    "last_observed": str(p["date"].max()) if p.height else None,
                    "requested_start": str(request.start), "requested_end": str(request.end),
                    "boundary_gap": bool(p.height and ((p["date"].min()-request.start).days > 7 or (request.end-p["date"].max()).days > 7)),
                    "events_returned": e.height, "snapshot": str(chosen), "error_type": None})
            else:
                coverage.append({"provider_symbol": symbol, "status": m["status"], "rows": 0, "error_type": m.get("error_type")})
        combine = lambda frames: pl.concat(frames, how="diagonal_relaxed") if frames else pl.DataFrame(schema={"provider_symbol": pl.String})
        from marketdata.validation.yahoo_quality import attach_yahoo_diagnostics, VERSION
        tables=attach_yahoo_diagnostics({"prices": combine(prices), "events": combine(events), "coverage": pl.DataFrame(coverage, infer_schema_length=None)})
        return tables, {"semantics": SEMANTICS, "snapshots": snapshots,'quality_diagnostics_version':VERSION,
            'quality_note':'Field validity only; no economic adjustment audit, no repair, no price replacement'}

    def _download(self, query, root):
        folder = root / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid4().hex[:8])
        folder.mkdir(parents=True)
        manifest = {"query": query, "obtained_at": datetime.now(timezone.utc).isoformat(), "status": "access_failed", "hashes": {}, "attempts": 0}
        try:
            import yfinance as yf
            if version("yfinance") != YFINANCE:
                raise RuntimeError(f"Unsupported yfinance version {version('yfinance')}: the adapter is validated on {YFINANCE}; install the declared yahoo extra")
        except (ImportError, RuntimeError) as exc:
            manifest.update(status="optional_dependency_unavailable", error_type=type(exc).__name__)
            atomic_write_bytes(folder / "manifest.json", json.dumps(manifest, indent=2).encode())
            return folder
        with _LOCK:
            yf.set_tz_cache_location(str(self.root / "library_cache"))
            for attempt in range(self.retries):
                manifest["attempts"] = attempt + 1
                attempt_path = folder / f"attempt_{attempt+1}"
                attempt_path.mkdir()
                ticker = yf.Ticker(query["symbol"])
                capture = _Capture(ticker._data, attempt_path)
                ticker._data = capture
                try:
                    frame = ticker.history(start=query["start"], end=str(datetime.fromisoformat(query["end_inclusive"]).date() + timedelta(days=1)), **OPTIONS, raise_errors=True)
                    # Audit artifact, not the canonical table; may include library transformations.
                    frame.reset_index().to_parquet(attempt_path / "library_returned.parquet", index=False)
                    windows = [r for r in capture.responses if r["is_window"] and r["body"].get("chart", {}).get("result")]
                    if not windows:
                        raise ValueError("No captured history response; adapter contract changed or empty response")
                    result = windows[-1]["body"]["chart"]["result"][0]
                    # Validate before publishing cache success.
                    p, _ = normalize_chart(result, query["symbol"], datetime.fromisoformat(query["start"]).date(), datetime.fromisoformat(query["end_inclusive"]).date(), query["binding"])
                    atomic_write_bytes(folder / "chart.json", json.dumps(result, ensure_ascii=False).encode())
                    manifest["status"] = "observed" if p.height else "no_records_returned"
                    break
                except Exception as exc:
                    manifest["error_type"] = type(exc).__name__
                    if type(exc).__name__ == "YFPricesMissingError":
                        manifest["status"] = "no_price_history_returned"
                        break
                    errors = [r["body"].get("chart", {}).get("error") for r in capture.responses]
                    if any(e and e.get("code") == "Not Found" for e in errors):
                        manifest["status"] = "provider_symbol_not_found"
                        break
                    if any(e for e in errors):
                        manifest["status"] = "provider_query_rejected"
                    if attempt + 1 < self.retries:
                        time.sleep(2 ** attempt)
                finally:
                    manifest.setdefault("responses", []).extend({k: v for k, v in r.items() if k != "body"} for r in capture.responses)
        for file in folder.rglob("*"):
            if file.is_file():
                manifest["hashes"][file.relative_to(folder).as_posix()] = compute_file_sha256(file)
        atomic_write_bytes(folder / "manifest.json", json.dumps(manifest, indent=2).encode())
        return folder
