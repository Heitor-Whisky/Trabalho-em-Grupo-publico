"""Rules of the window price source (decisions B3 and B4 of 08/12/2026, PENDENCIAS 0q)."""
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.return_rules import RIGHTS_COLUMNS, RIGHTS_FACTOR, b3_window_corrections, rights_corrections, rights_quotes

D = [date(2020, 1, d) for d in (2, 3, 6, 7)]


def window(company, yahoo, symbol="XXXX3.SA", correction_type=None):
    return dict(company_id=company, formation_date=date(2019, 12, 31), provider_symbol=symbol, entry=D[0], exit=D[-1], return_yahoo_adj=yahoo,
                correction_type=correction_type)


def series(symbol, closes, cash=(0, 0, 0, 0), breaks=(None,) * 4, segments=(0,) * 4, volume=(100,) * 4):
    adjusted = list(closes)
    return pl.DataFrame({"provider_symbol": symbol, "date": D, "close": list(closes), "adjusted_close": adjusted, "adjustment_segment": list(segments),
                         "break_reason": pl.Series(list(breaks), dtype=pl.String), "volume": list(volume), "cash_per_share": [float(c) for c in cash]})


def test_every_complete_window_moves_to_b3_whatever_the_difference():
    w = pl.DataFrame([window("A", 0.13), window("B", 0.105, "BBBB3.SA"), window("C", 0.20, "CCCC3.SA", "documental")])
    bars = pl.concat([series("XXXX3.B3", [10.0, 10.5, 10.8, 11.0]), series("BBBB3.B3", [10.0, 10.5, 10.8, 11.0]),
                      series("CCCC3.B3", [10.0, 10.5, 10.8, 11.0])])
    corr, kept = b3_window_corrections(w, bars)
    assert corr["company_id"].to_list() == ["A", "B"]  # C already has a correction
    row = corr.row(0, named=True)
    assert row["return"] == pytest.approx(0.10) and row["correction_type"] == "b3_series"
    assert (row["entry_adjusted"], row["exit_adjusted"], row["entry_segment"], row["exit_segment"]) == (10.0, 11.0, 0, 0)
    assert "divergencia_maior_1pp" in row["evidence"] and kept.height == 0
    assert "serie_b3_completa" in corr["evidence"][1] and corr["return"][1] == pytest.approx(0.10) and "maior" not in corr["evidence"][1]


def test_large_cash_is_named_in_the_evidence_even_when_returns_agree():
    w = pl.DataFrame([window("A", 0.10), window("B", 0.10, "BBBB3.SA")])
    bars = pl.concat([series("XXXX3.B3", [10.0, 10.5, 10.8, 11.0], cash=(0, 0.6, 0, 0)),
                      series("BBBB3.B3", [10.0, 10.5, 10.8, 11.0], cash=(0, 0.4, 0, 0))])
    corr, _ = b3_window_corrections(w, bars)
    assert ["provento_maior_5pct" in e for e in corr["evidence"]] == [True, False]


def test_incomplete_b3_series_keeps_the_provider_and_lists_why():
    w = pl.DataFrame([window("A", 0.20), window("B", 0.20, "BBBB3.SA"), window("C", 0.20, "CCCC3.SA"), window("E", 0.20, "EEEE3.SA")])
    bars = pl.concat([series("XXXX3.B3", [10.0, 10.5, 5.0, 11.0], breaks=(None, None, "unrecorded_stock_event", None), segments=(0, 0, 1, 1)),
                      series("BBBB3.B3", [10.0, 10.5, 10.8, 11.0], volume=(100, 100, 100, 0)),
                      series("CCCC3.B3", [10.0, 10.5, 10.8, 11.0], cash=(0, 1.0, 0, 0)).filter(pl.col("date") != D[-1])])
    corr, kept = b3_window_corrections(w, bars)
    assert corr.height == 0
    assert dict(zip(kept["company_id"], kept["situacao_b3"])) == {"A": "quebra_b3", "B": "sem_volume_b3", "C": "sem_extremo_b3"}


