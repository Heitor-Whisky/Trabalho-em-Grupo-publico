"""Dated vintages of the CVM annual archives, and what changed against the documents already known.

marketdata.sources.cvm.downloader writes to a fixed path, so each download replaces the last and the version CVM replaced is gone. Here every download goes to data/raw/safras/<date>: a vintage is the only
record of a version CVM no longer publishes.
"""
import io
import json
import shutil
import zipfile
from datetime import date
from pathlib import Path
from typing import Iterable, Optional

import polars as pl

from marketdata.config import load_config
from marketdata.sources.base import BaseDownloader
from marketdata.sources.cvm.validation import package_validator
from marketdata.utils.files import compute_file_sha256

VINTAGES = Path("data/raw/safras")
KINDS = ("dfp", "itr")
INDEX_COLUMNS = {"CD_CVM": "cd_cvm", "CATEG_DOC": "categoria", "DT_REFER": "reference_date", "VERSAO": "filing_version", "ID_DOC": "document_id", "DT_RECEB": "filing_date"}


def archive_name(kind: str, year: int) -> str:
    return f"{kind}_cia_aberta_{year}.zip"


def snapshot(root: Path, years: Iterable[int], today: Optional[date] = None, config=None, downloader=None) -> dict:
    """Downloads the archives of ``years``, the company registry and the FCA of ``years`` to a new dated folder and records the sha256 of each. An existing vintage is refused."""
    today = today or date.today()
    target = Path(root) / VINTAGES / f"{today:%Y%m%d}"
    if target.exists():
        raise FileExistsError(f"a safra já existe: {target}")
    partial = target.with_name(target.name + ".parcial")  # renamed to the dated folder only when every file and the manifest are written
    if partial.exists():
        shutil.rmtree(partial)
    config = config or load_config()
    downloader = downloader or BaseDownloader(timeout=config.network.timeout, retries=config.network.retries, backoff_factor=config.network.backoff_factor, user_agent=config.network.user_agent)
    patterns = {"dfp": config.sources.cvm_dfp_pattern, "itr": config.sources.cvm_itr_pattern}
    files = {}
    for kind in KINDS:
        for year in years:
            name = archive_name(kind, year)
            result = downloader.download_file(patterns[kind].format(year=year), partial / kind / name, force=True, is_zip=True, content_validator=package_validator(name))
            if not result.success:
                raise RuntimeError(f"{name}: {result.error_message}")
            files[f"{kind}/{name}"] = compute_file_sha256(partial / kind / name)
    registry = partial / "cad" / "cad_cia_aberta.csv"  # the registry of the same day: sector and registration of a company the universe does not know yet (live/companies.py)
    result = downloader.download_file(config.sources.cvm_cad_url, registry, force=True)
    if not result.success:
        raise RuntimeError(f"cadastro: {result.error_message}")
    files["cad/cad_cia_aberta.csv"] = compute_file_sha256(registry)
    for year in years:  # the FCA: exchange tickers by CNPJ, for the inclusion rule of a proposed company
        name = f"fca_cia_aberta_{year}.zip"
        result = downloader.download_file(config.sources.cvm_fca_pattern.format(year=year), partial / "fca" / name, force=True, is_zip=True)
        if not result.success:
            raise RuntimeError(f"{name}: {result.error_message}")
        files[f"fca/{name}"] = compute_file_sha256(partial / "fca" / name)
    manifest = {"baixada_em": today.isoformat(), "arquivos": files}
    (partial / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    partial.rename(target)
    return manifest | {"pasta": str(target)}


def archive_index(path: Path, kind: str, year: int) -> pl.DataFrame:
    """The document index of an annual archive: one row per document it publishes today."""
    with zipfile.ZipFile(path) as archive:
        body = archive.read(f"{kind}_cia_aberta_{year}.csv")
    frame = pl.read_csv(io.BytesIO(body), separator=";", encoding="latin1", infer_schema_length=0, truncate_ragged_lines=True)
    return frame.select(*[pl.col(k).alias(v) for k, v in INDEX_COLUMNS.items()]).with_columns(pl.col("filing_version").cast(pl.Int32), pl.lit(kind.upper()).alias("document_type"), pl.lit(year).alias("ano_arquivo"))


def detect(index: pl.DataFrame, known: pl.DataFrame, selected_cvm: Iterable[str]) -> dict:
    """What an index brings against the known documents (document_id, cd_cvm, document_type, reference_date, filing_version, and the source archive), for the selected companies.
    novos: a document_id never seen; reversionados: the new ones of a statement already known, so a version CVM published replaced another; sumidos: a known document of a covered archive that is no longer
    published. A vanished document stays in the candidates: it is the evidence of what was known. The index lists old versions too, and an archive has rows only for the latest, so only that one counts."""
    selected = sorted(set(selected_cvm))
    statement = ["cd_cvm", "document_type", "reference_date"]
    index = index.filter(pl.col("cd_cvm").is_in(selected))
    index = index.filter(pl.col("filing_version") == pl.col("filing_version").max().over(statement))
    new = index.join(known.select("document_id"), on="document_id", how="anti")
    known_statements = known.select(*statement, pl.col("filing_version").alias("versao_conhecida")).group_by(statement).agg(pl.col("versao_conhecida").max())
    revised = new.join(known_statements, on=statement)
    covered = index.select("document_type", "reference_date").unique()
    vanished = known.filter(pl.col("cd_cvm").is_in(selected)).join(covered, on=["document_type", "reference_date"], how="semi").join(index.select("document_id"), on="document_id", how="anti")
    return {"novos": new, "reversionados": revised, "sumidos": vanished}
