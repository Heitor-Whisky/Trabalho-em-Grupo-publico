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
    "DRA_con": ("DRA", True),
    "DRA_ind": ("DRA", False),
    "DMPL_con": ("DMPL", True),
    "DMPL_ind": ("DMPL", False),
    "DVA_con": ("DVA", True),
    "DVA_ind": ("DVA", False),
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

    def _extract_filing_metadata(
        self, zf: zipfile.ZipFile, root_csv_name: str
    ) -> Dict[Tuple[str, str, int], Tuple[Optional[str], str, str]]:
        """Extract mapping of (cnpj, reference_date, version) -> (filing_date, id_doc, link_doc)."""
        meta_map: Dict[Tuple[str, str, int], Tuple[Optional[str], str, str]] = {}
        if root_csv_name not in zf.namelist():
            return meta_map

        try:
            with zf.open(root_csv_name) as f:
                df_meta = pl.read_csv(
                    io.BytesIO(f.read()),
                    separator=";",
                    encoding="latin1",
                    ignore_errors=False,
                    infer_schema=False,
                )

            for row in df_meta.iter_rows(named=True):
                cnpj = clean_cnpj(row.get("CNPJ_CIA"))
                dt_ref = str(row.get("DT_REFER", "")).strip()
                try:
                    versao = int(row.get("VERSAO", 1))
                except (ValueError, TypeError):
                    versao = 1

                # A missing delivery date stays null, so the counts of absent filing dates see it.
                dt_receb = (row.get("DT_RECEB") or "").strip() or None
                id_doc = str(row.get("ID_DOC", "")).strip()
                link_doc = str(row.get("LINK_DOC", "")).strip()

                if cnpj and dt_ref:
                    meta_map[(cnpj, dt_ref, versao)] = (dt_receb, id_doc, link_doc)
        except Exception as e:
            raise ValueError(f"Invalid filing metadata: {root_csv_name}") from e

        return meta_map

    def parse(
        self,
        file_path: Path,
        target_statement_types: Optional[List[str]] = None,
        consolidated_only: bool = False,
        company_cvm_codes=None,
        start_reference_date=None,
        end_reference_date=None,
        **kwargs,
    ) -> pl.DataFrame:
        """Parse all financial statement CSVs from a DFP or ITR ZIP package."""
        if not file_path.exists():
            raise FileNotFoundError(f"Statements file not found: {file_path}")
        from marketdata.sources.cvm.validation import validate_cvm_package, CVMContentError
        validation = kwargs.get('_content_validation') or validate_cvm_package(file_path)
        if not validation['usable']:
            raise CVMContentError(validation)

        logger.info("Parsing CVM financial statements package: %s", file_path)
        is_itr = "itr" in file_path.name.lower()
        period_type = "QUARTERLY" if is_itr else "ANNUAL"
        now_ts = datetime.now(timezone.utc).isoformat()
        from marketdata.utils.files import compute_file_sha256

        source_file = file_path.name
        source_hash = compute_file_sha256(file_path)

        frames: List[pl.DataFrame] = []

        with zipfile.ZipFile(file_path, "r") as z:
            # 1. Read metadata from root csv (e.g. dfp_cia_aberta_2023.csv)
            root_candidates = [validation['root_member']] if validation['root_member'] else []
            meta_map = {}
            if root_candidates:
                meta_map = self._extract_filing_metadata(z, root_candidates[0])

            # 2. Iterate through statement files
            for internal_name in z.namelist():
                if internal_name not in validation['usable_members']:
                    continue
                # Identify statement type and consolidation
                matched_key = None
                for key in STATEMENT_TYPE_MAP:
                    if f"_{key}_" in internal_name or internal_name.endswith(
                        f"_{key}.csv"
                    ):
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
                        quote_char='"',
                        ignore_errors=False,
                        infer_schema=False,
                    )
                except pl.exceptions.ComputeError as e:
                    # Some official files have literal, unescaped quotes in DS_CONTA.
                    # Accept delimiter-only parsing only if EVERY physical row has the exact width.
                    lines = content.decode("latin1").splitlines()
                    width = len(lines[0].split(";"))
                    if any(len(line.split(";")) != width for line in lines if line):
                        raise ValueError(
                            f"Invalid statement CSV structure: {internal_name}"
                        ) from e
                    logger.warning(
                        "Literal-quote fallback with validated column counts: %s",
                        internal_name,
                    )
                    df = pl.read_csv(
                        io.BytesIO(content),
                        separator=";",
                        encoding="latin1",
                        quote_char=None,
                        infer_schema=False,
                    )
                    df = df.with_columns(
                        pl.all().str.strip_prefix('"').str.strip_suffix('"')
                    )

                df = df.with_row_index("source_row", offset=2)
                # Optional research scope is applied before normalization and
                # materializing the long-form output. Default ingestion is unchanged.
                if company_cvm_codes is not None:
                    df = df.filter(pl.col("CD_CVM").str.replace_all(r"\D", "").str.pad_start(6, "0").is_in(list(company_cvm_codes)))
                if start_reference_date:
                    df = df.filter(pl.col("DT_REFER") >= str(start_reference_date))
                if end_reference_date:
                    df = df.filter(pl.col("DT_REFER") <= str(end_reference_date))
                if df.is_empty():
                    continue

                # Ensure required columns exist
                has_dt_ini = "DT_INI_EXERC" in df.columns
                has_escala = "ESCALA_MOEDA" in df.columns
                has_ordem = "ORDEM_EXERC" in df.columns

                # Select and normalize columns
                stmt_df = df.select(
                    [
                        pl.col("source_row"),
                        pl.lit(internal_name).alias("source_csv"),
                        (pl.col("COLUNA_DF") if "COLUNA_DF" in df.columns else pl.lit(None, dtype=pl.String)).alias("equity_column"),
                        (pl.col("ST_CONTA_FIXA") if "ST_CONTA_FIXA" in df.columns else pl.lit(None, dtype=pl.String)).alias("fixed_account"),
                        pl.col("VL_CONTA").alias("value_original_text"),
                        pl.col("CNPJ_CIA")
                        .str.replace_all(r"\D", "")
                        .str.pad_start(14, "0")
                        .alias("cnpj"),
                        pl.col("CD_CVM")
                        .str.replace_all(r"\D", "")
                        .str.pad_start(6, "0")
                        .alias("cd_cvm"),
                        pl.col("DT_REFER").cast(pl.Utf8).alias("reference_date"),
                        pl.col("VERSAO")
                        .cast(pl.Int32, strict=True)
                        .alias("filing_version"),
                        pl.lit(stmt_type, dtype=pl.Utf8).alias("statement_type"),
                        pl.lit(is_con, dtype=pl.Boolean).alias("consolidated"),
                        pl.col("CD_CONTA")
                        .cast(pl.Utf8)
                        .str.strip_chars()
                        .alias("account_code"),
                        pl.col("DS_CONTA")
                        .cast(pl.Utf8)
                        .str.strip_chars()
                        .alias("account_name"),
                        pl.col("VL_CONTA")
                        .str.replace_all(",", ".")
                        .cast(pl.Float64, strict=True)
                        .alias("value"),
                        (
                            pl.col("ESCALA_MOEDA")
                            .cast(pl.Utf8)
                            .str.strip_chars()
                            .alias("scale")
                            if has_escala
                            else pl.lit("UNIDADE", dtype=pl.Utf8).alias("scale")
                        ),
                        (
                            pl.col("MOEDA")
                            .cast(pl.Utf8)
                            .str.strip_chars()
                            .alias("currency")
                            if "MOEDA" in df.columns
                            else pl.lit("REAL", dtype=pl.Utf8).alias("currency")
                        ),
                        (
                            pl.col("ORDEM_EXERC")
                            .cast(pl.Utf8)
                            .str.strip_chars()
                            .alias("exercise_order")
                            if has_ordem
                            else pl.lit("ÚLTIMO", dtype=pl.Utf8).alias("exercise_order")
                        ),
                        (
                            pl.col("DT_INI_EXERC").cast(pl.Utf8).alias("start_date")
                            if has_dt_ini
                            else pl.lit(None, dtype=pl.Utf8).alias("start_date")
                        ),
                        (
                            pl.col("DT_FIM_EXERC").cast(pl.Utf8).alias("end_date")
                            if "DT_FIM_EXERC" in df.columns
                            else pl.col("DT_REFER").cast(pl.Utf8).alias("end_date")
                        ),
                    ]
                )

                frames.append(stmt_df)

        if not frames:
            logger.warning("No financial statements parsed from %s", file_path)
            return pl.DataFrame()

        combined = pl.concat(frames)

        required = ["company_id", "fiscal_year", "quarter"]
        result = combined.with_columns(
            pl.when(pl.col("cd_cvm").is_not_null() & (pl.col("cd_cvm") != ""))
            .then(pl.concat_str([pl.lit("BR_CVM_"), pl.col("cd_cvm")]))
            .otherwise(pl.concat_str([pl.lit("BR_CNPJ_"), pl.col("cnpj")]))
            .alias("company_id"),
            pl.col("reference_date")
            .str.to_date(strict=True)
            .dt.year()
            .alias("fiscal_year"),
            pl.col("reference_date")
            .str.to_date(strict=True)
            .dt.quarter()
            .cast(pl.Int32)
            .alias("quarter"),
            pl.lit(period_type).alias("period_type"),
            pl.lit("CVM_ENET").alias("source"),
            pl.lit(source_file).alias("source_file"),
            pl.lit(source_hash).alias("source_sha256"),
            pl.lit(now_ts).alias("ingestion_timestamp"),
        )
        if meta_map:
            metadata = pl.DataFrame(
                [
                    {
                        "cnpj": k[0],
                        "reference_date": k[1],
                        "filing_version": k[2],
                        "filing_date": v[0],
                        "document_id": v[1],
                        "document_url": v[2],
                    }
                    for k, v in meta_map.items()
                ],
                schema_overrides={
                    "filing_version": pl.Int32,
                    "filing_date": pl.String,
                    "document_id": pl.String,
                    "document_url": pl.String,
                },
            )
            result = result.join(
                metadata,
                on=["cnpj", "reference_date", "filing_version"],
                how="left",
                validate="m:1",
            )
        else:
            result = result.with_columns(
                [
                    pl.lit(None, dtype=pl.String).alias(c)
                    for c in ["filing_date", "document_id", "document_url"]
                ]
            )

        # Multiply value by scale factor if scale is MIL (thousands)
        # Note: We preserve original value and also normalize value to base unit
        result = result.with_columns(
            [
                pl.when(
                    (pl.col("scale").str.to_uppercase() == "MIL")
                    & ~pl.col("account_code").str.starts_with("3.99")
                )
                .then(pl.col("value") * 1000.0)
                .otherwise(pl.col("value"))
                .alias("value_normalized")
            ]
        )

        result = result.with_columns(
            [
                pl.when(pl.col("account_code").str.starts_with("3.99"))
                .then(pl.lit("BRL/share"))
                .otherwise(pl.lit("BRL"))
                .alias("unit"),
            ]
        )
        if result.filter(
            ~pl.col("scale").str.to_uppercase().is_in(["MIL", "UNIDADE", "UNIDADES"])
        ).height:
            raise ValueError("Unsupported monetary scale")
        if result.filter(
            ~pl.col("currency").str.to_uppercase().is_in(["REAL", "REAIS", "BRL"])
        ).height:
            raise ValueError(
                "Unsupported financial currency; conversion to BRL is not implicit"
            )
        if result.filter(
            pl.col("value_normalized").is_not_null()
            & ~pl.col("value_normalized").is_finite()
        ).height:
            raise ValueError("Non-finite financial value")
        logger.info("Parsed %d statement line items from %s", len(result), source_file)
        import json
        return result.with_columns(pl.lit(validation['status']).alias('source_content_status'),
            pl.lit(json.dumps(validation['issues'],ensure_ascii=False)).alias('source_content_issues'))