def test_a_window_b3_cannot_price_is_listed_only_with_a_reason():
    w = pl.DataFrame([window("A", 0.10), window("B", 0.20, "BBBB3.SA")])
    bars = pl.concat([series(s, [10.0, 10.5, 10.8, 11.0], volume=(100, 100, 100, 0)) for s in ("XXXX3.B3", "BBBB3.B3")])
    corr, kept = b3_window_corrections(w, bars)
    assert corr.height == 0 and kept.select("company_id", "motivo").rows() == [("B", "divergencia_maior_1pp")]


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


def exchange_bars():
    """The delisted share ends on 6/1; AAAA3 trades on 6/1; NOVA3 only from 7/1; the acquirer XOLD3 becomes XNEW3 on 8/1 in one lineage."""
    days = [date(2020, 1, d) for d in (2, 3, 6, 7, 8)]

    def s(symbol, ds, close, adjusted, tickers=None):
        return pl.DataFrame({"provider_symbol": symbol, "date": ds, "close": close, "adjusted_close": adjusted, "adjustment_segment": 0,
                             "break_reason": pl.Series([None] * len(ds), dtype=pl.String), "volume": [50.0] * len(ds), "cash_per_share": 0.0,
                             "source_ticker": tickers or [symbol.split(".")[0]] * len(ds)})
    return pl.concat([s("TTTT3.B3", days[:3], [10.0, 9.0, 12.0], [5.0, 4.5, 6.0]), s("AAAA3.B3", days[2:], [20.0, 21.0, 22.0], [40.0, 42.0, 44.0]),
                      s("NOVA3.B3", days[3:], [30.0, 33.0], [30.0, 33.0]),
                      s("XNEW3.B3", days[2:], [8.0, 8.0, 9.0], [8.0, 8.0, 9.0], ["XOLD3", "XOLD3", "XNEW3"]),
                      s("XOLD3.B3", days[2:4], [8.0, 8.0], [8.0, 8.0])])


def exits(rows):
    from marketdata.services.return_rules import delisting_corrections
    ids = [r["company_id"] for r in rows]
    w = pl.DataFrame([dict(company_id=c, formation_date=date(2019, 12, 31), provider_symbol="TTTT3.SA", entry=date(2020, 1, 2), exit=date(2020, 1, 8))
                      for c in ids])
    return {r["company_id"]: r for r in delisting_corrections(registry(rows), w, exchange_bars()).iter_rows(named=True)}


def test_mixed_exchange_adds_the_cash_part():
    # decision 1 of 13/12/2026: 0.5 AAAA3 (20 at the last session, ×44/40 to the exit) plus R$ 1.50
    by = exits([dict(company_id="A", tipo="troca", relacao_troca=0.5, simbolo_incorporadora="AAAA3.B3", valor_dinheiro="1.5")])
    assert by["A"]["exit_adjusted"] == pytest.approx(0.5 * 20.0 * 44.0 / 40.0 + 1.5)
    assert "mais R$ 1.5 em dinheiro" in by["A"]["evidence"]


def test_new_share_is_valued_at_its_first_session_and_a_code_change_is_followed():
    # decision 2: NOVA3 starts on 7/1, after the last session (6/1); XOLD3 becomes XNEW3 on 8/1 in the XNEW3 lineage
    by = exits([dict(company_id="N", tipo="troca", relacao_troca=1.0, simbolo_incorporadora="NOVA3.B3"),
                dict(company_id="L", tipo="troca", relacao_troca=2.0, simbolo_incorporadora="XOLD3.B3")])
    assert by["N"]["exit_adjusted"] == pytest.approx(30.0 * 33.0 / 30.0) and "primeiro pregão, em 2020-01-07 com volume 50" in by["N"]["evidence"]
    assert by["L"]["exit_adjusted"] == pytest.approx(2.0 * 8.0 * 9.0 / 8.0) and "(série XNEW3.B3)" in by["L"]["evidence"]


