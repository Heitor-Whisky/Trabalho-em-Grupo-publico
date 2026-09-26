"""Company Service for cadastral metadata, search, and KPI summaries."""

import logging
from typing import Any, Dict, List, Optional
import polars as pl

from marketdata.api import MarketData
from marketdata.utils.identifiers import clean_ticker

logger = logging.getLogger(__name__)


class CompanyService:
    """Provides high-level company search, profiling, and headline metric summaries."""

    def __init__(self, market_data: Optional[MarketData] = None):
        self.md = market_data or MarketData()

    def search_companies(
        self,
        query: str = "",
        active_only: bool = False,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        """Search companies by ticker, corporate name, trade name, CNPJ, or CVM code."""
        q = (query or "").strip().upper()
        filters = ["(ticker IS NOT NULL OR cd_cvm IS NOT NULL)"]
        params = []
        if active_only:
            filters.append("company_status='ATIVO'")
        if q:
            filters.append(
                "(contains(upper(ticker),?) OR contains(upper(corporate_name),?) OR contains(upper(trade_name),?) OR contains(cd_cvm,?) OR contains(cnpj,?))"
            )
            params += [q, q, q, q, "".join(filter(str.isdigit, q)) or q]
        limit_sql = ""
        if limit is not None:
            if int(limit) < 1:
                raise ValueError("Search limit must be positive")
            limit_sql = " LIMIT ?"
            params.append(int(limit))
        sql = (
            "SELECT DISTINCT ticker,corporate_name,trade_name,cnpj,cd_cvm,sector,company_status,listing_segment FROM v_company_securities WHERE "
            + " AND ".join(filters)
            + " ORDER BY ticker NULLS LAST,corporate_name"
            + limit_sql
        )
        df = self.md.query(sql, params).data

        results = []
        for row in df.to_dicts():
            tk = row.get("ticker") or ""
            corp = row.get("corporate_name") or "NÃO INFORMADO"
            cvm = row.get("cd_cvm") or ""
            cnpj = row.get("cnpj") or ""

            if tk:
                label = f"{tk} - {corp}"
            else:
                label = f"[{cvm}] {corp}"

            if cnpj:
                label += f" ({cnpj})"

            row["label"] = label
            results.append(row)

        return results

    def get_company_header(self, identifier: str) -> Dict[str, Any]:
        """Fetch consolidated company cadastral details and list of available tickers."""
        info = self.md.company(identifier)
        if not info:
            return {}

        cid = info.get("company_id")
        sql_securities = f"""
        SELECT DISTINCT ticker, isin, share_class, listing_segment, active
        FROM securities
        WHERE company_id = ?
        ORDER BY ticker;
        """
        try:
            sec_df = self.md.query(sql_securities, [cid]).to_polars()
            securities = sec_df.to_dicts()
        except Exception:
            logger.exception("Failed to retrieve securities")
            raise

        tickers = [s["ticker"] for s in securities if s.get("ticker")]

        return {
            "company_id": cid,
            "corporate_name": info.get("corporate_name"),
            "trade_name": info.get("trade_name") or info.get("corporate_name"),
            "cnpj": info.get("cnpj"),
            "cd_cvm": info.get("cd_cvm"),
            "status": info.get("company_status", "ATIVO"),
            "sector": info.get("sector") or "Não classificado",
            "tickers": tickers,
            "securities": securities,
            "primary_ticker": info.get("ticker") or (tickers[0] if tickers else None),
        }

    def get_key_metrics_summary(self, identifier: str) -> Dict[str, Any]:
        """Calculate and return headline fundamentals summary with YoY variances."""
        df = self.md.fundamentals(identifier, period_type="ANNUAL").data
        if df.is_empty():
            return {}

        rows = df.sort("reference_date", descending=True).to_dicts()
        latest = rows[0]
        prev = next(
            (
                r
                for r in rows[1:]
                if str(r["reference_date"])
                == str(int(str(latest["reference_date"])[:4]) - 1)
                + str(latest["reference_date"])[4:]
            ),
            {},
        )

        def safe_yoy(
            curr_val: Optional[float], prev_val: Optional[float]
        ) -> Optional[float]:
            if curr_val is not None and prev_val is not None and prev_val != 0:
                return (curr_val - prev_val) / abs(prev_val)
            return None

        # Extract values (supporting both revenue and net_revenue, and ebitda or ebit)
        rev = (
            latest.get("revenue")
            if latest.get("revenue") is not None
            else latest.get("net_revenue")
        )
        rev_prev = (
            prev.get("revenue")
            if prev.get("revenue") is not None
            else prev.get("net_revenue")
        )
        ni = latest.get("net_income")
        ni_prev = prev.get("net_income")
        ebitda = latest.get("ebitda")
        ebitda_prev = prev.get("ebitda")
        roe = latest.get("roe")
        roe_prev = prev.get("roe")
        roic = latest.get("roic")
        net_debt = latest.get("net_debt")
        equity = latest.get("equity")
        assets = latest.get("total_assets")

        net_debt_ebitda = None
        if net_debt is not None and ebitda is not None and ebitda > 0:
            net_debt_ebitda = net_debt / ebitda

        return {
            "year": latest.get("fiscal_year")
            or (
                str(latest.get("reference_date"))[:4]
                if latest.get("reference_date")
                else None
            ),
            "reference_date": str(latest.get("reference_date")),
            "net_revenue": rev,
            "net_revenue_yoy": safe_yoy(rev, rev_prev),
            "net_income": ni,
            "net_income_yoy": safe_yoy(ni, ni_prev),
            "ebitda": ebitda,
            "ebitda_yoy": safe_yoy(ebitda, ebitda_prev),
            "roe": roe,
            "roe_delta_pp": (
                (roe - roe_prev) * 100
                if (roe is not None and roe_prev is not None)
                else None
            ),
            "roic": roic,
            "net_debt": net_debt,
            "net_debt_ebitda": net_debt_ebitda,
            "equity": equity,
            "total_assets": assets,
            "has_prior_year": bool(prev),
            "consolidated": latest.get("consolidated"),
            "financial_profile": latest.get("financial_profile"),
            "filing_date": latest.get("filing_date"),
        }
