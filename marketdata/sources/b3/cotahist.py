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
        """Parse iterable of fixed-width text lines (245 bytes) into Polars DataFrame."""
        now_ts = datetime.now(timezone.utc).isoformat()

        dates: List[str] = []
        bdi_codes = []
        option_indicators = []
        source_lines = []
        tickers_list: List[str] = []
        market_type_codes: List[str] = []
        market_type_names: List[str] = []
        short_names: List[str] = []
        specs: List[str] = []
        term_days_list: List[Optional[int]] = []
        currencies: List[str] = []
        opens: List[float] = []
        highs: List[float] = []
        lows: List[float] = []
        averages: List[float] = []
        closes_raw: List[float] = []
        best_bids: List[float] = []
        best_asks: List[float] = []
        trades: List[int] = []
        quantities: List[int] = []
        volumes: List[float] = []
        strike_prices: List[float] = []
        strike_points: List[float] = []
        expirations: List[Optional[str]] = []
        quote_factors: List[int] = []
        isins: List[str] = []
        dist_nums: List[int] = []

        for line_number, line in enumerate(lines, start=1):
            # TIPREG: Pos 01-02. Detail records have TIPREG == '01'
            if not line.startswith("01"):
                continue

            # Check line length (should be 245 chars + newline)
            if len(line.rstrip("\r\n")) != 245:
                raise ValueError("Invalid COTAHIST detail length: expected 245")

            ticker = line[12:24].strip().upper()
            if tickers and ticker not in tickers:
                continue

            tpmerc = line[24:27].strip()
            if market_types and tpmerc not in market_types:
                continue

            # Data do pregão: AAAAMMDD
            dt_raw = line[2:10]
            dt_iso = datetime.strptime(dt_raw, "%Y%m%d").date().isoformat()

            nomres = line[27:39].strip()
            especi = line[39:49].strip()
            prazot = line[49:52].strip()
            term_days = int(prazot) if prazot.isdigit() else None
            modref = line[52:56].strip()

            # Prices have 2 decimal places
            preabe = int(line[56:69]) / 100.0
            premax = int(line[69:82]) / 100.0
            premin = int(line[82:95]) / 100.0
            premed = int(line[95:108]) / 100.0
            preult = int(line[108:121]) / 100.0
            preofc = int(line[121:134]) / 100.0
            preofv = int(line[134:147]) / 100.0
            totneg = int(line[147:152])
            quatot = int(line[152:170])
            voltot = int(line[170:188]) / 100.0
            preexe = int(line[188:201]) / 100.0

            datven_raw = line[202:210].strip()
            datven_iso = None
            if (
                len(datven_raw) == 8
                and datven_raw.isdigit()
                and datven_raw != "99991231"
            ):
                datven_iso = f"{datven_raw[0:4]}-{datven_raw[4:6]}-{datven_raw[6:8]}"

            fatcot_raw = line[210:217].strip()
            fatcot = int(fatcot_raw) if fatcot_raw.isdigit() else 0
            ptoexe = int(line[217:230]) / 1_000_000.0
            codisin = line[230:242].strip()
            dismes_raw = line[242:245].strip()
            dismes = int(dismes_raw) if dismes_raw.isdigit() else 0

            if fatcot <= 0:
                raise ValueError("Invalid FATCOT")
            bdi_codes.append(line[10:12])
            option_indicators.append(line[201:202])
            source_lines.append(line_number)
            dates.append(dt_iso)
            tickers_list.append(ticker)
            market_type_codes.append(tpmerc)
            market_type_names.append(MARKET_TYPES.get(tpmerc, "OUTROS"))
            short_names.append(nomres)
            specs.append(especi)
            term_days_list.append(term_days)
            currencies.append(modref)
            opens.append(preabe)
            highs.append(premax)
            lows.append(premin)
            averages.append(premed)
            closes_raw.append(preult)
            best_bids.append(preofc)
            best_asks.append(preofv)
            trades.append(totneg)
            quantities.append(quatot)
            volumes.append(voltot)
            strike_prices.append(preexe)
            strike_points.append(ptoexe)
            expirations.append(datven_iso)
            quote_factors.append(fatcot)
            isins.append(codisin)
            dist_nums.append(dismes)

        if not dates:
            return pl.DataFrame()

        df = pl.DataFrame(
            {
                "date": dates,
                "bdi_code": bdi_codes,
                "option_indicator": option_indicators,
                "source_line": source_lines,
                "ticker": tickers_list,
                "security_id": [build_security_id(t) for t in tickers_list],
                "market_type_code": market_type_codes,
                "market_type": market_type_names,
                "short_name": short_names,
                "share_spec": specs,
                "term_days": term_days_list,
                "currency": currencies,
                "open": opens,
                "high": highs,
                "low": lows,
                "average": averages,
                "close_raw": closes_raw,
                "best_bid": best_bids,
                "best_ask": best_asks,
                "trades_count": trades,
                "quantity": quantities,
                "volume": volumes,
                "strike_price": strike_prices,
                "strike_price_points": strike_points,
                "expiration_date": expirations,
                "quote_factor": quote_factors,
                "isin": isins,
                "dist_number": dist_nums,
                "source": ["B3_COTAHIST"] * len(dates),
                "source_file": [source_file] * len(dates),
                "ingestion_timestamp": [now_ts] * len(dates),
            }
        )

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
