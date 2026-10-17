"""v12 B2: window alerts by the audit-chain rules (marketdata.services.return_crosscheck)."""
from datetime import date

import polars as pl
import pytest

from marketdata.services import return_crosscheck as rc

D0, E, X = date(2020, 3, 31), date(2020, 4, 1), date(2020, 6, 30)


def returns(rows):
    return pl.DataFrame([{"company_id": c, "formation_date": D0, "provider_symbol": s, "entry": E, "exit": X, "return_yahoo_adj": r, "horizon_months": 3}
                         for c, s, r in rows], schema_overrides={"return_yahoo_adj": pl.Float64})


def panel(rows):
    return pl.DataFrame([{"company_id": c, "formation_date": D0, "ticker": t, "predecessor_ticker": p} for c, t, p in rows],
                        schema={"company_id": pl.String, "formation_date": pl.Date, "ticker": pl.String, "predecessor_ticker": pl.String})


def corrections(rows=()):
    return pl.DataFrame([{"company_id": c, "formation_date": D0, "correction_type": t} for c, t in rows],
                        schema={"company_id": pl.String, "formation_date": pl.Date, "correction_type": pl.String})


def bars(symbol, entry_close, exit_close, segments=(0, 0), inside=None):
    base = {"events": None, "ex_marks": None, "distribution_changed": False, "ratio_event": False, "cash_event": False, "break_reason": None}
    rows = [{"provider_symbol": symbol, "date": E, "adjusted_close": entry_close, "adjustment_segment": segments[0], **base},
            {"provider_symbol": symbol, "date": X, "adjusted_close": exit_close, "adjustment_segment": segments[1], **base}]
    rows += [{"provider_symbol": symbol, "date": date(2020, 5, 4), "adjusted_close": entry_close, "adjustment_segment": segments[0], **base, **(inside or {})}]
    return pl.DataFrame(rows, schema={"provider_symbol": pl.String, "date": pl.Date, "adjusted_close": pl.Float64, "adjustment_segment": pl.Int64,
                                      "events": pl.String, "ex_marks": pl.String, "distribution_changed": pl.Boolean, "ratio_event": pl.Boolean,
                                      "cash_event": pl.Boolean, "break_reason": pl.String})


def vista(rows=()):
    return pl.DataFrame([{"ticker": t, "date": d, "bdi_code": b} for t, d, b in rows], schema={"ticker": pl.String, "date": pl.String, "bdi_code": pl.String})


def previous_alert(company, label):
    return pl.DataFrame([{"company_id": company, "formation_date": D0, "return_cross_check": label, "restituicao_capital_na_janela": False,
                          "provento_repetido_na_janela": None, "ret_alt_prov_rep_pct": None, "marca_x_sem_fator_na_janela": False,
                          "situacao_especial_na_janela": False, "dias_situacao_especial": 0, "bdi58_na_janela": False, "flag": False}],
                        schema={**rc.SCHEMA, "flag": pl.Boolean})


EMPTY_ALERTS = previous_alert("X", "concordante").head(0)


def build(r, p, c=None, b=None, v=None, previous=EMPTY_ALERTS, previous_windows=None, previous_corrections=None, **kw):
    pw = previous_windows if previous_windows is not None else r.head(0)
    pc = previous_corrections if previous_corrections is not None else corrections()
    return rc.build(previous, pw, r, p, c if c is not None else corrections(), pc, b if b is not None else bars("Z.B3", 1, 1), v if v is not None else vista(), **kw)


@pytest.mark.parametrize("b3_exit,label", [(110.5, "concordante"), (113.0, "divergencia_1_5pp"), (120.0, "divergente_inconclusivo")])
def test_provider_window_compared_with_the_b3_series(b3_exit, label):
    alerts, _ = build(returns([("A", "AAAA3.SA", 0.10)]), panel([("A", "AAAA3", None)]), b=bars("AAAA3.B3", 100.0, b3_exit),
                      flags={"flag": pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.Date})})
    assert alerts["return_cross_check"].to_list() == [label]


