"""Export Service for multi-company, multi-period, and multi-statement dataset extraction."""

import io
import logging
import re
from typing import Any, Dict, List, Optional, Union
import numpy as np
import pandas as pd
import polars as pl

from marketdata.analytics.metrics import calculate_financial_ratios
from marketdata.api import MarketData
from marketdata.config import AppConfig, load_config
from marketdata.utils.identifiers import clean_ticker
from marketdata.utils.duckdb_results import to_polars

logger = logging.getLogger(__name__)


class ExportService:
    """Service dedicated to statistical data extraction, panel building, and multi-sheet exports."""

    def __init__(
        self,
        market_data: Optional[MarketData] = None,
        config: Optional[AppConfig] = None,
    ):
        self.config = config or load_config()
        self.md = market_data or MarketData(config=self.config)

    def get_available_sectors(self) -> List[str]:
        """Return unique sorted list of sectors present in the company database."""
        sql = """
        SELECT DISTINCT sector
        FROM v_company_securities
        WHERE sector IS NOT NULL AND sector != ''
        ORDER BY sector;
        """
        try:
            df = self.md.query(sql).to_polars()
            return [s for s in df["sector"].to_list() if s]
        except Exception as exc:
            logger.warning("Error fetching sectors: %s", exc)
            raise

    def get_tickers_by_sector(self, sector: str) -> List[str]:
        """Return list of distinct active tickers for a given economic sector."""
        if not sector:
            return []
        sec_clean = sector.replace("'", "''")
        sql = f"""
        SELECT DISTINCT ticker
        FROM v_company_securities
        WHERE sector = '{sec_clean}' AND ticker IS NOT NULL
        ORDER BY ticker;
        """
        try:
            df = self.md.query(sql).to_polars()
            return [t for t in df["ticker"].to_list() if t]
        except Exception as exc:
            logger.warning("Error fetching tickers by sector: %s", exc)
            raise

    def get_sample_tickers(self) -> List[str]:
        """Return standard portfolio sample tickers configured in the project."""
        return list(self.config.sample_tickers)

    def get_all_active_tickers(self) -> List[str]:
        """Return list of all distinct tickers available in securities."""
        sql = "SELECT DISTINCT ticker FROM securities WHERE ticker IS NOT NULL ORDER BY ticker;"
        try:
            df = self.md.query(sql).to_polars()
            return [t for t in df["ticker"].to_list() if t]
        except Exception:
            logger.exception("Failed to list tickers")
            raise

    @staticmethod
    def parse_pasted_tickers(raw_text: str) -> List[str]:
        """Parse free-form string of tickers separated by commas, spaces, semicolons, or newlines."""
        if not raw_text:
            return []
        tokens = re.split(r"[\s,;|\n\r]+", raw_text.strip().upper())
        return [clean_ticker(t) for t in tokens if t and len(t) >= 4]

    @staticmethod
    def _selection(tickers, column="ticker"):
        if tickers is None:
            return "TRUE", []
        values = list(dict.fromkeys(clean_ticker(t) for t in tickers if t))
        return (
            (column + " IN (" + ",".join("?" for _ in values) + ")", values)
            if values
            else ("FALSE", [])
        )

    @staticmethod
    def _years(start, end):
        if start is not None and end is not None and start > end:
            raise ValueError("Ano inicial deve ser menor ou igual ao final")

    def export_panel_fundamentals(
        self,
        tickers=None,
        start_year=None,
        end_year=None,
        period_type="ANNUAL",
        include_ratios=True,
    ):
        self._years(start_year, end_year)
        if period_type.upper() not in ["ANNUAL", "QUARTERLY", "ALL"]:
            raise ValueError("Periodicidade inválida")
        selection, params = self._selection(tickers, "s.ticker")
        filters = ["EXISTS (SELECT 1 FROM securities s WHERE s.company_id=f.company_id AND " + selection + ")"] if tickers is not None else ["TRUE"]
        if period_type.upper() != "ALL":
            filters.append("f.period_type=?")
            params.append(period_type.upper())
        # Alias selection is explicit; a company is not limited to a primary ticker.
        df = self.md.query(
            "SELECT f.* FROM fundamentals f WHERE " + " AND ".join(filters) + " ORDER BY f.company_id,f.reference_date",
            params,
        ).data
        if df.is_empty():
            return df
        if tickers is not None:
            label_filter, label_params = self._selection(tickers)
            labels = self.md.query("SELECT company_id,min(ticker) AS selected_ticker FROM securities WHERE "
                                   + label_filter + " GROUP BY company_id", label_params).data
            df = df.join(labels, on="company_id").drop("ticker").rename({"selected_ticker": "ticker"})
        if include_ratios:
            df = pl.concat(
                [calculate_financial_ratios(g) for g in df.partition_by("company_id")],
                how="diagonal_relaxed",
            )
        if start_year is not None:
            df = df.filter(pl.col("fiscal_year") >= start_year)
        if end_year is not None:
            df = df.filter(pl.col("fiscal_year") <= end_year)
        return df

    def export_statements_multi(
        self,
        tickers=None,
        statement_types=None,
        start_year=None,
        end_year=None,
        frequency="annual",
        consolidated=None,
    ):
        from marketdata.analytics.statements import select_periods

        self._years(start_year, end_year)
        target = (
            ["DRE", "BPA", "BPP", "DFC_MI"]
            if statement_types is None
            else statement_types
        )
        allowed = {"DRE", "BPA", "BPP", "DFC_MI", "DFC_MD", "DRA", "DVA", "DMPL"}
        if any(t not in allowed for t in target):
            raise ValueError("Demonstrativo inválido")
        selection, params = self._selection(tickers)
        aliases = self.md.query(
            "SELECT DISTINCT company_id,ticker FROM securities WHERE " + selection,
            params,
        ).data
        if aliases.is_empty():
            return {t: pd.DataFrame() for t in target}
        ids = aliases["company_id"].drop_nulls().unique().to_list()
        if not ids:
            return {t: pd.DataFrame() for t in target}
        df = self.md.query(
            "SELECT * FROM financial_statements WHERE company_id IN ("
            + ",".join("?" for _ in ids)
            + ")",
            ids,
        ).data
        if df.is_empty():
            return {t: pd.DataFrame() for t in target}
        basis_history = df
        df = df.filter(
            pl.col("filing_version")
            == pl.col("filing_version")
            .max()
            .over(["company_id", "reference_date", "period_type"])
        )
        if consolidated is None:
            df = df.filter(
                pl.col("consolidated")
                == pl.col("consolidated").max().over(["company_id", "reference_date"])
            )
        else:
            df = df.filter(pl.col("consolidated") == consolidated)
        df = select_periods(df, frequency, basis_history=basis_history)
        if df.is_empty():
            return {t: pd.DataFrame() for t in target}
        if start_year is not None:
            df = df.filter(pl.col("fiscal_year") >= start_year)
        if end_year is not None:
            df = df.filter(pl.col("fiscal_year") <= end_year)
        # Compatibility label only: one row per company, never one per alias.
        labels = aliases.group_by("company_id").agg(pl.col("ticker").sort().first())
        df = df.with_columns(pl.lit(frequency.upper()).alias("period_type"),
                             pl.lit("latest").alias("export_version_mode")).join(labels, on="company_id")
        return {
            t: df.filter(pl.col("statement_type") == t)
            .sort(["ticker", "reference_date", "account_code"])
            .to_pandas()
            for t in target
        }

    def export_research_statements(self, company_ids=None, start=None, end=None,
                                   version_mode="all", as_of_date=None, stored_frame=None):
        """Export stored line items with document periods intact, without alias joins.

        all preserves every stored version and comparative. latest/as_of choose the
        document version BEFORE any account/regime selection. No derived quarters
        are fabricated across versions. Use the existing period API for a single
        explicit knowledge cut when derived quarters are required.
        """
        from datetime import date
        if version_mode not in {"all", "latest", "as_of"}:
            raise ValueError("Modo de versão inválido: all, latest ou as_of")
        if (version_mode == "as_of") != bool(as_of_date):
            raise ValueError("as_of_date deve ser informado exclusivamente no modo as_of")
        filters, params = [], []
        for value, column, operator in ((start, "reference_date", ">="), (end, "reference_date", "<="),
                                         (as_of_date, "filing_date", "<=")):
            if value:
                date.fromisoformat(str(value))
                filters.append(f"try_cast({column} AS DATE) {operator} cast(? AS DATE)")
                params.append(str(value))
        if start and end and str(start) > str(end):
            raise ValueError("Intervalo de datas invertido")
        if stored_frame is None and not (self.md.config.storage.silver_dir / "financial_statements.parquet").exists():
            return pl.DataFrame(schema={"company_id": pl.String, "export_version_mode": pl.String, "export_as_of_date": pl.String})
        if company_ids is not None:
            ids = list(dict.fromkeys(company_ids))
            filters.append("company_id IN (" + ",".join("?" for _ in ids) + ")" if ids else "FALSE")
            params.extend(ids)
        sql = "SELECT * FROM financial_statements"
        if filters:
            sql += " WHERE " + " AND ".join(filters)
        if version_mode != "all":
            sql += " QUALIFY filing_version=max(filing_version) OVER (PARTITION BY company_id,reference_date,period_type)"
        sql += " ORDER BY company_id,reference_date,period_type,filing_version,statement_type,consolidated,account_code,start_date"
        if stored_frame is not None:
            if stored_frame.is_empty():
                return stored_frame
            import duckdb
            with duckdb.connect() as con:
                con.register("financial_statements", stored_frame.to_arrow())
                result = to_polars(con.sql(sql, params=params))
        else:
            result = self.md.query(sql, params).data
        return result.with_columns(pl.lit(version_mode).alias("export_version_mode"),
                                   pl.lit(str(as_of_date) if as_of_date else None, dtype=pl.String).alias("export_as_of_date"))

    def export_treated_statements(self, **kwargs):
        """Version selection precedes treatment; returns canonical values and lineage."""
        from marketdata.services.accounting_treatment import AccountingTreatment
        return AccountingTreatment().transform(self.export_research_statements(**kwargs))

    def export_prices_panel(
        self,
        tickers=None,
        start_date=None,
        end_date=None,
        interval="daily",
        compute_returns=True,
        price_basis="raw_unadjusted",
    ):
        from datetime import date
        from marketdata.services.market_service import resample_prices
        from marketdata.analytics.price_adjustments import BASES, adjust_prices

        if price_basis not in BASES:
            raise ValueError("Base de preço inválida")
        if interval not in ["daily", "weekly", "monthly"]:
            raise ValueError("Intervalo inválido")
        selection, params = self._selection(tickers)
        filters = [selection, "market_type_code='010'"]
        for value, op in [(start_date, ">="), (end_date, "<=")]:
            if value:
                date.fromisoformat(str(value))
                if op != ">=" or price_basis == "raw_unadjusted":
                    filters.append("date" + op + "?")
                    params.append(str(value))
        if start_date and end_date and str(start_date) > str(end_date):
            raise ValueError("Intervalo de datas invertido")
        df = self.md.query(
            "SELECT * FROM prices_daily WHERE "
            + " AND ".join(filters)
            + " ORDER BY ticker,date",
            params,
        ).data
        if df.is_empty():
            return df
        if price_basis != "raw_unadjusted":
            ids = df["security_id"].drop_nulls().unique().to_list()
            events = self.md.query("SELECT * FROM corporate_actions WHERE security_id IN ("
                                   + ",".join("?" for _ in ids) + ")", ids).data if ids else pl.DataFrame()
            df = adjust_prices(df, events, price_basis, end_date)
            if start_date:
                df = df.filter(pl.col("date") >= str(start_date))
            if df.is_empty():
                return df
        if interval != "daily":
            frames = []
            for g in df.partition_by(["ticker", "security_id"] if "security_id" in df else "ticker"):
                frame = resample_prices(g.to_pandas(), interval)
                frame["ticker"] = g["ticker"][0]
                frames.append(pl.from_pandas(frame))
            df = pl.concat(frames, how="diagonal_relaxed")
        if compute_returns:
            close_column = "close_raw" if price_basis == "raw_unadjusted" else "close_adjusted"
            df = df.sort(["ticker", "date"])
            identity = ["ticker", "security_id"] if "security_id" in df else ["ticker"]
            prev = pl.col(close_column).shift(1).over(identity)
            valid = (prev > 0) & (pl.col(close_column) > 0)
            df = df.with_columns(
                pl.when(valid)
                .then(pl.col(close_column) / prev - 1)
                .alias("return_" + interval),
                pl.when(valid)
                .then((pl.col(close_column) / prev).log())
                .alias("log_return_" + interval),
            )
        return df.with_columns(
            pl.lit(price_basis).alias("price_basis"),
            pl.lit(interval).alias("interval"),
        )

    def export_companies_metadata(self, tickers=None):
        selection, params = self._selection(tickers)
        return self.md.query(
            "SELECT DISTINCT * FROM v_company_securities WHERE "
            + selection
            + " ORDER BY ticker,company_id",
            params,
        ).data

    @staticmethod
    def build_table_files(sheets, fmt):
        """Keep heterogeneous tables separate; bundle multiple tables in a ZIP."""
        import zipfile

        extension = "parquet" if fmt == "Parquet" else "csv"
        def encode(frame):
            return (ExportService.build_parquet(frame) if extension == "parquet"
                    else ExportService.build_csv(frame, "br" if fmt == "CSV brasileiro" else "intl"))
        if len(sheets) == 1:
            return encode(next(iter(sheets.values()))), extension
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, frame in sheets.items():
                safe_name = re.sub(r"[^\w-]", "_", name)
                archive.writestr(f"{safe_name}.{extension}", encode(frame))
        return output.getvalue(), "zip"

    @staticmethod
    def build_multisheet_excel(
        sheets_dict: Dict[str, Union[pd.DataFrame, pl.DataFrame]],
    ) -> bytes:
        """Create multi-tab Excel workbook in memory."""
        output = io.BytesIO()
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            for sheet_name, df_data in sheets_dict.items():
                if df_data is None:
                    continue
                pdf = (
                    df_data.to_pandas()
                    if isinstance(df_data, pl.DataFrame)
                    else df_data
                )
                if pdf.empty:
                    # Write empty header row
                    pdf = pd.DataFrame(
                        {
                            "Aviso": [
                                "Nenhum dado encontrado para os filtros selecionados"
                            ]
                        }
                    )
                clean_name = re.sub(r"[\\/*?:\[\]]", "_", str(sheet_name))[
                    :31
                ]  # Excel max sheet name is 31 chars
                if len(pdf) > 1_048_575:
                    raise ValueError(
                        "Excel suporta no máximo 1.048.575 registros por aba; use Parquet"
                    )
                pdf.to_excel(writer, sheet_name=clean_name, index=False)
                # Treat strings as text, including source account labels starting with '='.
                for row in writer.sheets[clean_name]:
                    for cell in row:
                        if cell.data_type == "f":
                            cell.data_type = "s"
        return output.getvalue()

    @staticmethod
    def build_csv(
        df: Union[pd.DataFrame, pl.DataFrame],
        standard: str = "intl",
    ) -> bytes:
        """Generate CSV formatted for international statistical packages (comma/dot) or Excel BR (semicolon/comma)."""
        pdf = df.to_pandas() if isinstance(df, pl.DataFrame) else df
        if standard.lower() == "intl":
            # International standard: comma delimiter, dot decimal (R, Stata, Python, Julia)
            return pdf.to_csv(index=False, sep=",", decimal=".").encode("utf-8")
        else:
            # Brazilian standard: semicolon delimiter, comma decimal (Excel pt-BR)
            return pdf.to_csv(index=False, sep=";", decimal=",").encode("utf-8-sig")

    @staticmethod
    def build_parquet(df: Union[pd.DataFrame, pl.DataFrame]) -> bytes:
        """Generate compressed Apache Parquet bytes buffer."""
        buf = io.BytesIO()
        if isinstance(df, pl.DataFrame):
            df.write_parquet(buf)
        else:
            df.to_parquet(buf, index=False)
        return buf.getvalue()
