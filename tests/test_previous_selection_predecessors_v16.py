"""v16, phase 5, fix 5: the betas of a successor issuer borrow the months of its predecessor issuer's instruments
(market_signals.previous_selections with ``signal_previous_selection_predecessors``)."""
from datetime import date

import polars as pl
import pytest

from marketdata.services import market_signals as ms


def old_previous_selections(formation):
    """The v15 implementation, kept here as the reference the new code must reproduce without predecessors."""
    out = {}
    f = formation.filter(pl.col("provider_symbol").is_not_null()).with_columns(
        pl.col("occurrence_start").cast(pl.String).str.to_date(strict=False).alias("_start")).sort("company_id", "formation_date")
    for (company,), g in f.partition_by("company_id", as_dict=True, maintain_order=True).items():
        last = {}
        for r in g.iter_rows(named=True):
            chain = [(s, st) for s, (fd, st) in sorted(last.items(), key=lambda x: x[1][0], reverse=True) if s != r["provider_symbol"]]
            if chain:
                out[(company, r["formation_date"])] = chain
            last[r["provider_symbol"]] = (r["formation_date"], r["_start"])
    return out


def formation():
    rows = [("S", date(2014, 12, 31), "ALLL3.B3", "2011-01-03"), ("S", date(2015, 3, 31), "ALLL3.B3", "2011-01-03"),
            ("S", date(2015, 6, 30), None, None), ("S", date(2017, 3, 31), "RAIL3.SA", "2017-03-13"), ("S", date(2017, 6, 30), "RAIL3.SA", "2017-03-13"),
            ("P", date(2015, 6, 30), "RUMO3.B3", "2015-04-01"), ("P", date(2016, 12, 31), "RUMO3.B3", "2015-04-01"),
            ("Q", date(2016, 3, 31), "QQQ4.SA", "2010-01-04"), ("Q", date(2016, 6, 30), "QQQ3.SA", "2016-05-02"), ("Q", date(2016, 9, 30), "QQQ4.SA", "2010-01-04")]
    return pl.DataFrame(rows, schema={"company_id": pl.String, "formation_date": pl.Date, "provider_symbol": pl.String, "occurrence_start": pl.String},
                        orient="row")


def test_without_predecessors_the_chain_is_the_v15_one():
    assert ms.previous_selections(formation()) == old_previous_selections(formation())
    assert ms.previous_selections(formation(), []) == old_previous_selections(formation())


def test_the_successor_borrows_the_predecessor_instruments_known_before_the_date():
    out = ms.previous_selections(formation(), [{"company_id": "S", "predecessor": "P"}])
    # RAIL3 at 2017-03-31: RUMO3 (last selected by P at 2016-12-31) then ALLL3 (S's own, 2015-03-31): the chain goes back in time
    assert out[("S", date(2017, 3, 31))] == [("RUMO3.B3", date(2015, 4, 1)), ("ALLL3.B3", date(2011, 1, 3))]
    # before P's first formation nothing is borrowed; P's own chains do not change
    assert ("S", date(2015, 3, 31)) not in out and ("S", date(2014, 12, 31)) not in out
    assert out[("S", date(2017, 6, 30))] == [("RUMO3.B3", date(2015, 4, 1)), ("ALLL3.B3", date(2011, 1, 3))]
    assert {k: v for k, v in out.items() if k[0] != "S"} == {k: v for k, v in old_previous_selections(formation()).items() if k[0] != "S"}


def test_invalid_pairs_fail():
    for pairs in ([{"company_id": "S", "predecessor": "S"}], [{"company_id": "S"}], [{"company_id": "S", "predecessor": "P"}] * 2):
        with pytest.raises(ValueError, match="signal_previous_selection_predecessors"):
            ms.previous_selections(formation(), pairs)


def test_previous_months_takes_the_predecessor_months_before_the_successor_start():
    """With the chain above, the months of RUMO3 fill the beta window from April 2015 until RAIL3's start; ALLL3 the months before."""
    def rets(symbol, months):
        return pl.DataFrame({"_i": [m for m, _ in months], "date": [d for _, d in months], "prev_date": [date(d.year, d.month, 1) for _, d in months],
                             "ret": [0.01] * len(months)}).with_columns(pl.lit(symbol).alias("provider_symbol"))
    r = {"RUMO3.B3": rets("RUMO3.B3", [(10, date(2015, 5, 29)), (20, date(2016, 3, 31)), (30, date(2017, 1, 31))]),
         "ALLL3.B3": rets("ALLL3.B3", [(5, date(2014, 12, 30)), (8, date(2015, 3, 31)), (12, date(2015, 7, 31))])}
    h = r["RUMO3.B3"].head(0)
    out, borrowed = ms._previous_months(h, r, [("RUMO3.B3", date(2015, 4, 1)), ("ALLL3.B3", date(2011, 1, 3))], date(2017, 3, 13), 40, 60)
    assert borrowed == 5 and out["date"].to_list() == [date(2014, 12, 30), date(2015, 3, 31), date(2015, 5, 29), date(2016, 3, 31), date(2017, 1, 31)]
