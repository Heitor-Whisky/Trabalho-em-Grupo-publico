"""Parser for CVM financial statements (DFP and ITR) preserving long format and filing lineage."""

from datetime import datetime, timezone
import io
import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
import zipfile
import polars as pl

from marketdata.sources.base import BaseParser
from marketdata.utils.dates import parse_date, quarter_from_date
from marketdata.utils.identifiers import build_company_id, clean_cnpj, clean_cvm_code

logger = logging.getLogger(__name__)

STATEMENT_TYPE_MAP = {
    "BPA_con": ("BPA", True),
    "BPA_ind": ("BPA", False),
    "BPP_con": ("BPP", True),
    "BPP_ind": ("BPP", False),
    "DRE_con": ("DRE", True),
    "DRE_ind": ("DRE", False),
    "DFC_MI_con": ("DFC_MI", True),
    "DFC_MI_ind": ("DFC_MI", False),
    "DFC_MD_con": ("DFC_MD", True),
    "DFC_MD_ind": ("DFC_MD", False),
}


class FinancialStatementsParser(BaseParser):
    """Parses DFP and ITR ZIP packages into canonical financial_statements table."""

    def _extract_filing_metadata(self, zf: zipfile.ZipFile, root_csv_name: str) -> Dict[Tuple[str, str, int], Tuple[str, str, str]]:
        """Extract mapping of (cnpj, reference_date, version) -> (filing_date, id_doc, link_doc)."""
        meta_map: Dict[Tuple[str, str, int], Tuple[str, str, str]] = {}
        if root_csv_name not in zf.namelist():
            return meta_map

        try:
            with zf.open(root_csv_name) as f:
                df_meta = pl.read_csv(
                    io.BytesIO(f.read()),
                    separator=";",
                    encoding="latin1",
                    ignore_errors=True,
                    infer_schema_length=10000,
                )

            for row in df_meta.iter_rows(named=True):
                cnpj = clean_cnpj(row.get("CNPJ_CIA"))
                dt_ref = str(row.get("DT_REFER", "")).strip()
                try:
                    versao = int(row.get("VERSAO", 1))
                except (ValueError, TypeError):
                    versao = 1

                dt_receb = str(row.get("DT_RECEB", "")).strip()
                id_doc = str(row.get("ID_DOC", "")).strip()
                link_doc = str(row.get("LINK_DOC", "")).strip()

                if cnpj and dt_ref:
                    meta_map[(cnpj, dt_ref, versao)] = (dt_receb, id_doc, link_doc)
        except Exception as e:
            logger.warning("Failed to parse filing metadata from %s: %s", root_csv_name, e)

        return meta_map

    def parse(
        self,
        file_path: Path,
        target_statement_types: Optional[List[str]] = None,
        consolidated_only: bool = True,
        **kwargs,
    ) -> pl.DataFrame:
        """Parse all financial statement CSVs from a DFP or ITR ZIP package."""
        if not file_path.exists():
            raise FileNotFoundError(f"Statements file not found: {file_path}")

        logger.info("Parsing CVM financial statements package: %s", file_path)
        is_itr = "itr" in file_path.name.lower()
        period_type = "QUARTERLY" if is_itr else "ANNUAL"
        now_ts = datetime.now(timezone.utc).isoformat()
        source_file = file_path.name

        frames: List[pl.DataFrame] = []

        with zipfile.ZipFile(file_path, "r") as z:
            # 1. Read metadata from root csv (e.g. dfp_cia_aberta_2023.csv)
            root_candidates = [f for f in z.namelist() if f == f"{file_path.stem}.csv"]
            meta_map = {}
            if root_candidates:
                meta_map = self._extract_filing_metadata(z, root_candidates[0])

            # 2. Iterate through statement files
            for internal_name in z.namelist():
                # Identify statement type and consolidation
                matched_key = None
                for key in STATEMENT_TYPE_MAP:
                    if f"_{key}_" in internal_name or internal_name.endswith(f"_{key}.csv"):
                        matched_key = key
                        break

                if not matched_key:
                    continue

                stmt_type, is_con = STATEMENT_TYPE_MAP[matched_key]
                if consolidated_only and not is_con:
                    continue
                if target_statement_types and stmt_type not in target_statement_types:
                    continue

                logger.debug("Reading statement CSV: %s", internal_name)
                with z.open(internal_name) as f:
                    content = f.read()

                try:
                    df = pl.read_csv(
                        io.BytesIO(content),
                        separator=";",
                        encoding="latin1",
                        quote_char=None,
                        ignore_errors=True,
                        infer_schema_length=10000,
                    )
                except Exception as e:
                    logger.warning("Error reading %s in %s: %s", internal_name, file_path.name, e)
                    continue

                if df.is_empty():
                    continue

                # Ensure required columns exist
                has_dt_ini = "DT_INI_EXERC" in df.columns
                has_escala = "ESCALA_MOEDA" in df.columns
                has_ordem = "ORDEM_EXERC" in df.columns

                # Select and normalize columns
                stmt_df = df.select([
                    pl.col("CNPJ_CIA").cast(pl.Utf8).map_elements(clean_cnpj, return_dtype=pl.Utf8).alias("cnpj"),
                    pl.col("CD_CVM").cast(pl.Utf8).map_elements(clean_cvm_code, return_dtype=pl.Utf8).alias("cd_cvm"),
                    pl.col("DT_REFER").cast(pl.Utf8).alias("reference_date"),
                    pl.col("VERSAO").cast(pl.Int32, strict=False).fill_null(1).alias("filing_version"),
                    pl.lit(stmt_type, dtype=pl.Utf8).alias("statement_type"),
                    pl.lit(is_con, dtype=pl.Boolean).alias("consolidated"),
                    pl.col("CD_CONTA").cast(pl.Utf8).str.strip_chars().alias("account_code"),
                    pl.col("DS_CONTA").cast(pl.Utf8).str.strip_chars().alias("account_name"),
                    pl.col("VL_CONTA").cast(pl.Float64, strict=False).alias("value"),
                    pl.col("ESCALA_MOEDA").cast(pl.Utf8).str.strip_chars().alias("scale") if has_escala else pl.lit("UNIDADE", dtype=pl.Utf8).alias("scale"),
                    pl.col("MOEDA").cast(pl.Utf8).str.strip_chars().alias("currency") if "MOEDA" in df.columns else pl.lit("REAL", dtype=pl.Utf8).alias("currency"),
                    pl.col("ORDEM_EXERC").cast(pl.Utf8).str.strip_chars().alias("exercise_order") if has_ordem else pl.lit("ÚLTIMO", dtype=pl.Utf8).alias("exercise_order"),
                    pl.col("DT_INI_EXERC").cast(pl.Utf8).alias("start_date") if has_dt_ini else pl.lit(None, dtype=pl.Utf8).alias("start_date"),
                    pl.col("DT_FIM_EXERC").cast(pl.Utf8).alias("end_date") if "DT_FIM_EXERC" in df.columns else pl.col("DT_REFER").cast(pl.Utf8).alias("end_date"),
                ])

                frames.append(stmt_df)

        if not frames:
            logger.warning("No financial statements parsed from %s", file_path)
            return pl.DataFrame()

        combined = pl.concat(frames)

        # Build company_id, fiscal_year, quarter, filing_date
        result = combined.with_columns([
            pl.struct(["cd_cvm", "cnpj"]).map_elements(
                lambda s: build_company_id(s["cd_cvm"], s["cnpj"]),
                return_dtype=pl.Utf8
            ).alias("company_id"),
            pl.col("reference_date").map_elements(
                lambda d: parse_date(d).year if parse_date(d) else 0,
                return_dtype=pl.Int32
            ).alias("fiscal_year"),
            pl.col("reference_date").map_elements(
                lambda d: quarter_from_date(parse_date(d)) if parse_date(d) else 0,
                return_dtype=pl.Int32
            ).alias("quarter"),
            pl.lit(period_type, dtype=pl.Utf8).alias("period_type"),
            pl.lit("CVM_ENET", dtype=pl.Utf8).alias("source"),
            pl.lit(source_file, dtype=pl.Utf8).alias("source_file"),
            pl.lit(now_ts, dtype=pl.Utf8).alias("ingestion_timestamp"),
        ])

        # Attach filing_date from metadata map
        if meta_map:
            result = result.with_columns([
                pl.struct(["cnpj", "reference_date", "filing_version"]).map_elements(
                    lambda s: meta_map.get((s["cnpj"], s["reference_date"], s["filing_version"]), (None, None, None))[0],
                    return_dtype=pl.Utf8
                ).alias("filing_date")
            ])
        else:
            result = result.with_columns(pl.lit(None, dtype=pl.Utf8).alias("filing_date"))

        # Multiply value by scale factor if scale is MIL (thousands)
        # Note: We preserve original value and also normalize value to base unit
        result = result.with_columns([
            pl.when(pl.col("scale").str.to_uppercase() == "MIL")
            .then(pl.col("value") * 1000.0)
            .otherwise(pl.col("value"))
            .alias("value_normalized")
        ])

        logger.info("Parsed %d statement line items from %s", len(result), source_file)
        return result
