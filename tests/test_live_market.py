import json
from datetime import date, datetime, timedelta, timezone

import polars as pl
import pytest

from marketdata.live import market
from marketdata.services.b3_total_return import cash_events, stock_events, total_return

DAYS = [date(2026, 6, 24) + timedelta(days=i) for i in range(12)]


def quotes(closes, dists=None, specs=None, ticker="ABCD3", isin="BRABCDACNOR1"):
    n = len(closes)
    return pl.DataFrame({"ticker": [ticker] * n, "date": DAYS[:n], "close": closes, "volume": [100] * n, "financial_volume": [1000.0] * n,
                         "trades": [5] * n, "isin": [isin] * n, "share_spec": specs or ["ON NM"] * n, "dist_number": dists or [100] * n,
                         "close_raw": closes, "bdi_code": ["02"] * n, "bdi_alert": [False] * n})


def build(q, cash, stock):
    bars = q.with_columns(pl.lit("ABCD3.B3").alias("provider_symbol"), pl.lit("C1").alias("company_id"), pl.lit("ON").alias("share_type"),
                          pl.col("ticker").alias("source_ticker"))
    s, _ = total_return(bars, cash, stock, marker_breaks=True, junction_break_log=market.JUNCTION)
    s = s.with_columns(pl.lit(market.B3_PRICE_SOURCE).alias("price_source"),
                       (pl.col("close") * pl.col("share_ratio") / (pl.col("close").shift(1).over("provider_symbol") - pl.col("cash_per_share"))).log().alias("log_gross"))
    return s.drop("share_spec")


def events(cash_rows=(), stock_rows=()):
    cash = cash_events([{"company_id": "C1", "typeStock": "ON", "corporateAction": "DIVIDENDO", "lastDatePriorEx": d, "valueCash": v, "quotedPerShares": "1",
                         "dateApproval": d} for d, v in cash_rows] or [{"company_id": "X", "typeStock": "ON", "corporateAction": "DIVIDENDO",
                                                                     "lastDatePriorEx": "01/01/2000", "valueCash": "0,1", "quotedPerShares": "1", "dateApproval": "01/01/2000"}])
    stock = stock_events([{"company_id": "C1", "isinCode": "BRABCDACNOR1", "label": lab, "factor": f, "lastDatePrior": d, "approvedOn": d, "assetIssued": "BRABCDACNOR1"}
                          for d, lab, f in stock_rows] or [{"company_id": "X", "isinCode": "X", "label": "GRUPAMENTO", "factor": "2", "lastDatePrior": "01/01/2000",
                                                             "approvedOn": "01/01/2000", "assetIssued": "X"}])
    return cash, stock


def test_b3_tail_equals_the_full_series_and_keeps_the_frozen_level():
    closes = [10.0, 10.2, 10.1, 10.4, 10.3, 10.6, 10.0, 10.1, 5.2, 5.3]
    q = quotes(closes, dists=[100] * 8 + [101, 101], specs=["ON NM"] * 8 + ["ON EB NM", "ON NM"])
    cash, stock = events([("29/06/2026", "0,5")], [("01/07/2026", "DESDOBRAMENTO", "100")])
    full = build(q, cash, stock)
    cut = DAYS[5]
    # The frozen file was anchored at its own end: level differs from the full series by a constant.
    frozen = build(q.filter(pl.col("date") <= cut), cash, stock)
    tail, report = market.extend_b3_series(frozen, q, cash, stock, cut)
    expected = full.filter(pl.col("date") > cut)
    assert report["extended"] == 1 and report["splice_revisions"] == [] and tail["break_reason"].null_count() == tail.height
    for c in ["close", "cash_per_share", "share_ratio", "bar", "adjustment_segment", "events", "break_reason", "log_gross"]:
        assert tail[c].to_list() == pytest.approx(expected[c].to_list()) if tail[c].dtype == pl.Float64 else tail[c].to_list() == expected[c].to_list()
    # Ratio across the cut is the full series' ratio.
    spliced = market.splice(frozen, tail).sort("date")
    ratio = spliced["adjusted_close"][-1] / spliced.filter(pl.col("date") == cut)["adjusted_close"][0]
    expected_ratio = full["adjusted_close"][-1] / full.filter(pl.col("date") == cut)["adjusted_close"][0]
    assert ratio == pytest.approx(expected_ratio, rel=1e-12)
    assert spliced.filter(pl.col("date") <= cut).equals(frozen)


