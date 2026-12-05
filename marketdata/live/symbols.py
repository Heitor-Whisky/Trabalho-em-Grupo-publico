"""The reading's market files of a live release: instruments, ticker windows, symbol dates and successions, in a market folder with mercado.json.

The reader (marketdata/fundamentals/instruments.py) dates each symbol by its trades and bounds a symbol of two companies by the window of its source. A release takes these files from the
previous release, or from a market folder (python -m marketdata atualizar mercado <rotulo> --mercado <pasta>), which marketdata/live/release.py copies the previous panel next to.
mercado.json maps each key of MARKET to a project-relative path, with its sha256: a market folder can point to a file of another folder (the successions of the formation) without copying it.
The symbol dates are made last, from the instruments and windows of the folder, because a symbol without a trade gets no interval.
"""
import json
from pathlib import Path
from typing import Iterable

import polars as pl

from marketdata.live.tables import symbol_dates
from marketdata.utils.files import compute_file_sha256

MARKET = ("instruments", "ticker_windows", "symbol_dates", "successions")
MARKET_FILE = "mercado.json"


class MarketError(ValueError):
    """The market folder is incomplete or a file changed after it was written."""


def reading_symbols(instruments: pl.DataFrame, windows: pl.DataFrame, companies: pl.DataFrame, panel: pl.DataFrame) -> list:
    """Every symbol the reader can meet: instruments and their predecessors, windows, the companies table, the panel's labels and its measured instrument (gerar_tickers_b3.py, v17).
    The panel's labels (its ``ticker`` column) count only when the panel has the column: live releases after the capitalização única drop it (PENDENCIAS_PROXIMA_VERSAO.md, 0i)."""
    chain = instruments["predecessor_ticker"].drop_nulls().str.split(">").explode()
    listed = companies["ticker"].drop_nulls().str.split(", ").explode()
    labels = panel["ticker"].drop_nulls().str.split(", ").explode() if "ticker" in panel.columns else pl.Series([], dtype=pl.String)
    measured = panel["provider_symbol"].drop_nulls().str.replace(r"[.](SA|B3)$", "")
    return sorted(set(instruments["ticker"].to_list()) | set(chain.to_list()) | set(windows["ticker"].to_list()) | set(listed.to_list()) | set(labels.to_list()) | set(measured.to_list()))


def dated_symbols(cotahist: Iterable[Path], symbols: list) -> tuple:
    """(symbol dates, symbols without a trade) over the spot-market files ``cotahist``."""
    traded = symbol_dates([str(p) for p in cotahist], symbols)
    return traded, sorted(set(symbols) - set(traded["ticker"].to_list()))


def write_market(root: Path, folder: Path, files: dict, extra: dict = None) -> dict:
    """mercado.json in ``folder``: each key of MARKET with its project-relative path and sha256."""
    root = Path(root)
    missing = sorted(set(MARKET) - set(files))
    if missing:
        raise MarketError(f"pasta de mercado sem {missing}")
    entry = {key: {"arquivo": Path(files[key]).resolve().relative_to(root.resolve()).as_posix(), "sha256": compute_file_sha256(Path(files[key]))} for key in MARKET}
    content = {"arquivos": entry, **(extra or {})}
    (Path(folder) / MARKET_FILE).write_text(json.dumps(content, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    return content


def read_market(root: Path, folder: Path) -> dict:
    """{key: project-relative path} of a market folder, each file checked against its sha256."""
    root, folder = Path(root), Path(folder)
    if not folder.is_absolute():
        folder = root / folder
    path = folder / MARKET_FILE
    if not path.is_file():
        raise MarketError(f"{folder} não tem {MARKET_FILE}")
    entry = json.loads(path.read_text("utf8"))["arquivos"]
    missing = sorted(set(MARKET) - set(entry))
    if missing:
        raise MarketError(f"{path}: faltam {missing}")
    for key in MARKET:
        target = root / entry[key]["arquivo"]
        if not target.is_file():
            raise MarketError(f"{path}: arquivo ausente: {entry[key]['arquivo']}")
        if compute_file_sha256(target) != entry[key]["sha256"]:
            raise MarketError(f"{path}: {entry[key]['arquivo']} mudou depois de escrito")
    return {key: entry[key]["arquivo"] for key in MARKET}
