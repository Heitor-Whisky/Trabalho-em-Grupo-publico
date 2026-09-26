"""Update Service for monitoring database health, storage sizes, and running pipeline updates."""

import logging
from pathlib import Path
import time
from typing import Any, Callable, Dict, List, Optional
import polars as pl

from marketdata.api import MarketData
from marketdata.config import AppConfig, load_config
from marketdata.database.duckdb import DatabaseManager
from marketdata.pipeline.runner import PipelineRunner

logger = logging.getLogger(__name__)


class UpdateService:
    """Provides system diagnostics, dataset health summaries, and pipeline orchestration."""

    def __init__(
        self,
        market_data: Optional[MarketData] = None,
        config: Optional[AppConfig] = None,
    ):
        self.config = config or load_config()
        self.md = market_data or MarketData(
            config_path=(
                self.config.storage.base_dir.parent / "config.yaml"
                if hasattr(self.config, "storage")
                else None
            )
        )

    def get_system_overview(self) -> Dict[str, Any]:
        """Aggregate health metrics, storage volume, and data counts across all layers."""
        storage = self.config.storage
        errors = []

        def get_dir_stats(path: Path) -> Dict[str, Any]:
            if not path.exists():
                return {"count": 0, "size_mb": 0.0}
            files = [f for f in path.rglob("*") if f.is_file()]
            total_size = sum(f.stat().st_size for f in files)
            return {"count": len(files), "size_mb": total_size / (1024 * 1024)}

        raw_stats = get_dir_stats(storage.raw_dir)
        bronze_stats = get_dir_stats(storage.bronze_dir)
        silver_stats = get_dir_stats(storage.silver_dir)
        gold_stats = get_dir_stats(storage.gold_dir)

        db_path = storage.database_path
        db_size_mb = (
            (db_path.stat().st_size / (1024 * 1024)) if db_path.exists() else 0.0
        )

        # Query counts from DuckDB
        counts = {
            "companies": 0,
            "financial_statements": 0,
            "prices": 0,
            "fundamentals": 0,
            "prices_min_date": None,
            "prices_max_date": None,
            "financials_min_date": None,
            "financials_max_date": None,
        }

        try:
            df_c = self.md.query("SELECT count(*) as c FROM companies;").to_polars()
            counts["companies"] = int(df_c["c"][0])
        except Exception:
            logger.exception("Dataset status query failed")
            errors.append("Falha ao consultar dataset; consulte os logs")

        try:
            df_f = self.md.query(
                "SELECT count(*) as c, min(reference_date) as min_d, max(reference_date) as max_d FROM v_latest_financials;"
            ).to_polars()
            counts["financial_statements"] = int(df_f["c"][0])
            counts["financials_min_date"] = (
                str(df_f["min_d"][0]) if df_f["min_d"][0] is not None else None
            )
            counts["financials_max_date"] = (
                str(df_f["max_d"][0]) if df_f["max_d"][0] is not None else None
            )
        except Exception:
            logger.exception("Dataset status query failed")
            errors.append("Falha ao consultar dataset; consulte os logs")

        try:
            df_p = self.md.query(
                "SELECT count(*) as c, min(date) as min_d, max(date) as max_d FROM prices_daily;"
            ).to_polars()
            counts["prices"] = int(df_p["c"][0])
            counts["prices_min_date"] = (
                str(df_p["min_d"][0]) if df_p["min_d"][0] is not None else None
            )
            counts["prices_max_date"] = (
                str(df_p["max_d"][0]) if df_p["max_d"][0] is not None else None
            )
        except Exception:
            logger.exception("Dataset status query failed")
            errors.append("Falha ao consultar dataset; consulte os logs")

        try:
            df_fd = self.md.query("SELECT count(*) as c FROM fundamentals;").to_polars()
            counts["fundamentals"] = int(df_fd["c"][0])
        except Exception:
            logger.exception("Dataset status query failed")
            errors.append("Falha ao consultar dataset; consulte os logs")

        # Silver datasets breakdown
        silver_datasets = []
        if storage.silver_dir.exists():
            for p in sorted(storage.silver_dir.glob("*.parquet")):
                try:
                    rows = pl.scan_parquet(p).select(pl.len()).collect().item()
                    silver_datasets.append(
                        {
                            "name": p.name,
                            "rows": rows,
                            "size_mb": p.stat().st_size / (1024 * 1024),
                        }
                    )
                except Exception:
                    logger.exception("Cannot inspect Parquet %s", p)

        # Gold datasets breakdown
        gold_datasets = []
        if storage.gold_dir.exists():
            for p in sorted(storage.gold_dir.glob("*.parquet")):
                try:
                    rows = pl.scan_parquet(p).select(pl.len()).collect().item()
                    gold_datasets.append(
                        {
                            "name": p.name,
                            "rows": rows,
                            "size_mb": p.stat().st_size / (1024 * 1024),
                        }
                    )
                except Exception:
                    logger.exception("Cannot inspect Parquet %s", p)

        return {
            "counts": counts,
            "errors": errors,
            "storage": {
                "raw": raw_stats,
                "bronze": bronze_stats,
                "silver": silver_stats,
                "gold": gold_stats,
                "database_size_mb": db_size_mb,
                "database_path": str(db_path),
            },
            "silver_datasets": silver_datasets,
            "gold_datasets": gold_datasets,
        }

    def run_incremental_update(
        self,
        start_year: int,
        end_year: int,
        sample_only: bool = True,
        force: bool = False,
        progress_callback: Optional[Callable[[str], None]] = None,
    ) -> Dict[str, Any]:
        """Execute incremental update pipeline and refresh DuckDB catalog."""
        start_time = time.time()
        tickers = set(self.config.sample_tickers) if sample_only else None

        runner = PipelineRunner(self.config)

        if progress_callback:
            progress_callback("Iniciando download e processamento incremental...")

        try:
            runner.update(
                start_year=start_year,
                end_year=end_year,
                tickers=tickers,
                force_download=force,
            )

            if progress_callback:
                progress_callback("Atualizando visualizações no DuckDB...")

            self.md.close()
            self.config = load_config()
            self.md = MarketData()

            elapsed = time.time() - start_time
            if progress_callback:
                progress_callback(f"Atualização concluída em {elapsed:.1f}s.")

            return {
                "success": True,
                "elapsed_seconds": elapsed,
                "message": f"Base atualizada com sucesso para {start_year}-{end_year}.",
            }
        except Exception as exc:
            logger.exception("Error executing incremental update: %s", exc)
            return {
                "success": False,
                "error": str(exc),
                "elapsed_seconds": time.time() - start_time,
            }
