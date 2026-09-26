"""Parser for CVM shares outstanding from capital composition reports."""

from datetime import datetime, timezone
import io
import logging
from pathlib import Path
from typing import Optional
import zipfile
import polars as pl

from marketdata.sources.base import BaseParser
from marketdata.utils.identifiers import build_company_id, clean_cnpj, clean_cvm_code

logger = logging.getLogger(__name__)


class SharesOutstandingParser(BaseParser):
    """Parses composicao_capital from DFP/ITR ZIP files to build shares_outstanding history."""

    def parse(self, file_path: Path, **kwargs) -> pl.DataFrame:
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        logger.info("Parsing CVM capital composition file: %s", file_path)
        now_ts = datetime.now(timezone.utc).isoformat()
        source_file = file_path.name

        with zipfile.ZipFile(file_path, "r") as z:
            target = [f for f in z.namelist() if "composicao_capital" in f.lower()]
            if not target:
                logger.warning("No composicao_capital CSV found in %s", file_path)
                return pl.DataFrame()

            csv_name = target[0]
            with z.open(csv_name) as f:
                content = f.read()

        df = pl.read_csv(
            io.BytesIO(content),
            separator=";",
            encoding="latin1",
            ignore_errors=False,
            infer_schema=False,
        )

        # Expected columns: CNPJ_CIA, DT_REFER, VERSAO, QT_ACAO_ORDIN_CAP_INTEGR, QT_ACAO_PREF_CAP_INTEGR, QT_ACAO_TOTAL_CAP_INTEGR
        if "CNPJ_CIA" not in df.columns or "DT_REFER" not in df.columns:
            logger.warning("Missing required columns in %s", csv_name)
            return pl.DataFrame()

        if "CD_CVM" not in df.columns:
            with zipfile.ZipFile(file_path) as archive:
                with archive.open(file_path.stem + ".csv") as meta:
                    metadata = pl.read_csv(
                        io.BytesIO(meta.read()),
                        separator=";",
                        encoding="latin1",
                        infer_schema=False,
                    )
            join_cols = ["CNPJ_CIA", "DT_REFER", "VERSAO"]
            metadata = metadata.select(join_cols + ["CD_CVM", "DT_RECEB"]).unique(
                join_cols
            )
            df = df.join(metadata, on=join_cols, how="left", validate="m:1")
        has_cd_cvm = "CD_CVM" in df.columns

        # Convert to tidy shares outstanding format: one row per share_class (ON, PN, TOTAL)
        base = df.select(
            [
                pl.col("CNPJ_CIA")
                .cast(pl.Utf8)
                .map_elements(clean_cnpj, return_dtype=pl.Utf8)
                .alias("cnpj"),
                (
                    pl.col("CD_CVM")
                    .cast(pl.Utf8)
                    .map_elements(clean_cvm_code, return_dtype=pl.Utf8)
                    .alias("cd_cvm")
                    if has_cd_cvm
                    else pl.lit(None, dtype=pl.Utf8).alias("cd_cvm")
                ),
                pl.col("DT_REFER").cast(pl.Utf8).alias("reference_date"),
                pl.col("VERSAO").cast(pl.Int32, strict=True).alias("filing_version"),
                (
                    pl.col("DT_RECEB")
                    if "DT_RECEB" in df.columns
                    else pl.lit(None, dtype=pl.String)
                ).alias("filing_date"),
                pl.col("QT_ACAO_ORDIN_CAP_INTEGR")
                .cast(pl.Int64, strict=True)
                .alias("shares_on"),
                pl.col("QT_ACAO_PREF_CAP_INTEGR")
                .cast(pl.Int64, strict=True)
                .alias("shares_pn"),
                pl.col("QT_ACAO_TOTAL_CAP_INTEGR")
                .cast(pl.Int64, strict=True)
                .alias("shares_total"),
                (
                    pl.col("QT_ACAO_ORDIN_TESOURO")
                    .cast(pl.Int64, strict=True)
                    .alias("treasury_on")
                    if "QT_ACAO_ORDIN_TESOURO" in df.columns
                    else pl.lit(None, dtype=pl.Int64).alias("treasury_on")
                ),
                (
                    pl.col("QT_ACAO_PREF_TESOURO")
                    .cast(pl.Int64, strict=True)
                    .alias("treasury_pn")
                    if "QT_ACAO_PREF_TESOURO" in df.columns
                    else pl.lit(None, dtype=pl.Int64).alias("treasury_pn")
                ),
                (
                    pl.col("QT_ACAO_TOTAL_TESOURO")
                    .cast(pl.Int64, strict=True)
                    .alias("treasury_total")
                    if "QT_ACAO_TOTAL_TESOURO" in df.columns
                    else pl.lit(None, dtype=pl.Int64).alias("treasury_total")
                ),
            ]
        ).with_columns(
            [
                pl.struct(["cd_cvm", "cnpj"])
                .map_elements(
                    lambda s: build_company_id(s["cd_cvm"], s["cnpj"]),
                    return_dtype=pl.Utf8,
                )
                .alias("company_id")
            ]
        )

        # Unpivot to canonical shares_outstanding schema: (company_id, reference_date, share_class, shares_outstanding)
        frames = []
        for s_class, col_name, treas_col in [
            ("ON", "shares_on", "treasury_on"),
            ("PN", "shares_pn", "treasury_pn"),
            ("TOTAL", "shares_total", "treasury_total"),
        ]:
            sub = base.select(
                [
                    pl.col("company_id"),
                    pl.col("cnpj"),
                    pl.col("cd_cvm"),
                    pl.col("reference_date"),
                    pl.col("filing_version"),
                    pl.lit(s_class, dtype=pl.Utf8).alias("share_class"),
                    pl.col(col_name).alias("shares_issued"),
                    (pl.col(col_name) - pl.col(treas_col)).alias("shares_outstanding"),
                    pl.col("filing_date"),
                    pl.col(treas_col).alias("treasury_shares"),
                    pl.lit("CVM_COMP_CAPITAL", dtype=pl.Utf8).alias("source"),
                    pl.lit(source_file, dtype=pl.Utf8).alias("source_file"),
                    pl.lit(now_ts, dtype=pl.Utf8).alias("ingestion_timestamp"),
                ]
            )
            frames.append(sub)

        combined = pl.concat(frames)
        if combined.filter(
            (pl.col("shares_outstanding") < 0) | (pl.col("shares_issued") < 0)
        ).height:
            raise ValueError("Negative shares count after treasury deduction")
        return combined
