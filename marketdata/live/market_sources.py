"""Dated vintages of the market sources, for the splice of marketdata/live/market.py:

    python -m marketdata fontes b3
    python -m marketdata fontes yahoo [--fim AAAA-MM-DD]

b3: the COTAHIST of the year (data/research/cotahist_b3_<date>: the ZIP, its spot-market parquet in the format of
cotahist_vista_v11_20261004 and a manifest) and the B3 events of every issuer code of the reference series of the formation
(data/research/eventos_b3_<date>: the responses as they came, by marketdata.sources.b3.listed_companies, with the issuer rule of every
collection since v8). The trading names come from the spot market under BDI v1, the old years from cotahist_vista_v11_20261004 and this
year from the new file.
yahoo: the daily chart of every symbol the formation's Yahoo collection observed, with the same start and the same ISIN binding as that
collection (data/research/precos_yahoo_<date>: workspace/, precos.parquet, fontes.csv and cobertura.csv in the columns of
precos_yahoo_v12_20261017). The end is the last session of the newest COTAHIST vintage, never today: a bar of an open session would
enter the vintage.

A vintage never overwrites another: an existing folder is refused. Each is written to <name>.parcial and renamed when complete; an
interrupted collection resumes from the partial folder, because saved responses and captures are reused.
"""
import json
import os
import shutil
from datetime import date
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.fundamentals.release import project_root
from marketdata.live import market
from marketdata.utils.files import compute_file_sha256

RESEARCH = Path("data/research")
FORMATION = Path("data/audits/formacao_v17_20261030/formacao_v17.json")
OLD_VISTA = RESEARCH / "cotahist_vista_v11_20261004" / "anos"


def formation_inputs(root: Path, config: Path = FORMATION) -> dict:
    """The inputs of a formation configuration, as paths (path arithmetic only: junctions are never followed)."""
    source = Path(root) / config
    inputs = json.loads(source.read_text(encoding="utf8"))["inputs"]
    resolve = lambda v: Path(os.path.normpath(os.path.join(str(source.parent), v)))
    return {k: [resolve(x) for x in v] if isinstance(v, list) else resolve(v) for k, v in inputs.items()}


def issuer_codes(series: list) -> tuple:
    """Four-letter code -> company of the reference series: the codes of the tickers each symbol traded under and of the symbol itself.
    A code of two companies (a predecessor and its successor under the same code) goes to the company that traded under it last, and on
    a tie (the successor's series carries the predecessor's bars: AMBV, GETI and IMCH in v17) to the last company_id. The company only
    feeds the issuer check of the collection (same CVM code); the events of a code reach every company whose series has the code
    (market.b3_events). The shared codes are returned for the record."""
    rows = pl.concat([s.select("company_id", "date", pl.col(c).str.slice(0, 4).alias("code"))
                      for s in series for c in ("source_ticker", "provider_symbol")])
    last = rows.group_by("code", "company_id").agg(pl.col("date").max().alias("last")).sort("code", "last", "company_id")
    company_of = dict(last.group_by("code", maintain_order=True).agg(pl.col("company_id").last()).iter_rows())
    shared = (last.group_by("code", maintain_order=True).agg(pl.col("company_id"), pl.col("last").cast(pl.String))
              .filter(pl.col("company_id").list.len() > 1))
    return company_of, [{"code": c, "companhias": ids, "ultima_barra": d, "escolhida": company_of[c]} for c, ids, d in shared.iter_rows()]


def trading_names(vista: list, codes) -> tuple:
    """The spot-market short names of each code under BDI v1: every name (normalized) and the last one."""
    from marketdata.sources.b3.listed_companies import normalized

    quotes = (pl.scan_parquet([str(p) for p in vista])
              .filter((pl.col("market_type_code") == "010") & pl.col("bdi_code").is_in(market.BDI_V1)
                      & pl.col("ticker").str.slice(0, 4).is_in(sorted(codes)))
              .select(pl.col("ticker").str.slice(0, 4).alias("code"), "date", "source_line", pl.col("short_name").str.strip_chars())
              .collect().sort("date", "source_line"))
    by_code = quotes.group_by("code", maintain_order=True).agg(pl.col("short_name").last().alias("last"), pl.col("short_name").unique().alias("all"))
    return ({c: {normalized(n) for n in names} for c, names in by_code.select("code", "all").iter_rows()},
            dict(by_code.select("code", "last").iter_rows()))


def _partial(target: Path, resume: bool) -> Path:
    if target.exists():
        raise FileExistsError(f"a safra já existe: {target}")
    partial = target.with_name(target.name + ".parcial")
    if partial.exists() and not resume:
        shutil.rmtree(partial)
    partial.mkdir(parents=True, exist_ok=True)
    return partial