def test_cash_alternative_and_foreign_currency():
    # decision 3: the default is an asset without a B3 quote; the documented cash alternative, in dollars at the documented rate
    by = exits([dict(company_id="M", tipo="dinheiro_alternativo", valor_dinheiro="13"),
                dict(company_id="B", tipo="dinheiro_alternativo", valor_dinheiro="2", moeda="USD", cambio_brl="5.25", cambio_documento="PTAX 2020-01-06")])
    assert by["M"]["return"] == pytest.approx(0.3) and "alternativa documentada" in by["M"]["evidence"]
    assert by["B"]["exit_adjusted"] == pytest.approx(10.5) and "USD 2 a R$ 5.25 (PTAX 2020-01-06)" in by["B"]["evidence"]
    with pytest.raises(ValueError, match="sem câmbio documentado"):
        exits([dict(company_id="B", tipo="dinheiro_alternativo", valor_dinheiro="2", moeda="USD", cambio_brl="5.25")])


def test_exchange_for_two_assets_reads_both():
    # decision 4: 0.5 AAAA3 and 1 NOVA3 (from its first session)
    by = exits([dict(company_id="D", tipo="troca", relacao_troca=0.5, simbolo_incorporadora="AAAA3.B3", relacao_troca_2="1",
                     simbolo_incorporadora_2="NOVA3.B3")])
    assert by["D"]["exit_adjusted"] == pytest.approx(0.5 * 20.0 * 44.0 / 40.0 + 33.0)
    assert by["D"]["exit_volume"] == 50.0
    with pytest.raises(ValueError, match="sem relação de troca ou sem símbolo"):
        exits([dict(company_id="D", tipo="troca", relacao_troca=0.5, simbolo_incorporadora="AAAA3.B3", relacao_troca_2="1")])


def test_asset_without_a_series_at_the_exit_is_refused():
    with pytest.raises(ValueError, match="nenhuma série com pregão na saída"):
        exits([dict(company_id="Z", tipo="troca", relacao_troca=1.0, simbolo_incorporadora="ZZZZ3.B3")])


def test_versioned_registry_is_complete():
    """The registry of the 65 windows (E1, 13/12/2026), 58 rows less Brookfield
    (BISA3 trades until the window exit, so it is not an exit: 23/12/2026), and the two exits the queue missed (Petz and AES Brasil, 23/12/2026), and EMAE (absorbed by Sabesp, 30/12/2026): none pending. The fills done on the PC on 13/12/2026: Biosev's PTAX (BCB,
    14/05/2021, date by convention), the code of Mosaico's subscription warrant (BPAN12) and Magnesita's asset abroad (C1): the London
    close of RHI Magnesita on 01/04/2019, the window exit, 4650 GBp (Yahoo), and the GBP PTAX of that day (BCB, 5.0847)."""
    from marketdata.services.return_rules import REGISTRY, registry_pending
    from marketdata.utils.paths import localizar
    reg = pl.read_csv(localizar(REGISTRY), infer_schema=False)
    assert reg.height == 61 and reg["sha256"].str.len_chars().eq(64).all()
    assert registry_pending(reg).height == 0
    # what the value of an offer the v17 suspended does not prove, and the default option of an exit with a choice (23/12/2026)
    noted = reg.filter(pl.col("ressalva").is_not_null() & (pl.col("ressalva") != ""))
    assert sorted(noted["company_id"]) == ["BR_CVM_006815", "BR_CVM_022551", "BR_CVM_025640"]


def test_share_still_trading_at_the_window_exit_is_refused():
    from marketdata.services.return_rules import delisting_corrections
    w = pl.DataFrame([dict(company_id="A", formation_date=date(2019, 12, 31), provider_symbol="TTTT3.SA", entry=date(2020, 1, 2), exit=date(2020, 1, 6))])
    with pytest.raises(ValueError, match="ainda negocia"):
        delisting_corrections(registry([dict(company_id="A", tipo="dinheiro", valor_dinheiro="13")]), w, delisting_bars())


