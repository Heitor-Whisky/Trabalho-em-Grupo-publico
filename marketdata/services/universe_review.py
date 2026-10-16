"""Review of companies excluded for unverified price-interval boundaries (round5, 337 -> 277).

The reference sheet's "intervals" (Tickers tab, primeiro_pregao/ultimo_pregao) are continuous windows of
observed BDI-02 trading for each ticker and ISIN: a gap of more than 365 days opens a new row. Quotes of the
same ticker and ISIN under special statuses (judicial or extrajudicial recovery, sanctioned, BDI 58 "Outros")
fall outside them without being another instrument. These pure functions rebuild the windows from the quotes
of the statuses accepted as the same security, flag isolated prints whose price is incompatible with the
neighbouring quotes, and measure trading presence as the formation panel does (no data access here).
"""
from datetime import date, timedelta

import polars as pl

GAP_DAYS = 365
SAME_SECURITY_BDI = ('02', '05', '06', '07', '08', '58')


def trading_windows(quotes, gap_days=GAP_DAYS, keys=('ticker', 'isin')):
    """Continuous windows of trading dates per key: consecutive dates more than ``gap_days`` apart start a
    new window, the rule of the reference sheet. Returns keys, window (1, 2, ...), start, end, days."""
    keys = list(keys)
    q = quotes.select(keys + ['date']).unique().sort(keys + ['date'])
    gap = (pl.col('date') - pl.col('date').shift().over(keys)).dt.total_days()
    q = q.with_columns((gap.gt(gap_days).fill_null(True)).cast(pl.Int64).cum_sum().over(keys).alias('window'))
    return (q.group_by(keys + ['window'], maintain_order=True)
            .agg(pl.col('date').min().alias('start'), pl.col('date').max().alias('end'), pl.len().alias('days'))
            .sort(keys + ['start']))


def isolated_prints(quotes, max_days=2, gap_days=180, price_ratio=3.0, keys=('ticker', 'isin')):
    """Quotes forming a short isolated run (at most ``max_days`` trading days, more than ``gap_days`` from any
    other quote of the same key) whose price differs by more than ``price_ratio`` times from the nearest quote
    outside the run. Such prints (e.g. one odd-lot trade at ten times the last price after months without
    trading) do not describe the security's trading and are left out of the windows. Returns the flagged rows."""
    keys = list(keys)
    q = quotes.select(keys + ['date', 'close']).sort(keys + ['date'])
    gap = (pl.col('date') - pl.col('date').shift().over(keys)).dt.total_days()
    q = q.with_columns(gap.gt(gap_days).fill_null(True).cast(pl.Int64).cum_sum().over(keys).alias('_run'))
    runs = q.group_by(keys + ['_run']).agg(pl.len().alias('_n'), pl.col('date').min().alias('_first'),
                                           pl.col('date').max().alias('_last'), pl.col('close').median().alias('_close'))
    runs = runs.sort(keys + ['_run']).with_columns(
        pl.col('_close').shift().over(keys).alias('_before'), pl.col('_close').shift(-1).over(keys).alias('_after'),
        (pl.col('_first') - pl.col('_last').shift().over(keys)).dt.total_days().alias('_gap_before'),
        (pl.col('_first').shift(-1).over(keys) - pl.col('_last')).dt.total_days().alias('_gap_after'))
    neighbour = pl.when(pl.col('_gap_before').is_null()).then(pl.col('_after')).when(pl.col('_gap_after').is_null()).then(
        pl.col('_before')).when(pl.col('_gap_before') <= pl.col('_gap_after')).then(pl.col('_before')).otherwise(pl.col('_after'))
    runs = runs.with_columns(neighbour.alias('_neighbour'))
    ratio = pl.max_horizontal(pl.col('_close') / pl.col('_neighbour'), pl.col('_neighbour') / pl.col('_close'))
    bad = runs.filter((pl.col('_n') <= max_days) & pl.col('_neighbour').is_not_null() & (pl.col('_close') > 0)
                      & (pl.col('_neighbour') > 0) & (ratio > price_ratio)).select(keys + ['_run'])
    return q.join(bad, on=keys + ['_run'], how='semi').drop('_run')


def year_window(day):
    """Liquidity window of a formation date, as in the formation panel: ``liquidity.year_before`` up to the day before."""
    from marketdata.services.liquidity import year_before
    return date.fromisoformat(year_before(day)), day - timedelta(days=1)


def presence(traded_dates, calendar_dates, day):
    """Share of the calendar's sessions in the liquidity window of ``day`` with at least one trade."""
    start, end = year_window(day)
    expected = [d for d in calendar_dates if start <= d <= end]
    if not expected:
        return None
    traded = set(traded_dates)
    return sum(d in traded for d in expected) / len(expected)
