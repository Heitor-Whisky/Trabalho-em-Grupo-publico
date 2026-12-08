"""Rules of the window price source (decisions B3 and B4 of 08/12/2026, PENDENCIAS 0q)."""
from datetime import date

import polars as pl
import pytest

from marketdata.services.return_rules import b3_window_corrections

D = [date(2020, 1, d) for d in (2, 3, 6, 7)]


def window(company, yahoo, symbol="XXXX3.SA", correction_type=None):
    return dict(company_id=company, formation_date=date(2019, 12, 31), provider_symbol=symbol, entry=D[0], exit=D[-1], return_yahoo_adj=yahoo,
                correction_type=correction_type)


def series(symbol, closes, cash=(0, 0, 0, 0), breaks=(None,) * 4, segments=(0,) * 4, volume=(100,) * 4):
    adjusted = list(closes)
    return pl.DataFrame({"provider_symbol": symbol, "date": D, "close": list(closes), "adjusted_close": adjusted, "adjustment_segment": list(segments),
                         "break_reason": pl.Series(list(breaks), dtype=pl.String), "volume": list(volume), "cash_per_share": [float(c) for c in cash]})


def test_divergence_above_one_point_moves_a_complete_window_to_b3():
    w = pl.DataFrame([window("A", 0.13), window("B", 0.105, "BBBB3.SA"), window("C", 0.20, "CCCC3.SA", "documental")])
    bars = pl.concat([series("XXXX3.B3", [10.0, 10.5, 10.8, 11.0]), series("BBBB3.B3", [10.0, 10.5, 10.8, 11.0]),
                      series("CCCC3.B3", [10.0, 10.5, 10.8, 11.0])])
    corr, kept = b3_window_corrections(w, bars)
    assert corr["company_id"].to_list() == ["A"]
    row = corr.row(0, named=True)
    assert row["return"] == pytest.approx(0.10) and row["correction_type"] == "b3_series"
    assert (row["entry_adjusted"], row["exit_adjusted"], row["entry_segment"], row["exit_segment"]) == (10.0, 11.0, 0, 0)
    assert "divergencia_maior_1pp" in row["evidence"] and kept.height == 0


def test_large_cash_moves_the_window_even_when_returns_agree():
    w = pl.DataFrame([window("A", 0.10), window("B", 0.10, "BBBB3.SA")])
    bars = pl.concat([series("XXXX3.B3", [10.0, 10.5, 10.8, 11.0], cash=(0, 0.6, 0, 0)),
                      series("BBBB3.B3", [10.0, 10.5, 10.8, 11.0], cash=(0, 0.4, 0, 0))])
    corr, _ = b3_window_corrections(w, bars)
    assert corr["company_id"].to_list() == ["A"]
    assert "provento_maior_5pct" in corr["evidence"][0]


def test_incomplete_b3_series_keeps_the_provider_and_lists_why():
    w = pl.DataFrame([window("A", 0.20), window("B", 0.20, "BBBB3.SA"), window("C", 0.20, "CCCC3.SA"), window("E", 0.20, "EEEE3.SA")])
    bars = pl.concat([series("XXXX3.B3", [10.0, 10.5, 5.0, 11.0], breaks=(None, None, "unrecorded_stock_event", None), segments=(0, 0, 1, 1)),
                      series("BBBB3.B3", [10.0, 10.5, 10.8, 11.0], volume=(100, 100, 100, 0)),
                      series("CCCC3.B3", [10.0, 10.5, 10.8, 11.0], cash=(0, 1.0, 0, 0)).filter(pl.col("date") != D[-1])])
    corr, kept = b3_window_corrections(w, bars)
    assert corr.height == 0
    assert dict(zip(kept["company_id"], kept["situacao_b3"])) == {"A": "quebra_b3", "B": "sem_volume_b3", "C": "sem_extremo_b3"}



def delisting_bars():
    days = [date(2020, 1, d) for d in (2, 3, 6, 7, 8)]
    t = pl.DataFrame({"provider_symbol": "TTTT3.B3", "date": days[:3], "close": [10.0, 9.0, 12.0], "adjusted_close": [5.0, 4.5, 6.0],
                      "adjustment_segment": 0, "break_reason": pl.Series([None] * 3, dtype=pl.String), "volume": [100.0] * 3, "cash_per_share": 0.0})
    a = pl.DataFrame({"provider_symbol": "AAAA3.B3", "date": days[2:], "close": [20.0, 21.0, 22.0], "adjusted_close": [40.0, 42.0, 44.0],
                      "adjustment_segment": 0, "break_reason": pl.Series([None] * 3, dtype=pl.String), "volume": [50.0] * 3, "cash_per_share": 0.0})
    return pl.concat([t, a])


def registry(rows):
    base = dict(formation_date="2019-12-31", simbolo_b3="TTTT3.B3", valor_dinheiro=None, relacao_troca=None, simbolo_incorporadora=None,
                documento="FR.pdf", sha256="ab" * 32, publicado_em="2020-01-03")
    return pl.DataFrame([{**base, **r} for r in rows])


def test_delisting_exits_by_kind():
    from marketdata.services.return_rules import delisting_corrections
    w = pl.DataFrame([dict(company_id=c, formation_date=date(2019, 12, 31), provider_symbol="TTTT3.SA", entry=date(2020, 1, 2), exit=date(2020, 1, 8))
                      for c in "ABCD"])
    reg = registry([dict(company_id="A", tipo="dinheiro", valor_dinheiro=13.0), dict(company_id="B", tipo="troca", relacao_troca=0.5,
                    simbolo_incorporadora="AAAA3.B3"), dict(company_id="C", tipo="sem_valor"), dict(company_id="D", tipo="sem_documento", documento="")])
    out = delisting_corrections(reg, w, delisting_bars())
    by = {r["company_id"]: r for r in out.iter_rows(named=True)}
    # entry on the scale of the raw close at the last session (6/1): 5 × 12 / 6 = 10
    assert by["A"]["correction_type"] == "opa_cash_exit" and by["A"]["return"] == pytest.approx(0.3)
    assert by["B"]["correction_type"] == "delisting_exchange" and by["B"]["return"] == pytest.approx(0.5 * 20.0 * 44.0 / 40.0 / 10.0 - 1)
    assert by["B"]["exit_volume"] == 50.0 and by["B"]["provider_symbol"] == "TTTT3.SA"
    assert by["C"]["correction_type"] == "delisting_last_trade" and by["C"]["return"] == pytest.approx(0.2)
    assert by["D"]["correction_type"] == "suspend" and by["D"]["return"] is None and "sem documento" in by["D"]["evidence"]


def test_delisting_exit_needs_a_document_and_its_window():
    from marketdata.services.return_rules import delisting_corrections
    w = pl.DataFrame([dict(company_id="A", formation_date=date(2019, 12, 31), provider_symbol="TTTT3.SA", entry=date(2020, 1, 2), exit=date(2020, 1, 8))])
    with pytest.raises(ValueError, match="sem documento"):
        delisting_corrections(registry([dict(company_id="A", tipo="sem_valor", documento="")]), w, delisting_bars())
    with pytest.raises(ValueError, match="sem janela"):
        delisting_corrections(registry([dict(company_id="Z", tipo="sem_valor")]), w, delisting_bars())
