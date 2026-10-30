"""The read layer: identity over time, as_of without look-ahead, and the guards, on a small release built here."""
import json

import polars as pl
import pytest

from marketdata.fundamentals import Fundamentals, IdentifierError, Indicator, IndicatorError, QueryError, Release, ReleaseError, open_release, register
from marketdata.fundamentals.reader import is_look_ahead
from marketdata.fundamentals.release import ANCHOR
from marketdata.utils.code_identity import import_closure

FILES = {"panel": "painel.parquet", "dictionary": "dicionario.parquet", "companies": "empresas.parquet", "availability": "disponibilidade.parquet", "lineage": "longo.parquet",
         "instruments": "candidatos.csv", "ticker_windows": "janelas.csv", "successions": "sucessoes.csv"}


@pytest.fixture
def f(tmp_path):
    pl.DataFrame({"company_id": ["A", "A", "A", "B", "C"], "reference_date": ["2022-12-31", "2023-03-31", "2023-06-30", "2023-03-31", "2015-03-31"],
                  "knowledge_date": ["2023-03-01", "2023-05-10", "2023-08-10", "2023-05-15", "2015-05-10"], "observation_document": ["d1", "d2", "d3", "d4", "d5"],
                  "ticker": [None] * 5, "revenue_ttm": [100.0, 110.0, None, 50.0, 7.0], "assets": [1000.0, 1100.0, 1200.0, 500.0, 9.0], "revenue_ttm_restated": [101.0, 111.0, 121.0, 51.0, 7.0],
                  "return_yahoo_adj_3m": [0.1, 0.2, 0.3, 0.4, 0.5], "revenue_ttm__gap_cause": [None, None, "sem_documento", None, None]}).write_parquet(tmp_path / FILES["panel"])
    pl.DataFrame({"variable": ["revenue_ttm", "assets"], "label": ["Receita líquida TTM", "Ativo total"], "unit": ["R$", "R$"], "definition": ["Receita de doze meses", "Ativo"],
                  "formula": ["", ""], "alias_of": [None, None]}).write_parquet(tmp_path / FILES["dictionary"])
    pl.DataFrame({"name": ["ALFA S.A.", "ALFA ENERGIA S.A.", "GAMA LTDA"], "company_id": ["A", "B", "C"], "ticker": ["AAAA3, VELH3", "AAAA3", "GAMA3"], "codigo_cvm": ["000123", "000456", "000789"],
                  "cnpj": ["11111111000111", "22222222000122", "33333333000133"], "sector": ["Varejo", "Energia", "Varejo"], "situacao": ["Ativo", "Ativo", "Cancelada"]}).write_parquet(tmp_path / FILES["companies"])
    pl.DataFrame({"company_id": ["A"], "reference_date": ["2023-03-31"], "variable": ["revenue_ttm"], "result_available_from": ["2023-07-01"]}).write_parquet(tmp_path / FILES["availability"])
    pl.DataFrame({"company_id": ["A"], "reference_date": ["2023-03-31"], "variable": ["revenue_ttm"], "value": [110.0], "status": ["principal"], "reasons": [[]], "calculation_json": ["{}"]},
                 schema_overrides={"reasons": pl.List(pl.String)}).write_parquet(tmp_path / FILES["lineage"])
    (tmp_path / FILES["instruments"]).write_text("company_id,ticker,share_class,valid_from,valid_to,predecessor_ticker\nA,AAAA3,ON,2020-01-01,2021-12-31,VELH3\nB,AAAA3,ON,2022-01-01,,\n"
                                                 "A,AAAA4,PN,2022-01-01,,\nA,AAAA3F,ON,2022-01-01,,\nC,GAMA3,ON,2011-01-01,2016-01-01,\n", encoding="utf8")
    (tmp_path / FILES["ticker_windows"]).write_text("company_id,ticker,isin,valid_from,valid_to\n", encoding="utf8")
    (tmp_path / FILES["successions"]).write_text("company_id,provider_symbol\n", encoding="utf8")
    return Fundamentals(Release("teste", tmp_path, FILES))


