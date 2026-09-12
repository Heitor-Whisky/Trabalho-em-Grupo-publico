"""DuckDB database connection manager, catalog registration, and query executor."""

import logging
from pathlib import Path
from typing import Any, Dict, List, Optional, Union
import duckdb
import pandas as pd
import polars as pl

from marketdata.config import AppConfig, load_config
from marketdata.database.views import create_all_views

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Manages DuckDB persistent analytical catalog over Parquet files."""

    def __init__(self, config: Optional[AppConfig] = None):
        self.config = config or load_config()
        self.db_path = self.config.storage.database_path
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._conn: Optional[duckdb.DuckDBPyConnection] = None

    def get_connection(self) -> duckdb.DuckDBPyConnection:
        """Obtain active DuckDB connection with views registered."""
        if self._conn is None:
            self._conn = duckdb.connect(str(self.db_path))
            self.refresh_views()
        return self._conn

    def refresh_views(self) -> None:
        """Re-create/refresh all SQL views on top of current silver and gold Parquet files."""
        if self._conn is None:
            self._conn = duckdb.connect(str(self.db_path))
        create_all_views(self._conn, self.config)

    def query(self, sql: str) -> pl.DataFrame:
        """Execute arbitrary SQL and return Polars DataFrame."""
        conn = self.get_connection()
        try:
            arrow_table = conn.execute(sql).arrow()
            return pl.from_arrow(arrow_table)
        except Exception as e:
            logger.error("Error executing query: %s\nSQL: %s", e, sql)
            raise

    def query_pandas(self, sql: str) -> pd.DataFrame:
        """Execute arbitrary SQL and return Pandas DataFrame."""
        conn = self.get_connection()
        return conn.execute(sql).df()

    def close(self) -> None:
        """Close database connection."""
        if self._conn:
            self._conn.close()
            self._conn = None
