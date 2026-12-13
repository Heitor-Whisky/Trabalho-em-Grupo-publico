"""The read layer: identity over time, as_of without look-ahead, and the guards, on a small release built here. Each block answers a defect the adversarial review reproduced on the real panel."""
import datetime
import json
from pathlib import Path

import pandas as pd
import polars as pl
import pytest

from marketdata.fundamentals import study
from marketdata.fundamentals.derived import REGISTRY
from marketdata.fundamentals import Fundamentals, IdentifierError, Indicator, IndicatorError, QueryError, Release, ReleaseError, open_release, register
from marketdata.fundamentals.columns import SAFE_AT_A_DATE, classify
from marketdata.fundamentals.instruments import _symbol_intervals
from marketdata.fundamentals.release import ANCHOR, ANCHORS, iso_day
from marketdata.utils.code_identity import import_closure

REGISTRY_ENTRIES = {k: v for k, v in REGISTRY.items() if v.group}
FILES = {"panel": "painel.parquet", "dictionary": "dicionario.parquet", "companies": "empresas.parquet", "columns": "colunas.csv", "knowledge": "conhecimento.parquet", "lineage": "longo.parquet",
         "lineage_restated": "longo_r.parquet", "restated_knowledge": "reap.parquet", "instruments": "candidatos.csv", "ticker_windows": "janelas.csv", "successions": "sucessoes.csv", "symbol_dates": "tickers.csv"}
LINEAGE = {"revenue_ttm", "assets", "net_debt_identified"}


@pytest.fixture
def f(tmp_path):
    panel = pl.DataFrame({
        "company_id": ["A", "A", "A", "B", "C"], "reference_date": ["2022-12-31", "2023-03-31", "2023-06-30", "2023-03-31", "2015-03-31"],
        "knowledge_date": ["2023-03-01", "2023-05-10", "2023-08-10", "2023-05-15", "2015-05-10"], "observation_document": ["d1", "d2", "d3", "d4", "d5"], "ticker": ["VELH3", None, None, None, None],
        "provider_symbol": ["AAAA4.SA", "AAAA4.SA", "AAAA4.SA", None, None], "selection_knowledge_date": ["2023-03-01", "2023-09-01", "2023-09-01", None, None], "mean_daily_volume": [10.0, 20.0, 30.0, None, None],
        "revenue_ttm": [100.0, 110.0, None, 50.0, 7.0], "assets": [1000.0, 1100.0, 1200.0, 500.0, 9.0], "net_debt_identified": [5, 6, 7, 8, 9], "revenue_ttm_restated": [101.0, 111.0, 121.0, 51.0, 7.0],
        "revenue_ttm_yoy_single_basis": [0.1, 0.2, 0.3, 0.4, 0.5], "revenue_ttm_yoy__prior_restated": [False] * 5, "revenue_ttm_yoy__prior_restatement_pct": [0.0, 0.1, 0.2, 0.3, 0.4], "return_yahoo_adj_3m": [0.1, 0.2, 0.3, 0.4, 0.5], "revenue_ttm__gap": ["available"] * 5,
        "revenue_ttm__gap_cause": [None, None, "sem_documento", None, None], "revenue_ttm__route_class": ["same_cutoff_derivation", "continuity_hypothesis", None, None, None], "net_income_owners_icpc09_ttm": [1.0] * 5,
        "last_component_available_from": [None, "2023-07-01", None, None, None], "flag": [True, False, True, False, True], "nota": ["x", "y", "z", "w", "v"], "lista": [["a"], ["b", "c"], [], ["d"], ["e"]],
        "nao_classificada": [1.0] * 5})
    panel.write_parquet(tmp_path / FILES["panel"])
    classes = {c: classify(c, LINEAGE) for c in panel.columns}
    classes.update({"flag": "contabil", "nota": "rotulo", "lista": "rotulo"})
    pl.DataFrame({"coluna": list(classes), "classe": list(classes.values())}).write_csv(tmp_path / FILES["columns"])
    pl.DataFrame({"variable": ["revenue_ttm", "assets", "return_yahoo_adj_3m"], "label": ["Receita líquida TTM", "Ativo total", "Retorno"], "unit": ["R$", "R$", "razão"], "definition": ["Receita de doze meses", "Ativo", "Retorno"],
                  "formula": ["", "", ""], "restriction_note": [None, None, "Não usar como retorno da base"], "alias_of": [None, None, None]}).write_parquet(tmp_path / FILES["dictionary"])
    pl.DataFrame({"name": ["ALFA S.A.", "ALFA ENERGIA S.A.", "GAMA LTDA"], "company_id": ["A", "B", "C"], "ticker": ["AAAA3, VELH3", "AAAA3", "GAMA3"], "codigo_cvm": ["000123", "000456", "000789"],
                  "cnpj": ["11111111000111", "22222222000122", "33333333000133"], "sector": ["Varejo", "Energia", "Varejo"], "situacao": ["Ativo", "Ativo", "Cancelada"]}).write_parquet(tmp_path / FILES["companies"])
    pl.DataFrame({"company_id": ["A"], "reference_date": ["2023-03-31"], "variable": ["revenue_ttm"], "known_from": ["2023-07-01"]}).write_parquet(tmp_path / FILES["knowledge"])
    pl.DataFrame({"company_id": ["A"], "reference_date": ["2023-03-31"], "variable": ["revenue_ttm"], "restated_available_from": ["2024-05-01"], "restated_documents": [["dr1", "dr2"]]}).write_parquet(tmp_path / FILES["restated_knowledge"])
    for key, value in (("lineage", 110.0), ("lineage_restated", 111.0)):
        pl.DataFrame({"company_id": ["A"], "reference_date": ["2023-03-31"], "variable": ["revenue_ttm"], "value": [value], "status": ["principal"], "reasons": [[]], "calculation_json": ["{}"]},
                     schema_overrides={"reasons": pl.List(pl.String)}).write_parquet(tmp_path / FILES[key])
    (tmp_path / FILES["instruments"]).write_text("company_id,ticker,share_class,valid_from,valid_to,predecessor_ticker\nA,AAAA3,ON,2020-01-01,2021-12-31,\nB,AAAA3,ON,2022-01-01,,\n"
                                                 "A,AAAA4,PN,2022-01-01,,VELH3\nA,AAAA3F,ON,2022-01-01,,\nC,GAMA3,ON,2011-01-01,2016-01-01,\nC,NOVA3,ON,2011-01-01,,GAM1>GAM2\n", encoding="utf8")
    (tmp_path / FILES["symbol_dates"]).write_text("ticker,first_trade,last_trade\nAAAA3,2020-01-01,2030-01-01\nAAAA4,2023-01-01,2030-01-01\nAAAA3F,2022-01-01,2030-01-01\nVELH3,2019-01-01,2022-12-31\n"
                                                  "GAMA3,2011-01-01,2016-01-01\nGAM1,2011-01-01,2012-01-01\nGAM2,2012-06-01,2014-01-01\nNOVA3,2014-06-01,2030-01-01\n", encoding="utf8")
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


def test_a_piece_of_a_word_or_a_stray_number_finds_nobody(f):
    for text in ("LFA", "GAM", "999", "12.345", "1.23", "-123", "", "12/3"):
        with pytest.raises(IdentifierError):
            f.instruments.resolve(text)


