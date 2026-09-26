"""Silver normalization layer: normalizes, links entities and builds canonical domain tables."""

import logging
from pathlib import Path
from typing import Optional
import polars as pl

from marketdata.utils.files import atomic_write_parquet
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
        atomic_write_parquet(out_file, df_clean)
        logger.info(
            "Built silver companies table at %s (%d rows)", out_file, len(df_clean)
        )
        return out_file

    def build_securities(self) -> Path:
        """Consolidate securities table in silver/securities.parquet, linking tickers to companies."""
        out_file = self.config.storage.silver_dir / "securities.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        from marketdata.utils.identifiers import extract_share_class

        companies_file = self.config.storage.silver_dir / "companies.parquet"
        if not companies_file.exists():
            self.build_companies()
        companies = pl.read_parquet(companies_file)
        unique = (
            companies.group_by("cnpj")
            .agg(pl.col("company_id").unique())
            .with_columns(
                pl.when(pl.col("company_id").list.len() == 1)
                .then(pl.col("company_id").list.first())
                .otherwise(None)
                .alias("company_id")
            )
        )
        frames = [
            pl.read_parquet(f)
            for f in sorted(
                (self.config.storage.bronze_dir / "cvm_fca").glob("*.parquet")
            )
        ]
        if not frames:
            raise ValueError("No FCA identity data available")
        aliases = pl.concat(frames, how="diagonal_relaxed").join(
            unique.rename({"company_id": "registry_company"}), on="cnpj", how="left"
        )
        aliases = aliases.with_columns(
            pl.when(pl.col("filing_cvm").is_not_null())
            .then(
                pl.concat_str(
                    [pl.lit("BR_CVM_"), pl.col("filing_cvm").str.pad_start(6, "0")]
                )
            )
            .otherwise(pl.col("registry_company"))
            .alias("company_id")
        ).drop("registry_company")
        # Preserve alias intervals; conflicting companies are never resolved by row order.
        aliases = aliases.sort("source_file", descending=True).unique(
            ["ticker", "cnpj", "start_date", "end_date"], keep="first"
        )
        quote_files = list(
            (self.config.storage.bronze_dir / "b3_cotahist").glob("*.parquet")
        )
        if quote_files:
            quoted = pl.concat(
                [
                    pl.scan_parquet(f).select(["ticker", "isin"]).unique().collect()
                    for f in quote_files
                ]
            ).unique()
            quoted = (
                quoted.group_by("ticker")
                .agg(pl.col("isin").filter(pl.col("isin") != "").unique())
                .with_columns(
                    pl.when(pl.col("isin").list.len() == 1)
                    .then(pl.col("isin").list.first())
                    .otherwise(None)
                    .alias("isin")
                )
            )
            aliases = aliases.drop("isin").join(quoted, on="ticker", how="left")
        aliases = aliases.with_columns(
            pl.when(pl.col("isin").is_not_null() & (pl.col("isin") != ""))
            .then(pl.concat_str([pl.lit("ISIN_"), pl.col("isin")]))
            .when(
                pl.col("company_id").is_not_null()
                & pl.col("share_class").is_in(
                    ["ON", "PN", "PNA", "PNB", "PNC", "PND", "UNT"]
                )
            )
            .then(
                pl.concat_str(
                    [pl.col("company_id"), pl.col("share_class")], separator="_"
                )
            )
            .otherwise(pl.concat_str([pl.lit("UNRESOLVED_"), pl.col("ticker")]))
            .alias("security_id"),
            pl.when(pl.col("company_id").is_null())
            .then(pl.lit("unresolved_company"))
            .otherwise(pl.lit("filing_identity"))
            .alias("identity_quality"),
        )
        atomic_write_parquet(out_file, aliases.sort(["ticker", "start_date"]))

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

        import duckdb

        with duckdb.connect() as con:
            paths = [str(f.resolve()) for f in cota_files]
            con.from_parquet(paths).create_view("raw_quotes")
            con.execute(
                "CREATE VIEW quotes AS SELECT * FROM raw_quotes QUALIFY row_number() OVER (PARTITION BY date,ticker,market_type_code,isin,dist_number ORDER BY ingestion_timestamp DESC)=1"
            )
            sec = self.config.storage.silver_dir / "securities.parquet"
            con.from_parquet(str(sec.resolve())).create_view("aliases")
            con.sql(
                """
              WITH matched AS (
                SELECT q.*, a.company_id AS matched_company, CASE WHEN length(q.isin)=12 THEN 'ISIN_'||q.isin ELSE a.security_id END AS matched_security,
                  count(DISTINCT a.company_id || a.security_id) OVER (PARTITION BY q.date,q.ticker,q.market_type_code,q.isin,q.dist_number) matches,
                  row_number() OVER (PARTITION BY q.date,q.ticker,q.market_type_code,q.isin,q.dist_number ORDER BY a.start_date DESC NULLS LAST) rn
                FROM quotes q LEFT JOIN (SELECT DISTINCT ticker,company_id,security_id,start_date,end_date,isin FROM aliases) a
                ON q.ticker=a.ticker AND (a.isin IS NULL OR a.isin=q.isin) AND (a.start_date IS NULL OR q.date>=a.start_date)
                   AND (a.end_date IS NULL OR q.date<=a.end_date)
              ) SELECT * EXCLUDE(matched_company,matched_security,matches,rn,security_id),
                CASE WHEN matches=1 THEN matched_company END company_id,
                CASE WHEN matches=1 THEN matched_security ELSE 'UNRESOLVED_'||ticker END security_id,
                CASE WHEN matches=1 THEN 'resolved' ELSE 'unresolved_or_ambiguous' END identity_quality
              FROM matched WHERE rn=1 ORDER BY ticker,date
            """
            ).write_parquet(str(out_file), compression="zstd", row_group_size=100000)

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

        keys = [
            "company_id",
            "reference_date",
            "statement_type",
            "account_code",
            "consolidated",
            "period_type",
            "filing_version",
            "exercise_order",
            "start_date",
            "end_date",
        ]
        lazy = pl.scan_parquet(stmt_files)
        # Keep conflicting source rows for audit; analytical selectors exclude affected current filings.
        clean = (
            lazy.with_columns(
                (pl.col("value_normalized").n_unique().over(keys) > 1).alias(
                    "value_conflict"
                )
            )
            .unique(subset=keys + ["value_normalized"], keep="first")
            .sort(["company_id", "reference_date", "statement_type", "account_code"])
        )
        clean.sink_parquet(out_file, compression="zstd", row_group_size=100000)
        count = pl.scan_parquet(out_file).select(pl.len()).collect().item()
        logger.info(
            "Built silver financial_statements table at %s (%d rows)", out_file, count
        )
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
                raise ValueError(f"Cannot read partition: {f}") from e

        if not frames:
            return out_file

        combined = pl.concat(frames, how="diagonal_relaxed")
        clean = combined.unique(
            subset=["company_id", "reference_date", "share_class", "filing_version"]
        ).sort(["company_id", "reference_date"])
        atomic_write_parquet(out_file, clean)
        logger.info(
            "Built silver shares_outstanding table at %s (%d rows)",
            out_file,
            len(clean),
        )
        return out_file

    def build_corporate_actions(self) -> Path:
        """Build corporate actions silver table."""
        out_file = self.config.storage.silver_dir / "corporate_actions.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        adapter = CorporateActionsAdapter()
        # Look for custom external file if present
        external_csv = (
            self.config.storage.raw_dir
            / "b3"
            / "corporate_actions"
            / "corporate_actions.csv"
        )
        df = adapter.load_from_csv(external_csv)
        atomic_write_parquet(out_file, df)
        logger.info(
            "Built silver corporate_actions table at %s (%d rows)", out_file, len(df)
        )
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
