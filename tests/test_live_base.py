"""The trail layers of the live base (marketdata/live/base.py) on small frames, and a live base published over the previous release (release.with_base). The reproduction of v17 by
the same functions is versionado/audits/bloco8_20261126/base/controle_camadas.py."""
import json
from datetime import date

import polars as pl
import pytest

from marketdata.fundamentals.release import ANCHOR, ANCHORS, open_release
from marketdata.live import base, release, update
from marketdata.live.symbols import MARKET
from marketdata.utils.files import compute_file_sha256


def _trail(path, rows):
    defaults = {"value": 1.0, "result_available_from": "2020-05-01", "result_known_at_observation_cutoff": True, "accepted_series_source_scopes": ["consolidated"], "unit": "BRL",
                "consolidated": True, "source_consolidated": True, "component_documents": ["D1"], "calculation_route": "direct", "reasons": [], "calculation_warnings": [], "calculation_json": "{}"}
    pl.DataFrame([defaults | r for r in rows]).write_parquet(path)
    return path


def test_the_lineage_is_the_trail_of_the_feature_variables_in_the_v17_columns(tmp_path):
    trail = _trail(tmp_path / "trilha.parquet", [{"company_id": "B", "reference_date": "2020-03-31", "variable": "assets"},
                                                 {"company_id": "A", "reference_date": "2020-03-31", "variable": "assets"},
                                                 {"company_id": "A", "reference_date": "2020-03-31", "variable": "ebit_ttm"}])
    out = base.lineage(trail, ["assets"])
    assert out.columns == list(base.LINEAGE_SCHEMA) and out["company_id"].to_list() == ["A", "B"] and set(out["variable"]) == {"assets"}
    with pytest.raises(ValueError, match="sem linhagem"):
        base.lineage(trail, ["assets", "cash"])
    cfg = {"features": [{"name": "x", "source": "assets", "transform": "log"}], "sensitivity_scenarios": [["s", {"features": [{"name": "y", "source": "cash", "transform": "log"}]}]],
           "market_columns": {"market_value": "market_value_date"}}
    assert base.lineage_variables(cfg) == ["assets", "cash"]


def test_a_cited_document_with_a_later_version_filed_by_the_formation_is_a_known_revision(tmp_path):
    documents = tmp_path / "documentos.parquet"
    pl.DataFrame({"document_key": ["A|ITR|2020-03-31|1|10", "A|ITR|2020-03-31|2|11", "A|ITR|2020-06-30|1|12", "A|ITR|2020-06-30|2|13"], "company_id": ["A"] * 4,
                  "document_type": ["ITR"] * 4, "reference_date": ["2020-03-31", "2020-03-31", "2020-06-30", "2020-06-30"], "filing_version": [1, 2, 1, 2],
                  "filing_date": ["2020-05-10", "2020-06-01", "2020-08-10", "2020-10-15"]}).write_parquet(documents)
    formation = tmp_path / "formacao.parquet"
    pl.DataFrame({"company_id": ["A", "A"], "formation_date": [date(2020, 6, 30), date(2020, 9, 30)], "reference_date": ["2020-03-31", "2020-06-30"]}).write_parquet(formation)
    lineage = pl.DataFrame({"company_id": ["A", "A", "A"], "reference_date": ["2020-03-31", "2020-03-31", "2020-06-30"], "variable": ["roa_ttm", "assets_average", "roa_ttm"],
                            "component_documents": [["A|ITR|2020-03-31|1|10"], ["A|ITR|2020-03-31|1|10", "A|ITR|2020-03-31|2|11"], ["A|ITR|2020-06-30|1|12"]]})
    hits = base.known_revisions(formation, lineage, documents)
    # roa of 2020-06-30 cites version 1, version 2 was filed on 2020-06-01; assets_average cites both (a check); the 2T version 2 came after the 30/09 formation
    assert hits.select("formation_date", "variable", "documento_usado", "versao_conhecida_na_formacao").rows() == [("2020-06-30", "roa_ttm", "A|ITR|2020-03-31|1|10", "A|ITR|2020-03-31|2|11")]


