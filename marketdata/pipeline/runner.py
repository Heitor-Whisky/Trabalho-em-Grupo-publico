"""Orchestrator for incremental update and data pipeline execution."""

import logging
from pathlib import Path
from typing import List, Optional, Set

from marketdata.config import AppConfig, load_config
from marketdata.pipeline.bronze import BronzePipeline
from marketdata.pipeline.gold import GoldPipeline
from marketdata.pipeline.silver import SilverPipeline
from marketdata.sources.b3.downloader import B3Downloader
from marketdata.sources.cvm.downloader import CVMDownloader

logger = logging.getLogger(__name__)


class PipelineRunner:
    """Orchestrates end-to-end incremental downloading, transformation and catalog updates."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or load_config()
        self.cvm_downloader = CVMDownloader(self.config)
        self.b3_downloader = B3Downloader(self.config)
        self.bronze = BronzePipeline(self.config)
        self.silver = SilverPipeline(self.config)
        self.gold = GoldPipeline(self.config)

    def download_cvm(self, year: Optional[int] = None, force: bool = False) -> None:
        """Download CVM open data files."""
        if year:
            results = [
                self.cvm_downloader.download_cad(force),
                self.cvm_downloader.download_fca(year, force),
                self.cvm_downloader.download_dfp(year, force),
                self.cvm_downloader.download_itr(year, force),
            ]
        else:
            results = self.cvm_downloader.download_all(force=force)
        if any(not r.success for r in results):
            raise RuntimeError([r.to_dict() for r in results if not r.success])
        return results

    def download_b3(self, year=None, force=False):
        results = (
            [self.b3_downloader.download_year(year, force)]
            if year
            else self.b3_downloader.download_years(force=force)
        )
        if any(not r.success for r in results):
            raise RuntimeError([r.to_dict() for r in results if not r.success])
        return results

    def update(
        self,
        start_year: Optional[int] = None,
        end_year: Optional[int] = None,
        tickers: Optional[Set[str]] = None,
        force_download: bool = False,
    ) -> None:
        """Incremental update: checks missing files, downloads, and runs bronze -> silver -> gold."""
        s_year = start_year or self.config.period.start_year
        e_year = end_year or self.config.period.end_year
        logger.info("Running incremental update for years %d to %d...", s_year, e_year)

        if s_year > e_year:
            raise ValueError("Start year must precede end year")
        results = self.cvm_downloader.download_all(
            start_year=s_year, end_year=e_year, force=force_download
        )
        results += self.b3_downloader.download_years(
            start_year=s_year, end_year=e_year, force=force_download
        )
        failures = [r.to_dict() for r in results if not r.success]
        if failures:
            raise RuntimeError(f"Update aborted; downloads failed: {failures}")
        return self.rebuild_local(tickers=tickers)

    def rebuild_local(self, tickers=None):
        """Build an isolated generation and atomically activate it only after verification."""
        import json
        import os
        import uuid
        from datetime import datetime, timezone
        import polars as pl
        from marketdata.database.duckdb import DatabaseManager
        from marketdata.utils.files import (
            atomic_write_bytes,
            atomic_write_parquet,
            compute_file_sha256,
        )
        from marketdata.validation.prices import validate_prices_parquet

        base = self.config.storage.base_dir.resolve()
        base.mkdir(parents=True, exist_ok=True)
        lock = base / "update.lock"
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            raise RuntimeError("Another update is running (data/update.lock)")
        os.close(fd)
        run_id = (
            datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S")
            + "_"
            + uuid.uuid4().hex[:8]
        )
        generation = base / "generations" / run_id
        config = self.config.model_copy(deep=True)
        for key in ["bronze_dir", "silver_dir", "gold_dir"]:
            setattr(config.storage, key, generation / key.removesuffix("_dir"))
        config.storage.database_path = generation / "market.duckdb"
        config.ensure_directories()
        manifest = {
            "generation": run_id,
            "status": "building",
            "created_at": datetime.now(timezone.utc).isoformat(),
            "tickers": sorted(tickers) if tickers is not None else None,
            "inputs": [],
            "outputs": [],
            "code_sha256": {
                str(p.relative_to(Path(__file__).parents[2])): compute_file_sha256(p)
                for p in sorted(Path(__file__).parents[1].rglob("*.py"))
            },
        }
        try:
            for path in sorted(config.storage.raw_dir.rglob("*")):
                if path.is_file() and path.suffix.lower() in [".zip", ".csv"]:
                    manifest["inputs"].append(
                        {
                            "path": str(path.resolve()),
                            "sha256": compute_file_sha256(path),
                            "bytes": path.stat().st_size,
                        }
                    )
            BronzePipeline(config).run_all(tickers=tickers, force=True)
            SilverPipeline(config).run_all()
            gold = GoldPipeline(config)
            gold.run_all()
            manifest["mapping_sha256"] = compute_file_sha256(gold.mapping_file)
            conflict = (
                pl.scan_parquet(
                    config.storage.silver_dir / "financial_statements.parquet"
                )
                .filter(pl.col("value_conflict"))
                .select(
                    [
                        "company_id",
                        "reference_date",
                        "statement_type",
                        "consolidated",
                        "filing_version",
                        "exercise_order",
                    ]
                )
                .unique()
                .collect()
            )
            atomic_write_parquet(
                config.storage.silver_dir / "financial_conflicts.parquet", conflict
            )
            manifest["conflicting_filing_groups"] = len(conflict)
            for name in [
                "companies",
                "securities",
                "financial_statements",
                "prices_daily",
                "shares_outstanding",
            ]:
                path = config.storage.silver_dir / (name + ".parquet")
                if not path.exists():
                    raise ValueError(f"Missing required dataset: {name}")
                if pl.scan_parquet(path).select(pl.len()).collect().item() == 0:
                    raise ValueError(f"Empty required dataset: {name}")
            quality = validate_prices_parquet(
                config.storage.silver_dir / "prices_daily.parquet"
            ).summary()
            manifest["price_validation"] = quality
            if not quality["is_valid"]:
                raise ValueError(f"Price validation failed: {quality}")
            for path in sorted(generation.rglob("*.parquet")):
                manifest["outputs"].append(
                    {
                        "path": str(path.resolve()),
                        "sha256": compute_file_sha256(path),
                        "rows": pl.scan_parquet(path).select(pl.len()).collect().item(),
                    }
                )
            with __import__("duckdb").connect() as validation:
                for path in [
                    config.storage.gold_dir / "fundamentals.parquet",
                    config.storage.silver_dir / "financial_statements.parquet",
                ]:
                    relation = validation.from_parquet(str(path))
                    relation.filter("company_id='BR_CVM_009512'").limit(10).fetchall()
            # Detect an input modified while parsing; never publish a mixed source snapshot.
            for item in manifest["inputs"]:
                if compute_file_sha256(Path(item["path"])) != item["sha256"]:
                    raise ValueError("Raw source changed during rebuild")
            manifest["status"] = "complete"
            atomic_write_bytes(
                generation / "manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
            )
            db = DatabaseManager(config)
            try:
                db.refresh_views()
            finally:
                db.close()
            pointer = {
                key: str(getattr(config.storage, key).resolve())
                for key in ["bronze_dir", "silver_dir", "gold_dir", "database_path"]
            }
            pointer["generation"] = run_id
            pointer["manifest"] = str(generation / "manifest.json")
            atomic_write_bytes(
                base / "current.json", json.dumps(pointer, indent=2).encode("utf-8")
            )
            self.config = config
            logger.info("Activated complete generation %s", run_id)
            return manifest
        except Exception as exc:
            manifest["status"] = "failed"
            manifest["error"] = str(exc)
            atomic_write_bytes(
                generation / "manifest.json",
                json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"),
            )
            logger.exception(
                "Generation %s failed; previous generation remains active", run_id
            )
            raise
        finally:
            lock.unlink(missing_ok=True)
