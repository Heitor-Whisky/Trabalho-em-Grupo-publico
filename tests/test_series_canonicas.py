"""As séries canônicas da B3 (marketdata/live/series_canonicas.py): o que a montagem recusa e o que ela conta como mudança."""
from datetime import date, timedelta

import polars as pl
import pytest

from marketdata.live import series_canonicas as sc
from marketdata.services.return_rules import OPTIONAL_COLUMNS, REGISTRY, REGISTRY_COLUMNS, delisting_corrections

DAYS = [date(2020, 1, 1) + timedelta(days=i) for i in range(5)]


def config(**changes):
    return {"formacao": "f.json", "cotahist": "c", "eventos": ["e1", "e2"], "documentados": "d.csv", "parcelas": None, "formula_dia_ex": "canonical",
            "series": {"s.parquet": {"bdi": "v1", "alerta": []}}, "deslistagem": "r.csv",
            "acrescentados": {"NOVA3.B3": {"tipo": "ON", "company_id": None, "bdi": ["02"], "desde": "2020-01-01", "ate": None}}, "codigos_novos": {}, **changes}


def frozen(symbol="AAAA3.B3", closes=(10.0, 11.0, 12.0)):
    n = len(closes)
    return pl.DataFrame({"provider_symbol": symbol, "date": DAYS[:n], "company_id": "A", "share_type": "ON", "source_ticker": symbol[:-3], "close": closes,
                         "volume": [100] * n, "isin": "BRAAAAACNOR1", "dist_number": [1] * n})


def quotes(closes=(10.0, 11.0, 12.0)):
    f = frozen(closes=closes)
    return f.select(pl.col("source_ticker").alias("ticker"), "date", "close", "volume", "isin", "dist_number", pl.lit("ON NM").alias("share_spec"))


def test_configuration_is_exact():
    assert sc.validate(config())
    bad = [config(formula_dia_ex="outra"), config(eventos="e1"), config(eventos=[]), config(series={"s": {"bdi": "v9", "alerta": []}}),
           config(acrescentados={"NOVA3": {}}), config(codigos_novos={"NOVA3.B3": {"codigo": "NOVA3"}}), {**config(), "a_mais": 1}, {k: v for k, v in config().items() if k != "parcelas"}]
    for cfg in bad:
        with pytest.raises(SystemExit):
            sc.validate(cfg)


def test_versioned_configuration_covers_the_registry():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    cfg = sc.validate(json.loads((root / "config/fase_f/series_canonicas.json").read_text("utf8")))
    assert cfg["formula_dia_ex"] == "canonical" and cfg["deslistagem"] == REGISTRY and len(cfg["eventos"]) == 4
    assert all((root / cfg[k]).exists() for k in ("parcelas", "documentados"))


def test_the_two_versioned_configurations_differ_only_in_the_market_they_read():
    """A Brisanet Participações (026085) negociou como BRIT3 e só aparece na linhagem da sucessora; a formação a lê pelo símbolo próprio."""
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    old, new = (sc.validate(json.loads((root / f"config/fase_f/{n}.json").read_text("utf8"))) for n in ("series_canonicas", "series_canonicas_rodada6"))
    assert {k for k in old if old[k] != new[k]} == {"cotahist", "eventos", "codigos_novos"} and new["eventos"][:-1] == old["eventos"]
    # RAIZ4 trocou de código em novembro de 2026, depois do fim da safra da configuração antiga
    assert set(new["codigos_novos"]) - set(old["codigos_novos"]) == {"RAIZ4.B3"} and new["codigos_novos"]["RAIZ4.B3"]["codigo"] == "RAIZ55"
    assert new["acrescentados"]["BRIT3.B3"] == {"tipo": "ON", "company_id": "BR_CVM_026085", "bdi": ["02"], "desde": "2021-07-29", "ate": "2024-12-04"}


