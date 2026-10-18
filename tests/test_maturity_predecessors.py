"""v12.1: maturity_predecessors counts the predecessor issuer's formation-eligible dates for its successor (D1, Ambev and IMC)."""
import pandas as pd
import pytest

from marketdata.services.estimation_preparation import predecessor_maturity


def frame():
    dates = pd.to_datetime(["2013-03-31", "2013-06-30", "2013-09-30", "2014-03-31", "2014-06-30", "2014-09-30", "2014-12-31", "2015-03-31"])
    d = pd.DataFrame({"company_id": ["OLD"] * 3 + ["NEW"] * 5, "signal_date": dates})
    pool = pd.Series(True, index=d.index)
    mature = pd.Series([False, False, False, False, False, False, False, True], index=d.index)  # NEW's own fourth earlier date only in 2015-03
    return d, pool, mature


def test_successor_rows_mature_with_the_predecessor_dates_and_only_those_are_marked():
    d, pool, mature = frame()
    via = predecessor_maturity(d, pool, mature, 4, [{"company_id": "NEW", "predecessor": "OLD"}])
    # NEW 2014-06-30: 3 OLD + 1 own earlier dates = 4; 2014-03-31 has only 3; 2015-03-31 already mature on its own; OLD untouched
    assert via.tolist() == [False, False, False, False, True, True, True, False]


def test_dates_outside_the_pool_do_not_count_and_bad_pairs_fail():
    d, pool, mature = frame()
    pool.iloc[0] = False
    via = predecessor_maturity(d, pool, mature, 4, [{"company_id": "NEW", "predecessor": "OLD"}])
    assert via.tolist() == [False, False, False, False, False, True, True, False]
    with pytest.raises(ValueError, match="ausente"):
        predecessor_maturity(d, pool, mature, 4, [{"company_id": "NEW", "predecessor": "NONE"}])
    with pytest.raises(ValueError, match="repetido"):
        predecessor_maturity(d, pool, mature, 4, [{"company_id": "NEW", "predecessor": "OLD"}, {"company_id": "NEW", "predecessor": "OLD"}])


def test_prior_eligible_formations_counts_earlier_pool_dates_and_the_predecessor():
    from marketdata.services.estimation_preparation import prior_eligible_formations
    d, pool, _ = frame()
    own = prior_eligible_formations(d, pool)
    assert own.tolist() == [0, 1, 2, 0, 1, 2, 3, 4]
    joined = prior_eligible_formations(d, pool, [{"company_id": "NEW", "predecessor": "OLD"}])
    assert joined.tolist() == [0, 1, 2, 3, 4, 5, 6, 7]