def test_b3_tail_keeps_the_cash_letter_left_over_before_the_cut_at_a_bonus():
    # Dividend on 30/06, bonus on 03/07 with the D still on the paper: the bar before, with the same letter, is the last frozen one.
    q = quotes([10.0, 10.2, 10.1, 10.4, 10.3, 10.6, 10.0, 10.1, 10.2, 5.2], dists=[100] * 6 + [101] * 3 + [102],
               specs=["ON NM"] * 6 + ["ON ED NM"] * 3 + ["ON EDB NM"])
    cash, stock = events([("29/06/2026", "0,5")], [("02/07/2026", "DESDOBRAMENTO", "100")])
    frozen = build(q.filter(pl.col("date") <= DAYS[8]), cash, stock)
    tail, _ = market.extend_b3_series(frozen, q, cash, stock, DAYS[8], cash_formula="canonical")
    assert tail["ex_marks"].to_list() == ["DB"] and tail["share_ratio"].to_list() == [2.0] and tail["break_reason"].to_list() == [None]
    old, _ = market.extend_b3_series(frozen, q, cash, stock, DAYS[8])
    assert old["break_reason"].to_list() == ["unrecorded_cash_event"]


def test_b3_splice_reports_a_revision_of_the_last_frozen_bar():
    q = quotes([10.0, 10.2, 10.1, 10.4, 10.3, 10.6, 10.8])
    cash, stock = events()
    frozen = build(q.filter(pl.col("date") <= DAYS[5]), cash, stock).with_columns(
        pl.when(pl.col("date") == DAYS[5]).then(9.9).otherwise(pl.col("close")).alias("close"))
    _, report = market.extend_b3_series(frozen, q, cash, stock, DAYS[5])
    assert [(r["column"], r["frozen"], r["recomputed"]) for r in report["splice_revisions"]] == [("close", 9.9, 10.6)]


def test_stale_symbol_and_disagreeing_past_are_not_continued():
    q = quotes([10.0, 10.2, 10.1, 10.4])
    cash, stock = events()
    frozen = build(q.head(2), cash, stock)
    tail, report = market.extend_b3_series(frozen, q, cash, stock, DAYS[1] + timedelta(days=60), stale_days=31)
    assert tail.height == 0 and report["live"] == 0
    _, report = market.extend_b3_series(frozen, q, cash, stock, DAYS[1] + timedelta(days=60))
    assert report["live"] == 1 and report["frozen_disagrees"][0]["pregoes_antes_do_corte"] == 2


def test_volumes_tail_takes_the_last_ticker():
    frozen = pl.DataFrame({"provider_symbol": ["ABCD3.SA"] * 2, "date": DAYS[:2], "financial_volume": [1.0, 2.0], "quantity": [1, 2], "trades": [1, 1],
                           "source_ticker": ["ABCD3"] * 2, "bdi_code": ["02"] * 2})
    tail, report = market.extend_volumes(frozen, quotes([10.0, 10.1, 10.2, 10.3]), DAYS[1])
    assert tail["date"].to_list() == DAYS[2:4] and tail["quantity"].to_list() == [100, 100] and tail.schema == frozen.schema


def chart(path, symbol, days, adj, close):
    stamps = [int(datetime(d.year, d.month, d.day, 13, tzinfo=timezone.utc).timestamp()) for d in days]
    body = {"meta": {"symbol": symbol, "currency": "BRL", "exchangeTimezoneName": "America/Sao_Paulo"}, "timestamp": stamps,
            "indicators": {"quote": [{"open": close, "high": close, "low": close, "close": close, "volume": [10] * len(days)}],
                           "adjclose": [{"adjclose": adj}]}}
    path.write_text(json.dumps(body), encoding="utf-8")
    return path


