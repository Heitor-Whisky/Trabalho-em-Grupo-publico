"""SQL View registration and DDL creation over Medallion Parquet datasets."""

import logging
from pathlib import Path
import duckdb

from marketdata.config import AppConfig

logger = logging.getLogger(__name__)


def create_all_views(conn: duckdb.DuckDBPyConnection, config: AppConfig) -> None:
    """Create or replace all core tables and analytical views inside DuckDB."""
    silver_dir = config.storage.silver_dir
    gold_dir = config.storage.gold_dir

    # Helper to check if parquet exists before creating view
    def view_from_parquet(view_name: str, p_path: Path):
        norm_path = str(p_path.resolve()).replace("\\", "/").replace("'", "''")
        if p_path.exists():
            conn.execute(
                f"CREATE OR REPLACE VIEW {view_name} AS SELECT * FROM read_parquet('{norm_path}');"
            )
        else:
            # Create empty placeholder table
            logger.debug(
                "Parquet %s not found yet, skipping view %s", p_path, view_name
            )

    # 1. Base Silver views
    view_from_parquet("companies", silver_dir / "companies.parquet")
    view_from_parquet("securities", silver_dir / "securities.parquet")
    view_from_parquet("prices_daily", silver_dir / "prices_daily.parquet")
    view_from_parquet(
        "financial_statements", silver_dir / "financial_statements.parquet"
    )
    view_from_parquet("shares_outstanding", silver_dir / "shares_outstanding.parquet")
    view_from_parquet("corporate_actions", silver_dir / "corporate_actions.parquet")

    view_from_parquet("financial_conflicts", silver_dir / "financial_conflicts.parquet")

    # 2. Gold views
    view_from_parquet("fundamentals", gold_dir / "fundamentals.parquet")
    view_from_parquet(
        "financial_statements_quarterly",
        gold_dir / "financial_statements_quarterly.parquet",
    )

    # 3. Analytical Derived Views
    # v_company_securities
    try:
        conn.execute(
            """
            CREATE OR REPLACE VIEW v_company_securities AS
            SELECT
                c.company_id,
                c.cnpj,
                c.cd_cvm,
                c.corporate_name,
                c.trade_name,
                c.status AS company_status,
                c.sector,
                s.security_id,
                s.ticker,
                s.isin,
                s.share_class,
                s.listing_segment,
                s.active AS security_active
            FROM companies c
            LEFT JOIN securities s ON c.company_id = s.company_id;
        """
        )
    except duckdb.CatalogException as e:
        logger.debug("Could not create v_company_securities yet: %s", e)

    # v_prices: standard lot market (010)
    try:
        conn.execute(
            """
            CREATE OR REPLACE VIEW v_prices AS
            SELECT *
            FROM prices_daily
            WHERE market_type_code = '010';
        """
        )
    except duckdb.CatalogException as e:
        logger.debug("Could not create v_prices yet: %s", e)

    # v_latest_financials: Latest restated version
    try:
        from marketdata.analytics.statements import LATEST_SQL

        conn.execute("CREATE OR REPLACE VIEW v_latest_financials AS " + LATEST_SQL)

    except duckdb.CatalogException as e:
        logger.debug("Could not create v_latest_financials yet: %s", e)

    # v_annual_fundamentals and v_quarterly_fundamentals
    try:
        conn.execute(
            """
            CREATE OR REPLACE VIEW v_annual_fundamentals AS
            SELECT *
            FROM fundamentals
            WHERE period_type = 'ANNUAL';
        """
        )
        conn.execute(
            """
            CREATE OR REPLACE VIEW v_quarterly_fundamentals AS
            SELECT *
            FROM fundamentals
            WHERE period_type = 'QUARTERLY';
        """
        )
    except duckdb.CatalogException as e:
        logger.debug("Could not create fundamental views yet: %s", e)

    # 4. System / Audit Tables
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS data_sources (
            source_id VARCHAR PRIMARY KEY,
            source_name VARCHAR,
            base_url VARCHAR,
            description VARCHAR,
            updated_at TIMESTAMP
        );
    """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS ingestion_log (
            log_id BIGINT PRIMARY KEY,
            source VARCHAR,
            file_name VARCHAR,
            records_count BIGINT,
            status VARCHAR,
            timestamp TIMESTAMP
        );
    """
    )

    conn.execute("DELETE FROM data_sources")
    conn.executemany(
        "INSERT INTO data_sources VALUES (?,?,?,?,current_timestamp)",
        [
            (
                "CVM",
                "Comissão de Valores Mobiliários",
                "https://dados.cvm.gov.br",
                "DFP, ITR, FCA e cadastro",
            ),
            (
                "B3",
                "B3 COTAHIST",
                "https://www.b3.com.br",
                "Cotações históricas brutas",
            ),
        ],
    )
    manifest = config.storage.gold_dir.parent / "manifest.json"
    if manifest.exists():
        import json

        data = json.loads(manifest.read_text(encoding="utf-8"))
        conn.execute("DELETE FROM ingestion_log")
        for index, item in enumerate(data.get("outputs", []), start=1):
            conn.execute(
                "INSERT INTO ingestion_log VALUES (?,?,?,?,?,current_timestamp)",
                [
                    index,
                    data.get("generation"),
                    item["path"],
                    item["rows"],
                    data["status"],
                ],
            )
    logger.debug("Registered database views and system tables.")