def test_asset_quoted_only_abroad_is_valued_at_its_close_there_and_the_rate():
    # C1 of 13/12/2026: R$ 1.85 plus 0.2 of an asset quoted in London (GBP 50 on the window exit, at R$ 0.5): a cash-like exit
    ext = dict(relacao_externo="0.2", ativo_externo="RHIM (LSE)", preco_externo="50", moeda_externo="GBP", cambio_externo="0.5",
               data_externo="2020-01-08", fonte_externo="LSE e PTAX")
    by = exits([dict(company_id="M", tipo="troca", valor_dinheiro="1.85", **ext),
                dict(company_id="K", tipo="troca", relacao_troca=0.5, simbolo_incorporadora="AAAA3.B3", **ext)])
    assert by["M"]["exit_adjusted"] == pytest.approx(1.85 + 5.0) and by["M"]["correction_type"] == "opa_cash_exit"
    assert "ressalva" not in by["M"]["evidence"]
    noted = exits([dict(company_id="M", tipo="troca", valor_dinheiro="1.85", ressalva="é o teto", **ext)])["M"]
    assert noted["evidence"].endswith("; ressalva: é o teto") and noted["return"] == by["M"]["return"]
    assert "0.2 de RHIM (LSE) a GBP 50 a R$ 0.5 em 2020-01-08 (LSE e PTAX)" in by["M"]["evidence"]
    assert by["K"]["exit_adjusted"] == pytest.approx(0.5 * 20.0 * 44.0 / 40.0 + 5.0) and by["K"]["correction_type"] == "delisting_exchange"
    with pytest.raises(ValueError, match="fora da semana"):
        exits([dict(company_id="M", tipo="troca", valor_dinheiro="1.85", **{**ext, "data_externo": "2019-12-20"})])
    with pytest.raises(ValueError, match="sem relação, preço"):
        exits([dict(company_id="M", tipo="troca", valor_dinheiro="1.85", **{**ext, "preco_externo": ""})])


ROOT = Path(__file__).resolve().parents[1]
RIGHT = dict(company_id="A", formation_date="2019-12-31", simbolo_b3="XXXX3.B3", tipo="direito", decisao="corrigir", dia_ex=str(D[2]), novas_por_acao="0.5", direito="XXXX1", preco_do_direito="2",
             preco_em=str(D[3]), documento="aviso", sha256="a" * 64, motivo="")


def righted(yahoo=0.0, bars=None, **change):
    bars = series("XXXX3.B3", [10.0, 12.0, 11.0, 11.0], cash=(0, 0, 1.0, 0), breaks=(None, None, "spinoff_or_subscription", None), segments=(0, 0, 1, 1)) if bars is None else bars
    table = pl.DataFrame([{**RIGHT, **change}], schema={c: pl.String for c in RIGHTS_COLUMNS})
    return rights_corrections(table, pl.DataFrame([window("A", yahoo)]).drop("correction_type"), bars).row(0, named=True)


def test_a_subscription_right_is_added_at_its_last_close():
    # 10 to 12, then (11 + 1) / 12 over the ex day, and half a right at 2 per share held on the eve
    got = righted()
    assert (got["entry_adjusted"], got["exit_adjusted"]) == (10.0, pytest.approx(12.0 + 0.5 * 2)) and got["return"] == pytest.approx(0.30)
    assert got["correction_type"] == "documental" and str(D[2]) in got["evidence"]
    # at the lowest price the right still counts when one tick of it is worth little; above it, a wide band does not stop (VIVR3 03/2020 in E10)
    assert righted(preco_do_direito="0.01")["return"] == pytest.approx(0.2005) and righted(novas_por_acao="20")["return"] == pytest.approx(0.2 + 4)
    # the provider dropped the symbol: there is nothing to differ from, and the B3 series with its document gives the window (RAIZ4 09/2026)
    alone = righted(yahoo=None)
    assert alone["return"] == pytest.approx(0.30) and "Yahoo sem retorno" in alone["evidence"]
    held = righted(decisao="suspender", motivo="sem preço", preco_do_direito=None, direito=None, preco_em=None)
    assert held["correction_type"] == "suspend" and held["return"] is None and held["evidence"].endswith("sem preço")