def test_the_ticker_comes_from_dated_intervals_with_the_main_class_first(f):
    assert f.instruments.tickers_at("A", "2023-06-30") == ["AAAA3F", "AAAA4"] and f.instruments.ticker_at("C", "2020-01-01") == "NOVA3"
    assert f.instruments.ticker_at("C", "2030-01-01") == "NOVA3"


def test_a_symbol_exists_only_between_its_trades(f):
    assert f.instruments.tickers_at("C", "2012-03-01") == ["GAM1", "GAMA3"] and f.instruments.tickers_at("C", "2013-01-01") == ["GAM2", "GAMA3"]
    assert f.instruments.tickers_at("C", "2012-05-31") == ["GAM1", "GAMA3"] and f.instruments.tickers_at("C", "2012-06-01") == ["GAM2", "GAMA3"]
    assert "NOVA3" not in f.instruments.tickers_at("C", "2013-01-01") and "GAM1" in f.instruments.tickers_until("C", "2011-06-01") and "NOVA3" not in f.instruments.tickers_until("C", "2011-06-01")


def test_an_old_symbol_holds_until_its_last_trade(f):
    assert "VELH3" in f.instruments.tickers_at("A", "2022-12-31") and "VELH3" not in f.instruments.tickers_at("A", "2023-06-30")
    assert "AAAA4" not in f.instruments.tickers_at("A", "2022-06-30")


def test_a_label_after_the_end_of_an_interval_does_not_invert_it(f):
    intervals = f.instruments.intervals.drop_nulls(["valid_from", "valid_to"])
    assert intervals.filter(pl.col("valid_from") > pl.col("valid_to")).is_empty()


def test_a_chain_of_old_symbols_is_split(f):
    assert f.instruments.resolve("GAM1") == "C" and f.instruments.resolve("GAM2") == "C"
    assert not [t for t in f.instruments.intervals["ticker"].to_list() if ">" in t]


def test_tickers_ever_stop_at_the_date(f):
    assert "AAAA4" in f.company_sheet("A", as_of="2023-03-15").identity["tickers_ever"] and "AAAA4" not in f.company_sheet("A", as_of="2022-06-30").identity["tickers_ever"]
    assert f.instruments.tickers_until("C", "2010-01-01") == []


def test_as_of_returns_what_was_known_on_the_date(f):
    assert f.value("A", "assets", as_of="2023-06-01").value == 1100.0
    assert f.value("A", "assets", as_of="2023-04-01").value == 1000.0
    assert f.value("A", "assets", as_of="2022-01-01").value is None
    assert f.value("A", "assets").reference_date == "2023-06-30"


@pytest.mark.parametrize("bad", ["2024-6-30", "30/06/2024", "2024/06/30", "20240630", "06/30/2024", "2023-02-30", "ontem", 20240630, "", " ", float("nan"), pd.NaT])
def test_a_date_in_any_other_form_is_refused_everywhere(f, bad):
    for query in (lambda: f.value("A", "assets", as_of=bad), lambda: f.value("A", "assets", reference=bad), lambda: f.series("A", ["assets"], as_of=bad), lambda: f.series("A", ["assets"], start=bad),
                  lambda: f.cross_section(["assets"], as_of=bad), lambda: f.cross_section(["assets"], reference=bad), lambda: f.company_sheet("A", as_of=bad), lambda: f.instruments.resolve("AAAA3", bad),
                  lambda: f.instruments.ticker_at("A", bad), lambda: f.instruments.tickers_until("A", bad), lambda: f.provenance("A", bad, "revenue_ttm")):
        with pytest.raises(QueryError, match="inválida"):
            query()


def test_date_objects_are_accepted_and_normalized(f):
    assert iso_day(datetime.date(2023, 6, 1)) == "2023-06-01" and iso_day(datetime.datetime(2023, 6, 1, 13, 0)) == "2023-06-01"
    assert f.value("A", "assets", as_of=datetime.date(2023, 6, 1)).as_of == "2023-06-01"


def test_a_cell_later_than_its_statement_gives_none_not_an_older_value(f):
    early = f.value("A", "revenue_ttm", as_of="2023-06-01")
    assert (early.value, early.reference_date, early.gap, early.known_from) == (None, "2023-03-31", "nao_conhecido_na_data", None)
    assert (f.value("A", "revenue_ttm", as_of="2023-06-01", allow_stale=True).value, f.value("A", "revenue_ttm", as_of="2023-06-01", allow_stale=True).reference_date) == (100.0, "2022-12-31")
    late = f.value("A", "revenue_ttm", as_of="2023-07-02")
    assert (late.value, late.known_from) == (110.0, "2023-07-01")


def test_the_value_sheet_and_cross_section_read_the_same_statement(f):
    row = f.cross_section(["revenue_ttm"], as_of="2023-06-01").data.filter(pl.col("company_id") == "A").row(0, named=True)
    sheet = f.company_sheet("A", as_of="2023-06-01").indicators.filter(pl.col("variable") == "revenue_ttm").row(0, named=True)
    assert row["reference_date"] == sheet["reference_date"] == f.value("A", "revenue_ttm", as_of="2023-06-01").reference_date == "2023-03-31"
    assert row["revenue_ttm"] is None and sheet["value"] is None and sheet["known_from"] is None


def test_the_gap_cause_is_a_final_diagnosis_and_stays_out_of_as_of(f):
    assert f.value("A", "revenue_ttm", reference="2023-06-30").gap == "sem_documento"
    assert f.value("A", "revenue_ttm", reference="2023-06-30", as_of="2023-08-20").gap == "sem_valor_na_data"
    assert f.value("A", "revenue_ttm", reference="2023-06-30", as_of="2023-01-01").gap == "nao_conhecido_na_data"


def test_an_old_value_is_not_passed_off_as_current(f):
    latest = f.value("A", "revenue_ttm")
    assert (latest.value, latest.reference_date, latest.gap) == (None, "2023-06-30", "sem_documento")
    stale = f.value("A", "revenue_ttm", allow_stale=True)
    assert (stale.value, stale.reference_date) == (110.0, "2023-03-31")


def test_the_cross_section_hides_late_cells_and_can_drop_old_statements(f):
    rows = f.cross_section(["revenue_ttm", "assets"], as_of="2023-06-01").data
    a = rows.filter(pl.col("company_id") == "A").row(0, named=True)
    assert (a["reference_date"], a["revenue_ttm"], a["assets"]) == ("2023-03-31", None, 1100.0)
    assert rows.height == 3
    assert set(f.cross_section(["assets"], as_of="2023-06-01", max_age_days=200).data["company_id"]) == {"A", "B"}
    assert f.cross_section(["assets"], as_of="2023-06-01", where=pl.col("current_sector") == "Energia").data["company_id"].to_list() == ["B"]


@pytest.mark.parametrize("column", ["return_yahoo_adj_3m", "revenue_ttm_restated", "revenue_ttm_yoy_single_basis", "revenue_ttm_yoy__prior_restatement_pct", "net_income_owners_icpc09_ttm", "revenue_ttm__gap",
                                    "last_component_available_from", "nao_classificada"])
def test_only_classified_safe_columns_pass_under_as_of(f, column):
    assert f.classes[column] not in SAFE_AT_A_DATE
    for query in (lambda: f.value("A", column, as_of="2023-06-01"), lambda: f.series("A", [column], as_of="2023-06-01"), lambda: f.cross_section([column], as_of="2023-06-01")):
        with pytest.raises(QueryError, match="as_of"):
            query()


