"""Command Line Interface for MarketData infrastructure (python -m marketdata)."""

import argparse
import logging
from pathlib import Path
import sys
from typing import List, Optional

from marketdata.config import load_config
from marketdata.database.duckdb import DatabaseManager
from marketdata.pipeline.bronze import BronzePipeline
from marketdata.pipeline.gold import GoldPipeline
from marketdata.pipeline.runner import PipelineRunner
from marketdata.pipeline.silver import SilverPipeline
from marketdata.validation.financials import validate_balance_sheet_equation
from marketdata.validation.prices import validate_prices_dataframe


def setup_logging(level_name: str = "INFO") -> None:
    """Configure console and file logging."""
    logging.basicConfig(
        level=getattr(logging, level_name.upper(), logging.INFO),
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout)],
    )


def cmd_download_cvm(args: argparse.Namespace) -> None:
    """Download CVM cadastral, FCA, DFP and ITR files."""
    config = load_config()
    runner = PipelineRunner(config)
    if args.year:
        print(f"Downloading CVM data for year {args.year}...")
        runner.download_cvm(year=args.year, force=args.force)
    else:
        s_year = args.start_year or config.period.start_year
        e_year = args.end_year or config.period.end_year
        print(f"Downloading CVM data from {s_year} to {e_year}...")
        runner.cvm_downloader.download_all(start_year=s_year, end_year=e_year, force=args.force)
    print("CVM download completed.")


def cmd_download_b3(args: argparse.Namespace) -> None:
    """Download B3 COTAHIST series."""
    config = load_config()
    runner = PipelineRunner(config)
    if args.year:
        print(f"Downloading B3 COTAHIST for year {args.year}...")
        runner.download_b3(year=args.year, force=args.force)
    else:
        s_year = args.start_year or config.period.start_year
        e_year = args.end_year or config.period.end_year
        print(f"Downloading B3 COTAHIST from {s_year} to {e_year}...")
        runner.b3_downloader.download_years(start_year=s_year, end_year=e_year, force=args.force)
    print("B3 download completed.")


def cmd_update(args: argparse.Namespace) -> None:
    """Incremental update: downloads missing files, parses to bronze, silver and gold."""
    config = load_config()
    runner = PipelineRunner(config)
    s_year = args.start_year or config.period.start_year
    e_year = args.end_year or config.period.end_year
    tickers = set(config.sample_tickers) if args.sample_only else None

    print(f"Starting incremental update for years {s_year}-{e_year}...")
    runner.update(start_year=s_year, end_year=e_year, tickers=tickers, force_download=args.force)

    # Refresh DuckDB
    db = DatabaseManager(config)
    db.refresh_views()
    print("Incremental update successfully completed. Database refreshed.")


def cmd_build_financials(args: argparse.Namespace) -> None:
    """Build bronze and silver financial statements."""
    config = load_config()
    bronze = BronzePipeline(config)
    silver = SilverPipeline(config)

    print("Building bronze financial statements...")
    bronze.process_statements(force=args.force)
    bronze.process_shares(force=args.force)

    print("Consolidating silver financial statements and shares...")
    silver.build_financial_statements()
    silver.build_shares_outstanding()

    db = DatabaseManager(config)
    db.refresh_views()
    print("Financial statements build finished.")


def cmd_build_prices(args: argparse.Namespace) -> None:
    """Build bronze and silver quotation prices."""
    config = load_config()
    bronze = BronzePipeline(config)
    silver = SilverPipeline(config)
    tickers = set(config.sample_tickers) if args.sample_only else None

    print("Building bronze COTAHIST...")
    bronze.process_cotahist(tickers=tickers, force=args.force)

    print("Consolidating silver prices_daily...")
    silver.build_prices_daily()

    db = DatabaseManager(config)
    db.refresh_views()
    print("Quotation prices build finished.")


def cmd_build_fundamentals(args: argparse.Namespace) -> None:
    """Calculate quarterly standalone financials and derive fundamental metrics."""
    config = load_config()
    gold = GoldPipeline(config)

    print("Building quarterly standalone and fundamentals...")
    gold.run_all()

    db = DatabaseManager(config)
    db.refresh_views()
    print("Fundamentals build finished.")


def cmd_validate(args: argparse.Namespace) -> None:
    """Execute automated data sanity and accounting consistency validations."""
    config = load_config()
    import polars as pl

    print("=== DATA QUALITY & CONSISTENCY VALIDATION ===")
    # 1. Validate Prices
    prices_file = config.storage.silver_dir / "prices_daily.parquet"
    if prices_file.exists():
        df_prices = pl.read_parquet(prices_file)
        p_report = validate_prices_dataframe(df_prices)
        print("\n[PRICES VALIDATION]")
        for k, v in p_report.summary().items():
            print(f"  - {k}: {v}")
    else:
        print("\n[PRICES VALIDATION] silver/prices_daily.parquet not found.")

    # 2. Validate Fundamentals / Balance Sheet
    fund_file = config.storage.gold_dir / "fundamentals.parquet"
    if fund_file.exists():
        df_fund = pl.read_parquet(fund_file)
        f_report = validate_balance_sheet_equation(df_fund)
        print("\n[BALANCE SHEET EQUATION VALIDATION]")
        for k, v in f_report.summary().items():
            print(f"  - {k}: {v}")
    else:
        print("\n[BALANCE SHEET EQUATION VALIDATION] gold/fundamentals.parquet not found.")

    print("\nValidation report finished.")


