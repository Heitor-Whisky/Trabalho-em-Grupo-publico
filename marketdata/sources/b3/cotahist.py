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

        for line in lines:
            # TIPREG: Pos 01-02. Detail records have TIPREG == '01'
            if not line.startswith("01"):
                continue

            # Check line length (should be 245 chars + newline)
            if len(line) < 240:
                continue

            ticker = line[12:24].strip().upper()
            if tickers and ticker not in tickers:
                continue

            tpmerc = line[24:27].strip()
            if market_types and tpmerc not in market_types:
                continue

            # Data do pregão: AAAAMMDD
            dt_raw = line[2:10]
            try:
                dt_iso = f"{dt_raw[0:4]}-{dt_raw[4:6]}-{dt_raw[6:8]}"
            except Exception:
                dt_iso = dt_raw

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
            if len(datven_raw) == 8 and datven_raw.isdigit() and datven_raw != "99991231":
                datven_iso = f"{datven_raw[0:4]}-{datven_raw[4:6]}-{datven_raw[6:8]}"

            fatcot_raw = line[210:217].strip()
            fatcot = int(fatcot_raw) if fatcot_raw.isdigit() else 1
            ptoexe = int(line[217:230]) / 100.0
            codisin = line[230:242].strip()
            dismes_raw = line[242:245].strip()
            dismes = int(dismes_raw) if dismes_raw.isdigit() else 0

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

        df = pl.DataFrame({
            "date": dates,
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
        })

        return df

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

        logger.info("Parsing COTAHIST file: %s (ticker filter: %s)", file_path.name, f"{len(ticker_set)} tickers" if ticker_set else "ALL")

        if file_path.suffix.lower() == ".zip":
            with zipfile.ZipFile(file_path, "r") as zf:
                txt_names = [f for f in zf.namelist() if "cotahist" in f.lower() or f.endswith(".txt")]
                if not txt_names:
                    txt_names = zf.namelist()
                target_txt = txt_names[0]
                with zf.open(target_txt) as f:
                    text_stream = io.TextIOWrapper(f, encoding="latin1")
                    df = self.parse_lines(text_stream, tickers=ticker_set, market_types=market_set, source_file=file_path.name)
        else:
            with open(file_path, "r", encoding="latin1") as f:
                df = self.parse_lines(f, tickers=ticker_set, market_types=market_set, source_file=file_path.name)

        logger.info("Parsed %d quotation records from %s", len(df), file_path.name)
        return df