def test_a_label_waits_for_the_cell_it_describes(f):
    hidden = f.value("A", "revenue_ttm__route_class", as_of="2023-06-01")
    assert (hidden.value, hidden.gap) == (None, "nao_conhecido_na_data")
    assert f.value("A", "revenue_ttm__route_class", as_of="2023-07-02").value == "continuity_hypothesis"
    assert f.cross_section(["revenue_ttm__route_class"], as_of="2023-06-01").data.filter(pl.col("company_id") == "A")["revenue_ttm__route_class"].item() is None
    row = f.company_sheet("A", as_of="2023-06-01").indicators.filter(pl.col("variable") == "revenue_ttm").row(0, named=True)
    assert row["route"] is None and row["value"] is None


def test_columns_without_a_date_here_have_no_known_from(f):
    for column in ("return_yahoo_adj_3m", "net_income_owners_icpc09_ttm", "last_component_available_from", "revenue_ttm_yoy_single_basis"):
        assert f.value("A", column, reference="2023-03-31").known_from is None
        assert f.series("A", [column]).data["known_from"].null_count() == 3


def test_the_instrument_columns_can_be_asked_for(f):
    assert f.value("A", "provider_symbol", reference="2022-12-31").value == "AAAA4.SA"
    assert f.series("A", ["selection_knowledge_date"]).data.height == 3
    assert f.series("A", ["selection_knowledge_date", "provider_symbol"]).data.height == 6
    assert "provider_symbol" in f.cross_section(["provider_symbol"], reference="2022-12-31").data.columns


def test_market_columns_and_mixed_scope_lists_with_later_content_are_refused():
    for column in ("candidate_count", "calculable_candidates", "variables_mixed_scope", "has_mixed_scope_rolling_values"):
        assert classify(column, LINEAGE) == "diagnostico"


def test_a_column_nobody_classified_is_refused(f):
    del f.classes["assets"]
    with pytest.raises(QueryError, match="as_of"):
        f.value("A", "assets", as_of="2023-06-01")


def test_classify_fails_closed():
    assert classify("coluna_nova", LINEAGE) == "diagnostico" and classify("revenue_ttm", LINEAGE) == "contabil"
    assert classify("revenue_ttm_yoy__prior_restatement_pct", LINEAGE) == "comparacao" and classify("x_single_basis", LINEAGE) == "base_unica"


def test_a_market_column_counts_from_its_own_date_and_says_its_instrument(f):
    assert f.value("A", "mean_daily_volume", as_of="2023-06-01").gap == "nao_conhecido_na_data"
    known = f.value("A", "mean_daily_volume", reference="2022-12-31", as_of="2023-06-01")
    assert (known.value, known.provider_symbol, known.known_from) == (10.0, "AAAA4.SA", "2023-03-01")
    rows = f.cross_section(["mean_daily_volume"], as_of="2023-06-01").data.filter(pl.col("company_id") == "A")
    assert rows["mean_daily_volume"].item() is None and rows["provider_symbol"].item() is None
    assert f.series("A", ["mean_daily_volume"], end="2022-12-31").data["provider_symbol"].to_list() == ["AAAA4.SA"]


def test_the_route_says_when_a_cell_rests_on_a_hypothesis(f):
    assert f.value("A", "revenue_ttm", reference="2023-03-31").route == "continuity_hypothesis"
    assert f.series("A", ["revenue_ttm"]).data.sort("reference_date")["route"].to_list()[:2] == ["same_cutoff_derivation", "continuity_hypothesis"]


def test_a_restated_value_carries_its_own_date_and_documents(f):
    v = f.value("A", "revenue_ttm", reference="2023-03-31", basis="restated")
    assert (v.value, v.known_from, v.document) == (111.0, "2024-05-01", "dr1; dr2")
    unknown = f.value("A", "revenue_ttm", reference="2022-12-31", basis="restated")
    assert unknown.value == 101.0 and unknown.known_from is None and unknown.document is None


def test_restated_needs_no_as_of(f):
    with pytest.raises(QueryError, match="as_of"):
        f.value("A", "revenue_ttm", as_of="2023-01-01", basis="restated")


def test_identity_columns_are_not_variables(f):
    for column in ("company_id", "reference_date", "knowledge_date", "ticker"):
        with pytest.raises(QueryError, match="identifica"):
            f.series("A", [column])
    with pytest.raises(QueryError, match="identifica"):
        f.cross_section(["ticker"])


def test_repeated_names_are_read_once(f):
    assert f.series("A", ["assets", "assets"]).data.height == 3
    assert f.cross_section(["assets", "assets"], reference="2023-03-31").data.columns.count("assets") == 1


def test_types_survive(f):
    assert f.value("A", "flag", reference="2023-03-31").value is False
    assert f.series("A", ["net_debt_identified"]).data["value"].dtype == pl.Float64
    assert f.value("A", "lista", reference="2023-03-31").value == "b; c"
    with pytest.raises(QueryError, match="separado"):
        f.series("A", ["assets", "nota"])


def test_csv_handles_list_columns(f, tmp_path):
    out = tmp_path / "saida.csv"
    f.provenance("A", "2023-03-31", "revenue_ttm").to_csv(out)
    assert "principal" in out.read_text("utf8")


def test_an_unknown_variable_suggests_the_nearest(f):
    with pytest.raises(QueryError, match="revenue_ttm"):
        f.value("A", "revenue_tm")


def test_the_series_is_long_with_the_date_each_cell_was_known(f):
    rows = f.series("A", ["assets", "revenue_ttm"]).data
    assert {"reference_date", "variable", "value", "known_from", "observation_document", "route", "provider_symbol"} <= set(rows.columns)
    assert rows.filter((pl.col("variable") == "revenue_ttm") & (pl.col("reference_date") == "2023-03-31"))["known_from"].item() == "2023-07-01"


def test_the_sheet_under_as_of_leaves_out_what_is_only_true_today(f):
    now, then = f.company_sheet("A"), f.company_sheet("C", as_of="2015-06-01")
    assert now.identity["current_situation"] == "Ativo" and "current_situation" not in then.identity
    assert now.coverage["references"] == 3 and then.coverage["last"] == "2015-03-31"
    assert f.company_sheet("A", as_of="2010-01-01").indicators.is_empty()


def test_provenance_of_first_reported_and_restated(f):
    first = f.provenance("A", "2023-03-31", "revenue_ttm")
    assert "calculation_json" not in first.data.columns and first.data["value"].item() == 110.0
    assert "calculation_json" in f.provenance("A", "2023-03-31", "revenue_ttm", full=True).data.columns
    assert f.provenance("A", "2023-03-31", "revenue_ttm_restated").data["value"].item() == 111.0
    for bad in ("nao_existe", "revenue_ttm__gap", "revenue_ttm_yoy__prior_restated"):
        with pytest.raises(QueryError):
            f.provenance("A", "2023-03-31", bad)


