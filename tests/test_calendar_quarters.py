"""v15.5: one implementation of the calendar quarter ends (formation_panel and version_selection)."""
from datetime import date

from marketdata.services.formation_panel import formation_dates, quarter_end
from marketdata.sources.cvm.version_selection import formation_calendar
from marketdata.utils.dates import calendar_quarter_end, calendar_quarter_ends


def test_calendar_quarter_end_and_offsets():
    assert calendar_quarter_end(date(2011, 1, 15)) == date(2011, 3, 31)
    assert calendar_quarter_end(date(2011, 12, 31)) == date(2011, 12, 31)
    assert calendar_quarter_end(date(2011, 12, 31), 1) == date(2012, 3, 31)
    assert calendar_quarter_end(date(2012, 3, 31), -1) == date(2011, 12, 31)
    assert calendar_quarter_end(date(2024, 2, 10), 0) == date(2024, 3, 31)
    assert quarter_end is calendar_quarter_end


def test_formation_calendar_aligns_a_start_inside_a_quarter():
    # before v15.5 a start of 2011-01-15 gave 2011-01-31, 2011-04-30, ... (month ends 3 months apart from the start)
    assert formation_calendar("2011-01-15", "2011-12-31") == ["2011-03-31", "2011-06-30", "2011-09-30", "2011-12-31"]
    assert formation_calendar("2011-06-30", "2026-06-30") == [d.isoformat() for d in formation_dates(date(2011, 6, 30), date(2026, 6, 30))]
    assert len(formation_calendar("2011-06-30", "2026-06-30")) == 61
    assert calendar_quarter_ends(date(2020, 4, 1), date(2020, 6, 29)) == []
