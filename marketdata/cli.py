"""Command Line Interface for MarketData infrastructure (python -m marketdata)."""

import argparse
import logging
from pathlib import Path
import sys

from marketdata.config import load_config
from marketdata.pipeline.runner import PipelineRunner
from marketdata.validation.financials import validate_balance_sheet_equation
from marketdata.validation.prices import validate_prices_dataframe


def _check_downloads(results):
    failed = [r.to_dict() for r in results if not r.success]
    if failed:
        raise RuntimeError(f"Downloads failed: {failed}")


# Commands whose calculation trail (calculation_json) depends on the iteration order of sets: they always run with the documented
# research environment (versionado/audits/melhorias_20261016/semente: same values, different trail order with another PYTHONHASHSEED).
DETERMINISTIC_COMMANDS = {"regenerate-derived", "reintegrate", "research", "prepare-research", "audit-gaps", "deliver-panel", "release-panel", "formation", "prepare-estimation", "estimate", "cadeia-base", "ff3"}
RESEARCH_ENVIRONMENT = {"PYTHONHASHSEED": "0", "MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE"}  # MKL_CBWR: without it, least squares varies in the last digits with memory alignment


def ensure_research_environment(command, argv=None, environ=None, run=None):
    """Re-run the command with RESEARCH_ENVIRONMENT when it is not set (returns the exit code),
    or None when the current process already has them. The hash seed cannot change inside a running interpreter."""
    import os
    import subprocess
    environ = os.environ if environ is None else environ
    if command not in DETERMINISTIC_COMMANDS or all(environ.get(k) == v for k, v in RESEARCH_ENVIRONMENT.items()):
        return None
    argv = sys.argv[1:] if argv is None else argv
    print(f"marketdata {command}: reexecutando com {RESEARCH_ENVIRONMENT} (ambiente documentado das rodadas de pesquisa)", file=sys.stderr)
    return (run or subprocess.run)([sys.executable, "-m", "marketdata", *argv], env={**environ, **RESEARCH_ENVIRONMENT}).returncode


LEGACY_COMMANDS = {"gui", "rebuild-local", "download-cvm", "download-b3", "update", "build-financials", "build-prices",
                   "build-fundamentals", "validate", "status"}


def setup_logging(level_name: str = "INFO", stream=None) -> None:
    """Configure console and file logging (console on ``stream``, stdout by default)."""
    from logging.handlers import RotatingFileHandler

    cfg = load_config()
    target = cfg.logging.file
    if not target.is_absolute():
        target = cfg.storage.base_dir.parent / target
    target.parent.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=getattr(logging, cfg.logging.level.upper(), logging.INFO),
        format=cfg.logging.format,
        handlers=[
            logging.StreamHandler(stream or sys.stdout),
            RotatingFileHandler(
                target, maxBytes=5_000_000, backupCount=3, encoding="utf-8"
            ),
        ],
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
        results = runner.cvm_downloader.download_all(
            start_year=s_year, end_year=e_year, force=args.force
        )
        _check_downloads(results)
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
        results = runner.b3_downloader.download_years(
            start_year=s_year, end_year=e_year, force=args.force
        )
        _check_downloads(results)
    print("B3 download completed.")


def cmd_update(args: argparse.Namespace) -> None:
    """Incremental update: downloads missing files, parses to bronze, silver and gold."""
    config = load_config()
    runner = PipelineRunner(config)
    s_year = args.start_year or config.period.start_year
    e_year = args.end_year or config.period.end_year
    tickers = set(config.sample_tickers) if args.sample_only else None

    print(f"Starting incremental update for years {s_year}-{e_year}...")
    runner.update(
        start_year=s_year, end_year=e_year, tickers=tickers, force_download=args.force
    )

    print("Incremental update successfully completed. Database refreshed.")


def cmd_build_financials(args: argparse.Namespace) -> None:
    """Rebuild a complete generation so financial and price identities stay consistent."""
    cmd_rebuild_local(args)


def cmd_build_prices(args: argparse.Namespace) -> None:
    cmd_rebuild_local(args)


def cmd_build_fundamentals(args: argparse.Namespace) -> None:
    cmd_rebuild_local(args)