def test_the_dictionary_shows_restrictions_and_finds_undocumented_columns(f):
    found = f.search_dictionary("retorno").data
    assert found.filter(pl.col("variable") == "return_yahoo_adj_3m")["restriction_note"].item() == "Não usar como retorno da base" and "classe" in found.columns
    assert "last_component_available_from" in f.search_dictionary("component").data["variable"].to_list()
    assert f.search_dictionary("receita liquida").data["variable"].to_list() == ["revenue_ttm"]
    with pytest.raises(QueryError):
        f.search_dictionary("revenue", limit=-1)
    assert f.search_dictionary("revenue", limit=0).data.is_empty()
    limited = f.search_dictionary("revenue", limit=1)
    assert limited.data.height == 1 and limited.total > 1 and f.search_dictionary("revenue", limit=None).data.height == limited.total
    with pytest.raises(QueryError, match="três letras"):
        f.search_dictionary("de a")


def test_every_result_carries_its_release(f):
    assert f.series("A", ["assets"]).release == "teste" and f.value("A", "assets").release == "teste"


def test_the_anchor_is_pinned_and_latest_follows_the_live_catalog(tmp_path):
    assert open_release(ANCHOR, tmp_path).name == "v17" and open_release("latest", tmp_path).name == "v17"
    with pytest.raises(ReleaseError, match="desconhecido"):
        open_release("nao_existe", tmp_path)
    live = tmp_path / "data/live"
    live.mkdir(parents=True)
    (live / "catalogo_live.json").write_text(json.dumps({"latest": "2026-11-20", "releases": {"2026-11-20": dict.fromkeys(ANCHORS[ANCHOR], "x.parquet")}}), encoding="utf8")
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
    assert row["known_from"] == "2023-07-01" and row["route"] == "continuity_hypothesis"
    early = f.value("A", "revenue_ttm / assets", as_of="2023-06-01")
    assert (early.value, early.gap) == (None, "nao_conhecido_na_data")
    a = f.cross_section(["revenue_ttm / assets"], as_of="2023-06-01").data.filter(pl.col("company_id") == "A")
    assert a["revenue_ttm / assets"].item() is None and a["reference_date"].item() == "2023-03-31"


def test_a_gap_in_an_operand_propagates_and_a_zero_denominator_gives_null(f):
    assert f.value("A", "revenue_ttm / assets", reference="2023-06-30").value is None
    assert f.series("A", ["assets / (assets - assets)"]).data["value"].null_count() == 3


def test_an_indicator_with_no_rows_gives_nothing_instead_of_crashing(f):
    assert f.series("A", ["revenue_ttm / assets"], start="2030-01-01").data.is_empty()
    assert f.value("A", "revenue_ttm / assets", reference="2030-01-01").value is None


def test_an_indicator_can_be_named_for_the_session(f):
    f.define("giro", "revenue_ttm / assets", "Giro", "vezes")
    assert f.value("B", "giro").value == pytest.approx(0.1)
    assert "giro" in f.cross_section(["giro", "assets"], reference="2023-03-31").data.columns


def test_an_indicator_cannot_take_the_name_of_a_column_or_a_catalog_entry(f):
    register(Indicator("catalogado_teste", "assets + 1"))
    for name in ("assets", "catalogado_teste", "nome com espaco", "current_name", "ticker", "value"):
        with pytest.raises(IndicatorError):
            f.define(name, "assets * 2")


@pytest.mark.parametrize("bad", ["__import__('os').system('x')", "revenue_ttm ** 2", "assets if assets else 0", "(lambda: 1)()", "revenue_ttm.sum()", "assets # comentario", "assets[0]", "assets > 1"])
def test_expressions_are_only_arithmetic(f, bad):
    with pytest.raises(IndicatorError):
        f.value("A", bad)


def test_expressions_have_a_size_limit(f):
    for bad in ("assets" + " + assets" * 200, "(" * 200 + "assets" + ")" * 200, "pos(" * 18 + "assets" + ")" * 18, "1/(" * 19 + "assets" + ")" * 19, "pos(1/" * 9 + "assets" + ")" * 9):
        with pytest.raises(IndicatorError):
            f.value("A", bad)


def test_a_catalog_entry_with_the_name_of_a_column_stops_the_reader(f):
    from marketdata.fundamentals import derived

    derived.REGISTRY["assets"] = Indicator("assets", "revenue_ttm * 2")
    try:
        with pytest.raises(IndicatorError, match="nome de coluna"):
            Fundamentals(f.release)
    finally:
        del derived.REGISTRY["assets"]


def test_an_empty_market_cell_is_empty_not_unknown(f):
    row = f.value("B", "mean_daily_volume", reference="2023-03-31", as_of="2030-01-01")
    assert (row.value, row.gap, row.reference_date) == (None, "sem_valor_na_data", "2023-03-31")
    assert f.series("B", ["mean_daily_volume"], as_of="2030-01-01").data.height == f.series("B", ["mean_daily_volume"]).data.height


def test_an_empty_operand_stays_in_a_series_under_as_of(f):
    assert f.series("A", ["revenue_ttm / assets"], as_of="2030-01-01").data.height == f.series("A", ["revenue_ttm / assets"]).data.height


def test_an_infinity_inside_an_expression_does_not_become_zero(f):
    assert f.value("A", "1 / (assets * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15 * 1e15)", reference="2022-12-31").value is None


@pytest.mark.parametrize("name", ["assets\n", "ticker\n", "novo\n"])
def test_a_name_with_a_trailing_newline_is_refused(f, name):
    with pytest.raises(IndicatorError):
        f.define(name, "revenue_ttm * 2")
    with pytest.raises(IndicatorError):
        register(Indicator(name, "revenue_ttm * 2"))


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), -1, "200", True])
def test_a_bad_age_limit_is_refused(f, bad):
    with pytest.raises(QueryError, match="max_age_days"):
        f.cross_section(["assets"], as_of="2024-01-01", max_age_days=bad)


def test_a_required_date_cannot_be_missing(f):
    with pytest.raises(QueryError):
        f.provenance("A", None, "revenue_ttm")


def test_a_retired_symbol_taken_back_later_does_not_return_in_between():
    sources = [{"company_id": "X", "chain": ["VELHO3", "NOVO3"], "share_class": "ON", "valid_from": "2010-01-01", "valid_to": "2020-01-01"},
               {"company_id": "X", "chain": ["VELHO3"], "share_class": "ON", "valid_from": "2025-06-05", "valid_to": None},
               {"company_id": "X", "chain": ["VELHO3"], "share_class": None, "valid_from": None, "valid_to": None}]
    rows = _symbol_intervals(sources, {"VELHO3": ("2010-01-01", "2026-10-01"), "NOVO3": ("2018-03-05", "2020-01-01")})
    assert sorted((r["ticker"], r["valid_from"], r["valid_to"]) for r in rows) == [("NOVO3", "2018-03-05", "2020-01-01"), ("VELHO3", "2010-01-01", "2018-03-04"), ("VELHO3", "2025-06-05", None)]


def test_a_symbol_of_two_companies_traded_only_after_the_window_of_one_is_not_hers():
    """Brisanet: the holding (026085) keeps the series BRIT3>BRST3 until 2024-12-04, and BRST3 trades from 2024-12-05 for the successor (027693)."""
    sources = [{"company_id": "H", "chain": ["BRIT3", "BRST3"], "share_class": "ON", "valid_from": "2021-07-29", "valid_to": "2024-12-04"},
               {"company_id": "S", "chain": ["BRST3"], "share_class": "ON", "valid_from": "2024-12-05", "valid_to": None}]
    rows = _symbol_intervals(sources, {"BRIT3": ("2021-07-29", "2024-12-04"), "BRST3": ("2024-12-05", "2026-11-25")})
    assert sorted((r["company_id"], r["ticker"], r["valid_from"], r["valid_to"]) for r in rows) == [("H", "BRIT3", "2021-07-29", "2024-12-04"), ("S", "BRST3", "2024-12-05", None)]