def test_a_symbol_that_changed_hands_needs_a_date(f):
    assert f.instruments.resolve("AAAA3", "2021-06-30") == "A" and f.instruments.resolve("AAAA3.SA", "2023-06-30") == "B"
    with pytest.raises(IdentifierError, match="ambíguo"):
        f.instruments.resolve("AAAA3")


def test_a_company_is_found_by_code_cnpj_old_symbol_and_name(f):
    assert f.instruments.resolve("123") == "A" and f.instruments.resolve("22.222.222/0001-22") == "B"
    assert f.instruments.resolve("VELH3") == "A" and f.instruments.resolve("alfa energia") == "B"
    with pytest.raises(IdentifierError, match="ambíguo"):
        f.instruments.resolve("ALFA")
    with pytest.raises(IdentifierError, match="nenhuma"):
        f.instruments.resolve("ZZZZ3")


def test_the_ticker_comes_from_dated_intervals_with_the_main_class_first(f):
    assert f.instruments.tickers_at("A", "2023-06-30") == ["AAAA3F", "AAAA4"] and f.instruments.ticker_at("A", "2021-01-01") == "AAAA3"
    assert f.instruments.ticker_at("C", "2020-01-01") is None


def test_as_of_returns_what_was_known_on_the_date(f):
    assert f.value("A", "assets", as_of="2023-06-01").value == 1100.0
    assert f.value("A", "assets", as_of="2023-04-01").value == 1000.0
    assert f.value("A", "assets", as_of="2022-01-01").value is None
    assert f.value("A", "assets").reference_date == "2023-06-30"


def test_a_cell_available_after_its_row_stays_hidden_until_its_own_date(f):
    early = f.value("A", "revenue_ttm", as_of="2023-06-01")
    assert (early.value, early.reference_date) == (100.0, "2022-12-31")
    late = f.value("A", "revenue_ttm", as_of="2023-07-02")
    assert (late.value, late.known_from) == (110.0, "2023-07-01")


def test_the_cross_section_hides_late_cells_and_can_drop_old_statements(f):
    rows = f.cross_section(["revenue_ttm", "assets"], as_of="2023-06-01").data
    a = rows.filter(pl.col("company_id") == "A").row(0, named=True)
    assert (a["reference_date"], a["revenue_ttm"], a["assets"]) == ("2023-03-31", None, 1100.0)
    assert rows.height == 3
    assert set(f.cross_section(["assets"], as_of="2023-06-01", max_age_days=200).data["company_id"]) == {"A", "B"}
    assert f.cross_section(["assets"], as_of="2023-06-01", where=pl.col("sector") == "Energia").data["company_id"].to_list() == ["B"]


def test_look_ahead_columns_are_refused_under_as_of(f):
    assert all(is_look_ahead(c) for c in ("revenue_ttm_restated", "cfo_ttm_yoy_single_basis", "return_yahoo_adj_3m", "exit_12m", "occurrence_end"))
    assert not is_look_ahead("revenue_ttm")
    for query in (lambda: f.value("A", "return_yahoo_adj_3m", as_of="2023-01-01"), lambda: f.cross_section(["revenue_ttm_restated"], as_of="2023-01-01"),
                  lambda: f.series("A", ["return_yahoo_adj_3m"], as_of="2023-01-01"), lambda: f.value("A", "revenue_ttm", as_of="2023-01-01", basis="restated")):
        with pytest.raises(QueryError):
            query()
    assert f.value("A", "revenue_ttm", reference="2023-03-31", basis="restated").value == 111.0


def test_an_empty_cell_says_why(f):
    v = f.value("A", "revenue_ttm", reference="2023-06-30")
    assert v.value is None and v.gap == "sem_documento"