def cmd_rebuild_local(args: argparse.Namespace) -> None:
    config = load_config()
    sample = getattr(args, "sample_only", False)
    tickers = set(config.sample_tickers) if sample else None
    # Preserve an existing explicit sample scope for legacy financial-only commands.
    if args.command in ["build-financials", "build-fundamentals"]:
        import json

        pointer = config.storage.base_dir / "current.json"
        if pointer.exists():
            manifest = json.loads(
                Path(json.loads(pointer.read_text())["manifest"]).read_text(
                    encoding="utf-8"
                )
            )
            tickers = (
                set(manifest["tickers"])
                if manifest.get("tickers") is not None
                else None
            )
    PipelineRunner(config).rebuild_local(tickers=tickers)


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
        print(
            "\n[BALANCE SHEET EQUATION VALIDATION] gold/fundamentals.parquet not found."
        )

    print("\nValidation report finished.")


def cmd_status(args: argparse.Namespace) -> None:
    """Show storage status, file counts, and database summary."""
    config = load_config()
    import polars as pl

    print("=== MARKETDATA INFRASTRUCTURE STATUS ===")
    print(f"Base storage dir: {config.storage.base_dir.resolve()}")
    print(f"Database path:    {config.storage.database_path.resolve()}")

    print("\n[RAW STORAGE FILES]")
    for sub in [
        "cvm/cad",
        "cvm/fca",
        "cvm/dfp",
        "cvm/itr",
        "cvm/legacy",
        "b3/cotahist",
    ]:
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


def cmd_gui(args: argparse.Namespace) -> None:
    """Launch Streamlit Web Graphical User Interface."""
    import subprocess
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent
    app_path = root / "ui" / "app.py"
    if not app_path.exists():
        print(f"Error: GUI entrypoint not found at {app_path}")
        sys.exit(1)

    port = args.port or 8501
    cmd = [
        sys.executable,
        "-m",
        "streamlit",
        "run",
        str(app_path),
        f"--server.port={port}",
        "--server.address=127.0.0.1",
        "--browser.gatherUsageStats=false",
    ]
    if args.headless:
        cmd.append("--server.headless=true")

    print(f"Launching Streamlit MarketData GUI on http://localhost:{port}...")
    try:
        # run from the project root so that .streamlit/config.toml (theme, upload limit) applies, as in abrir_interface.cmd
        subprocess.run(cmd, check=True, cwd=root)
    except KeyboardInterrupt:
        print("\nGUI stopped by user.")