def test_a_label_of_a_symbol_that_was_never_the_companys_does_not_make_it_ambiguous(tmp_path):
    """Brisanet (13/12/2026): the companies table lists BRST3 also for the holding (026085), whose window ended the day before BRST3 first traded for the
    successor (027693). The label must not make BRST3 ambiguous, with or without a date; a symbol that really changed hands still needs one."""
    from marketdata.fundamentals.instruments import Instruments
    files = {"companies": "empresas.parquet", "symbol_dates": "tickers.csv", "instruments": "candidatos.csv", "ticker_windows": "janelas.csv"}
    pl.DataFrame({"name": ["BRISANET PARTICIPACOES", "BRISANET SERVICOS"], "company_id": ["H", "S"], "ticker": ["BRST3", "BRST3"], "codigo_cvm": ["026085", "027693"],
                  "cnpj": ["1", "2"], "sector": ["Tel", "Tel"], "situacao": ["Ativo", "Ativo"]}).write_parquet(tmp_path / files["companies"])
    (tmp_path / files["symbol_dates"]).write_text("ticker,first_trade,last_trade\nBRIT3,2021-07-29,2024-12-04\nBRST3,2024-12-05,2026-11-25\n", encoding="utf8")
    (tmp_path / files["instruments"]).write_text("company_id,ticker,share_class,valid_from,valid_to,predecessor_ticker\nH,BRST3,ON,2021-07-29,2024-12-04,BRIT3\nS,BRST3,ON,2024-12-05,,\n", encoding="utf8")
    (tmp_path / files["ticker_windows"]).write_text("company_id,ticker,isin,valid_from,valid_to\n", encoding="utf8")
    instruments = Instruments(Release("teste", tmp_path, files))
    assert instruments.resolve("BRST3") == "S" and instruments.resolve("BRST3", "2025-06-30") == "S" and instruments.resolve("BRST3", "2023-06-30") == "S"
    assert instruments.resolve("BRIT3", "2023-06-30") == "H" and instruments.tickers_until("H", None) == ["BRIT3"]


def test_a_live_entry_cannot_take_the_anchor_name(tmp_path):
    (tmp_path / "data/live").mkdir(parents=True)
    (tmp_path / "data/live/catalogo_live.json").write_text(json.dumps({"latest": "v17", "releases": {"v17": dict.fromkeys(ANCHORS[ANCHOR], "x.parquet")}}), encoding="utf8")
    with pytest.raises(ReleaseError, match="âncora"):
        open_release("latest", tmp_path)


def test_a_pinned_file_that_is_missing_is_an_error(f):
    broken = Release(f.release.name, f.release.root, {**f.release.files, "restated_knowledge": "nao_existe.parquet"})
    with pytest.raises(ReleaseError, match="arquivo ausente"):
        Fundamentals(broken).value("A", "revenue_ttm", reference="2023-03-31", basis="restated")
    assert Fundamentals(Release(f.release.name, f.release.root, {k: v for k, v in f.release.files.items() if k != "restated_knowledge"})).restated_knowledge is None


def test_a_live_release_without_a_required_file_is_refused(tmp_path):
    (tmp_path / "data/live").mkdir(parents=True)
    (tmp_path / "data/live/catalogo_live.json").write_text('{"latest": "x", "releases": {"x": {"panel": "p.parquet"}}}', encoding="utf8")
    with pytest.raises(ReleaseError, match="sem os arquivos"):
        open_release("latest", tmp_path)


def test_a_single_basis_cell_cites_no_document(f):
    assert f.value("A", "revenue_ttm_yoy_single_basis", reference="2023-03-31").document is None


def test_only_a_number_in_the_statement_cites_it(f):
    """The statement is cited for its own cells; a market or forward-return column names its instrument instead, and the other classes cite nothing."""
    accounting = f.value("A", "revenue_ttm", reference="2022-12-31")
    assert accounting.document is not None and accounting.provider_symbol is None
    for column in ("mean_daily_volume", "return_yahoo_adj_3m"):
        v = f.value("A", column, reference="2022-12-31")
        assert v.document is None and v.provider_symbol == "AAAA4.SA", column
    for column in ("net_income_owners_icpc09_ttm", "revenue_ttm_yoy__prior_restatement_pct"):
        assert f.value("A", column, reference="2022-12-31").document is None, column


def test_the_guide_quotes_the_check_it_cites():
    report = json.loads(Path("versionado/audits/instrumento_20261031/conferencia_leitura.json").read_text("utf8"))
    guide = Path("docs/operacao/CONSULTA.md").read_text("utf8")
    number = lambda n: f"{n:,}".replace(",", ".")
    oracle, control = report["oraculo"], report["controle_guarda_da_celula"]
    for cited in (f"{number(report['celulas_conferidas'])} células", f"{number(oracle['celulas_com_as_of'])} células", f"em {len(oracle['datas'])} datas e {oracle['variaveis']} variáveis",
                  f"as {control['celulas_expostas']} células", f"{control['celulas']} reprovações em {control['datas_que_reprovaram']} datas",
                  f"{number(report['controle_guarda_do_demonstrativo']['celulas'])} em {report['controle_guarda_do_demonstrativo']['datas_que_reprovaram']}",
                  f"{report['ticker_em_2026_06_30']['com_ticker']} das {report['ticker_em_2026_06_30']['companhias']}", f"{number(report['simbolos_contra_pregoes']['conferidos'])} símbolos"):
        assert cited in guide, cited


@pytest.mark.parametrize("bad", ["1e999 * assets", "assets - 1e999", "assets / 1e999", "assets * 1e16", "assets / 1e-300", "0x" + "f" * 260 + " * assets"])
def test_a_number_out_of_range_is_refused(f, bad):
    with pytest.raises(IndicatorError, match="fora do limite"):
        f.value("A", bad)


def test_a_derived_value_cites_every_operand_document_and_no_empty_route(f):
    row = f.series("A", ["revenue_ttm_restated / revenue_ttm_restated"]).data.filter(pl.col("reference_date") == "2023-03-31").row(0, named=True)
    assert row["observation_document"] == "dr1; dr2"
    assert f.series("A", ["assets * 2"]).data["route"].to_list() == [None, None, None]


def test_an_empty_value_always_says_why(f):
    assert f.value("A", "revenue_ttm / assets", reference="2023-06-30").gap == "operando_vazio"
    assert f.value("A", "revenue_ttm / (assets - assets)", reference="2022-12-31").gap == "resultado_indefinido"
    assert f.value("A", "assets / pos(0 - assets)", reference="2022-12-31", as_of="2024-01-01").gap == "resultado_indefinido"
    assert f.value("A", "assets", reference="2023-02-15").gap == "sem_demonstrativo"


def test_under_as_of_the_gap_does_not_tell_who_never_files(f):
    never, later = (f.value("A", "assets", reference=day, as_of="2021-01-01").gap for day in ("2029-03-31", "2023-03-31"))
    assert never == later == "nao_conhecido_na_data"
    assert f.value("B", "mean_daily_volume", reference="2023-03-31").gap == "sem_valor_na_data"
    assert f.value("A", "assets", reference="2030-01-01").gap == "sem_demonstrativo"