@pytest.mark.parametrize("change, message", [
    ({"yahoo": 0.295}, "A regra não corrige"), ({"yahoo": None, "preco_do_direito": "0.01", "novas_por_acao": "20"}, "A regra não corrige"), ({"preco_do_direito": "0.01", "novas_por_acao": "20"}, "A regra não corrige"),
    ({"dia_ex": str(D[1])}, "sem quebra de subscrição"), ({"dia_ex": "2020-02-03", "preco_em": "2020-02-04"}, "fora da janela"), ({"preco_em": "2020-02-03"}, "preço de depois da saída"),
    ({"sha256": "a"}, "sem tipo, decisão, dia ex, documento"), ({"tipo": "bonus"}, "sem tipo, decisão, dia ex, documento"), ({"decisao": "manter"}, "sem tipo, decisão, dia ex, documento"), ({"direito": None}, "sem relação, código, preço"),
    ({"simbolo_b3": "YYYY3.B3"}, "outro símbolo"), ({"formation_date": "2018-12-31"}, "sem janela"), ({"decisao": "suspender"}, "sem motivo"),
    ({"bars": series("XXXX3.B3", [10.0, 12.0, 11.0, 11.0], breaks=(None, "unrecorded_stock_event", "spinoff_or_subscription", None), segments=(0, 1, 2, 2))}, "quebra entre"),
    ({"bars": series("XXXX3.B3", [10.0, 12.0, 11.0, 11.0], breaks=(None, None, "spinoff_or_subscription", None), segments=(0, 0, 1, 1), volume=(1, 1, 1, 0))}, "sem pregão com volume")])
def test_a_right_the_rule_does_not_prove_stops(change, message):
    with pytest.raises(ValueError, match=message):
        righted(**change)


def many(rows, bars=None, yahoo=None):
    bars = series("XXXX3.B3", [10.0, 12.0, 11.0, 11.0], cash=(0, 0, 1.0, 0), breaks=(None, None, "spinoff_or_subscription", None), segments=(0, 0, 1, 1)) if bars is None else bars
    table = pl.DataFrame([{**RIGHT, "fator_cotacao": None, **row} for row in rows], schema={c: pl.String for c in (*RIGHTS_COLUMNS, RIGHTS_FACTOR)})
    return rights_corrections(table, pl.DataFrame([window("A", yahoo)]).drop("correction_type"), bars)


def test_every_right_of_the_window_is_added_at_its_price_per_right():
    # RAIZ1, RAIZ14 and RAIZ16 (11/2026) are three rights of the same share, quoted by 100
    lots = [dict(direito="XXXX1", novas_por_acao="1.5", preco_do_direito="100", fator_cotacao="100"), dict(direito="XXXX14", novas_por_acao="0.5", preco_do_direito="50", fator_cotacao="100")]
    got = many(lots).row(0, named=True)
    assert got["return"] == pytest.approx(0.2 + (1.5 * 1 + 0.5 * 0.5) / 10) and "XXXX14 a R$ 50 por 100" in got["evidence"] and got["evidence"].count("documento aviso") == 1
    # the lowest price is of the quotation: R$ 0.01 by 100 is R$ 0.0001 a right, and 20 of them are worth 0.02 points of a share of 12
    assert many([{**lots[0], "novas_por_acao": "20", "preco_do_direito": "0.01"}]).height == 1
    with pytest.raises(ValueError, match="A regra não corrige"):  # the band is of all the rights together
        many([{**r, "novas_por_acao": "7", "preco_do_direito": "0.01", "fator_cotacao": None} for r in lots])
    held = many([{**r, "decisao": "suspender", "motivo": "sem preço"} for r in lots]).row(0, named=True)
    assert held["correction_type"] == "suspend" and held["evidence"].endswith("; sem preço")
    for wrong, message in ([lots[0], lots[0]], "repetido"), ([lots[0], {**lots[1], "direito": "XXXX1 "}], "repetido"), ([lots[0], {**lots[1], "decisao": "suspender"}], "mesmo tipo"), ([lots[0], {**lots[1], "dia_ex": str(D[3])}], "mesmo tipo"), (
            [lots[0], {**lots[1], "preco_do_direito": None}], "sem relação, código, preço"), ([{**lots[0], "fator_cotacao": "0.5"}], "Fator de cotação"):
        with pytest.raises(ValueError, match=message):
            many(wrong)