def test_the_ttm_conflict_is_an_accepted_quarters_sum_whose_comparison_found_a_conflict(tmp_path):
    conflict = {"calculation_route": base.TTM_ROUTE, "calculation_warnings": [base.TTM_WARNING], "calculation_json": '{"x": {"comparison": "conflict"}}'}
    trail = _trail(tmp_path / "t.parquet", [{"company_id": "A", "reference_date": "2020-03-31", "variable": "revenue_ttm", **conflict},
                                            {"company_id": "B", "reference_date": "2020-03-31", "variable": "revenue_ttm", **conflict, "calculation_json": '{"comparison": "equal"}'},
                                            {"company_id": "C", "reference_date": "2020-03-31", "variable": "assets", **conflict}])
    assert base.ttm_conflicts(trail).rows() == [("A", "2020-03-31", "revenue_ttm")]


def test_the_scope_tolerance_is_half_a_percent_or_four_units_of_the_document_scale():
    assert base._equal(1000.0, 1004.0, "UNIDADE") and not base._equal(1000.0, 1006.0, "UNIDADE")
    assert base._equal(1_000_000.0, 1_004_000.0, "MIL") and base._equal(1_000_000.0, 1_004_900.0, "UNIDADE") and not base._equal(1_000_000.0, 1_006_000.0, "UNIDADE")


def _flag_sources(tmp_path, live=False):
    write = lambda name, frame: (frame.write_csv(tmp_path / name), tmp_path / name)[1]
    fixed = write("fixas.csv", pl.DataFrame({"company_id": ["A"], "formation_date": ["2020-06-30"], "janela_apos_cancelamento_registro": ["false"],
                                             "capitalizacao_direitos_economicos": ["false"], "capitalizacao_corrigida": ["false"]}))
    units = write("unit.csv", pl.DataFrame({"company_id": ["A"], "ano_mes": ["2020-06"], "tipo": ["classes_pela_unit"], "q_ON": ["1"], "q_PN": ["2"]}))
    v15 = write("v15.csv", pl.DataFrame({"company_id": ["B"], "ano_mes": ["2020-06"], "tipo": ["quantidade_documental_fora_do_ff3"]}))
    v153 = write("v153.csv", pl.DataFrame({"company_id": ["B"], "ano_mes": ["2020-09"], "tipo": ["escala_potencia_10"]}))
    v17 = write("v17.csv", pl.DataFrame({"company_id": ["A"], "formation_date": ["2020-09-30"]}))
    levels = write("niveis.csv", pl.DataFrame({"company_id": ["B"], "reference_date": ["2020-03-31"], "nivel": ["1"]}))
    successions = write("sucessoes.csv", pl.DataFrame({"company_id": ["B", "A"], "predecessor_company_id": ["Z", ""]}))
    extra = {}
    if live:
        anchor = tmp_path / "ancora.parquet"
        pl.DataFrame({"company_id": ["A", "A", "B"], "formation_date": [date(2020, 6, 30), date(2020, 9, 30), date(2020, 6, 30)]}).write_parquet(anchor)
        extra = {"live_capitalization": (write("viva.csv", pl.DataFrame({"company_id": ["B"], "ano_mes": ["2020-09"]})),), "anchor": anchor}
    return base.FlagSources(fixed=fixed, units=units, capitalization_v15=v15, capitalization_v15_3=v153, capitalization_v17=v17, cfo_levels=levels, successions=successions, **extra)


def _flag_formation(tmp_path):
    formation = tmp_path / "formacao.parquet"
    pl.DataFrame({"company_id": ["A", "A", "B", "B"], "formation_date": [date(2020, 6, 30), date(2020, 9, 30), date(2020, 6, 30), date(2020, 9, 30)],
                  "reference_date": ["2020-03-31", "2020-06-30", "2020-03-31", "2020-06-30"], "occurrence_start": ["2019-01-02", "2019-01-02", "2020-01-02", "2020-01-02"],
                  "selection_tier": ["main", "main", "fallback", "fallback"], "market_value_date": ["2020-06-30", "2020-09-30", "2020-06-30", "2020-09-30"],
                  "beta_months_predecessor": [0, 0, 12, 0], "beta_months_previous_selection": [0, 0, 0, 0]}).write_parquet(formation)
    trail = _trail(tmp_path / "trilha.parquet", [{"company_id": "A", "reference_date": "2020-06-30", "variable": "assets_average", "calculation_warnings": ["prior_year_balance_individual_scope"]}])
    return formation, trail