def test_an_expression_needs_a_numeric_column_of_the_panel(f):
    with pytest.raises(IndicatorError, match="sem coluna"):
        f.value("A", "1 + 1")
    with pytest.raises(IndicatorError, match="fora do painel"):
        f.value("A", "receita / assets")
    with pytest.raises(IndicatorError, match="não numéricas"):
        f.value("A", "nota + assets")
    with pytest.raises(IndicatorError, match="não numéricas"):
        f.value("A", "flag + assets")
    with pytest.raises(IndicatorError, match="não entram"):
        f.value("A", "mean_daily_volume / assets")


@pytest.mark.parametrize("expression", ["revenue_ttm_restated / assets", "revenue_ttm_yoy_single_basis * assets", "revenue_ttm_restated * revenue_ttm_yoy_single_basis"])
def test_the_three_bases_never_mix(f, expression):
    with pytest.raises(IndicatorError, match="mistura"):
        f.value("A", expression)


def test_a_restatement_comparison_enters_no_expression(f):
    for expression in ("assets * revenue_ttm_yoy__prior_restatement_pct", "revenue_ttm_restated * revenue_ttm_yoy__prior_restatement_pct"):
        with pytest.raises(IndicatorError, match="não entram"):
            f.value("A", expression)


def test_look_ahead_stays_refused_inside_an_expression(f):
    assert f.value("A", "revenue_ttm_restated - revenue_ttm_restated", reference="2023-03-31").value == 0
    with pytest.raises(QueryError, match="as_of"):
        f.value("A", "revenue_ttm_restated / revenue_ttm_restated", as_of="2023-06-01")


def test_a_published_definition_only_changes_with_a_new_version():
    register(Indicator("margem_teste", "ebit_ttm / revenue_ttm"))
    with pytest.raises(IndicatorError, match="suba a versão"):
        register(Indicator("margem_teste", "ebitda_ttm / revenue_ttm"))
    assert register(Indicator("margem_teste", "ebitda_ttm / revenue_ttm", version=2)).version == 2
    with pytest.raises(IndicatorError):
        register(Indicator("x y", "assets"))
    with pytest.raises(IndicatorError):
        register(Indicator("sem_coluna", "1 + 1"))


def test_pos_keeps_a_multiple_over_a_negative_denominator_out(f):
    f.define("multiplo", "assets / pos(revenue_ttm - 105)")
    rows = f.series("A", ["multiplo"]).data.sort("reference_date")
    assert rows["value"].to_list()[:2] == [None, pytest.approx(220.0)]
    with pytest.raises(IndicatorError):
        f.value("A", "abs(assets)")
    with pytest.raises(IndicatorError):
        f.value("A", "pos(assets, assets)")


def test_an_empty_cell_without_a_gap_column_takes_the_reasons_from_the_lineage(f):
    root = f.release.root
    pl.DataFrame({"company_id": ["A"], "reference_date": ["2023-06-30"], "variable": ["assets"], "value": [None], "status": ["unavailable"], "reasons": [["motivo_x", "motivo_y"]]},
                 schema_overrides={"value": pl.Float64}).write_parquet(root / FILES["lineage"])
    assert f._gap("A", "assets", "2023-06-30") == "motivo_x; motivo_y"


def parser():
    import argparse

    from marketdata.fundamentals import command

    built = argparse.ArgumentParser()
    command.add_arguments(built)
    return built, command


def test_the_query_command_prints_a_value(f, capsys, monkeypatch):
    built, command = parser()
    monkeypatch.setattr(command, "Fundamentals", lambda release: f)
    command.run(built.parse_args(["valor", "A", "assets", "--as-of", "2023-06-01"]))
    assert json.loads(capsys.readouterr().out)["value"] == 1100.0
    command.run(built.parse_args(["corte", "assets", "revenue_ttm / assets", "--referencia", "2023-03-31", "--saida", str(out := f.release.root / "corte.csv")]))
    assert pl.read_csv(out).height == 2


@pytest.mark.parametrize("arguments", [["origem", "A", "2023-03-31", "revenue_ttm", "--as-of", "2023-01-01"], ["ficha", "A", "--referencia", "2023-03-31"], ["valor", "A", "assets", "--max-idade", "9"], ["dicionario", "x", "--as-of", "2023-01-01"],
                                       ["valor", "A"], ["origem", "A", "revenue_ttm"]])
def test_a_flag_or_term_that_does_not_apply_is_refused(f, monkeypatch, arguments):
    built, command = parser()
    monkeypatch.setattr(command, "Fundamentals", lambda release: f)
    with pytest.raises(QueryError):
        command.run(built.parse_args(arguments))


def test_a_new_study_starts_with_a_declaration_to_fill_and_refuses_a_second_time(tmp_path):
    folder = study.new_study("teste", tmp_path)
    assert (folder / study.DECLARATION).exists() and "PREENCHER" in (folder / study.SPECIFICATION).read_text("utf8")
    with pytest.raises(QueryError, match="já existe"):
        study.new_study("teste", tmp_path)
    with pytest.raises(QueryError, match="preencha"):
        study.prepare(folder)


STUDY_CFG = {"grid": {"samples": {"desde_2012": "formacao_2011", "completa": None}, "dependent": {"retorno": "r_w", "bruto": "r", "capm": "c"}, "sets": {"ampliado": ["a_winsor", "b_winsor", "c_winsor"], "outro": ["a_winsor"]},
                      "variants": {"macrossetor_data": {"column": "setor", "sets": [], "samples": []}, "limiares": {"x": "y"}}, "complete_columns": {"outro": "complete_outro_v"}, "variants_set": "outro", "variants_bm": "bm", "w25": True},
             "analyses": {"main": {"amostra": "completa"}, "sets": [], "replicas": 999, "fe_bootstrap": True, "company_bootstrap": True, "vif_periods": {}}, "same_sample": {}}


def test_a_study_configuration_is_the_base_cut_to_what_the_family_uses():
    declaration = {"amostra": "desde_2012", "conjuntos": {"novo": {"base": "ampliado", "menos": ["c_winsor"], "mais": ["x_winsor"]}}, "familia": [{"hipotese": "H1", "conjunto": "novo", "modelo": "m", "variavel": "x_winsor"}]}
    cfg = study.study_configuration(declaration, STUDY_CFG)
    assert cfg["grid"]["sets"] == {"ampliado": ["a_winsor", "b_winsor", "c_winsor"], "novo": ["a_winsor", "b_winsor", "x_winsor"]}
    assert list(cfg["grid"]["samples"]) == ["desde_2012"] and list(cfg["grid"]["dependent"]) == ["retorno", "bruto"] and set(cfg["grid"]["variants"]) == {"limites_no_conjunto", "macrossetor_data"}
    assert cfg["stages"] == ["grade", "analises"] and "same_sample" not in cfg and cfg["analyses"]["multiple_testing"]["family"] == [{"conjunto": "novo", "modelo": "m", "variavel": "x_winsor"}]
    assert STUDY_CFG["grid"]["sets"]["ampliado"] == ["a_winsor", "b_winsor", "c_winsor"]