def test_a_frozen_bar_that_the_quotes_do_not_repeat_stops():
    assert sc.rebuilt_bars(frozen(), quotes(), "s").height == 3
    for other in (quotes((10.0, 11.0, 12.5)), quotes((10.0, 11.0))):
        with pytest.raises(SystemExit, match="não são as da COTAHIST"):
            sc.rebuilt_bars(frozen(), other, "s")


def test_sessions_the_frozen_series_skipped_come_back_only_between_its_own_bars():
    old = frozen(closes=(10.0, 11.0, 12.0, 13.0)).filter(~pl.col("date").is_in([DAYS[0], DAYS[2]]))
    q = quotes((10.0, 11.0, 12.0, 13.0))
    # day 0 is before the first bar; day 2 is between two bars of the same code and share
    assert sc.skipped_bars(old, q)["date"].to_list() == [DAYS[2]] and sc.skipped_bars(old, q)["provider_symbol"].to_list() == ["AAAA3.B3"]
    assert sc.skipped_bars(old, q.with_columns(pl.lit("BRBBBBACNOR1").alias("isin"))).is_empty()  # another share under the same code
    renamed = old.with_columns(pl.when(pl.col("date") == DAYS[3]).then(pl.lit("BBBB3")).otherwise("source_ticker").alias("source_ticker"))
    assert sc.skipped_bars(renamed, q).is_empty()  # the code changed in between: whose session it was takes a document
    assert sc.skipped_bars(frozen(), quotes()).is_empty()


def test_a_code_changed_before_the_cut_continues_only_from_the_documented_day():
    old = frozen("NOVA3.B3").with_columns(pl.lit("VELH3").alias("source_ticker"))
    new = quotes((12.0, 13.0)).with_columns(pl.lit("NOVA3").alias("ticker"), pl.Series("date", DAYS[3:]))
    renamed = {"NOVA3.B3": {"codigo": "NOVA3", "desde": str(DAYS[3]), "documento": "comunicado"}}
    bars, stopped = sc.later_bars(old, new, DAYS[4], DAYS[4], renamed)
    assert bars["date"].to_list() == DAYS[3:] and set(bars["provider_symbol"]) == {"NOVA3.B3"} and set(bars["source_ticker"]) == {"NOVA3"} and not stopped
    bars, stopped = sc.later_bars(old, new, DAYS[4], DAYS[4], {})
    assert bars.is_empty() and stopped[0]["provider_symbol"] == "NOVA3.B3"
    with pytest.raises(SystemExit, match="não começa em"):
        sc.later_bars(old, new, DAYS[4], DAYS[4], {"NOVA3.B3": {**renamed["NOVA3.B3"], "desde": str(DAYS[4])}})


def test_a_new_code_that_is_not_the_symbol_is_read_from_the_quotes():
    # RAIZ4 passou a RAIZ55 e o símbolo da base continua RAIZ4: sem o código novo na leitura, a série pararia no antigo
    renamed = {"AAAA3.B3": {"codigo": "AAAA55", "desde": str(DAYS[3]), "documento": "comunicado"}, "BBBB3.B3": {"codigo": "BBBB55", "desde": str(DAYS[3]), "documento": "outro"}}
    assert sc.tickers_read(frozen(), renamed) == {"AAAA3", "AAAA55"}
    new = quotes((13.0,)).with_columns(pl.lit("AAAA55").alias("ticker"), pl.Series("date", DAYS[4:]))
    old = quotes((10.0, 11.0, 12.0, 12.5))
    one = {"AAAA3.B3": {**renamed["AAAA3.B3"], "desde": str(DAYS[4])}}
    bars, stopped = sc.later_bars(frozen(), pl.concat([old, new]), DAYS[2], DAYS[4], one)
    # o pregão do código antigo entre o fim da série e a troca também entra
    assert bars["date"].to_list() == DAYS[3:] and bars["source_ticker"].to_list() == ["AAAA3", "AAAA55"] and set(bars["provider_symbol"]) == {"AAAA3.B3"} and not stopped
    with pytest.raises(SystemExit, match="negocia entre"):  # a série congelada devia ter esse pregão
        sc.later_bars(frozen(), pl.concat([old, new]), DAYS[3], DAYS[4], one)
    with pytest.raises(SystemExit, match="a partir de"):  # os dois códigos no mesmo dia
        sc.later_bars(frozen(), pl.concat([quotes((10.0, 11.0, 12.0, 12.5, 13.0)), new]), DAYS[2], DAYS[4], one)


