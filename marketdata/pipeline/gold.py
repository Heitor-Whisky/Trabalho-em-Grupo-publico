"""Gold layer: standalone quarterly transformations and audited fundamentals derivation."""

from datetime import datetime, timezone
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import polars as pl
import yaml

from marketdata.config import AppConfig, load_config
from marketdata.utils.dates import parse_date

logger = logging.getLogger(__name__)


class GoldPipeline:
    """Calculates quarterly standalone metrics and builds standardized fundamental metrics."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or load_config()
        self.mapping_file = Path("config/account_mappings.yaml")
        if not self.mapping_file.exists():
            self.mapping_file = Path(__file__).parent.parent.parent / "config" / "account_mappings.yaml"

    def _load_mappings(self) -> Dict[str, Any]:
        """Load accounting definitions and formula configurations."""
        if self.mapping_file.exists():
            with open(self.mapping_file, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        return {}

    def build_quarterly_financials(self) -> Path:
        """Derive value_quarter and value_ytd for all flow statements (DRE, DFC)."""
        silver_stmt = self.config.storage.silver_dir / "financial_statements.parquet"
        out_file = self.config.storage.gold_dir / "financial_statements_quarterly.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        if not silver_stmt.exists():
            logger.warning("Silver financial statements not found: %s", silver_stmt)
            return out_file

        df = pl.read_parquet(silver_stmt)

        # Filter latest version for each (company_id, reference_date, statement_type, account_code, consolidated)
        df_latest = df.sort("filing_version", descending=True).unique(
            subset=["company_id", "reference_date", "statement_type", "account_code", "consolidated", "exercise_order"],
            keep="first"
        )

        # Separate stock accounts (BPA, BPP) from flow accounts (DRE, DFC_MI, DFC_MD)
        stock_stmts = ["BPA", "BPP"]
        flow_stmts = ["DRE", "DFC_MI", "DFC_MD"]

        df_stock = df_latest.filter(pl.col("statement_type").is_in(stock_stmts)).with_columns([
            pl.col("value_normalized").alias("value_ytd"),
            pl.col("value_normalized").alias("value_quarter"),
        ])

        df_flow = df_latest.filter(pl.col("statement_type").is_in(flow_stmts))

        if df_flow.is_empty():
            df_combined = df_stock
        else:
            # Sort flow statements by company, statement, account, year, and quarter
            # For flow accounts:
            # When CVM reports standalone directly (start_date month matches quarter start):
            # Q1: start month 1, end month 3
            # Q2 standalone: start month 4, end month 6
            # Q3 standalone: start month 7, end month 9
            # Q4 standalone: DFP full year minus Q3 9M YTD

            df_flow_sorted = df_flow.sort([
                "company_id",
                "statement_type",
                "account_code",
                "consolidated",
                "fiscal_year",
                "quarter",
                "exercise_order"
            ])

            # For each company and account, calculate quarter delta from YTD if standalone is not directly reported
            # We can use lag(value_normalized) over (company_id, statement_type, account_code, consolidated, fiscal_year)
            df_flow_calc = df_flow_sorted.with_columns([
                pl.col("value_normalized").alias("value_ytd"),
                pl.col("value_normalized").shift(1).over([
                    "company_id", "statement_type", "account_code", "consolidated", "fiscal_year"
                ]).alias("prev_ytd")
            ]).with_columns([
                pl.when(pl.col("quarter") == 1)
                .then(pl.col("value_ytd"))
                .when(pl.col("prev_ytd").is_not_null())
                .then(pl.col("value_ytd") - pl.col("prev_ytd"))
                .otherwise(pl.col("value_ytd"))
                .alias("value_quarter")
            ]).drop("prev_ytd")

            df_combined = pl.concat([df_stock, df_flow_calc], how="diagonal")

        df_combined.write_parquet(out_file)
        logger.info("Saved quarterly financials with value_quarter to %s (%d rows)", out_file, len(df_combined))
        return out_file

    def build_fundamentals(self) -> Path:
        """Derive standard fundamental metrics with audited formula lineage."""
        out_file = self.config.storage.gold_dir / "fundamentals.parquet"
        out_file.parent.mkdir(parents=True, exist_ok=True)

        q_file = self.config.storage.gold_dir / "financial_statements_quarterly.parquet"
        if not q_file.exists():
            self.build_quarterly_financials()

        if not q_file.exists():
            return out_file

        df_q = pl.read_parquet(q_file).filter(
            (pl.col("consolidated") == True) & (pl.col("exercise_order") == "ÚLTIMO")
        )

        mappings = self._load_mappings()
        now_ts = datetime.now(timezone.utc).isoformat()

        # Map CVM accounts to standard metrics:
        # revenue, gross_profit, ebit, net_income
        # total_assets, current_assets, cash_and_equivalents, current_liabilities, non_current_liabilities, equity, short_term_debt, long_term_debt
        # cfo, capex
        metric_code_targets = {
            "revenue": ["3.01"],
            "gross_profit": ["3.03"],
            "ebit": ["3.05"],
            "net_income": ["3.11", "3.09"],
            "total_assets": ["1"],
            "current_assets": ["1.01"],
            "cash_and_equivalents": ["1.01.01", "1.01.02"],
            "total_liabilities_and_equity": ["2"],
            "current_liabilities": ["2.01"],
            "non_current_liabilities": ["2.02"],
            "equity": ["2.03"],
            "short_term_debt": ["2.01.04"],
            "long_term_debt": ["2.02.01"],
            "cfo": ["6.01"],
            "capex": ["6.02.01", "6.02.02"],
        }

        # Filter rows matching these target codes
        all_targets = [c for codes in metric_code_targets.values() for c in codes]
        df_target = df_q.filter(pl.col("account_code").is_in(all_targets))

        # Assign metric name
        conditions = []
        for m_name, codes in metric_code_targets.items():
            conditions.append(
                pl.when(pl.col("account_code").is_in(codes)).then(pl.lit(m_name))
            )

        if not conditions:
            return out_file

        df_mapped = df_target.with_columns([
            pl.coalesce(conditions).alias("metric_name")
        ]).filter(pl.col("metric_name").is_not_null())

        # Pivot metrics per company_id, reference_date, fiscal_year, quarter, period_type
        # We pivot value_normalized (for stock) and value_quarter / value_ytd (for flow)
        pivoted = df_mapped.pivot(
            on="metric_name",
            index=["company_id", "cnpj", "cd_cvm", "reference_date", "fiscal_year", "quarter", "period_type", "filing_date"],
            values="value_normalized",
            aggregate_function="first",
        )

        # Attach ticker from silver securities
        sec_file = self.config.storage.silver_dir / "securities.parquet"
        if sec_file.exists():
            df_sec = pl.read_parquet(sec_file).select(["company_id", "ticker"]).filter(pl.col("company_id").is_not_null())
            # For each company_id, take primary ticker (prefer ON/PN like PETR4)
            df_sec_primary = df_sec.group_by("company_id").agg(pl.col("ticker").sort().last())
            pivoted = pivoted.join(df_sec_primary, on="company_id", how="left")
        else:
            pivoted = pivoted.with_columns(pl.lit(None, dtype=pl.Utf8).alias("ticker"))

        # Calculate derived metrics
        # gross_debt = short_term_debt + long_term_debt
        # net_debt = gross_debt - cash_and_equivalents
        # working_capital = current_assets - current_liabilities
        # invested_capital = equity + net_debt
        # fcf = cfo - abs(capex)
        def col_or_zero(c: str) -> pl.Expr:
            return pl.col(c).fill_null(0.0) if c in pivoted.columns else pl.lit(0.0)

        pivoted = pivoted.with_columns([
            (col_or_zero("short_term_debt") + col_or_zero("long_term_debt")).alias("gross_debt"),
        ]).with_columns([
            (pl.col("gross_debt") - col_or_zero("cash_and_equivalents")).alias("net_debt"),
            (col_or_zero("current_assets") - col_or_zero("current_liabilities")).alias("working_capital"),
        ]).with_columns([
            (col_or_zero("equity") + pl.col("net_debt")).alias("invested_capital"),
            (col_or_zero("cfo") - col_or_zero("capex").abs()).alias("fcf"),
            pl.lit(mappings.get("version", "1.0.0"), dtype=pl.Utf8).alias("methodology_version"),
            pl.lit(now_ts, dtype=pl.Utf8).alias("ingestion_timestamp"),
        ])

        # Sort chronologically
        pivoted = pivoted.sort(["company_id", "reference_date"])
        pivoted.write_parquet(out_file)
        logger.info("Saved derived fundamentals to %s (%d rows)", out_file, len(pivoted))
        return out_file

    def run_all(self) -> None:
        """Run complete gold analytical pipeline."""
        logger.info("Starting Gold Pipeline execution...")
        self.build_quarterly_financials()
        self.build_fundamentals()
        logger.info("Gold Pipeline execution completed.")
