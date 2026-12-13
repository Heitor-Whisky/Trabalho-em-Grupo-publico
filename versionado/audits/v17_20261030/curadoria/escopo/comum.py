"""Curadoria de escopo v17 (fase 2): caminhos e leitura em lotes, só leitura. Executar da raiz do projeto."""
import json
import os
import sys
from pathlib import Path

sys.dont_write_bytecode = True
os.environ.setdefault("MKL_THREADING_LAYER", "sequential")
os.environ.setdefault("POLARS_MAX_THREADS", "4")
import polars as pl

ROOT = Path(__file__).resolve().parents[5]
OUT = Path(__file__).resolve().parent
A16 = ROOT / "data/audits/v16_20261028"
A162 = ROOT / "data/audits/v16_2_20261030"
LONG = A162 / "pit/reintegrado/analytical_long.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
PANEL = ROOT / "data/exports/v16_2_20261030/painel_fundamentos.parquet"
SCOPE = A162 / "scope_policy_v16_2.json"
CATALOG = A16 / "documentary_control_rules_v7.json"
STAGES = ["basic", "current", "legacy"]
FILES = [A16 / f"{s}_candidate_accounts_v16{r}.parquet" for s in STAGES for r in ("", "_reapresentado")]
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
COLS = ["canonical_id", "company_id", "document_id", "document_key", "document_type", "reference_date", "filing_version", "filing_date",
        "statement_type", "account_code", "account_name", "consolidated", "start_date", "end_date", "exercise_order", "equity_column", "currency",
        "scale", "quality_status", "analytic_value"]


def company_rows(companies):
    """Rows of ``companies`` from the six candidate files, each canonical_id once, with the column pit (document of the PIT run)."""
    parts = []
    for f in FILES:
        pit = "reapresentado" not in f.name
        parts.append(pl.scan_parquet(f).filter(pl.col("company_id").is_in(companies)).select(COLS).with_columns(pl.lit(pit).alias("pit")).collect())
    return (pl.concat(parts).sort("pit", descending=True).unique("canonical_id", keep="first", maintain_order=True)
            .with_columns(pl.col("analytic_value").cast(pl.Float64).alias("v")))


def all_companies():
    return sorted(pl.scan_parquet(FILES[0]).select(pl.col("company_id").unique()).collect()["company_id"].to_list())


def documents(companies=None):
    d = pl.scan_parquet(A16 / "documents_v16_reapresentado.parquet")
    if companies is not None:
        d = d.filter(pl.col("company_id").is_in(companies))
    return d.collect()