def test_a_distribution_of_the_last_session_has_to_be_declared():
    # LCAM3 on 01/07/2022, GNDI3 on 11/02/2022 and PARD3 on 28/04/2023: the holder gets it, and no session trades ex
    bars, end = frozen(), DAYS[4]
    cash = pl.DataFrame({"company_id": "A", "share_type": ["ON", "ON", "PN"], "com_date": [DAYS[1], DAYS[2], DAYS[2]], "value_per_share": [0.3, 0.8, 0.5]})
    row = lambda final: pl.DataFrame([{"simbolo_b3": "AAAA3.B3", "provento_final": final}], schema={"simbolo_b3": pl.String, "provento_final": pl.String})
    assert sc.undeclared_final(row(None), bars, cash, end) == [("AAAA3.B3", str(DAYS[2]), 0.8, 0.0)]
    assert sc.undeclared_final(row("0.8"), bars, cash, end) == []
    assert sc.undeclared_final(row("0.5"), bars, cash, end) and sc.undeclared_final(row("0.8"), bars, cash.head(1), end)
    assert sc.undeclared_final(row(None), bars, cash, DAYS[2]) == []  # still trading at the end of the vintage


def test_registry_symbols_without_a_series_are_listed():
    bars = pl.concat([frozen("AAAA3.B3"), frozen("NNEW3.B3").with_columns(pl.lit("NOLD3").alias("source_ticker"))])
    row = lambda c, own, got: {"company_id": c, "simbolo_b3": own, "simbolo_incorporadora": got, "simbolo_incorporadora_2": None}
    registry = pl.DataFrame([row("A", "AAAA3.B3", "NOLD3.B3"), row("B", "NOLD3.B3", "AAAA3.B3"), row("C", "AAAA3.B3", "ZZZZ3.B3")],
                            schema_overrides={"simbolo_incorporadora_2": pl.String})
    # the asset received may be known by its code in a lineage; the share that left needs its own series
    assert sc.missing_from_registry(registry, bars) == [("B", "NOLD3.B3"), ("C", "ZZZZ3.B3")]


def test_changes_name_the_break_and_the_cause_of_each_day():
    def series(adjusted, cash=(0.0,) * 4, ratio=(1.0,) * 4, segments=(0,) * 4, reasons=(None,) * 4):
        return pl.DataFrame({"provider_symbol": "AAAA3.B3", "date": DAYS[:4], "adjusted_close": adjusted, "adjustment_segment": segments, "cash_per_share": cash,
                             "share_ratio": ratio, "events": [None] * 4, "break_reason": reasons},
                            schema_overrides={"events": pl.String, "break_reason": pl.String})
    old = series([10.0, 11.0, 12.0, 13.0], cash=(0.0, 1.0, 0.5, 0.0))
    breaks, days = sc.changes(series([10.0, 11.5, 13.0, 13.0], cash=(0.0, 1.0, 1.0, 0.0)), old)
    assert breaks.is_empty() and days["causa"].to_list() == ["formula", "provento", "sem_causa"]
    broken = series([10.0, 11.0, 12.0, 13.0], segments=(0, 0, 1, 1), reasons=(None, None, "unrecorded_stock_event", None))
    assert sc.changes(broken, old)[0]["mudanca"].to_list() == ["entra"] and sc.changes(old, broken)[0]["mudanca"].to_list() == ["sai"]