def cmd_status(args: argparse.Namespace) -> None:
    """Show storage status, file counts, and database summary."""
    config = load_config()
    import polars as pl

    print("=== MARKETDATA INFRASTRUCTURE STATUS ===")
    print(f"Base storage dir: {config.storage.base_dir.resolve()}")
    print(f"Database path:    {config.storage.database_path.resolve()}")

    print("\n[RAW STORAGE FILES]")
    for sub in ["cvm/cad", "cvm/fca", "cvm/dfp", "cvm/itr", "cvm/legacy", "b3/cotahist"]:
        p = config.storage.raw_dir / sub
        files = list(p.glob("*.*")) if p.exists() else []
        total_size = sum(f.stat().st_size for f in files)
        print(f"  {sub:15}: {len(files):3} files ({total_size / (1024*1024):.2f} MB)")

    print("\n[SILVER PARQUET DATASETS]")
    for p in sorted(config.storage.silver_dir.glob("*.parquet")):
        try:
            df = pl.read_parquet(p)
            size_mb = p.stat().st_size / (1024 * 1024)
            print(f"  {p.name:30}: {len(df):8} rows ({size_mb:.2f} MB)")
        except Exception:
            print(f"  {p.name:30}: (error reading)")

    print("\n[GOLD ANALYTICAL DATASETS]")
    for p in sorted(config.storage.gold_dir.glob("*.parquet")):
        try:
            df = pl.read_parquet(p)
            size_mb = p.stat().st_size / (1024 * 1024)
            print(f"  {p.name:30}: {len(df):8} rows ({size_mb:.2f} MB)")
        except Exception:
            print(f"  {p.name:30}: (error reading)")


def main() -> None:
    """CLI entrypoint."""
    setup_logging()
    parser = argparse.ArgumentParser(
        prog="marketdata",
        description="Official B3 and CVM Brazilian financial data pipeline and query interface",
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")

    # download-cvm
    p_cvm = subparsers.add_parser("download-cvm", help="Download CVM open data files")
    p_cvm.add_argument("--year", type=int, help="Single year to download")
    p_cvm.add_argument("--start-year", type=int, help="Starting year")
    p_cvm.add_argument("--end-year", type=int, help="Ending year")
    p_cvm.add_argument("--force", action="store_true", help="Force re-download")

    # download-b3
    p_b3 = subparsers.add_parser("download-b3", help="Download B3 COTAHIST quotation files")
    p_b3.add_argument("--year", type=int, help="Single year to download")
    p_b3.add_argument("--start-year", type=int, help="Starting year")
    p_b3.add_argument("--end-year", type=int, help="Ending year")
    p_b3.add_argument("--force", action="store_true", help="Force re-download")

    # update
    p_upd = subparsers.add_parser("update", help="Run full incremental update (download, bronze, silver, gold)")
    p_upd.add_argument("--start-year", type=int, help="Starting year")
    p_upd.add_argument("--end-year", type=int, help="Ending year")
    p_upd.add_argument("--sample-only", action="store_true", help="Filter COTAHIST for sample tickers only")
    p_upd.add_argument("--force", action="store_true", help="Force reprocessing")

    # build-financials
    p_bf = subparsers.add_parser("build-financials", help="Process and consolidate financial statements")
    p_bf.add_argument("--force", action="store_true", help="Force reprocessing")

    # build-prices
    p_bp = subparsers.add_parser("build-prices", help="Process and consolidate quotation prices")
    p_bp.add_argument("--sample-only", action="store_true", help="Filter COTAHIST for sample tickers only")
    p_bp.add_argument("--force", action="store_true", help="Force reprocessing")

    # build-fundamentals
    p_fund = subparsers.add_parser("build-fundamentals", help="Build quarterly standalone and derived fundamentals")

    # validate
    subparsers.add_parser("validate", help="Run automated data sanity and accounting validation checks")

    # status
    subparsers.add_parser("status", help="Show infrastructure storage and database status")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    cmd_map = {
        "download-cvm": cmd_download_cvm,
        "download-b3": cmd_download_b3,
        "update": cmd_update,
        "build-financials": cmd_build_financials,
        "build-prices": cmd_build_prices,
        "build-fundamentals": cmd_build_fundamentals,
        "validate": cmd_validate,
        "status": cmd_status,
    }

    cmd_func = cmd_map.get(args.command)
    if cmd_func:
        cmd_func(args)


if __name__ == "__main__":
    main()
