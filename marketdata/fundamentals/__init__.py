"""Query layer over the delivered panels. Nothing in the accounting run imports this package, so changing it does not change a run's identity.

    from marketdata.fundamentals import Fundamentals
    f = Fundamentals()                                   # the v17 anchor; Fundamentals("latest") follows the live release
    f.value("PETR4", "roe_total_ttm", as_of="2024-06-30")
    f.series("VALE3", ["revenue_ttm", "ebitda_margin"], start="2018-01-01").to_pandas()
    f.cross_section(["roe_total_ttm", "net_debt_ebitda"], as_of="2024-06-30", where=pl.col("current_sector").str.contains("Energia"))
    f.search_dictionary("divida liquida ebitda")
    f.series("WEGE3", ["ebit_ttm / assets"])             # a ratio typed in the query; f.define("giro_lucro", "...") names it for the session
"""
from marketdata.fundamentals.derived import Indicator, IndicatorError, register
from marketdata.fundamentals.instruments import IdentifierError, Instruments
from marketdata.fundamentals.reader import Fundamentals, QueryError, Result, Sheet, Value
from marketdata.fundamentals.release import ANCHOR, Release, ReleaseError, open_release

__all__ = ["ANCHOR", "Fundamentals", "IdentifierError", "Indicator", "IndicatorError", "Instruments", "QueryError", "Release", "ReleaseError", "Result", "Sheet", "Value", "open_release", "register"]
