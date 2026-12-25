"""Dated vintages of the outside series: a new folder per vintage, a sha256 for each, and an existing vintage is never overwritten.

    python -m marketdata fontes nefin
    python -m marketdata fontes cdi
    python -m marketdata fontes cvm
    python -m marketdata fontes cotahist --zips <folder>   (marketdata/live/market_sources.py)
    python -m marketdata fontes b3 --licenca <document>
    python -m marketdata fontes yahoo --licenca <document>

The CDI of a day comes out after it: while the last rate is older than the last session of the newest COTAHIST vintage, the collection stays in
<name>.parcial and stops, and the next run asks only for the open year again.

NEFIN publishes one file that it rewrites, so an old vintage only survives if it is kept here. When the file has the same sha256 as the latest vintage, no folder is created: the answer says so.
"""
import json
import shutil
from datetime import date
from pathlib import Path
from typing import Optional

import httpx
import polars as pl

from marketdata.fundamentals.release import project_root
from marketdata.live.market_sources import _promote, latest_cotahist
from marketdata.sources.bcb.sgs import collect_series
from marketdata.utils.files import compute_file_sha256
from marketdata.utils.paths import buscar, localizar

NEFIN_URL = "https://nefin.com.br/nefindata/risk-factors/nefin_factors.csv"
NEFIN_FILE = "nefin_factors.csv"
NEFIN_COLUMNS = ["Date", "Rm_minus_Rf", "SMB", "HML", "WML", "IML", "Risk_Free"]
RESEARCH = Path("data/research")


def latest_nefin(root: Path) -> Optional[Path]:
    found = sorted(buscar(root, RESEARCH, f"nefin_*/{NEFIN_FILE}"), key=lambda p: p.parent.name)  # as safras do git (versionado/) e as baixadas (data/)
    return found[-1] if found else None


def renew_nefin(root: Optional[Path] = None, today: Optional[date] = None, transport: Optional[httpx.BaseTransport] = None) -> dict:
    root, today = Path(root or project_root()), today or date.today()
    target = root / RESEARCH / f"nefin_{today:%Y%m%d}"
    if target.exists():
        raise FileExistsError(f"a safra já existe: {target}")
    partial = target.with_name(target.name + ".partial")
    shutil.rmtree(partial, ignore_errors=True)
    partial.mkdir(parents=True)
    previous = latest_nefin(root)
    with httpx.Client(timeout=60.0, transport=transport, follow_redirects=True) as client:
        response = client.get(NEFIN_URL)
        response.raise_for_status()
    downloaded = partial / NEFIN_FILE
    downloaded.write_bytes(response.content)
    frame = pl.read_csv(downloaded, infer_schema_length=0)
    missing = sorted(set(NEFIN_COLUMNS) - set(frame.columns))
    if missing or frame.is_empty():
        shutil.rmtree(partial)
        raise ValueError(f"arquivo do NEFIN fora do formato esperado: faltam {missing}")
    sha = compute_file_sha256(downloaded)
    last = frame["Date"].max()
    if previous and compute_file_sha256(previous) == sha:
        shutil.rmtree(partial)
        return {"novo": False, "safra": str(previous.parent), "fim": last, "sha256": sha}
    (partial / "manifest.json").write_text(json.dumps({"url": NEFIN_URL, "baixado_em": today.isoformat(), "sha256": sha, "linhas": frame.height, "fim": last}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    partial.rename(target)
    return {"novo": True, "safra": str(target), "fim": last, "sha256": sha, "anterior": str(previous.parent) if previous else None}


def last_session(root: Path) -> Optional[date]:
    """The last session of the newest COTAHIST vintage, or None without one."""
    try:
        manifest = latest_cotahist(root) / "manifest.json"
    except FileNotFoundError:
        return None
    return date.fromisoformat(json.loads(localizar(manifest, root).read_text(encoding="utf8"))["vista"]["ultimo_pregao"])


def renew_cdi(root: Optional[Path] = None, today: Optional[date] = None, start_year: int = 2010, **client_args) -> dict:
    root, today = Path(root or project_root()), today or date.today()
    target = root / RESEARCH / f"cdi_bcb_{today:%Y%m%d}"
    if target.exists():
        raise FileExistsError(f"a safra já existe: {target}")
    partial = target.with_name(target.name + ".parcial")
    frame, manifest = collect_series(partial, 12, start_year, today, **client_args)
    last, session = frame["date"].max(), last_session(root)
    if last is None or (session is not None and session < today and last < session):
        raise RuntimeError(f"o CDI do Banco Central vai até {last}, e o último pregão da safra do COTAHIST é {session}: a taxa do dia ainda não saiu. "
                           f"O que já veio está em {partial}; rode de novo mais tarde")
    frame.write_parquet(partial / "cdi_diario.parquet")
    _promote(partial, target)
    return {"novo": True, "safra": str(target), "linhas": frame.height, "fim": str(frame["date"].max()) if "date" in frame.columns else None, "manifesto": sorted(manifest)[:4]}


YEARS_BACK = 6
LICENCE = ("a B3 e o Yahoo proíbem a coleta automatizada sem permissão (lido em 24/12/2026: página de cotações históricas da B3 e seção 2(d) dos termos do Yahoo). "
           "Com a licença, diga qual é em --licenca <documento>. O COTAHIST baixado no navegador entra por: fontes cotahist --zips <pasta>")


def cvm_years(today: date) -> list:
    """The archives a vintage downloads: this year and the six before it. CVM keeps a document in the archive of its reference year, not of the year it was filed, and filings arrive late:
    of 20,660 documents up to 02/11/2026, 222 were filed two or more calendar years after the reference year, up to six (44 of them first filings). Seven years cover every lag seen, at about
    40 MB a year. A filing older than that is not seen, and the receipt of a vintage says which years it covered."""
    return list(range(today.year - YEARS_BACK, today.year + 1))


def run(args) -> None:
    if args.fonte == "cvm":
        from marketdata.fundamentals.release import project_root
        from marketdata.live import download

        print(json.dumps(download.snapshot(project_root(), cvm_years(date.today())), ensure_ascii=False, indent=1))
        return
    if args.fonte == "cotahist":
        from marketdata.live import market_sources

        if args.zips is None:
            raise SystemExit("fontes cotahist pede --zips <pasta com os COTAHIST_A<ano>.ZIP baixados no navegador>")
        out = market_sources.renew_cotahist(downloader=market_sources.LocalZips(args.zips))
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
        return
    if args.fonte in ("b3", "yahoo"):
        from marketdata.live import market_sources

        if not (args.licenca or "").strip():
            raise SystemExit(LICENCE)
        out = market_sources.renew_b3() if args.fonte == "b3" else market_sources.renew_yahoo(end=args.fim, accept_missing=args.aceitar_faltas)
        folder = Path((out["eventos"] if args.fonte == "b3" else out)["safra"])
        (folder / "licenca.json").write_text(json.dumps({"fonte": args.fonte, "licenca": args.licenca.strip()}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
        print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
        return
    print(json.dumps(renew_nefin() if args.fonte == "nefin" else renew_cdi(), ensure_ascii=False, indent=1))