def test_the_ex_day_the_exchange_only_renumbered_counts_with_the_document():
    plain = series("XXXX3.B3", [10.0, 12.0, 11.0, 11.0])
    marked = lambda day: plain.with_columns((pl.col("date") == day).alias("distribution_changed"))
    assert many([{}], marked(D[2]))["return"].item() == pytest.approx(11 / 10 - 1 + 12 / 10 * 0.5 * 2 / 12)
    # a dividend or a split of the day explains the new number: it proves no right
    paid = lambda column, value: marked(D[2]).with_columns(pl.when(pl.col("date") == D[2]).then(pl.lit(value)).otherwise(pl.lit(1.0 if column == "share_ratio" else 0.0)).alias(column))
    for bars in (plain, marked(D[1]), paid("cash_per_share", 1.0), paid("share_ratio", 2.0)):
        with pytest.raises(ValueError, match="sem quebra de subscrição"):
            many([{}], bars)


def test_the_price_of_a_right_is_its_last_close_up_to_the_exit():
    quotes = pl.DataFrame({"ticker": ["XXXX1"] * 3, "date": [str(D[2]), str(D[3]), "2030-01-02"], "close_raw": [3.0, 2.0, 9.0], "quote_factor": [1, 1, 1]})
    windows = pl.DataFrame([window("A", None)])
    table = lambda **k: pl.DataFrame([{**RIGHT, **k}], schema={c: pl.String for c in (*RIGHTS_COLUMNS, *([RIGHTS_FACTOR] if RIGHTS_FACTOR in k else []))})
    check = lambda **k: rights_quotes(table(**k), windows, quotes)
    assert check().is_empty() and check(decisao="suspender", preco_do_direito=None).is_empty()
    # the close of an earlier day agrees with the file, and is not the last one
    for wrong in (dict(preco_do_direito="200"), dict(fator_cotacao="100"), dict(preco_em=str(D[2]), preco_do_direito="3"), dict(direito="XXXX2"), dict(formation_date="2018-12-31")):
        assert check(**wrong).height == 1


def test_shares_of_another_company_are_added_at_their_close_on_the_exit_day():
    # 10 to 12, then 8 / 12 over the ex day, and half a share of the other company, worth 9 on the exit day
    own = lambda reason: series("XXXX3.B3", [10.0, 12.0, 8.0, 8.0], breaks=(None, None, reason, None), segments=(0, 0, 1, 1))
    other = series("YYYY3.B3", [8.0, 8.0, 8.0, 9.0])
    change = dict(tipo="acao", direito="YYYY3", preco_do_direito="9")
    for reason in ("recorded_event_without_ratio", "spinoff_or_subscription"):
        got = righted(bars=pl.concat([own(reason), other]), **change)
        assert got["return"] == pytest.approx(0.8 + 0.45 - 1) and "E02" in got["evidence"] and "ação recebida" in got["evidence"]
    both = pl.concat([own("recorded_event_without_ratio"), other])
    for wrong in ({"preco_do_direito": "8"}, {"preco_em": str(D[2]), "preco_do_direito": "8"}, {"direito": "ZZZZ3"}):
        with pytest.raises(ValueError, match="sem o fechamento da própria série"):
            righted(bars=both, **{**change, **wrong})
    with pytest.raises(ValueError, match="sem quebra de subscrição"):  # a right does not explain an event registered without a ratio
        righted(bars=both)