def test_the_marks_recompute_the_rules_on_every_row_and_the_curated_tables_only_on_their_keys(tmp_path):
    formation, trail = _flag_formation(tmp_path)
    revisions = pl.DataFrame({"company_id": ["B"], "formation_date": ["2020-09-30"]})
    marks, report = base.row_flags(formation, trail, revisions, _flag_sources(tmp_path), conflicts=pl.DataFrame({"company_id": ["A"], "reference_date": ["2020-03-31"], "variable": ["ebit_ttm"]}))
    true = {c: marks.filter(pl.col(c) == "true").select(base.FK).rows() for c in marks.columns if c not in base.FK}
    assert true["liquidez_flexivel"] == [("B", "2020-06-30"), ("B", "2020-09-30")] and true["historico_menor_que_um_ano"] == [("B", "2020-06-30"), ("B", "2020-09-30")]
    assert true["ativo_anterior_individual"] == [("A", "2020-09-30")]  # the warning of the statement of 2020-06-30
    assert true["capitalizacao_unit"] == [("A", "2020-06-30")] and true["capitalizacao_unit_alupar"] == []
    assert true["capitalizacao_quantidade_documental"] == [("B", "2020-06-30")] and true["capitalizacao_corrigida"] == [("B", "2020-09-30")]
    assert true["revisao_conhecida_nao_usada"] == [("B", "2020-09-30")] and true["formacao_2011"] == []
    assert true["cfo_ponte_substituida"] == [("B", "2020-06-30")] and true["ttm_rotas_divergentes"] == [("A", "2020-06-30")] and true["capitalizacao_v17_corrigida"] == [("A", "2020-09-30")]
    assert true["sucessao_v17"] == [("B", "2020-06-30")] and report["sucessores"] == ["B"]  # a successor's row with predecessor beta months
    assert not set(base.LIVE_MARKS) & set(marks.columns)
    with pytest.raises(ValueError, match="fora da tabela"):
        base.row_flags(formation, trail, pl.DataFrame({"company_id": ["C"], "formation_date": ["2020-06-30"]}), _flag_sources(tmp_path), conflicts=pl.DataFrame(
            schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String}))


def test_the_live_marks_flag_the_live_capitalization_and_the_keys_the_curated_layers_never_examined(tmp_path):
    formation, trail = _flag_formation(tmp_path)
    marks, report = base.row_flags(formation, trail, pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.String}), _flag_sources(tmp_path, live=True),
                                   conflicts=pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String}))
    assert marks.columns[-2:] == base.LIVE_MARKS
    assert marks.filter(pl.col("curadoria_pendente") == "true").select(base.FK).rows() == [("B", "2020-09-30")]
    assert marks.filter(pl.col("capitalizacao_viva_corrigida") == "true").select(base.FK).rows() == [("B", "2020-09-30")]
    assert report["capitalizacao_viva_sem_linha"] == []


def _live_release(root, label):
    folder = root / "data/live" / label
    folder.mkdir(parents=True)
    pl.DataFrame({"company_id": ["A"]}).write_parquet(folder / "painel_fundamentos.parquet")
    files = {key: f"data/live/{label}/painel_fundamentos.parquet" for key in [*ANCHORS[ANCHOR], "gap_cells", "documents"] if key not in MARKET and key != "formation_rows"}
    market = {key: ANCHORS[ANCHOR][key] for key in MARKET}
    receipt = {"nome": label, "anterior": ANCHOR, "rodada": "C:/motor_execucoes/vivo_x", "arquivos": {k: "painel_fundamentos.parquet" for k in files}, "mercado": market,
               "mercado_de": "data/research/simbolos", "sha256": {"painel_fundamentos.parquet": compute_file_sha256(folder / "painel_fundamentos.parquet")}, "files": files | market}
    (folder / "release.json").write_text(json.dumps(receipt), encoding="utf8")
    (root / "data/live/catalogo_live.json").write_text(json.dumps({"latest": label, "releases": {label: files | market}, "versoes": {label: {"numero": "2.0", "x": 2, "y": 0, "completa": False, "anterior": "v17", "metodo": {}}}}), encoding="utf8")
    return folder