def test_a_jump_is_measured_against_the_day():
    def one(symbol, moves):
        return pl.DataFrame({"provider_symbol": symbol, "date": DAYS[:3], "log_gross": moves, "ratio_event": False, "break_reason": pl.Series([None] * 3, dtype=pl.String)})
    series = pl.concat([one("AAAA3.B3", [None, 0.0, -0.5]), one("BBBB3.B3", [None, 0.0, -0.5]), one("CCCC3.B3", [None, 0.6, -0.5])])
    none = pl.DataFrame(schema={"mudanca": pl.String, "causa": pl.String})
    found = sc.queue(series, pl.DataFrame(), [], none, none, [], DAYS[0])
    assert found.select("tipo", "item", "data").rows() == [("salto_sem_evento", "CCCC3.B3", str(DAYS[1]))]


# --- o ativo recebido na saída da bolsa --------------------------------------------------------------------------------------------------------------

def bars(symbol, closes, adjusted, tickers=None, segments=None, reasons=None, cash=None, start=0):
    n = len(closes)
    return pl.DataFrame({"provider_symbol": symbol, "date": DAYS[start:start + n], "close": closes, "adjusted_close": adjusted, "adjustment_segment": segments or [0] * n,
                         "break_reason": pl.Series(reasons or [None] * n, dtype=pl.String), "volume": [50.0] * n, "cash_per_share": cash or [0.0] * n,
                         "source_ticker": tickers or [symbol[:-3]] * n})


def exit_value(row, *received):
    full = {**{c: None for c in REGISTRY_COLUMNS + OPTIONAL_COLUMNS}, "company_id": "T", "formation_date": "2019-12-31", "simbolo_b3": "TTTT3.B3", "tipo": "troca",
            "relacao_troca": "2", "documento": "doc", "sha256": "0" * 64, "publicado_em": "2019-12-01", **row}
    registry = pl.DataFrame([full], schema={c: pl.String for c in full})
    window = pl.DataFrame([{"company_id": "T", "formation_date": date(2019, 12, 31), "provider_symbol": "TTTT3.SA", "entry": DAYS[0], "exit": DAYS[4]}])
    return delisting_corrections(registry, window, pl.concat([bars("TTTT3.B3", [10.0, 10.0], [10.0, 10.0]), *received])).row(0, named=True)


def test_successor_lineage_that_starts_in_the_share_that_left():
    # AMBV3 and ABEV3, RUMO3 and RAIL3: the bars of the old code are not the first session of the new one, and the break between them is the exchange
    lineage = bars("NOVA3.B3", [10.0, 10.0, 5.0, 5.0, 6.0], [10.0, 10.0, 5.0, 5.0, 6.0], ["TTTT3", "TTTT3", "NOVA3", "NOVA3", "NOVA3"], [0, 0, 1, 1, 1],
                   [None, None, "lineage_exchange", None, None])
    got = exit_value({"simbolo_incorporadora": "NOVA3.B3"}, lineage)
    assert got["exit_adjusted"] == pytest.approx(2 * 6.0) and str(DAYS[2]) in got["evidence"]
    other = lineage.with_columns(pl.col("source_ticker").replace("TTTT3", "OUTR3"))
    with pytest.raises(ValueError, match="em outro código"):
        exit_value({"simbolo_incorporadora": "NOVA3.B3"}, other)


def test_the_named_series_wins_over_a_lineage_that_repeats_it():
    # GOLL4 has its own series and is the start of GOLL54's
    own = bars("AAAA3.B3", [5.0] * 5, [5.0] * 5)
    assert exit_value({"simbolo_incorporadora": "AAAA3.B3"}, own, own.with_columns(pl.lit("AAAA54.B3").alias("provider_symbol")))["exit_adjusted"] == pytest.approx(10.0)