def test_an_old_value_is_not_passed_off_as_current(f):
    latest = f.value("A", "revenue_ttm")
    assert (latest.value, latest.reference_date, latest.gap) == (None, "2023-06-30", "sem_documento")
    stale = f.value("A", "revenue_ttm", allow_stale=True)
    assert (stale.value, stale.reference_date) == (110.0, "2023-03-31")


def test_an_unknown_variable_suggests_the_nearest(f):
    with pytest.raises(QueryError, match="revenue_ttm"):
        f.value("A", "revenue_tm")


def test_the_series_is_long_with_the_date_each_cell_was_known(f):
    rows = f.series("A", ["assets", "revenue_ttm"]).data
    assert rows.columns == ["company_id", "reference_date", "observation_document", "variable", "value", "known_from"]
    assert rows.filter((pl.col("variable") == "revenue_ttm") & (pl.col("reference_date") == "2023-03-31"))["known_from"].item() == "2023-07-01"


def test_the_sheet_provenance_and_dictionary(f):
    sheet = f.company_sheet("A")
    assert sheet.identity["tickers_ever"] == ["AAAA3", "AAAA3F", "AAAA4", "VELH3"] and sheet.coverage["references"] == 3
    assert sheet.indicators.filter(pl.col("variable") == "revenue_ttm")["reference_date"].item() == "2023-03-31"
    provenance = f.provenance("A", "2023-03-31", "revenue_ttm")
    assert "calculation_json" not in provenance.data.columns and provenance.data["status"].item() == "principal"
    assert "calculation_json" in f.provenance("A", "2023-03-31", "revenue_ttm", full=True).data.columns
    assert f.search_dictionary("receita liquida").data["variable"].to_list() == ["revenue_ttm"]


def test_every_result_carries_its_release(f):
    assert f.series("A", ["assets"]).release == "teste" and f.value("A", "assets").release == "teste"


def test_the_anchor_is_pinned_and_latest_follows_the_live_catalog(tmp_path):
    assert open_release(ANCHOR, tmp_path).name == "v17" and open_release("latest", tmp_path).name == "v17"
    with pytest.raises(ReleaseError, match="desconhecido"):
        open_release("nao_existe", tmp_path)
    live = tmp_path / "data/live"
    live.mkdir(parents=True)
    (live / "catalogo_live.json").write_text(json.dumps({"latest": "2026-11-20", "releases": {"2026-11-20": {"panel": "x.parquet"}}}), encoding="utf8")
    assert open_release("latest", tmp_path).name == "2026-11-20" and open_release(ANCHOR, tmp_path).files["panel"].endswith("painel_fundamentos.parquet")
    with pytest.raises(ReleaseError, match="ausente"):
        open_release("latest", tmp_path).path("panel")


def test_the_accounting_run_does_not_import_this_layer():
    for module in ("marketdata.services.derived_regeneration", "marketdata.services.research_run", "marketdata.services.panel_release", "marketdata.services.formation_panel"):
        assert not any("fundamentals" in p.parts for p in import_closure(module))


def test_a_ratio_typed_in_the_query_needs_no_run(f):
    rows = f.series("A", ["revenue_ttm / assets"]).data.filter(pl.col("value").is_not_null()).sort("reference_date")
    assert rows["value"].to_list() == pytest.approx([0.1, 0.1])
    assert f.cross_section(["revenue_ttm / assets"], reference="2023-03-31").data.filter(pl.col("company_id") == "B")["revenue_ttm / assets"].item() == pytest.approx(0.1)


def test_a_derived_value_is_known_from_the_latest_operand(f):
    row = f.series("A", ["revenue_ttm / assets"]).data.filter(pl.col("reference_date") == "2023-03-31").row(0, named=True)
    assert row["known_from"] == "2023-07-01"
    early = f.value("A", "revenue_ttm / assets", as_of="2023-06-01")
    assert (early.value, early.reference_date) == (pytest.approx(0.1), "2022-12-31")
    a = f.cross_section(["revenue_ttm / assets"], as_of="2023-06-01").data.filter(pl.col("company_id") == "A")
    assert a["revenue_ttm / assets"].item() is None and a["reference_date"].item() == "2023-03-31"