def test_a_live_base_copies_the_previous_release_and_adds_its_audited_rows_as_formation_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    _live_release(tmp_path, "bloco8_1")
    folder = tmp_path / "data/live/bases/viva_20261125"
    folder.mkdir(parents=True)
    with pytest.raises(release.PublishError, match="base sem"):
        release.build_with_base("bloco8_2", folder, "latest", tmp_path)
    for name in release.BASE_CHECKED:
        (folder / name).write_text(json.dumps({"inputs": {}, "winsorization": [0.01, 0.99]}) if name.endswith(".json") else name, encoding="utf8")
    receipt = release.build_with_base("bloco8_2", folder, "latest", tmp_path)
    # the first base on a panel-only release completes its version: the panel already raised X over v17
    assert receipt["versao"]["numero"] == "2.0" and receipt["versao"]["completa"] and receipt["versao"]["tag"] == "base-2.0"
    staging = tmp_path / "motor/vivo_bloco8_2/publicacao/release"
    opened = open_release(str(staging), tmp_path)
    assert opened.files["formation_rows"] == "data/live/bases/viva_20261125/observacoes_auditadas.parquet" and opened.files["instruments"] == ANCHORS[ANCHOR]["instruments"]
    assert receipt["anterior"] == "bloco8_1" and receipt["painel_de"] == "bloco8_1" and receipt["mercado_de"] == "data/research/simbolos"
    assert receipt["base"]["sha256"]["base_principal.parquet"] == compute_file_sha256(folder / "base_principal.parquet")
    outside = tmp_path.parent / "fora_do_projeto"
    with pytest.raises(release.PublishError, match="dentro do projeto"):
        release.build_with_base("bloco8_3", outside, "latest", tmp_path)