def test_raizen_has_the_three_rights_of_the_b3_letter():
    table = pl.read_csv(ROOT / "versionado/live/direitos_subscricao/direitos_subscricao.csv", infer_schema_length=0).filter(pl.col("simbolo_b3") == "RAIZ4.B3")
    # 153,58970572212% of new ON, the same of PNB and 649,30286755628% of units, each quoted per 100 rights (Ofício Circular 022/2026-VPE)
    assert table.select("direito", "novas_por_acao", RIGHTS_FACTOR).rows() == [
        ("RAIZ1", "1.5358970572212", "100"), ("RAIZ14", "1.5358970572212", "100"), ("RAIZ16", "6.4930286755628", "100")]
    assert table["sha256"].n_unique() == 1 and table["dia_ex"].unique().to_list() == ["2026-11-09"]


def test_the_versioned_table_is_the_reading_of_the_notices():
    read = lambda p: pl.read_csv(ROOT / p, infer_schema_length=0)
    key = ["company_id", "formation_date"]
    versioned = read("versionado/live/direitos_subscricao/direitos_subscricao.csv")
    whole = versioned.filter(pl.col("formation_date") < "2025").select(RIGHTS_COLUMNS)  # the windows the v17 has; the ones after it have their own test
    assert versioned.columns == [*RIGHTS_COLUMNS, RIGHTS_FACTOR] and versioned.filter(pl.col("formation_date") < "2025")[RIGHTS_FACTOR].is_null().all()
    table, shares = whole.filter(pl.col("tipo") == "direito"), whole.filter(pl.col("tipo") == "acao")
    measured = read("versionado/audits/avisos_ipe_20261224/direitos_janelas.csv").filter(pl.col("decisao").is_in(["corrigir", "suspender"])).sort(key)
    late = (pl.col("company_id") == "BR_CVM_025747") & (pl.col("formation_date") == "2024-09-30")
    same = [*key, "decisao", "dia_ex", "novas_por_acao", "direito", "preco_do_direito", "preco_em"]
    assert table.columns == RIGHTS_COLUMNS and table.filter(~late).sort(key).select(same).equals(measured.select(same)) and table.height == 12
    # IFCM3 09/2024 was not in the reading of the notices: the B3 did not mark its ex day, and the shares come from the ITR
    assert table.filter(late)["formation_date"].to_list() == ["2024-09-30"] and sorted(table.filter(pl.col("preco_do_direito") == "0.01")["decisao"]) == ["suspender"] * 4
    notices = read("versionado/audits/avisos_ipe_20261224/direitos.csv")
    assert table.join(notices.select(*key, "sha256"), on=[*key, "sha256"], how="semi").height == 11
    e10 = read("versionado/insumos/base/reconstrucoes_subscricoes_e10.csv")
    assert table.join(e10, on=key, how="semi").is_empty() and whole.join(read("versionado/live/deslistagem/registro_deslistagem.csv"), on=key, how="semi").is_empty()
    # shares of another company: E10 kept ENEV3 03/2012 with an alert, because the right had no value and nobody had read the spin-off of the same day
    assert shares.join(e10.filter(pl.col("decisao") != "manter"), on=key, how="semi").is_empty()
    read_shares = read("versionado/audits/avisos_ipe_20261224/acoes_janelas.csv").filter(pl.col("decisao") == "corrigir").select(
        *key, "dia_ex", "acoes_recebidas_por_acao", "acao_recebida", "preco_na_saida", pl.col("exit").alias("preco_em"))
    assert shares.height == 3 and shares.sort(key).select(*key, "dia_ex", "novas_por_acao", "direito", "preco_do_direito", "preco_em").rows() == read_shares.sort(key).rows()
