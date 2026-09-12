"""Silver normalization layer: normalizes, links entities and builds canonical domain tables."""

import logging
from pathlib import Path
from typing import Optional
import polars as pl

from marketdata.config import AppConfig, load_config
from marketdata.sources.b3.corporate_actions import CorporateActionsAdapter

logger = logging.getLogger(__name__)


class SilverPipeline:
    """Consolidates and normalizes bronze datasets into canonical silver domain Parquet files."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or load_config()

    def build_companies(self) -> Path:
        """Consolidate companies table in silver/companies.parquet."""
        bronze_cad = self.config.storage.bronze_dir / "cvm_cad.parquet"
        out_file = self.config.storage.silver_dir / "companies.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        if not bronze_cad.exists():
            logger.warning("Bronze cadastral file not found: %s", bronze_cad)
            return out_file

        df = pl.read_parquet(bronze_cad)
        df_clean = df.unique(subset=["company_id"]).sort("corporate_name")
        df_clean.write_parquet(out_file)
        logger.info("Built silver companies table at %s (%d rows)", out_file, len(df_clean))
        return out_file

    def build_securities(self) -> Path:
        """Consolidate securities table in silver/securities.parquet, linking tickers to companies."""
        out_file = self.config.storage.silver_dir / "securities.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        # 1. Read bronze companies to create cnpj -> company_id map
        companies_file = self.config.storage.silver_dir / "companies.parquet"
        if not companies_file.exists():
            self.build_companies()

        cnpj_map = {}
        if companies_file.exists():
            df_comp = pl.read_parquet(companies_file)
            for r in df_comp.select(["cnpj", "company_id"]).iter_rows():
                if r[0] and r[1]:
                    cnpj_map[r[0]] = r[1]

        # 2. Read all bronze FCA files
        fca_dir = self.config.storage.bronze_dir / "cvm_fca"
        fca_files = list(fca_dir.glob("*.parquet"))

        frames = []
        for f in fca_files:
            try:
                df_fca = pl.read_parquet(f)
                frames.append(df_fca)
            except Exception as e:
                logger.warning("Error reading %s: %s", f, e)

        # 3. Read cotahist to get tickers, names, and ISINs
        cotahist_dir = self.config.storage.bronze_dir / "b3_cotahist"
        cota_files = list(cotahist_dir.glob("*.parquet"))
        cota_frames = []
        for f in cota_files:
            try:
                df_c = pl.read_parquet(f).select(["ticker", "isin", "short_name", "share_spec"]).unique(subset=["ticker"])
                cota_frames.append(df_c)
            except Exception as e:
                logger.warning("Error reading %s: %s", f, e)

        cota_df = pl.concat(cota_frames).unique(subset=["ticker"]) if cota_frames else pl.DataFrame()

        if frames:
            combined_fca = pl.concat(frames).unique(subset=["ticker", "cnpj"])
            # Join with cnpj_map to assign company_id
            securities_df = combined_fca.with_columns([
                pl.col("cnpj").map_elements(lambda c: cnpj_map.get(c, None), return_dtype=pl.Utf8).alias("company_id")
            ])
            # Join with cotahist ISIN if missing in FCA
            if not cota_df.is_empty():
                securities_df = securities_df.join(
                    cota_df.select(["ticker", "isin"]),
                    on="ticker",
                    how="left",
                    suffix="_cota"
                ).with_columns([
                    pl.coalesce(["isin", "isin_cota"]).alias("isin")
                ]).drop(["isin_cota"])
        elif not cota_df.is_empty():
            # Fallback to COTAHIST tickers
            securities_df = cota_df.select([
                pl.col("ticker").alias("security_id"),
                pl.lit(None, dtype=pl.Utf8).alias("company_id"),
                pl.col("ticker"),
                pl.col("isin"),
                pl.col("share_spec").alias("share_class"),
                pl.lit("SHARES", dtype=pl.Utf8).alias("security_type"),
                pl.lit(None, dtype=pl.Utf8).alias("listing_segment"),
                pl.lit(None, dtype=pl.Utf8).alias("start_date"),
                pl.lit(None, dtype=pl.Utf8).alias("end_date"),
                pl.lit(True, dtype=pl.Boolean).alias("active"),
                pl.lit("B3_COTAHIST", dtype=pl.Utf8).alias("source"),
            ])
        else:
            securities_df = pl.DataFrame()

        if not securities_df.is_empty():
            securities_df = securities_df.unique(subset=["security_id"]).sort("ticker")
            securities_df.write_parquet(out_file)
            logger.info("Built silver securities table at %s (%d rows)", out_file, len(securities_df))

        return out_file

    def build_prices_daily(self) -> Path:
        """Consolidate daily quotation prices in silver/prices_daily.parquet."""
        out_file = self.config.storage.silver_dir / "prices_daily.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        cota_dir = self.config.storage.bronze_dir / "b3_cotahist"
        cota_files = sorted(cota_dir.glob("*.parquet"))

        if not cota_files:
            logger.warning("No bronze COTAHIST files found in %s", cota_dir)
            return out_file

        # Read securities to link company_id if available
        sec_file = self.config.storage.silver_dir / "securities.parquet"
        sec_map = {}
        if sec_file.exists():
            df_s = pl.read_parquet(sec_file)
            for r in df_s.select(["ticker", "company_id"]).iter_rows():
                if r[0] and r[1]:
                    sec_map[r[0]] = r[1]

        frames = []
        for f in cota_files:
            try:
                df = pl.read_parquet(f)
                frames.append(df)
            except Exception as e:
                logger.warning("Error reading %s: %s", f, e)

        if not frames:
            return out_file

        combined = pl.concat(frames)

        # Attach company_id
        combined = combined.with_columns([
            pl.col("ticker").map_elements(lambda t: sec_map.get(t, None), return_dtype=pl.Utf8).alias("company_id")
        ])

        # Deduplicate on date, ticker, market_type_code (preserves close_raw strictly)
        clean = combined.unique(subset=["date", "ticker", "market_type_code"]).sort(["ticker", "date"])
        clean.write_parquet(out_file)
        logger.info("Built silver prices_daily table at %s (%d rows)", out_file, len(clean))
        return out_file

    def build_financial_statements(self) -> Path:
        """Consolidate all DFP and ITR statements in silver/financial_statements.parquet."""
        out_file = self.config.storage.silver_dir / "financial_statements.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        stmt_dir = self.config.storage.bronze_dir / "cvm_statements"
        stmt_files = sorted(stmt_dir.glob("*.parquet"))

        if not stmt_files:
            logger.warning("No bronze statements files found in %s", stmt_dir)
            return out_file

        frames = []
        for f in stmt_files:
            try:
                df = pl.read_parquet(f)
                frames.append(df)
            except Exception as e:
                logger.warning("Error reading %s: %s", f, e)

        if not frames:
            return out_file

        combined = pl.concat(frames)

        # Ensure correct deduplication:
        # A statement item is identified by: company_id, reference_date, statement_type, account_code, consolidated, filing_version, exercise_order
        clean = combined.unique(subset=[
            "company_id",
            "reference_date",
            "statement_type",
            "account_code",
            "consolidated",
            "filing_version",
            "exercise_order",
            "start_date",
            "end_date",
        ]).sort(["company_id", "reference_date", "statement_type", "account_code"])

        clean.write_parquet(out_file)
        logger.info("Built silver financial_statements table at %s (%d rows)", out_file, len(clean))
        return out_file

    def build_shares_outstanding(self) -> Path:
        """Consolidate shares outstanding in silver/shares_outstanding.parquet."""
        out_file = self.config.storage.silver_dir / "shares_outstanding.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        shares_dir = self.config.storage.bronze_dir / "cvm_shares"
        shares_files = sorted(shares_dir.glob("*.parquet"))

        if not shares_files:
            return out_file

        frames = []
        for f in shares_files:
            try:
                df = pl.read_parquet(f)
                frames.append(df)
            except Exception as e:
                logger.warning("Error reading %s: %s", f, e)

        if not frames:
            return out_file

        combined = pl.concat(frames)
        clean = combined.unique(subset=["company_id", "reference_date", "share_class", "filing_version"]).sort(["company_id", "reference_date"])
        clean.write_parquet(out_file)
        logger.info("Built silver shares_outstanding table at %s (%d rows)", out_file, len(clean))
        return out_file

    def build_corporate_actions(self) -> Path:
        """Build corporate actions silver table."""
        out_file = self.config.storage.silver_dir / "corporate_actions.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        adapter = CorporateActionsAdapter()
        # Look for custom external file if present
        external_csv = self.config.storage.raw_dir / "b3" / "corporate_actions" / "corporate_actions.csv"
        df = adapter.load_from_csv(external_csv)
        df.write_parquet(out_file)
        logger.info("Built silver corporate_actions table at %s (%d rows)", out_file, len(df))
        return out_file

    def run_all(self) -> None:
        """Execute complete silver consolidation pipeline."""
        logger.info("Starting Silver Pipeline execution...")
        self.build_companies()
        self.build_securities()
        self.build_prices_daily()
        self.build_financial_statements()
        self.build_shares_outstanding()
        self.build_corporate_actions()
        logger.info("Silver Pipeline execution completed.")