def test_a_new_market_does_not_inherit_the_base_of_the_previous_release(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    folder = _live_release(tmp_path, "bloco8_2")
    receipt = json.loads((folder / "release.json").read_text("utf8")) | {"base": {"arquivos": {"formation_rows": "data/live/bases/x/observacoes_auditadas.parquet"}}}
    (folder / "release.json").write_text(json.dumps(receipt), encoding="utf8")
    market = tmp_path / "data/research/simbolos_novos"
    market.mkdir(parents=True)
    from marketdata.live.symbols import write_market
    for key in MARKET:
        (market / f"{key}.csv").write_text(f"{key}\n1\n", encoding="utf8")
    write_market(tmp_path, market, {key: market / f"{key}.csv" for key in MARKET})
    out = release.build_with_market("bloco8_3", market, "latest", tmp_path)
    assert "base" not in out and "formation_rows" not in open_release(str(tmp_path / "motor/vivo_bloco8_3/publicacao/release"), tmp_path).files
    # a new market is data (Y), but the market code of the previous release is not known here: X, and no base until the next release
    assert out["versao"]["numero"] == "3.0" and not out["versao"]["completa"] and out["versao"]["motivo"] == ["codigo_do_mercado: desconhecida"]


def test_no_exit_left_without_a_return_gives_no_rows():
    """Quando toda saída da bolsa tem o retorno documentado (B1), não sobra companhia candidata; a tabela sai vazia, sem parar o preparo."""
    import pandas as pd
    from marketdata.services import quality_flags as qf

    state = pd.DataFrame({"company_id": ["A", "A"], "formation_date": ["2021-03-31", "2021-06-30"], "included_main": [True, True], "accounting_usable": True,
                          "security_eligible": True, "return_observed": True, "primary_exclusion": ["", ""]})
    audit = pd.DataFrame({"company_id": ["A", "A"], "signal_date": ["2021-03-31", "2021-06-30"]})
    assert qf.delisting_rows(state, audit).empty


def test_a_window_whose_horizon_has_not_matured_is_never_a_delisting():
    import pandas as pd
    from marketdata.services.quality_flags import delisting_rows
    days = pd.to_datetime(["2026-03-31", "2026-06-30", "2026-09-30"])
    state = pd.DataFrame({"company_id": ["A"] * 3 + ["B"] * 3, "formation_date": list(days) * 2, "included_main": [True, False, False, True, True, False],
                          "accounting_usable": True, "security_eligible": True, "return_observed": [True, False, False, True, True, False],
                          "primary_exclusion": ["included", "instrument_or_return_unavailable", "instrument_or_return_unavailable", "included", "included",
                                                "instrument_or_return_unavailable"]})
    audit = pd.DataFrame({"company_id": ["A"] * 3 + ["B"] * 3, "signal_date": list(days) * 2,
                          "horizon_state": ["observed_window", "missing_within_coverage_or_unresolved", "horizon_not_matured",
                                            "observed_window", "observed_window", "horizon_not_matured"]})
    rows = delisting_rows(state, audit)
    # A stopped trading in the 30/06 window: a delisting; B's only candidate is the 30/09 window, whose return has not come yet
    assert list(zip(rows.company_id, rows.signal_date.dt.strftime("%Y-%m-%d"))) == [("A", "2026-06-30")]
    assert len(delisting_rows(state, audit.drop(columns="horizon_state"))) == 2  # without the horizon, the rule of v17


def test_a_window_with_prices_at_both_ends_and_a_broken_adjustment_is_not_a_delisting():
    import pandas as pd
    from marketdata.services.quality_flags import delisting_rows
    days = pd.to_datetime(["2024-03-31", "2024-06-30", "2024-09-30"])
    companies = [c for c in "ABC" for _ in days]
    state = pd.DataFrame({"company_id": companies, "formation_date": list(days) * 3, "included_main": [True, False, False] * 3, "accounting_usable": True,
                          "security_eligible": [True] * 5 + [False] + [True] * 3, "return_observed": [True, False, False] * 3,
                          "primary_exclusion": ["included"] + ["instrument_or_return_unavailable"] * 2 + ["included"] + ["instrument_or_return_unavailable"] * 2
                          + ["included"] + ["instrument_or_return_unavailable"] * 2})
    broken, gone = "adjustment_break_in_window", "adjusted_close_missing_at_endpoint"
    audit = pd.DataFrame({"company_id": companies, "signal_date": list(days) * 3,
                          "return_status_3m": ["observed", broken, gone, "observed", broken, None, "observed", gone, gone]})
    rows = lambda *h: [(c, str(d)[:10]) for c, d in zip(*(delisting_rows(state, audit, *h)[k] for k in ("company_id", "signal_date")))]
    # A broke in one window and left in the next; B only broke and kept trading; C left
    assert rows(3) == [("A", "2024-09-30"), ("C", "2024-06-30")]
    assert rows() == [("A", "2024-06-30"), ("B", "2024-06-30"), ("C", "2024-06-30")]  # without the option, the rule of v17


def test_a_comparative_presented_away_from_the_prior_year_report_marks_a_mixed_perimeter_ttm(tmp_path):
    v = lambda c, r, name, value: {"company_id": c, "reference_date": r, "variable": name, "value": value}
    trail = _trail(tmp_path / "t.parquet", [
        v("A", "2020-06-30", "revenue_ytd_same_doc", 100.0), v("A", "2021-06-30", "revenue_ytd_same_doc_prior_year", 60.0),  # spin-off: 40% away
        v("A", "2020-06-30", "net_income_total_ytd_same_doc", 10.0), v("A", "2021-06-30", "net_income_total_ytd_same_doc_prior_year", 10.0),
        v("B", "2020-06-30", "cfo_ytd_same_doc", 100.0), v("B", "2021-06-30", "cfo_ytd_same_doc_prior_year", 104.0),  # within 5%
        v("C", "2020-03-31", "cfo_ytd_same_doc", 0.0), v("C", "2021-03-31", "cfo_ytd_same_doc_prior_year", 3.0),  # against a zero original
        v("D", "2019-12-31", "revenue_ytd_same_doc", 100.0), v("D", "2020-12-31", "revenue_ytd_same_doc_prior_year", 50.0),  # December: one annual document
        v("E", "2020-06-30", "revenue_ytd_same_doc", 100.0), v("E", "2021-06-30", "revenue_ytd_same_doc_prior_year", None),
        v("F", "2021-06-30", "revenue_ytd_same_doc_prior_year", 50.0)])  # no prior-year statement
    mixed = base.mixed_perimeter(trail)
    assert mixed.select("company_id", "reference_date", "variable").rows() == [("A", "2021-06-30", "revenue_ttm"), ("C", "2021-03-31", "cfo_ttm")]
    assert mixed["dif_rel"].to_list() == [0.4, 1.0] and mixed["anterior"].to_list() == ["2020-06-30", "2020-03-31"]


def test_a_dfp_closing_outside_december_marks_the_rows_of_its_twelve_months_once_filed(tmp_path):
    documents = tmp_path / "documentos.parquet"
    pl.DataFrame({"company_id": ["A", "A", "B"], "document_type": ["DFP", "DFP", "DFP"], "reference_date": ["2020-03-31", "2020-12-31", "2020-12-31"],
                  "filing_date": ["2020-06-15", "2021-03-20", "2021-03-20"]}).write_parquet(documents)
    formation = tmp_path / "formacao.parquet"
    pl.DataFrame({"company_id": ["A", "A", "A", "A", "B"], "formation_date": [date(2020, 6, 30), date(2020, 6, 30), date(2020, 9, 30), date(2021, 6, 30), date(2020, 6, 30)],
                  "reference_date": ["2020-03-31", "2019-12-31", "2020-06-30", "2021-03-31", "2020-03-31"]}).write_parquet(formation)
    # the March DFP was filed on 15/06 and covers the statements up to twelve months after it; 2021-03-31 is one year later; B closes in December
    assert base.noncalendar_fiscal_year(formation, documents).rows() == [("A", "2020-06-30"), ("A", "2020-09-30")]


def test_the_plan_marks_come_only_with_the_documents_of_the_release(tmp_path):
    formation, trail = _flag_formation(tmp_path)
    _trail(trail, [{"company_id": "B", "reference_date": "2019-06-30", "variable": "revenue_ytd_same_doc", "value": 100.0},
                   {"company_id": "B", "reference_date": "2020-06-30", "variable": "revenue_ytd_same_doc_prior_year", "value": 50.0}])
    documents = tmp_path / "documentos.parquet"
    pl.DataFrame({"company_id": ["A"], "document_type": ["DFP"], "reference_date": ["2020-03-31"], "filing_date": ["2020-06-01"]}).write_parquet(documents)
    empty = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String})
    none = pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.String})
    marks, _ = base.row_flags(formation, trail, none, _flag_sources(tmp_path), conflicts=empty)
    assert not set(base.PLAN_MARKS) & set(marks.columns)
    sources = base.FlagSources(**{**_flag_sources(tmp_path).__dict__, "documents": documents})
    marks, report = base.row_flags(formation, trail, none, sources, conflicts=empty)
    assert marks.filter(pl.col("ttm_perimetro_misto") == "true").select(base.FK).rows() == [("B", "2020-09-30")] and report["ttm_perimetro_misto_celulas"] == 1
    assert marks.filter(pl.col("exercicio_nao_civil") == "true").select(base.FK).rows() == [("A", "2020-06-30"), ("A", "2020-09-30")]