def main() -> None:
    """CLI entrypoint."""
    parser = argparse.ArgumentParser(
        prog="marketdata",
        description="Official B3 and CVM Brazilian financial data pipeline and query interface",
    )
    subparsers = parser.add_subparsers(dest="command", help="Command to execute")
    p_continuity = subparsers.add_parser('audit-continuity', help='Audit an external expected grid and selected local fundamentals; no imputation or downloads')
    p_continuity.add_argument('config', type=Path)
    p_continuity.add_argument('output', type=Path)
    p_continuity.add_argument('--no-resume', action='store_true', help='Require a new output directory')
    p_gaps = subparsers.add_parser('audit-gaps', help='Per-cell gap states and closed-vocabulary causes of an integrated panel; optional release gate against a baseline')
    p_gaps.add_argument('config', type=Path)
    p_gaps.add_argument('output', type=Path)
    p_gate = subparsers.add_parser('quality-gate', help='Quality checks of an estimation base and/or a panel delivery (ok / alerta / falha); no data is changed')
    p_gate.add_argument('--base', type=Path, help='Folder of a prepare-estimation delivery')
    p_gate.add_argument('--painel', type=Path, help='Folder of a panel delivery (painel_fundamentos.parquet, dicionario.parquet)')
    p_gate.add_argument('--saida', type=Path, required=True, help='Output folder for qualidade.json and the case tables')
    p_gate.add_argument('--contas', type=Path, help='Candidate accounts (Parquet) for the document scale transitions')
    p_gate.add_argument('--controles', type=Path, help='Reviewed account controls (Parquet with treatment_timeline)')
    p_gate.add_argument('--lacunas', type=Path, help='Gap cells of the panel (celulas.parquet)')
    p_gate.add_argument('--ff3', type=Path, help='Daily returns of the Fama-French project (third source of the returns)')
    p_gate.add_argument('--causas', type=Path, help='Causes registry of the stress controls (default: versionado/live/causas_controles_estresse.json)')
    p_gate.add_argument('--eventos-b3', type=Path, help='Folder of a B3 events collection (eventos_dinheiro.parquet, emissores.parquet), for the ex-date control')
    p_gate.add_argument('--precos-yahoo', type=Path, help='Daily Yahoo closes the formation read (precos.parquet), for the ex-date control')
    p_gate.add_argument('--exigir', action='store_true', help='Exit with an error when a check fails')
    p_derived = subparsers.add_parser('regenerate-derived', help='Recompute configured local analytical layers in an isolated output')
    p_derived.add_argument('config', type=Path)
    p_derived.add_argument('--policy', type=Path, help='Versioned external comparability policy shared by every stage')
    p_derived.add_argument('--scope-policy', type=Path, help='Versioned policy for explicit individual inheritance when consolidated is not located')
    p_extract = subparsers.add_parser("extract", help="Standalone CVM/B3/Yahoo request; no research reference needed")
    p_extract.add_argument("request", type=Path, help="JSON source/identifiers/start/end/options")
    p_extract.add_argument("--workspace", type=Path, default=Path("data/extractions"))
    p_extract.add_argument("--raw-dir", action="append", default=[], type=Path)
    p_extract.add_argument("--offline", action="store_true")
    p_extract.add_argument("--refresh", action="store_true", help="New Yahoo snapshot; previous responses preserved")
    p_extract.add_argument("--output", type=Path)
    p_extract.add_argument("--format", choices=["csv", "parquet", "xlsx"], default="parquet")
    p_local = subparsers.add_parser("export-snapshot", help="Export an existing immutable extraction snapshot without network")
    p_local.add_argument("snapshot", type=Path)
    p_local.add_argument("output", type=Path)
    p_local.add_argument("--format", choices=["csv", "parquet", "xlsx"], default="parquet")
    p_reported = subparsers.add_parser('reported-query', help='Filter reported concepts from a verified CVM snapshot; no derivation or downloads')
    p_reported.add_argument('snapshot', type=Path)
    p_reported.add_argument('output', type=Path)
    p_reported.add_argument('--concept', action='append')
    p_reported.add_argument('--regime', choices=['both','consolidated','individual'], default='both')
    p_reported.add_argument('--format', choices=['csv','parquet'], default='parquet')
    p_query = subparsers.add_parser('consulta', help='Read a delivered panel: value, series, cross-section, company sheet, cell source or dictionary; no downloads')
    from marketdata.fundamentals.command import add_arguments as consulta_arguments
    consulta_arguments(p_query)
    p_update = subparsers.add_parser('atualizar', help='The accounting run as one command: prepare, run, compare against v17')
    from marketdata.fundamentals.command import update_arguments
    update_arguments(p_update)
    p_check = subparsers.add_parser('conferir', help='Run a conference script on the PC: one at a time (not during a run), under a memory ceiling')
    from marketdata.live.conferencia import adicionar_argumentos as check_arguments
    check_arguments(p_check)
    p_backup = subparsers.add_parser('backup', help='Copy outputs and sources to the Google Drive folder with a sha256 index; check the copy')
    from marketdata.live.backup_drive import adicionar_argumentos as backup_arguments
    backup_arguments(p_backup)
    p_chain = subparsers.add_parser('cadeia-base', help='One step of the live-base chain (formation, layers, base, lock, copy) with declared inputs')
    from marketdata.cadeia_base.cli import adicionar_argumentos as chain_arguments
    chain_arguments(p_chain)
    p_ff3 = subparsers.add_parser('ff3', help='The FF3 capitalization chain (share layer, documents, documental capitalization) with declared inputs')
    from marketdata.ff3.executar import adicionar_argumentos as ff3_arguments
    ff3_arguments(p_ff3)
    p_sources = subparsers.add_parser('fontes', help='Keep a dated vintage of an outside series (NEFIN, BCB CDI, CVM, market), or download a list of RAD documents')
    from marketdata.fundamentals.command import source_arguments
    source_arguments(p_sources)
    p_study = subparsers.add_parser('estudo', help='A research study on a frozen release: new, prepare, estimate, read, compare')
    from marketdata.fundamentals.command import study_arguments
    study_arguments(p_study)
    p_prepare = subparsers.add_parser('prepare-research', help='Treat completed local partitions using an external research policy; no downloads')
    p_prepare.add_argument('config', type=Path)
    p_estimation = subparsers.add_parser('prepare-estimation', help='Prepare a local estimation sample from a frozen panel using an explicit configuration')
    p_estimation.add_argument('config', type=Path)
    p_formation = subparsers.add_parser('formation', help='Build the formation panel (common dates, instrument, liquidity, returns) from a configuration')
    p_formation.add_argument('config', type=Path)
    for p_heavy in (p_estimation, p_formation):
        p_heavy.add_argument('--esperar', action='store_true', help='Wait for the heavy-work lock of the PC instead of refusing')
    p_estimate = subparsers.add_parser('estimate', help='Estimate a frozen base (grid, same-sample comparison, analyses) from a configuration; run with MKL_THREADING_LAYER=sequential')
    p_estimate.add_argument('config', type=Path)
    p_estimate.add_argument('--output', type=Path, help='Output folder in place of the configuration output')
    p_reintegrate = subparsers.add_parser('reintegrate', help='Reintegrate TTM and derived layers of a regeneration run from a configuration')
    p_reintegrate.add_argument('config', type=Path)
    p_stage_copy = subparsers.add_parser('staging-copy', help='Copy the final outputs of a staged run to the project and check every file by sha256')
    p_stage_copy.add_argument('source', type=Path)
    p_stage_copy.add_argument('destination', type=Path)
    p_stage_copy.add_argument('--record', type=Path, required=True, help='JSON record of the verified copy')
    p_stage_copy.add_argument('--all-files', action='store_true', help='Copy every file (default: the cut of a regeneration run)')
    p_stage_remove = subparsers.add_parser('staging-remove', help='Remove a staging folder after an identical verified copy (no junctions)')
    p_stage_remove.add_argument('folder', type=Path)
    p_stage_remove.add_argument('--record', type=Path, required=True)
    p_stage_remove.add_argument('--removed', type=Path, required=True, help='CSV list of the removed files')
    p_release = subparsers.add_parser('release-panel', help='Deliver a new version of the wide panel from a configuration (previous panel, runs, gaps, locks)')
    p_release.add_argument('config', type=Path)
    p_deliver = subparsers.add_parser('deliver-panel', help='Deliver the wide panel from the previous panel, a reintegrated run and the gap cells')
    p_deliver.add_argument('previous_panel', type=Path)
    p_deliver.add_argument('run', type=Path)
    p_deliver.add_argument('gap_cells', type=Path)
    p_deliver.add_argument('output', type=Path)

    p_ref = subparsers.add_parser("reference", help="Reconcile external XLSX; dry run by default, no downloads")
    p_ref.add_argument("path", type=Path)
    p_ref.add_argument("--start", required=True, help="YYYY-MM-DD")
    p_ref.add_argument("--end", required=True, help="YYYY-MM-DD")
    p_ref.add_argument("--selection-column", default="incluir_amostra_principal")
    p_ref.add_argument("--output", type=Path, help="Export local research tables to a new ZIP file")
    p_ref.add_argument("--format", choices=["Parquet", "CSV internacional", "Excel"], default="Parquet")
    p_ref.add_argument("--versions", choices=["all", "latest", "as_of"], default="all")
    p_ref.add_argument("--as-of-date")
    p_ref.add_argument("--historical-identifiers", type=Path, help="External validated historical CVM aliases JSON")
    p_ref.add_argument("--treated", action="store_true", help="Include canonical analytical values, restrictions and origin lineage")
    p_ref.add_argument('--raw-manifest', type=Path, help='Reuse validated files from a separate completed research run')
    p_ref.add_argument('--documents', nargs='+', choices=['ITR','DFP'], default=['ITR','DFP'])
    p_ref.add_argument("--details", action="store_true", help="Include complete task and identifier lists in JSON")
    p_ref.add_argument("--from-raw", action="store_true", help="Extract selected records from existing local ZIPs instead of the active generation")
    p_research = subparsers.add_parser("research", help="Isolated resumable research run with pilot gate")
    p_research.add_argument("path", type=Path)
    p_research.add_argument("--start", required=True)
    p_research.add_argument("--end", required=True)
    p_research.add_argument("--output", type=Path, required=True)
    p_research.add_argument("--pilot", type=Path, required=True, help="External pilot case specification JSON")
    p_research.add_argument("--no-download", action="store_true")
    p_research.add_argument('--historical-identifiers', type=Path)

    # gui
    p_gui = subparsers.add_parser(
        "gui", help="Launch Streamlit Web Graphical User Interface"
    )
    p_gui.add_argument(
        "--port",
        type=int,
        default=8501,
        help="Port to run Streamlit on (default: 8501)",
    )
    p_gui.add_argument(
        "--headless",
        action="store_true",
        help="Run in headless mode without opening browser",
    )

    # download-cvm
    p_cvm = subparsers.add_parser("download-cvm", help="Download CVM open data files")
    p_cvm.add_argument("--year", type=int, help="Single year to download")
    p_cvm.add_argument("--start-year", type=int, help="Starting year")
    p_cvm.add_argument("--end-year", type=int, help="Ending year")
    p_cvm.add_argument("--force", action="store_true", help="Force re-download")

    # download-b3
    p_b3 = subparsers.add_parser(
        "download-b3", help="Download B3 COTAHIST quotation files"
    )
    p_b3.add_argument("--year", type=int, help="Single year to download")
    p_b3.add_argument("--start-year", type=int, help="Starting year")
    p_b3.add_argument("--end-year", type=int, help="Ending year")
    p_b3.add_argument("--force", action="store_true", help="Force re-download")

    p_rebuild = subparsers.add_parser(
        "rebuild-local",
        help="Rebuild existing raw data as a verified generation, without downloading",
    )
    p_rebuild.add_argument("--sample-only", action="store_true")

    # update
    p_upd = subparsers.add_parser(
        "update", help="Run full incremental update (download, bronze, silver, gold)"
    )
    p_upd.add_argument("--start-year", type=int, help="Starting year")
    p_upd.add_argument("--end-year", type=int, help="Ending year")
    p_upd.add_argument(
        "--sample-only",
        action="store_true",
        help="Filter COTAHIST for sample tickers only",
    )
    p_upd.add_argument("--force", action="store_true", help="Force reprocessing")

    # build-financials
    p_bf = subparsers.add_parser(
        "build-financials", help="Process and consolidate financial statements"
    )
    p_bf.add_argument("--force", action="store_true", help="Force reprocessing")

    # build-prices
    p_bp = subparsers.add_parser(
        "build-prices", help="Process and consolidate quotation prices"
    )
    p_bp.add_argument(
        "--sample-only",
        action="store_true",
        help="Filter COTAHIST for sample tickers only",
    )
    p_bp.add_argument("--force", action="store_true", help="Force reprocessing")

    # build-fundamentals
    subparsers.add_parser(
        "build-fundamentals", help="Build quarterly standalone and derived fundamentals"
    )

    # validate
    subparsers.add_parser(
        "validate", help="Run automated data sanity and accounting validation checks"
    )

    # status
    subparsers.add_parser(
        "status", help="Show infrastructure storage and database status"
    )

    args = parser.parse_args()
    code = ensure_research_environment(args.command)
    if code is not None:
        sys.exit(code)
    if args.command and args.command not in LEGACY_COMMANDS:
        setup_logging(stream=sys.stderr)  # research commands print JSON on stdout: logs go to stderr and to the log file
    if args.command == 'staging-copy':
        import json
        from marketdata.utils import staging
        record = staging.copy_verified(args.source, args.destination, staging.all_files if args.all_files else staging.regeneration_selection)
        args.record.parent.mkdir(parents=True, exist_ok=True)
        args.record.write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding='utf-8')
        print(json.dumps({k: v for k, v in record.items() if k != 'arquivos_conferidos'}, ensure_ascii=False))
        sys.exit(0 if record['identica'] else 1)
    if args.command == 'staging-remove':
        import csv
        import json
        from marketdata.utils import staging
        removed = staging.remove_staging(args.folder, json.loads(args.record.read_text(encoding='utf-8')))
        args.removed.parent.mkdir(parents=True, exist_ok=True)
        with args.removed.open('w', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=['arquivo', 'bytes']); writer.writeheader(); writer.writerows(removed)
        print(json.dumps({'removidos': len(removed), 'bytes': sum(r['bytes'] for r in removed)}, ensure_ascii=False))
        return
    if args.command == 'release-panel':
        from marketdata.services.panel_release import main as release_main
        release_main([str(args.config)])
        return
    if args.command == 'quality-gate':
        import json
        from marketdata.validation.research_gate import run as run_gate
        result = run_gate(args.base, args.painel, args.saida, args.contas, args.controles, args.lacunas, args.ff3, args.causas,
                          args.eventos_b3, args.precos_yahoo)
        print(json.dumps({k: result[k] for k in ['situacao', 'falhas', 'alertas']}, ensure_ascii=False))
        if args.exigir and result['situacao'] == 'falha':
            raise SystemExit('quality-gate: ' + ', '.join(result['falhas']))
        return
    if args.command == 'estimate':
        import json
        from marketdata.estimation.run import execute as estimate
        manifest = estimate(args.config, args.output)
        print(json.dumps({"stages": manifest["stages"], "outputs": len(manifest["outputs"])}, ensure_ascii=False))
        return
    if args.command == 'formation':
        from marketdata.services.formation_panel import main as formation_main
        from marketdata.live import conferencia
        try:
            with conferencia.na_vez(f'formation {args.config}', esperar=args.esperar):
                formation_main([str(args.config)])
        except conferencia.Ocupado as e:
            raise SystemExit(f'a formação não começou: {e}') from None
        return
    if args.command == 'reintegrate':
        from marketdata.services.reintegrate_panel import main as reintegrate_main
        reintegrate_main([str(args.config)])
        return
    if args.command == 'deliver-panel':
        from marketdata.services.panel_delivery import main as deliver_main
        deliver_main([str(args.previous_panel), str(args.run), str(args.gap_cells), str(args.output)])
        return
    if args.command == 'audit-continuity':
        import json
        from marketdata.services.fundamental_continuity import run_configured
        result = run_configured(args.config, args.output, resume=not args.no_resume)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    if args.command == 'audit-gaps':
        import json
        from marketdata.services.gap_diagnostics import run_configured as run_gaps
        print(json.dumps(run_gaps(args.config, args.output), ensure_ascii=False, indent=2))
        return
    if args.command == 'reported-query':
        import json
        from marketdata.services.extraction_service import ExtractionBundle
        from marketdata.services.reported_fundamentals import ReportedFundamentals
        from marketdata.services.analytical_export import export_bytes
        bundle = ExtractionBundle.load(args.snapshot)
        if 'statements' not in bundle.tables:
            raise ValueError('Selecione um snapshot CVM com demonstrações reportadas')
        frame = ReportedFundamentals().query(bundle.tables['statements'], regime=args.regime, concepts=args.concept)
        args.output.parent.mkdir(parents=True, exist_ok=True)
        with args.output.open('xb') as handle:
            handle.write(export_bytes(frame, args.format))
        print(json.dumps({'rows': frame.height, 'regime': args.regime, 'concepts': args.concept,
            'source_snapshot': str(args.snapshot), 'output': str(args.output), 'derived': False},ensure_ascii=False))
        return
    if args.command == 'atualizar':
        from marketdata.live.update import run as update_run
        update_run(args)
        return 0
    if args.command == 'conferir':
        from marketdata.live.conferencia import executar as check_run
        raise SystemExit(check_run(args))
    if args.command == 'backup':
        from marketdata.live.backup_drive import executar as backup_run
        raise SystemExit(backup_run(args))
    if args.command == 'cadeia-base':
        from marketdata.cadeia_base.cli import executar as chain_run
        raise SystemExit(chain_run(args))
    if args.command == 'ff3':
        from marketdata.ff3.executar import executar as ff3_run
        raise SystemExit(ff3_run(args))
    if args.command == 'fontes' and args.fonte == 'rad':  # fora de live/sources.py, que entra no código do mercado da versão da base
        from marketdata.live.rad_coletor import executar as rad_run
        raise SystemExit(rad_run(args))
    if args.command == 'fontes':
        from marketdata.live.sources import run as sources_run
        sources_run(args)
        return 0
    if args.command == 'estudo':
        from marketdata.fundamentals.study import run as study_run
        study_run(args)
        return 0
    if args.command == 'consulta':
        from marketdata.fundamentals.command import run as consulta_run
        consulta_run(args)
        return
    if args.command == 'regenerate-derived':
        from marketdata.services.derived_regeneration import regenerate
        if args.scope_policy is None:regenerate(args.config, args.policy)
        else:regenerate(args.config, args.policy, args.scope_policy)
        return
    if args.command in {"extract", "export-snapshot"}:
        import json
        from marketdata.services.extraction_service import ExtractionRequest, ExtractionService, ExtractionBundle
        if args.command == "extract":
            request = ExtractionRequest.model_validate_json(args.request.read_text(encoding="utf-8-sig"))
            bundle = ExtractionService(args.workspace, args.raw_dir).run(request, offline=args.offline, refresh=args.refresh)
        else:
            bundle = ExtractionBundle.load(args.snapshot)
        if args.output:
            payload = bundle.export_bytes(args.format)
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("xb") as handle:
                handle.write(payload)
        print(json.dumps({"snapshot": str(bundle.path), "counts": {name: table.height for name, table in bundle.tables.items()},
                          "coverage": bundle.tables.get("coverage").to_dicts()}, ensure_ascii=False, default=str, indent=2))
        return
    if args.command == 'prepare-research':
        from marketdata.services.research_preparation import ResearchPreparation
        ResearchPreparation(args.config).execute()
        return
    if args.command == 'prepare-estimation':
        from marketdata.services.estimation_preparation import execute
        import json
        from marketdata.live import conferencia
        try:
            with conferencia.na_vez(f'prepare-estimation {args.config}', esperar=args.esperar):
                print(json.dumps(execute(args.config)['summary'],ensure_ascii=False,default=str))
        except conferencia.Ocupado as e:
            raise SystemExit(f'o preparo da base não começou: {e}') from None
        return
    if args.command == "research":
        import json
        from marketdata.services.research_run import ResearchRun
        run=ResearchRun(args.path,args.output,args.start,args.end,historical_path=args.historical_identifiers)
        try:
            summary=run.execute(json.loads(args.pilot.read_text(encoding="utf8")),download=not args.no_download)
            print(json.dumps(summary,ensure_ascii=True))
        finally:
            run.close()
        if summary.get("failed_partitions"):
            print("Partições falhadas: "+", ".join(summary["failed_partitions"]),file=sys.stderr)
            sys.exit(1)
        return
    if args.command == "reference":
        import json
        from marketdata.services.reference_service import ReferenceService
        from marketdata.services.export_service import ExportService
        service = ReferenceService()
        try:
            reference = service.load(args.path, args.selection_column, historical_path=args.historical_identifiers, raw_manifest_path=args.raw_manifest)
            plan = service.plan(reference, args.start, args.end, args.documents)
            if args.output:
                if args.output.exists():
                    parser.error("O arquivo de saída já existe; escolha outro caminho")
                tables = service.export(reference, args.start, args.end, args.versions, args.as_of_date, args.from_raw, treated=args.treated, document_types=args.documents)
                if args.format == "Excel":
                    payload = ExportService.build_multisheet_excel(tables)
                else:
                    payload, _ = ExportService.build_table_files(tables, args.format)
                with args.output.open("xb") as stream:
                    stream.write(payload)
            if not args.details:
                plan.pop("company_diagnostics", None)
                plan.pop("instrument_diagnostics", None)
                plan.pop("event_link_diagnostics", None)
                plan["tasks"] = [{"source": t["source"], "year": t["year"], "document": t.get("document"),
                                  "url": t["url"], "selected_records": len(t.get("company_ids", t.get("intervals", [])))} for t in plan["tasks"]]
            print(json.dumps(plan, ensure_ascii=True, default=str, indent=2))
        except (ValueError, OSError) as exc:
            parser.error(str(exc))
        finally:
            service.md.close()
        return
    setup_logging()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    cmd_map = {
        "gui": cmd_gui,
        "rebuild-local": cmd_rebuild_local,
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