def test_a_family_on_an_unknown_set_is_refused():
    with pytest.raises(QueryError, match="desconhecidos"):
        study.study_configuration({"amostra": "desde_2012", "conjuntos": {}, "familia": [{"hipotese": "H1", "conjunto": "nao_existe", "modelo": "m", "variavel": "x"}]}, STUDY_CFG)


def audited_rows(tmp_path):
    path = tmp_path / "auditada.parquet"
    pl.DataFrame({"company_id": ["A", "A"], "formation_date": [datetime.datetime(2023, 3, 31), datetime.datetime(2023, 6, 30)], "reference_date": ["2022-12-31", "2023-03-31"], "assets": [100.0, 200.0],
                  "x_available_from": [datetime.datetime(2023, 2, 1), datetime.datetime(2023, 9, 1)]}).write_parquet(path)
    return path


def test_an_indicator_takes_the_treated_operand_and_the_latest_availability(f, tmp_path):
    pl.read_parquet(f.release.path("panel")).with_columns(pl.lit([], dtype=pl.List(pl.String)).alias("variables_mixed_scope")).write_parquet(f.release.path("panel"))
    rows = study.indicator_rows(f, Indicator("n", "revenue_ttm / assets"), audited_rows(tmp_path), {"assets": ["x_available_from"]}, pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String}))
    assert rows["known_from"].to_list()[1] == "2023-09-01" and rows["value"].to_list()[1] == pytest.approx(f.value("A", "revenue_ttm", reference="2023-03-31").value / 200)


def test_scope_equivalence_lifts_the_mixed_mark(f, tmp_path):
    panel = pl.read_parquet(f.release.path("panel")).with_columns(pl.when(pl.col("company_id") == "A").then(pl.lit(["assets"])).otherwise(pl.lit([], dtype=pl.List(pl.String))).alias("variables_mixed_scope"))
    panel.write_parquet(f.release.path("panel"))
    audited = audited_rows(tmp_path)
    none = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String})
    proven = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2022-12-31", "2023-03-31"], "variable": ["assets", "assets"]})
    assert study.indicator_rows(f, Indicator("n", "revenue_ttm / assets"), audited, {}, none)["mixed_scope"].all()
    assert not study.indicator_rows(f, Indicator("n", "revenue_ttm / assets"), audited, {}, proven)["mixed_scope"].any()


def test_a_restated_operand_does_not_enter_a_base_column(f, tmp_path):
    with pytest.raises(IndicatorError, match="primeiro divulgado"):
        study.indicator_rows(f, Indicator("n", "revenue_ttm_restated * 2"), audited_rows(tmp_path), {}, pl.DataFrame())


def family_folder(tmp_path, coef=1.0, p_bh=0.01, raw=1.0, p_raw=0.05, robust=1.0):
    folder = tmp_path / "estudo"
    (folder / "resultado/grade").mkdir(parents=True)
    (folder / "resultado/analises").mkdir(parents=True)
    (folder / study.DECLARATION).write_text(json.dumps({"amostra": "s", "familia": [{"hipotese": "H1", "conjunto": "c", "modelo": "m", "variavel": "v"}]}), encoding="utf8")
    (folder / study.SPECIFICATION).write_text("x", encoding="utf8")
    (folder / study.REGISTER).write_text(json.dumps({"declaracao_sha256": study.compute_file_sha256(folder / study.DECLARATION), "especificacao_sha256": study.compute_file_sha256(folder / study.SPECIFICATION)}), encoding="utf8")
    row = {"amostra": "s", "winsorizacao": "1_99", "conjunto": "c", "modelo": "m", "variavel": "v", "p_t": None}
    grid = [{**row, "variante": "base", "dependente": "bruto", "coef": raw, "p_duplo_t": p_raw}] + [{**row, "variante": v, "dependente": "retorno", "coef": robust, "p_duplo_t": 0.5} for v in study.DEFAULT_ROBUSTNESS]
    pd.DataFrame(grid).to_csv(folder / "resultado/grade/dentro_da_amostra.csv", index=False)
    pd.DataFrame([{"conjunto": "c", "modelo": "m", "variavel": "v", "coef": coef, "t_principal": 3, "p_principal_student": 0.01, "p_bh": p_bh, "p_holm": p_bh, "n": 10}]).to_csv(folder / "resultado/analises/tabela_principal.csv", index=False)
    (folder / "base").mkdir()
    pl.DataFrame({"x": [1]}).write_parquet(folder / "base/base_principal.parquet")
    (folder / study.CONFIG).write_text("{}", encoding="utf8")
    manifest = {"configuration_sha256": study.compute_text_sha256(folder / study.CONFIG), "base": {"qualquer/caminho": study.compute_file_sha256(folder / "base/base_principal.parquet")}}
    (folder / "resultado/manifest.json").write_text(json.dumps(manifest), encoding="utf8")
    return folder


@pytest.mark.parametrize("change,reading", [({}, "resultado"), ({"p_bh": 0.2}, "sensivel: bh"), ({"p_raw": 0.2}, "sensivel: bruta"), ({"raw": -1.0}, "sensivel: bruta"), ({"robust": -1.0}, "sensivel: robustez")])
def test_the_reading_rule_needs_all_three_conditions(tmp_path, change, reading):
    assert study.read_family(family_folder(tmp_path, **change))["leitura"].item() == reading


def test_a_declaration_changed_after_preparing_cannot_be_read(tmp_path):
    folder = family_folder(tmp_path)
    (folder / study.SPECIFICATION).write_text("hipótese trocada depois do resultado", encoding="utf8")
    with pytest.raises(QueryError, match="mudou depois"):
        study.read_family(folder)


def test_a_result_of_another_preparation_cannot_be_read(tmp_path):
    folder = family_folder(tmp_path)
    pl.DataFrame({"x": [2]}).write_parquet(folder / "base/base_principal.parquet")
    with pytest.raises(QueryError, match="estime de novo"):
        study.read_family(folder)


def test_a_menos_outside_its_base_and_a_market_hypothesis_without_robustness_are_refused():
    cfg = {**STUDY_CFG, "grid": {**STUDY_CFG["grid"], "sets": {**STUDY_CFG["grid"]["sets"], "mercado": ["a_winsor", "m_winsor"]}}}
    typo = {"amostra": "desde_2012", "conjuntos": {"novo": {"base": "ampliado", "menos": ["c"], "mais": ["x_winsor"]}}, "familia": [{"hipotese": "H1", "conjunto": "novo", "modelo": "m", "variavel": "x_winsor"}]}
    with pytest.raises(QueryError, match="menos fora do conjunto"):
        study.study_configuration(typo, cfg)
    market = {"amostra": "desde_2012", "conjuntos": {"m2": {"base": "mercado", "mais": ["x_winsor"]}}, "familia": [{"hipotese": "H1", "conjunto": "m2", "modelo": "m", "variavel": "x_winsor"}]}
    with pytest.raises(QueryError, match="especificação anterior"):
        study.study_configuration(market, cfg)
    market["familia"][0]["robustez"] = [{"variante": "base", "conjunto": "outro", "variavel": "a_winsor"}]
    assert "m2" in study.study_configuration(market, cfg)["grid"]["sets"]


def test_catalog_operands_are_accounting_cells_of_the_panel():
    classes = dict(pl.read_csv("versionado/audits/instrumento_20261031/colunas_v17.csv").iter_rows())
    for name, indicator in REGISTRY_ENTRIES.items():
        assert indicator.definition and indicator.unit and indicator.group, name
        assert {classes.get(o) for o in indicator.operands} == {"contabil"}, name
        assert name not in classes


