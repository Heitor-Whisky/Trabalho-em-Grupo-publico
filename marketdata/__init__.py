"""MarketData - Official B3 and CVM Brazilian financial historical database."""

import os as _os

# Intel MKL with its default threading layer crashes numpy's lstsq on this platform (fatal exception 0xc06d007f); the documented
# research setting is the sequential layer. Set it before numpy loads, unless the caller chose another one explicitly.
_os.environ.setdefault("MKL_THREADING_LAYER", "sequential")

from marketdata.api import MarketData, QueryResult
from marketdata.config import AppConfig, load_config

__version__ = "0.1.0"
__all__ = ["MarketData", "QueryResult", "AppConfig", "load_config"]
