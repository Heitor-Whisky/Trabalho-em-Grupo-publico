"""Corporate actions data model and ingestion adapter."""

from datetime import date, datetime, timezone
import logging
from pathlib import Path
from typing import Any, Dict, List, Optional
import polars as pl
from pydantic import BaseModel, Field

from marketdata.utils.identifiers import build_company_id, build_security_id, clean_isin, clean_ticker

logger = logging.getLogger(__name__)


class CorporateActionEvent(BaseModel):
    """Schema for corporate action event (splits, dividends, JCP, bonuses, etc.)."""
    security_id: str
    company_id: Optional[str] = None
    ticker: str
    isin: Optional[str] = None
    event_type: str  # SPLIT, REVERSE_SPLIT, BONUS, DIVIDEND, JCP, SUBSCRIPTION, CAPITAL_CHANGE
    announcement_date: Optional[str] = None
    ex_date: str
    record_date: Optional[str] = None
    payment_date: Optional[str] = None
    cash_value: Optional[float] = None
    adjustment_factor: Optional[float] = None
    source: str = "OFFICIAL_MANUAL_OR_B3"
    source_reference: Optional[str] = None
    ingestion_timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


class CorporateActionsAdapter:
    """Modular adapter for corporate actions ingestion.

    Maintains official corporate action events without synthesizing or inventing adjustments.
    Prepares data for future derived price_split_adjusted and price_total_return_adjusted series.
    """

    def __init__(self):
        self.events: List[Dict[str, Any]] = []

    def add_event(self, event: CorporateActionEvent) -> None:
        """Register an official corporate action event."""
        self.events.append(event.model_dump())

    def load_from_csv(self, file_path: Path) -> pl.DataFrame:
        """Load external corporate actions verified dataset if available."""
        if not file_path.exists():
            logger.info("Corporate actions file not found: %s, returning empty frame", file_path)
            return self.to_dataframe()

        df = pl.read_csv(file_path)
        return df

    def to_dataframe(self) -> pl.DataFrame:
        """Export events to standardized Polars DataFrame."""
        if not self.events:
            # Return empty dataframe with correct schema
            return pl.DataFrame({
                "security_id": pl.Series(dtype=pl.Utf8),
                "company_id": pl.Series(dtype=pl.Utf8),
                "ticker": pl.Series(dtype=pl.Utf8),
                "isin": pl.Series(dtype=pl.Utf8),
                "event_type": pl.Series(dtype=pl.Utf8),
                "announcement_date": pl.Series(dtype=pl.Utf8),
                "ex_date": pl.Series(dtype=pl.Utf8),
                "record_date": pl.Series(dtype=pl.Utf8),
                "payment_date": pl.Series(dtype=pl.Utf8),
                "cash_value": pl.Series(dtype=pl.Float64),
                "adjustment_factor": pl.Series(dtype=pl.Float64),
                "source": pl.Series(dtype=pl.Utf8),
                "source_reference": pl.Series(dtype=pl.Utf8),
                "ingestion_timestamp": pl.Series(dtype=pl.Utf8),
            })
        return pl.DataFrame(self.events)