def test_break_missing_endpoint_and_b3_source():
    r = returns([("A", "AAAA3.SA", 0.10), ("B", "BBBB3.SA", 0.0), ("C", "CCCC3.B3", 0.0)])
    p = panel([("A", "AAAA3", None), ("B", "BBBB3", None), ("C", "CCCC3", None)])
    b = pl.concat([bars("AAAA3.B3", 100.0, 110.0, segments=(0, 1)), bars("CCCC3.B3", 1.0, 1.0)])
    alerts, _ = build(r, p, b=b, flags={"flag": pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.Date})})
    assert dict(alerts.select("company_id", "return_cross_check").iter_rows()) == {"A": "sem_comparacao_b3_quebra", "B": "somente_yahoo", "C": "somente_b3"}


def test_correction_type_labels_new_windows_and_booleans_from_bars_and_cotahist():
    r = returns([("A", "AAAA3.SA", 0.10)])
    b = bars("AAAA3.B3", 100.0, 110.0, inside={"events": "REST CAP DIN", "ex_marks": "X", "distribution_changed": True})
    v = vista([("AAAA3", "2020-05-04", "08"), ("OLD3", "2020-04-01", "58"), ("AAAA3", "2020-07-01", "08")])
    alerts, _ = build(r, panel([("A", "AAAA3", "OLD3")]), c=corrections([("A", "documental")]), b=b, v=v,
                      flags={"flag": pl.DataFrame([{"company_id": "A", "formation_date": D0}])})
    row = alerts.row(0, named=True)
    assert row["return_cross_check"] == "corrigido_documental"
    assert row["restituicao_capital_na_janela"] and row["marca_x_sem_fator_na_janela"] and row["bdi58_na_janela"] and row["flag"]
    assert row["situacao_especial_na_janela"] and row["dias_situacao_especial"] == 2  # [entry, exit]: 01/07 is outside
    assert row["provento_repetido_na_janela"] is None


def test_same_window_inherits_and_new_correction_relabels():
    r = returns([("A", "AAAA3.SA", 0.10), ("B", "BBBB3.SA", 0.10)])
    previous = pl.concat([previous_alert("A", "divergente_inconclusivo").with_columns(pl.lit(True).alias("flag")), previous_alert("B", "concordante")])
    alerts, details = build(r, panel([("A", "AAAA3", None), ("B", "BBBB3", None)]), c=corrections([("B", "b3_series")]), previous=previous,
                            previous_windows=r, flags={"flag": pl.DataFrame([{"company_id": "A", "formation_date": D0}])})
    assert details["added"].height == 0
    assert dict(alerts.select("company_id", "return_cross_check").iter_rows()) == {"A": "divergente_inconclusivo", "B": "corrigido_para_b3"}
    assert alerts.filter(pl.col("company_id") == "A")["flag"].item() is True  # inherited, not recomputed


def test_changed_instrument_is_redone_and_decision_relabels():
    r = returns([("A", "AAAA4.SA", 0.30)])
    previous = previous_alert("A", "concordante")
    previous_windows = returns([("A", "AAAA3.SA", 0.10)])
    decisions = pl.DataFrame([{"company_id": "A", "formation_date": D0, "provider_symbol": "AAAA4.SA", "label": "yahoo_confirmado", "theme": "E99"}])
    alerts, details = build(r, panel([("A", "AAAA4", None)]), b=bars("AAAA4.B3", 100.0, 110.0), previous=previous, previous_windows=previous_windows,
                            flags={"flag": pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.Date})}, decisions=decisions)
    assert alerts["return_cross_check"].to_list() == ["yahoo_confirmado"]
    assert details["redone"]["rotulo_anterior"].to_list() == ["concordante"]
    assert details["relabeled"]["rotulo_anterior"].to_list() == ["divergente_inconclusivo"]


def test_every_window_needs_one_alert():
    r = returns([("A", "AAAA3.SA", 0.10)])
    previous = pl.concat([previous_alert("A", "concordante"), previous_alert("A", "concordante")])
    no_flag = {"flag": pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.Date})}
    with pytest.raises(ValueError, match="alerta repetido"):
        build(r, panel([("A", "AAAA3", None)]), previous=previous, previous_windows=r, flags=no_flag)
    with pytest.raises(ValueError, match="sem regra para as janelas novas"):
        build(returns([("B", "BBBB3.SA", 0.0)]), panel([("B", "BBBB3", None)]))