def test_a_gap_in_an_operand_propagates_and_a_zero_denominator_gives_null(f):
    assert f.value("A", "revenue_ttm / assets", reference="2023-06-30").value is None
    assert f.series("A", ["assets / (assets - assets)"]).data["value"].null_count() == 3


def test_an_indicator_can_be_named_for_the_session(f):
    f.define("giro", "revenue_ttm / assets", "Giro", "vezes")
    assert f.value("B", "giro").value == pytest.approx(0.1)
    assert "giro" in f.cross_section(["giro", "assets"], reference="2023-03-31").data.columns


def test_expressions_are_only_arithmetic(f):
    for bad in ("__import__('os').system('x')", "revenue_ttm ** 2", "assets if assets else 0", "(lambda: 1)()", "revenue_ttm.sum()"):
        with pytest.raises(IndicatorError):
            f.value("A", bad)
    with pytest.raises(IndicatorError, match="sem coluna"):
        f.value("A", "1 + 1")
    with pytest.raises(IndicatorError, match="fora do painel"):
        f.value("A", "receita / assets")


def test_point_in_time_and_restated_do_not_mix_and_look_ahead_stays_refused(f):
    with pytest.raises(IndicatorError, match="mistura"):
        f.value("A", "revenue_ttm_restated / assets")
    assert f.value("A", "revenue_ttm_restated - revenue_ttm_restated", reference="2023-03-31").value == 0
    with pytest.raises(QueryError):
        f.value("A", "revenue_ttm_restated / revenue_ttm_restated", as_of="2023-06-01")


def test_a_published_definition_only_changes_with_a_new_version():
    register(Indicator("margem_teste", "ebit_ttm / revenue_ttm"))
    with pytest.raises(IndicatorError, match="suba a versão"):
        register(Indicator("margem_teste", "ebitda_ttm / revenue_ttm"))
    assert register(Indicator("margem_teste", "ebitda_ttm / revenue_ttm", version=2)).version == 2


def test_pos_keeps_a_multiple_over_a_negative_denominator_out(f):
    f.define("multiplo", "assets / pos(revenue_ttm - 105)")
    rows = f.series("A", ["multiplo"]).data.sort("reference_date")
    assert rows["value"].to_list()[:2] == [None, pytest.approx(220.0)]
    with pytest.raises(IndicatorError):
        f.value("A", "abs(assets)")
    with pytest.raises(IndicatorError):
        f.value("A", "pos(assets, assets)")


def test_an_empty_cell_without_a_gap_column_takes_the_reasons_from_the_lineage(tmp_path, f):
    root = f.release.root
    pl.DataFrame({"company_id": ["A"], "reference_date": ["2023-06-30"], "variable": ["assets"], "value": [None], "status": ["unavailable"], "reasons": [["motivo_x", "motivo_y"]]},
                 schema_overrides={"value": pl.Float64}).write_parquet(root / FILES["lineage"])
    assert f._gap("A", "assets", "2023-06-30") == "motivo_x; motivo_y"


def test_the_query_command_prints_a_value(f, capsys, monkeypatch):
    import argparse

    from marketdata.fundamentals import command

    monkeypatch.setattr(command, "Fundamentals", lambda release: f)
    parser = argparse.ArgumentParser()
    command.add_arguments(parser)
    command.run(parser.parse_args(["valor", "A", "assets", "--as-of", "2023-06-01"]))
    assert json.loads(capsys.readouterr().out)["value"] == 1100.0
    command.run(parser.parse_args(["corte", "assets", "revenue_ttm / assets", "--referencia", "2023-03-31", "--saida", str(root_csv := f.release.root / "corte.csv")]))
    assert pl.read_csv(root_csv).height == 2