def _promote(partial: Path, target: Path, attempts: int = 10, wait: float = 3.0, sleep=None) -> None:
    """Renames the complete partial folder to the vintage. OneDrive holds a folder it is still syncing (a Yahoo vintage has hundreds of
    capture folders) and the rename is refused for a few seconds: it is tried again."""
    import time

    for attempt in range(attempts):
        try:
            partial.rename(target)
            return
        except PermissionError:
            if attempt + 1 == attempts:
                raise
            (sleep or time.sleep)(wait)


def _write_json(path: Path, body: dict) -> None:
    path.write_text(json.dumps(body, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")


def renew_cotahist(root: Optional[Path] = None, today: Optional[date] = None, year: Optional[int] = None, downloader=None) -> dict:
    """The COTAHIST ZIP of ``year`` (default: this year) and its spot-market parquet, in data/research/cotahist_b3_<today>."""
    from marketdata.config import load_config
    from marketdata.sources.base import BaseDownloader

    root, today = Path(root or project_root()), today or date.today()
    year = year or today.year
    target = root / RESEARCH / f"cotahist_b3_{today:%Y%m%d}"
    partial = _partial(target, resume=False)
    config = load_config()
    downloader = downloader or BaseDownloader(timeout=config.network.timeout * 2, retries=config.network.retries,
                                              backoff_factor=config.network.backoff_factor, user_agent=config.network.user_agent)
    url = config.sources.b3_cotahist_pattern.format(year=year)
    archive = partial / f"COTAHIST_A{year}.ZIP"
    result = downloader.download_file(url, archive, force=True, is_zip=True)
    if not result.success:
        shutil.rmtree(partial)
        raise RuntimeError(f"COTAHIST_A{year}: {result.error_message}")
    parsed = market.parse_cotahist_vista(archive, partial / "vista" / f"COTAHIST_VISTA_{year}.parquet")
    manifest = {"url": url, "baixado_em": today.isoformat(), "ano": year, "arquivo": archive.name, "sha256": parsed["source_sha256"],
                "vista": {"arquivo": f"vista/COTAHIST_VISTA_{year}.parquet", "sha256": parsed["target_sha256"], "linhas": parsed["rows"],
                          "primeiro_pregao": parsed["first"], "ultimo_pregao": parsed["last"],
                          "linhas_de_outro_mercado_com_tamanho_errado": parsed["other_market_lines_of_wrong_length"]}}
    _write_json(partial / "manifest.json", manifest)
    _promote(partial, target)
    return manifest | {"safra": str(target)}


def latest_cotahist(root: Path) -> Path:
    found = sorted(p for p in (Path(root) / RESEARCH).glob("cotahist_b3_2*") if p.is_dir() and (p / "manifest.json").exists())
    if not found:
        raise FileNotFoundError("nenhuma safra do COTAHIST (python -m marketdata fontes b3)")
    return found[-1]


def vintage_vista(root: Path, vintage: Optional[Path] = None) -> list:
    """The spot-market files of a COTAHIST vintage: the old years of cotahist_vista_v11_20261004 and the vintage's year."""
    vintage = Path(vintage or latest_cotahist(root))
    manifest = json.loads((vintage / "manifest.json").read_text(encoding="utf8"))
    old = [p for p in sorted((Path(root) / OLD_VISTA).glob("COTAHIST_VISTA_*.parquet")) if int(p.stem.rsplit("_", 1)[1]) < manifest["ano"]]
    return old + [vintage / manifest["vista"]["arquivo"]]


def renew_events(root: Optional[Path] = None, today: Optional[date] = None, config: Path = FORMATION, **client_args) -> dict:
    """The B3 events of every issuer code of the formation's reference series, in data/research/eventos_b3_<today>."""
    from marketdata.sources.b3.listed_companies import collect_to_folder

    root, today = Path(root or project_root()), today or date.today()
    target = root / RESEARCH / f"eventos_b3_{today:%Y%m%d}"
    partial = _partial(target, resume=True)
    series = [pl.read_parquet(p, columns=["company_id", "date", "source_ticker", "provider_symbol"])
              for p in formation_inputs(root, config)["signal_reference_series"]]
    company_of, shared = issuer_codes(series)
    vista = vintage_vista(root)
    names, last = trading_names(vista, company_of)
    _write_json(partial / "pedido.json", {"configuracao": Path(config).as_posix(), "codigos": len(company_of), "codigos_compartilhados": shared,
                                          "nomes_de_pregao": [p.relative_to(root).as_posix() for p in vista], "companhia_do_codigo": company_of})
    manifest = collect_to_folder(partial, company_of, names, last, **client_args)
    _promote(partial, target)
    return {"safra": str(target), "codigos": len(company_of), "codigos_compartilhados": [s["code"] for s in shared],
            **{k: manifest.get(k) for k in ("requests_this_run", "cash_events", "stock_events", "issuers_by_status")}}


def renew_b3(root: Optional[Path] = None, today: Optional[date] = None, **client_args) -> dict:
    return {"cotahist": renew_cotahist(root, today), "eventos": renew_events(root, today, **client_args)}


def yahoo_request(root: Path, sources_csv: Path, end: date):
    """The request of the formation's Yahoo collection (its observed symbols, start and ISIN bindings, from each capture's query) up to ``end``."""
    from marketdata.services.extraction_service import ExtractionRequest

    sources = pl.read_csv(sources_csv, infer_schema_length=0).filter(pl.col("status") == "observed")
    queries = {s: json.loads((Path(root) / Path(p.replace("\\", "/")) / "manifest.json").read_text(encoding="utf8"))["query"]
               for s, p in sources.select("provider_symbol", "snapshot").iter_rows()}
    starts = {q["start"] for q in queries.values()}
    if len(starts) != 1:
        raise ValueError(f"capturas com inícios diferentes: {sorted(starts)}")
    return ExtractionRequest(source="yahoo", start=date.fromisoformat(starts.pop()), end=end, identifiers=sorted(queries),
                             bindings={s: q["binding"] for s, q in queries.items() if q["binding"]})


def renew_yahoo(root: Optional[Path] = None, today: Optional[date] = None, end: Optional[date] = None, config: Path = FORMATION, source=None) -> dict:
    """The daily charts of the formation's Yahoo symbols, in data/research/precos_yahoo_<today>."""
    root, today = Path(root or project_root()), today or date.today()
    if end is None:
        end = date.fromisoformat(json.loads((latest_cotahist(root) / "manifest.json").read_text(encoding="utf8"))["vista"]["ultimo_pregao"])
    if end >= today:
        raise ValueError(f"o fim ({end}) tem de ser um pregão encerrado, antes de {today}")
    target = root / RESEARCH / f"precos_yahoo_{today:%Y%m%d}"
    request = yahoo_request(root, formation_inputs(root, config)["sources"], end)
    partial = _partial(target, resume=True)
    if source is None:
        from marketdata.sources.yahoo import YahooSource
        source = YahooSource(partial / "workspace" / "yahoo")
    tables, meta = source.fetch(request)
    prices = tables["prices"]
    prices = (prices.select(market.YAHOO_COLUMNS).with_columns(pl.col("volume").cast(pl.Int64)).sort("provider_symbol", "date")
              if prices.height else pl.DataFrame(schema={c: pl.String for c in market.YAHOO_COLUMNS}))
    final = lambda p: (RESEARCH / target.name / Path(p).relative_to(partial)).as_posix()
    rows = [{"provider_symbol": s["query"]["symbol"], "status": s["status"], "snapshot": final(s["path"]),
             "chart_sha256": s.get("hashes", {}).get("chart.json"), "obtained_at": s.get("obtained_at")} for s in meta["snapshots"]]
    found = {r["provider_symbol"] for r in rows}
    rows += [{"provider_symbol": c["provider_symbol"], "status": c["status"], "snapshot": None, "chart_sha256": None, "obtained_at": None}
             for c in tables["coverage"].to_dicts() if c["provider_symbol"] not in found]
    fontes = pl.DataFrame(rows, schema={c: pl.String for c in ["provider_symbol", "status", "snapshot", "chart_sha256", "obtained_at"]}).sort("provider_symbol")
    prices.write_parquet(partial / "precos.parquet", compression="zstd")
    fontes.write_csv(partial / "fontes.csv")
    tables["coverage"].select(pl.all().cast(pl.String)).write_csv(partial / "cobertura.csv")
    manifest = {"baixado_em": today.isoformat(), "configuracao": Path(config).as_posix(), "inicio": str(request.start), "fim": str(end),
                "simbolos": len(request.identifiers), "por_situacao": fontes.group_by("status").len().sort("status").to_dicts(),
                "linhas": prices.height, "sha256": {n: compute_file_sha256(partial / n) for n in ("precos.parquet", "fontes.csv", "cobertura.csv")}}
    _write_json(partial / "manifest.json", manifest)
    _promote(partial, target)
    return manifest | {"safra": str(target)}
