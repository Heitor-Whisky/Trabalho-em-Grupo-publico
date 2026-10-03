"""Trading windows (reference-sheet rule), isolated prints and presence for the review of the 60 exclusions."""
from datetime import date, timedelta

import polars as pl

from marketdata.services.universe_review import isolated_prints, presence, trading_windows, year_window


def days(start, n, step=1):
    d = date.fromisoformat(start)
    return [d + timedelta(days=i * step) for i in range(n)]


def quotes(ticker, dates, close=1.0, isin='BRXXXXACNOR0'):
    closes = close if isinstance(close, list) else [close] * len(dates)
    return pl.DataFrame({'ticker': [ticker] * len(dates), 'isin': [isin] * len(dates), 'date': dates, 'close': closes})


def test_windows_split_only_on_gaps_longer_than_a_year():
    q = pl.concat([quotes('AAAA3', days('2015-01-02', 10)), quotes('AAAA3', [date(2016, 1, 10)]),  # 359-day gap: same window
                   quotes('AAAA3', [date(2017, 6, 1)])])                                               # 508-day gap: new window
    w = trading_windows(q)
    assert w['window'].to_list() == [1, 2]
    assert w['start'].to_list() == [date(2015, 1, 2), date(2017, 6, 1)]
    assert w['end'].to_list() == [date(2016, 1, 10), date(2017, 6, 1)]
    assert w['days'].to_list() == [11, 1]


def test_windows_are_per_ticker_and_isin():
    q = pl.concat([quotes('AAAA3', days('2015-01-02', 3)), quotes('AAAA3', days('2015-01-02', 3), isin='BROTHERACNOR1'),
                   quotes('BBBB4', days('2015-01-05', 2))])
    w = trading_windows(q)
    assert w.height == 3 and w.filter(pl.col('ticker') == 'AAAA3')['isin'].n_unique() == 2


def test_isolated_print_with_incompatible_price_is_flagged():
    regular = quotes('TENE7', days('2016-01-04', 60), close=0.98)
    odd = quotes('TENE7', [date(2017, 2, 8)], close=9.80)  # one trade, ten times the last price, 9 months later
    flagged = isolated_prints(pl.concat([regular, odd]))
    assert flagged['date'].to_list() == [date(2017, 2, 8)]


def test_isolated_print_with_compatible_price_is_kept():
    regular = quotes('SCLO4', days('2016-01-04', 60), close=1.00)
    late = quotes('SCLO4', [date(2017, 3, 1)], close=1.40)
    assert isolated_prints(pl.concat([regular, late])).height == 0


def test_long_runs_are_never_flagged_even_with_a_jump():
    first = quotes('XXXX3', days('2015-01-02', 30), close=1.0)
    second = quotes('XXXX3', days('2016-01-04', 30), close=8.0)  # a real re-rating after a halt
    assert isolated_prints(pl.concat([first, second])).height == 0


def test_presence_uses_the_formation_window_and_calendar():
    calendar = days('2014-01-01', 600)
    traded = [d for d in calendar if d.toordinal() % 10 != 0]  # misses one day in ten
    start, end = year_window(date(2015, 3, 31))
    assert (start, end) == (date(2014, 3, 31), date(2015, 3, 30))
    p = presence(traded, calendar, date(2015, 3, 31))
    assert 0.89 < p < 0.91
    assert presence(calendar, calendar, date(2015, 3, 31)) == 1.0
    assert presence(traded, [], date(2015, 3, 31)) is None