def test_yahoo_tail_is_put_on_the_frozen_level(tmp_path):
    days = DAYS[:5]
    old = market.yahoo_capture(chart(tmp_path / "a.json", "ABCD3.SA", days[:3], [1.0, 1.1, 1.2], [2.0, 2.2, 2.4]), "ABCD3.SA", days[0], days[-1], "BR1")
    # The newer capture re-based the history (a dividend after the cut): every adjusted value is 0.9 of the old one.
    new = chart(tmp_path / "b.json", "ABCD3.SA", days, [0.9, 0.99, 1.08, 1.17, 1.26], [2.0, 2.2, 2.4, 2.6, 2.8])
    tail, report = market.extend_yahoo(old, {"ABCD3.SA": new}, days[2], days[-1])
    assert tail["date"].to_list() == days[3:]
    assert tail["adjusted_close"].to_list() == pytest.approx([1.3, 1.4])
    assert tail["close"].to_list() == [2.6, 2.8]
    assert report["factor_not_one"][0]["factor"] == pytest.approx(1 / 0.9)


def test_splice_refuses_frozen_dates_and_other_schemas():
    frozen = pl.DataFrame({"provider_symbol": ["A"], "date": [DAYS[1]], "x": [1.0]})
    with pytest.raises(ValueError, match="congeladas"):
        market.splice(frozen, pl.DataFrame({"provider_symbol": ["A"], "date": [DAYS[1]], "x": [2.0]}))
    with pytest.raises(ValueError, match="esquema"):
        market.splice(frozen, pl.DataFrame({"provider_symbol": ["A"], "date": [DAYS[2]], "x": [2]}))
    assert market.splice(frozen, pl.DataFrame({"provider_symbol": ["A"], "date": [DAYS[2]], "x": [2.0]}))["x"].to_list() == [1.0, 2.0]


def test_vista_quotes_policy(tmp_path):
    rows = {"date": ["2026-07-01"] * 3 + ["2026-07-02"], "bdi_code": ["58", "02", "12", "02"], "source_line": [1, 2, 3, 4],
            "ticker": ["ABCD3"] * 4, "market_type_code": ["010"] * 4, "close_per_unit": [1.0, 2.0, 3.0, 4.0], "quantity": [1, 2, 3, 4],
            "volume": [1.0, 2.0, 3.0, 4.0], "trades_count": [1, 1, 1, 1], "isin": ["BR1"] * 4, "share_spec": ["ON"] * 4, "dist_number": [1] * 4,
            "close_raw": [1.0, 2.0, 3.0, 4.0]}
    pl.DataFrame(rows).write_parquet(tmp_path / "v.parquet")
    v1 = market.vista_quotes([tmp_path / "v.parquet"], ["ABCD3"], market.BDI_V1)
    v2 = market.vista_quotes([tmp_path / "v.parquet"], ["ABCD3"], market.BDI_V1, ("58",))
    assert v1["close"].to_list() == [2.0, 4.0] and v1["bdi_alert"].to_list() == [False, False]
    assert v2["close"].to_list() == [1.0, 4.0] and v2["bdi_alert"].to_list() == [True, False]
    # um arquivo por ano, com coluna que a receita não usa: as barras saem juntas, em ordem, e o corte de datas vale em cada arquivo
    later = pl.DataFrame(rows).filter(pl.col("bdi_code") == "02").with_columns(pl.col("date").str.replace("2026", "2027"), pl.lit("x").alias("sobra"))
    later.write_parquet(tmp_path / "w.parquet")
    both = market.vista_quotes([tmp_path / "w.parquet", tmp_path / "v.parquet"], ["ABCD3"], market.BDI_V1, end=date(2027, 7, 1))
    assert both["date"].to_list() == [date(2026, 7, 1), date(2026, 7, 2), date(2027, 7, 1)] and both["close"].to_list() == [2.0, 4.0, 2.0]


