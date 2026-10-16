"""Parser for B3 official COTAHIST fixed-width quotation files."""

from datetime import datetime, timezone
import io
import logging
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Union
import zipfile
import polars as pl

from marketdata.sources.base import BaseParser
from marketdata.utils.dates import parse_date
from marketdata.utils.identifiers import build_security_id, clean_isin, clean_ticker

logger = logging.getLogger(__name__)

# B3 Market Type Code mapping
MARKET_TYPES = {
    "010": "VISTA",
    "020": "FRACIONARIO",
    "030": "TERMO",
    "070": "OPCOES_COMPRA",
    "080": "OPCOES_VENDA",
    "012": "EXERCICIO_OPCOES_COMPRA",
    "013": "EXERCICIO_OPCOES_VENDA",
    "017": "LEILAO",
    "050": "FUTURO_COM_RETENCAO",
}


class CotahistParser(BaseParser):
    """Fixed-width layout parser for B3 COTAHIST historical quotation series."""

    def parse_lines(
        self,
        lines: Iterable[str],
        tickers: Optional[Set[str]] = None,
        market_types: Optional[Set[str]] = None,
        source_file: str = "",
    ) -> pl.DataFrame:
        """Parse iterable of fixed-width text lines (245 bytes) into Polars DataFrame.

        Vectorized over the detail records (TIPREG 01): the fields are sliced by position in Polars instead of a loop per line.
        Same output and checks as the per-line parser it replaced: every detail record must have 245 characters, FATCOT must be
        positive on the selected records, dates must parse, and source_line counts all lines of the input.
        """
        now_ts = datetime.now(timezone.utc).isoformat()
        numbers, raws = [], []
        for line_number, line in enumerate(lines, start=1):
            if line.startswith("01"):
                numbers.append(line_number)
                raws.append(line.rstrip("\r\n"))
        if not raws:
            return pl.DataFrame()
        frame = pl.DataFrame({"source_line": numbers, "raw": raws}, schema={"source_line": pl.Int64, "raw": pl.String})
        if frame.select(pl.col("raw").str.len_chars().ne(245).any()).item():
            raise ValueError("Invalid COTAHIST detail length: expected 245")

        def field(a: int, b: int) -> pl.Expr:
            return pl.col("raw").str.slice(a, b - a)

        frame = frame.with_columns(field(12, 24).str.strip_chars().str.to_uppercase().alias("ticker"),
                                   field(24, 27).str.strip_chars().alias("market_type_code"))
        if tickers:
            frame = frame.filter(pl.col("ticker").is_in(list(tickers)))
        if market_types:
            frame = frame.filter(pl.col("market_type_code").is_in(list(market_types)))
        if frame.is_empty():
            return pl.DataFrame()

        digits = r"^[0-9]+$"

        def integer(a: int, b: int) -> pl.Expr:
            return field(a, b).str.strip_chars().cast(pl.Int64, strict=True)

        def money(a: int, b: int, scale: float = 100.0) -> pl.Expr:
            # true IEEE division in numpy: Polars turns division by a constant into multiplication by its inverse,
            # which changes the last bit (56.30 -> 56.300000000000004) relative to int(...) / 100.0
            return integer(a, b).map_batches(lambda s: pl.Series(s.name, s.to_numpy() / scale), return_dtype=pl.Float64)

        prazot = field(49, 52).str.strip_chars()
        datven = field(202, 210).str.strip_chars()
        fatcot = field(210, 217).str.strip_chars()
        dismes = field(242, 245).str.strip_chars()
        try:
            frame.select(field(2, 10).str.to_date("%Y%m%d", strict=True))
        except pl.exceptions.InvalidOperationError as exc:  # same error type as datetime.strptime in the per-line parser
            raise ValueError(f"Invalid COTAHIST trading date: {exc}") from exc
        df = frame.select(
            field(2, 10).str.to_date("%Y%m%d", strict=True).cast(pl.String).alias("date"),
            field(10, 12).alias("bdi_code"),
            field(201, 202).alias("option_indicator"),
            "source_line",
            "ticker",
            (pl.lit("B3_") + pl.col("ticker")).alias("security_id"),
            "market_type_code",
            pl.col("market_type_code").replace_strict(MARKET_TYPES, default="OUTROS", return_dtype=pl.String).alias("market_type"),
            field(27, 39).str.strip_chars().alias("short_name"),
            field(39, 49).str.strip_chars().alias("share_spec"),
            pl.when(prazot.str.contains(digits)).then(prazot.cast(pl.Int64, strict=False)).otherwise(None).alias("term_days"),
            field(52, 56).str.strip_chars().alias("currency"),
            money(56, 69).alias("open"),
            money(69, 82).alias("high"),
            money(82, 95).alias("low"),
            money(95, 108).alias("average"),
            money(108, 121).alias("close_raw"),
            money(121, 134).alias("best_bid"),
            money(134, 147).alias("best_ask"),
            integer(147, 152).alias("trades_count"),
            integer(152, 170).alias("quantity"),
            money(170, 188).alias("volume"),
            money(188, 201).alias("strike_price"),
            money(217, 230, 1_000_000.0).alias("strike_price_points"),
            pl.when((datven.str.len_chars() == 8) & datven.str.contains(digits) & (datven != "99991231"))
            .then(datven.str.slice(0, 4) + "-" + datven.str.slice(4, 2) + "-" + datven.str.slice(6, 2)).otherwise(None).alias("expiration_date"),
            pl.when(fatcot.str.contains(digits)).then(fatcot.cast(pl.Int64, strict=False)).otherwise(0).alias("quote_factor"),
            field(230, 242).str.strip_chars().alias("isin"),
            pl.when(dismes.str.contains(digits)).then(dismes.cast(pl.Int64, strict=False)).otherwise(0).alias("dist_number"),
            pl.lit("B3_COTAHIST").alias("source"),
            pl.lit(source_file).alias("source_file"),
            pl.lit(now_ts).alias("ingestion_timestamp"),
        )
        if df.select(pl.col("quote_factor").le(0).any()).item():
            raise ValueError("Invalid FATCOT")

        return df.with_columns(
            pl.col("term_days").cast(pl.Int32),
            pl.col("expiration_date").cast(pl.String),
            (pl.col("close_raw") / pl.col("quote_factor")).alias("close_per_unit"),
            pl.lit("raw_unadjusted").alias("price_basis"),
        )

    def parse(
        self,
        file_path: Path,
        tickers: Optional[Union[List[str], Set[str]]] = None,
        market_types: Optional[Union[List[str], Set[str]]] = None,
        **kwargs,
    ) -> pl.DataFrame:
        """Parse COTAHIST file (either .ZIP or extracted .TXT)."""
        if not file_path.exists():
            raise FileNotFoundError(f"COTAHIST file not found: {file_path}")

        ticker_set = {clean_ticker(t) for t in tickers} if tickers else None
        market_set = set(market_types) if market_types else None

        logger.info(
            "Parsing COTAHIST file: %s (ticker filter: %s)",
            file_path.name,
            f"{len(ticker_set)} tickers" if ticker_set else "ALL",
        )

        if file_path.suffix.lower() == ".zip":
            with zipfile.ZipFile(file_path, "r") as zf:
                txt_names = [
                    f
                    for f in zf.namelist()
                    if "cotahist" in f.lower() or f.endswith(".txt")
                ]
                if not txt_names:
                    txt_names = zf.namelist()
                target_txt = txt_names[0]
                with zf.open(target_txt) as f:
                    text_stream = io.TextIOWrapper(f, encoding="latin1")
                    df = self.parse_lines(
                        text_stream,
                        tickers=ticker_set,
                        market_types=market_set,
                        source_file=file_path.name,
                    )
        else:
            with open(file_path, "r", encoding="latin1") as f:
                df = self.parse_lines(
                    f,
                    tickers=ticker_set,
                    market_types=market_set,
                    source_file=file_path.name,
                )

        logger.info("Parsed %d quotation records from %s", len(df), file_path.name)
        return df

    def parse_to_parquet(self, file_path, destination, tickers=None, batch_size=50000):
        from contextlib import ExitStack
        from itertools import islice
        import tempfile
        import pyarrow.parquet as pq
        from marketdata.utils.files import compute_file_sha256

        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        ticker_set = {clean_ticker(t) for t in tickers} if tickers is not None else None
        source_hash = compute_file_sha256(file_path)
        with tempfile.NamedTemporaryFile(
            dir=destination.parent, suffix=".partial", delete=False
        ) as f:
            temporary = Path(f.name)
        writer = None
        count = 0
        try:
            with ExitStack() as stack:
                if file_path.suffix.lower() == ".zip":
                    archive = stack.enter_context(zipfile.ZipFile(file_path))
                    names = [
                        n for n in archive.namelist() if n.lower().endswith(".txt")
                    ]
                    if len(names) != 1:
                        raise ValueError("COTAHIST ZIP must contain exactly one TXT")
                    stream = stack.enter_context(
                        io.TextIOWrapper(archive.open(names[0]), encoding="latin1")
                    )
                else:
                    stream = stack.enter_context(file_path.open(encoding="latin1"))
                offset = 0
                while lines := list(islice(stream, batch_size)):
                    frame = self.parse_lines(
                        lines, tickers=ticker_set, source_file=file_path.name
                    )
                    if not frame.is_empty():
                        frame = frame.with_columns(
                            pl.lit(source_hash).alias("source_sha256"),
                            (pl.col("source_line") + offset).alias("source_line"),
                        )
                        table = frame.to_arrow()
                        if writer is None:
                            writer = pq.ParquetWriter(
                                temporary, table.schema, compression="zstd"
                            )
                        writer.write_table(table)
                        count += len(frame)
                    offset += len(lines)
            if writer is not None:
                writer.close()
                writer = None
                temporary.replace(destination)
            return count
        finally:
            if writer is not None:
                writer.close()
            temporary.unlink(missing_ok=True)