def test_a_ttm_that_held_a_revenue_presentation_break_is_marked_with_or_without_a_value(tmp_path):
    trail = _trail(tmp_path / "t.parquet", [
        {"company_id": "A", "reference_date": "2025-03-31", "variable": "revenue_ttm", "calculation_warnings": [base.BREAK_CAUSE]},  # accumulated route
        {"company_id": "B", "reference_date": "2025-03-31", "variable": "revenue_ttm", "value": None, "reasons": [base.BREAK_CAUSE]},  # empty with its cause
        {"company_id": "C", "reference_date": "2025-03-31", "variable": "revenue_ttm"},
        {"company_id": "D", "reference_date": "2025-03-31", "variable": "assets", "reasons": [base.BREAK_CAUSE]}])
    assert sorted(base.presentation_break(trail).rows()) == [("A", "2025-03-31", "revenue_ttm"), ("B", "2025-03-31", "revenue_ttm")]


def test_debt_without_leases_rewrites_every_debt_feature_of_the_v17_configuration():
    import json
    from pathlib import Path

    from marketdata.live.base import debt_without_leases, lineage_variables

    cfg = json.loads(Path("examples/prepare_didactic_panel_v17.json").read_text("utf8"))
    out = debt_without_leases(cfg)
    debt = [f for f in out["features"] + [f for _, p in out["sensitivity_scenarios"] for f in p.get("features", [])] if f["name"] == "debt_assets_pct"]
    assert len(debt) == 5 and {f["source"] for f in debt} == {"gross_debt_without_leases"}
    assert all("gross_debt_without_leases" in f["component_units"] and "financial_debt_identified" not in f["component_units"] for f in debt)
    assert "gross_debt_without_leases" in lineage_variables(out) and "financial_debt_identified" not in lineage_variables(out)
    assert cfg["features"][5]["source"] == "financial_debt_identified"  # the input is not changed
    with pytest.raises(ValueError):
        debt_without_leases(out)