def test_derive_configuration_keeps_bytes_and_rebases(tmp_path):
    folder = tmp_path / "a" / "cfg"
    folder.mkdir(parents=True)
    (tmp_path / "data.parquet").write_bytes(b"x")
    source = folder / "f.json"
    cfg = {"inputs": {"panel": "../../data.parquet", "series": ["../../data.parquet"]}, "output": "resultado", "formation_end": "2026-06-30",
           "nome": "ação"}
    source.write_bytes(json.dumps(cfg, indent=2, ensure_ascii=False).replace("\n", "\r\n").encode("utf8"))
    assert market.derive_configuration(source, source) == source.read_bytes()
    target = tmp_path / "b" / "f.json"
    derived = json.loads(market.derive_configuration(source, target, values={"formation_end": "2026-09-30"}))
    assert derived["inputs"] == {"panel": "../data.parquet", "series": ["../data.parquet"]} and derived["output"] == "../a/cfg/resultado"
    assert derived["formation_end"] == "2026-09-30" and derived["nome"] == "ação"
    absolute = json.loads(market.derive_configuration(source, target, absolute_paths=True))
    assert absolute["inputs"]["panel"] == (tmp_path / "data.parquet").as_posix()
    with pytest.raises(KeyError):
        market.derive_configuration(source, target, values={"formation_ends": "x"})
    with pytest.raises(KeyError):
        market.derive_configuration(source, target, inputs={"prices": tmp_path / "data.parquet"})


def test_add_candidates_refuses_a_known_ticker():
    c = pl.DataFrame({"company_id": ["C1"], "ticker": ["ABCD3"], "isin": ["BR1"], "instrument_id": ["x"]})
    out = market.add_candidates(c, [{"company_id": "C2", "ticker": "EFGH3", "isin": "BR2"}])
    assert out.height == 2 and out["instrument_id"][1] not in (None, "x")
    with pytest.raises(ValueError):
        market.add_candidates(c, [{"company_id": "C1", "ticker": "ABCD3", "isin": "BR1"}])


def test_quotes_start_reaches_the_context_of_a_thin_share():
    frozen = pl.DataFrame({"provider_symbol": ["A.B3"] * 3 + ["B.B3"], "date": [date(2025, 1, 2), date(2025, 7, 18), date(2025, 11, 3), date(2026, 9, 30)]})
    assert market.quotes_start(frozen, date(2026, 10, 1)) == date(2025, 7, 18)
    assert market.quotes_start(frozen, date(2026, 10, 1), stale_days=31) == date(2026, 9, 30)


def test_a_documented_stock_event_that_the_b3_also_returns_otherwise_stops_the_series():
    def record(day, label, factor, isin="BRABCDACNOR1"):
        return {"company_id": "C1", "isinCode": isin, "label": label, "factor": factor, "lastDatePrior": day, "approvedOn": day, "assetIssued": isin}

    def run(documented, b3):
        raw = pl.DataFrame([{**r, "code": "ABCD"} for r in b3]).drop("company_id")
        cash = pl.DataFrame({"code": ["ABCD"], "typeStock": ["ON"], "corporateAction": ["DIVIDENDO"], "lastDatePriorEx": ["01/01/2000"], "valueCash": ["0,1"], "quotedPerShares": ["1"], "dateApproval": ["01/01/2000"]})
        return market.b3_events(cash, raw, pl.DataFrame({"company_id": ["C1"], "code": ["ABCD"]}), (), [documented])[1]

    split = record("01/07/2026", "DESDOBRAMENTO", "100")
    assert run(split, [split]).height == 1  # a cópia exata conta uma vez
    for other in (record("01/07/2026", "BONIFICACAO", "100"), record("01/07/2026", "DESDOBRAMENTO", "99,9"), record("14/07/2026", "DESDOBRAMENTO", "100"), record("01/07/2026", "GRUPAMENTO", "0,5", "BRABCDACNOR9")):
        with pytest.raises(SystemExit, match="se multiplicariam"):
            run(split, [other])
    # outro evento de verdade: longe no tempo, de outra espécie, ou que não muda a quantidade
    for other in (record("01/10/2026", "DESDOBRAMENTO", "100"), record("01/07/2026", "DESDOBRAMENTO", "50", "BRABCDACNPR8"), record("01/07/2026", "DESDOBRAMENTO", "0")):
        assert run(split, [other]).height == 2
