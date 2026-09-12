"""MarketData - Official B3 and CVM Brazilian financial historical database."""

from marketdata.api import MarketData, QueryResult
from marketdata.config import AppConfig, load_config

__version__ = "0.1.0"
__all__ = ["MarketData", "QueryResult", "AppConfig", "load_config"]