def test_the_catalog_needs_no_run_and_no_new_column(f):
    assert "ebitda_approx_ttm" in f.indicators and f.search_dictionary("dividas accruals", limit=None).total >= 0
    found = f.search_dictionary("conversao caixa").data
    assert found.filter(pl.col("variable") == "cash_conversion")["classe"].item() == "indicador"


def formation_release(f, tmp_path, rows):
    path = tmp_path / "formacao.parquet"
    pl.DataFrame(rows).with_columns(pl.col("formation_date").str.to_datetime()).write_parquet(path)
    return Fundamentals(Release(f.release.name, f.release.root, {**f.release.files, "formation_rows": str(path)}))


MULTIPLE_ROWS = {"company_id": ["A", "B"], "formation_date": ["2023-06-30", "2023-06-30"], "reference_date": ["2023-03-31", "2023-03-31"], "market_value": [1000.0, 500.0], "capitalizacao_corrigida": [False, False],
                 "equity_controlling": [100.0, -5.0], "net_income_owners_ttm": [50.0, -1.0], "net_debt_identified": [200.0, 10.0], "ebit_ttm": [60.0, -2.0], "dda_dva_ttm": [40.0, 1.0]}


def test_multiples_use_the_date_and_a_negative_base_gives_null(f, tmp_path):
    rows = formation_release(f, tmp_path, MULTIPLE_ROWS).multiples("2023-06-30").data.sort("company_id")
    assert rows.row(0, named=True)["pl"] == 20 and rows.row(0, named=True)["pvp"] == 10 and rows.row(0, named=True)["ev_ebitda"] == 12
    assert rows.row(1, named=True)["pl"] is None and rows.row(1, named=True)["pvp"] is None and rows.row(1, named=True)["ev_ebitda"] is None


def test_a_multiple_waits_for_a_cell_known_later(f, tmp_path):
    g = formation_release(f, tmp_path, MULTIPLE_ROWS)
    g._knowledge = pl.DataFrame({"company_id": ["A"], "reference_date": ["2023-03-31"], "variable": ["net_income_owners_ttm"], "known_from": ["2023-09-01"]})
    row = g.multiples("2023-06-30").data.filter(pl.col("company_id") == "A").row(0, named=True)
    assert row["pl"] is None and row["pvp"] == 10


def test_multiples_refuse_a_date_with_no_formation(f, tmp_path):
    with pytest.raises(QueryError, match="formação"):
        formation_release(f, tmp_path, MULTIPLE_ROWS).multiples("2023-06-29")
    with pytest.raises(QueryError, match="não tem linhas"):
        f.multiples("2023-06-30")
    with pytest.raises(QueryError):
        f.multiples(None)


def result_folder(path, coefs):
    (path / "grade").mkdir(parents=True)
    rows = [{**study.RESULT_FILTER, "conjunto": "c", "modelo": "m", "variavel": v, "coef": c, "n": 10} for v, c in coefs.items()]
    pd.DataFrame(rows).to_csv(path / "grade/dentro_da_amostra.csv", index=False)
    return path


def test_comparing_results_separates_data_from_specification(tmp_path):
    old, middle, new = (result_folder(tmp_path / n, c) for n, c in (("a", {"x": 1.0, "so_antigo": 9.0}), ("b", {"x": 1.5}), ("c", {"x": 3.5, "so_novo": 2.0})))
    table = study.compare_results(old, middle, new)
    assert table["variavel"].to_list() == ["x"] and table["passo_1"].item() == 0.5 and table["passo_2"].item() == 2.0
    with pytest.raises(QueryError, match="duas ou três"):
        study.compare_results(old)


def test_comparing_results_refuses_a_filter_that_leaves_nothing(tmp_path):
    old, new = (result_folder(tmp_path / n, {"x": c}) for n, c in (("a", 1.0), ("b", 2.0)))
    for folder in (old, new):
        grid = pd.read_csv(folder / "grade/dentro_da_amostra.csv").assign(amostra="completa")
        grid.to_csv(folder / "grade/dentro_da_amostra.csv", index=False)
    with pytest.raises(QueryError, match="completa"):
        study.compare_results(old, new)
    assert study.compare_results(old, new, sample="completa")["passo_1"].item() == 1.0
    other = result_folder(tmp_path / "c", {"y": 3.0})
    grid = pd.read_csv(other / "grade/dentro_da_amostra.csv").assign(amostra="completa")
    grid.to_csv(other / "grade/dentro_da_amostra.csv", index=False)
    with pytest.raises(QueryError, match="nenhum modelo em comum"):
        study.compare_results(old, other, sample="completa")


def test_a_flag_of_the_base_voids_the_study_indicator_as_in_the_base(f, tmp_path):
    pl.read_parquet(f.release.path("panel")).with_columns(pl.lit([], dtype=pl.List(pl.String)).alias("variables_mixed_scope")).write_parquet(f.release.path("panel"))
    audited = audited_rows(tmp_path)
    pl.read_parquet(audited).with_columns(pl.Series("irregular", [False, True])).write_parquet(audited)
    none = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String})
    rows = study.indicator_rows(f, Indicator("n", "revenue_ttm / assets"), audited, {}, none, {"assets": ["irregular"]})
    assert rows["inconsistent"].to_list() == [False, True]
    frame = rows.select(*study.ROW).with_columns(pl.col("formation_date").alias(study.SIGNAL)).to_pandas()
    added = study.add_indicator(frame, "n", rows.to_pandas())
    assert added["n_components_consistent"].to_list() == [True, False] and "inconsistent" not in added
    with pytest.raises(IndicatorError, match="ausentes"):
        study.indicator_rows(f, Indicator("n", "revenue_ttm / assets"), audited, {}, none, {"assets": ["nao_existe"]})


def test_the_catalog_matches_its_publication_record(tmp_path):
    from marketdata.fundamentals import catalog, derived

    derived.check_published(REGISTRY_ENTRIES, catalog.PUBLISHED)
    record = json.loads(catalog.PUBLISHED.read_text("utf8"))
    path = tmp_path / "registro.json"
    one = {"debt_assets": REGISTRY_ENTRIES["debt_assets"]}
    path.write_text(json.dumps({"debt_assets": record["debt_assets"]}), encoding="utf8")
    derived.check_published(one, path)
    changed = Indicator("debt_assets", "gross_debt_with_leases / pos(assets)", "x", "razão")
    with pytest.raises(IndicatorError, match="suba a versão"):
        derived.check_published({"debt_assets": changed}, path)
    raised = Indicator("debt_assets", "gross_debt_with_leases / pos(assets)", "x", "razão", version=2)
    with pytest.raises(IndicatorError, match="registre a nova"):
        derived.check_published({"debt_assets": raised}, path)
    path.write_text(json.dumps({"debt_assets": record["debt_assets"] + [{"versao": 2, "expressao": raised.expression, "unidade": "razão"}]}), encoding="utf8")
    derived.check_published({"debt_assets": raised}, path)
    with pytest.raises(IndicatorError, match="fora do catálogo"):
        derived.check_published({}, path)
    with pytest.raises(IndicatorError, match="novo"):
        derived.check_published({**one, "outro": Indicator("outro", "assets")}, tmp_path / "registro.json")
