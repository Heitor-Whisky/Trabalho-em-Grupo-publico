"""Date parsing and quarterly logic utilities."""

from datetime import date, datetime, timedelta
from typing import Optional, Union


def parse_date(val: Optional[Union[str, date, datetime]]) -> Optional[date]:
    """Parse various date formats (YYYY-MM-DD, YYYYMMDD, DD/MM/YYYY, etc.) to datetime.date."""
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val

    s = str(val).strip()
    if not s or s.lower() in ["", "nan", "null", "none"]:
        return None

    # Try ISO format YYYY-MM-DD
    if len(s) == 10 and s[4] == "-" and s[7] == "-":
        try:
            return date(int(s[0:4]), int(s[5:7]), int(s[8:10]))
        except ValueError:
            pass

    # Try compact YYYYMMDD (COTAHIST format)
    if len(s) == 8 and s.isdigit():
        try:
            return date(int(s[0:4]), int(s[4:6]), int(s[6:8]))
        except ValueError:
            pass

    # Try Brazilian DD/MM/YYYY
    if len(s) == 10 and s[2] == "/" and s[5] == "/":
        try:
            return date(int(s[6:10]), int(s[3:5]), int(s[0:2]))
        except ValueError:
            pass

    # Fallback to general parsing
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y", "%Y%m%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            continue

    return None


def quarter_from_date(dt: date) -> int:
    """Return fiscal quarter (1, 2, 3, 4) from reference date."""
    month = dt.month
    if month in (1, 2, 3):
        return 1
    elif month in (4, 5, 6):
        return 2
    elif month in (7, 8, 9):
        return 3
    else:
        return 4


def quarter_end_date(year: int, quarter: int) -> date:
    """Return canonical ending date for a given year and quarter."""
    if quarter == 1:
        return date(year, 3, 31)
    elif quarter == 2:
        return date(year, 6, 30)
    elif quarter == 3:
        return date(year, 9, 30)
    else:
        return date(year, 12, 31)


def calendar_quarter_end(day: date, offset: int = 0) -> date:
    """Last day of the calendar quarter containing ``day``, shifted by ``offset`` quarters (v15.5: the one implementation of the
    formation dates, used by formation_panel and version_selection). Not the same as knowledge_quarters.quarter_end, which shifts a
    month end by 3·offset months and so also serves fiscal years that do not end in December."""
    index = day.year * 4 + (day.month - 1) // 3 + offset
    year, quarter = divmod(index, 4)
    month = quarter * 3 + 3
    return date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)


def calendar_quarter_ends(start: date, end: date) -> list[date]:
    """Calendar quarter ends from the one containing ``start`` up to ``end`` (inclusive)."""
    out, day = [], calendar_quarter_end(start)
    while day <= end:
        out.append(day)
        day = calendar_quarter_end(day, 1)
    return out


def date_expr(name: str, dtype) -> "pl.Expr":
    """Polars expression turning column ``name`` into a Date whatever its type: Polars 2.0 no longer casts strings to Date.

    ``dtype`` is the column type in the frame's schema (``frame.collect_schema()[name]``) or its name (``"String"``). Text is read as ISO ``YYYY-MM-DD``
    (the first 10 characters, so ``2020-03-31 00:00:00`` also works); invalid text becomes null.
    """
    import polars as pl

    column = pl.col(name)
    if dtype == pl.String or str(dtype) in ("String", "Utf8"):
        return column.str.slice(0, 10).str.to_date("%Y-%m-%d", strict=False)
    return column.cast(pl.Date)