RIGHT = {"simbolo_incorporadora": "AAAA3.B3", "direito_relacao": "0.1", "direito_data_ex": str(DAYS[3]), "direito_preco": "2", "direito_data_preco": str(DAYS[4]),
         "direito_fonte": "aviso"}


def received(reason="spinoff_or_subscription"):
    # a 10% dividend on the third day, then ex right with cash 0.5 on the fourth
    return bars("AAAA3.B3", [8.0, 10.0, 9.0, 8.5, 9.5], [7.2, 9.0, 9.0, 8.5, 9.5], segments=[0, 0, 0, 1, 1], reasons=[None, None, None, reason, None],
                cash=[0.0, 0.0, 1.0, 0.5, 0.0])


def test_subscription_right_of_the_asset_received_is_valued_as_in_e10():
    # one share at 10 on the last session; the dividend reinvested makes 10/9 shares on the eve; each is worth (8.5 + 0.5) × 9.5/8.5 and 0.1 right at 2
    got = exit_value(RIGHT, received())
    assert got["exit_adjusted"] == pytest.approx(2 * (10 / 9) * (9.0 * 9.5 / 8.5 + 0.1 * 2)) and "direito de subscrição" in got["evidence"]


@pytest.mark.parametrize("change, series, message", [
    ({k: None for k in RIGHT if k.startswith("direito")}, received(), "quebra entre o primeiro pregão"),
    ({}, received("unrecorded_stock_event"), "sem quebra de subscrição"),
    ({"direito_data_ex": str(DAYS[2])}, received(), "sem quebra de subscrição"),
    ({"direito_data_preco": "2020-02-01"}, received(), "preço de depois da saída"),
    ({"direito_fonte": ""}, received(), "sem relação, preço, data ou documento"),
    ({"direito_data_preco": str(DAYS[2])}, received(), "sem relação, preço, data ou documento")])
def test_a_right_without_proof_is_refused(change, series, message):
    with pytest.raises(ValueError, match=message):
        exit_value({**RIGHT, **change}, series)


def test_new_shares_that_do_not_get_the_dividend_start_on_the_ex_day():
    # KROT3 on 04/07/2014: the shares issued to AEDU3 holders were left out of the dividend whose com date is AEDU3's last session
    series = bars("AAAA3.B3", [10.0, 10.0, 9.0, 9.0, 9.9], [9.0, 9.0, 9.0, 9.0, 9.9], cash=[0.0, 0.0, 1.0, 0.0, 0.0])
    row = {"simbolo_incorporadora": "AAAA3.B3"}
    assert exit_value(row, series)["exit_adjusted"] == pytest.approx(2 * 10.0 * 9.9 / 9.0)
    got = exit_value({**row, "ativo_desde": str(DAYS[2]), "ativo_desde_documento": "fato relevante"}, series)
    assert got["exit_adjusted"] == pytest.approx(2 * 9.9) and "sem os proventos anteriores: fato relevante" in got["evidence"]
    for change in ({"ativo_desde": str(DAYS[2])}, {"ativo_desde": str(DAYS[1]), "ativo_desde_documento": "x"}):
        with pytest.raises(ValueError, match="ativo_desde"):
            exit_value({**row, **change}, series)


def test_the_final_distribution_is_part_of_the_cash_and_needs_its_document():
    series, row = bars("AAAA3.B3", [5.0] * 5, [5.0] * 5), {"simbolo_incorporadora": "AAAA3.B3", "valor_dinheiro": "1.5"}
    got = exit_value({**row, "provento_final": "0.5", "provento_final_documento": "aviso"}, series)
    assert got["exit_adjusted"] == pytest.approx(2 * 5.0 + 1.5) and "provento do último pregão de R$ 0.5" in got["evidence"]
    for change in ({"provento_final": "0.5"}, {"provento_final_documento": "aviso"}, {"provento_final": "2", "provento_final_documento": "aviso"}):
        with pytest.raises(ValueError, match="Provento do último pregão"):
            exit_value({**row, **change}, series)
