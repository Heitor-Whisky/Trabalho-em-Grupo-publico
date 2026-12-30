"""Rule releases: the rule file, the rewrite gate with rules, and the check that holds every other company to the rules' columns and variables."""
import json
from fnmatch import fnmatchcase
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import release, rules, tables, update

RULE = {"id": "ebitda_dfc", "data": "2026-11-29", "descricao": "D&A da DFC pela soma das folhas", "decisao": "pesquisador, cartão de 29/11/2026",
        "documentos": ["LEIA_ME.md"], "variaveis": ["dda_*", "ebitda*"], "colunas": ["*ebitda*", "dda_*"]}


def _rule(tmp_path, name="regra.json", **changes):
    (tmp_path / "LEIA_ME.md").write_text("prova", encoding="utf8")
    (tmp_path / name).write_text(json.dumps({**RULE, **changes}), encoding="utf8")
    return tmp_path / name


def test_a_rule_file_says_what_it_changes_and_why(tmp_path):
    loaded = rules.load([_rule(tmp_path)], tmp_path)
    assert loaded[0]["id"] == "ebitda_dfc" and len(loaded[0]["sha256"]) == 64
    assert rules.rule_of("ebitda_estimated_ttm", loaded, "variaveis") == "ebitda_dfc"
    assert rules.rule_of("net_debt_ebitda", loaded, "variaveis") is None
    assert rules.rule_of("net_debt_ebitda", loaded, "colunas") == "ebitda_dfc"
    assert rules.load(None, tmp_path) == []


@pytest.mark.parametrize("changes, message", [
    ({"decisao": ""}, "faltam"),
    ({"companhias": ["001"]}, "todas as companhias"),
    ({"data": "29/11/2026"}, "AAAA-MM-DD"),
    ({"documentos": ["nao_existe.md"]}, "ausentes"),
    ({"colunas": "ebitda*"}, "lista"),
])
def test_a_rule_file_without_its_proof_or_naming_companies_is_refused(tmp_path, changes, message):
    with pytest.raises(rules.RuleError, match=message):
        rules.load([_rule(tmp_path, **changes)], tmp_path)


def test_a_rule_id_cannot_repeat(tmp_path):
    with pytest.raises(rules.RuleError, match="repetida"):
        rules.load([_rule(tmp_path), _rule(tmp_path, "outra.json")], tmp_path)


def test_the_rewrite_gate_counts_under_a_rule_the_cells_it_covers_and_fails_on_the_others(tmp_path):
    old = pl.DataFrame({"company_id": ["A", "A", "B"], "reference_date": ["2026-03-31"] * 3, "variable": ["ebitda_ttm", "revenue_ttm", "dda_income_ttm"],
                        "value": [1.0, 2.0, 3.0], "result_available_from": [None, None, None]}, schema_overrides={"result_available_from": pl.String})
    old.write_parquet(tmp_path / "old.parquet")
    pl.DataFrame({"filing_date": ["2026-08-10"]}).write_parquet(tmp_path / "docs.parquet")
    old.with_columns(pl.col("value") + 1).write_parquet(tmp_path / "new.parquet")
    loaded = rules.load([_rule(tmp_path)], tmp_path)
    gate = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", rules=loaded, allowed_out=tmp_path / "allowed.parquet")
    assert not gate["ok"] and gate["reescritas"] == 1 and gate["reescritas_por_regra"] == {"ebitda_dfc": 2}
    assert gate["exemplos"][0][2] == "revenue_ttm"
    assert sorted(pl.read_parquet(tmp_path / "allowed.parquet")["variable"].to_list()) == ["dda_income_ttm", "ebitda_ttm"]
    without = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet")
    assert without["reescritas"] == 3 and "reescritas_por_regra" not in without


def _gaps(tmp_path, failures):
    folder = tmp_path / "lacunas"
    folder.mkdir()
    pl.DataFrame({"company_id": ["A"], "reference_date": ["2026-03-31"], "variable": ["ebitda_ttm"], "gap_state": ["available"], "primary_cause": [None]},
                 schema_overrides={"primary_cause": pl.String}).write_parquet(folder / "celulas.parquet")
    pl.DataFrame(failures, schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "failure": pl.String, "cause": pl.String,
                                   "before": pl.UInt32, "after": pl.UInt32}).write_parquet(folder / "trava.parquet")
    pl.DataFrame({"company_id": ["A", "B", "N"], release.NEW_FLAG: [False, False, True]}).write_parquet(tmp_path / "universo.parquet")
    return folder


def test_a_rule_release_accepts_only_what_a_rule_covers_in_the_companies_without_a_new_input(tmp_path):
    loaded = rules.load([_rule(tmp_path)], tmp_path)
    changes = rules.attach(pl.DataFrame({"coluna": ["ebitda_ttm", "net_debt_ebitda", "revenue_ttm", "revenue_ttm_restated"], "company_id": ["A", "A", "B", "C"],
                                         "linhas": [3, 2, 1, 4]}, schema_overrides={"linhas": pl.UInt32}), "coluna", loaded, "colunas")
    gaps = _gaps(tmp_path, [{"company_id": "A", "reference_date": "2026-03-31", "variable": "ebitda_ttm", "failure": "available_value_lost"}])
    # B has a new input and C is seen by the restated cutoff: their changes follow the usual rules, not these
    receipt = release.rule_check(loaded, changes, gaps, changed=["B"], by_cutoff={"C": ["9"]}, universe=tmp_path / "universo.parquet", rewrites={"ebitda_dfc": 5})
    assert receipt[0]["colunas_mudadas"] == ["ebitda_ttm", "net_debt_ebitda"] and receipt[0]["linhas_de_colunas_mudadas"] == 5
    assert receipt[0]["reescritas_pit"] == 5 and receipt[0]["falhas_de_lacuna_explicadas"] == 1
    stray = changes.vstack(rules.attach(pl.DataFrame({"coluna": ["revenue_ttm"], "company_id": ["A"], "linhas": [1]}, schema_overrides={"linhas": pl.UInt32}),
                                        "coluna", loaded, "colunas"))
    with pytest.raises(release.PublishError, match="revenue_ttm"):
        release.rule_check(loaded, stray, gaps, changed=["B"], by_cutoff={"C": ["9"]}, universe=tmp_path / "universo.parquet", rewrites={})


@pytest.mark.parametrize("failure, ok", [("available_value_lost", True), ("internal_gap_unmapped", False), ("key_universe_changed", False)])
def test_a_rule_explains_lost_values_of_its_variables_but_never_an_unmapped_gap_or_a_changed_key_universe(tmp_path, failure, ok):
    loaded = rules.load([_rule(tmp_path)], tmp_path)
    empty = rules.attach(pl.DataFrame(schema={"coluna": pl.String, "company_id": pl.String, "linhas": pl.UInt32}), "coluna", loaded, "colunas")
    gaps = _gaps(tmp_path, [{"company_id": "A", "reference_date": "2026-03-31", "variable": "ebitda_ttm", "failure": failure}])
    check = lambda: release.rule_check(loaded, empty, gaps, changed=[], by_cutoff={}, universe=tmp_path / "universo.parquet", rewrites={})
    if ok:
        assert check()[0]["falhas_de_lacuna_explicadas"] == 1
    else:
        with pytest.raises(release.PublishError, match=failure):
            check()


def test_a_rule_does_not_explain_a_gap_of_a_variable_it_does_not_cover(tmp_path):
    loaded = rules.load([_rule(tmp_path)], tmp_path)
    empty = rules.attach(pl.DataFrame(schema={"coluna": pl.String, "company_id": pl.String, "linhas": pl.UInt32}), "coluna", loaded, "colunas")
    gaps = _gaps(tmp_path, [{"company_id": "A", "reference_date": "2026-03-31", "variable": "revenue_ttm", "failure": "available_value_lost"}])
    with pytest.raises(release.PublishError, match="revenue_ttm"):
        release.rule_check(loaded, empty, gaps, changed=[], by_cutoff={}, universe=tmp_path / "universo.parquet", rewrites={})


def test_regra_is_refused_outside_publicar():
    import argparse

    with pytest.raises(SystemExit, match="publicar"):
        update.run(argparse.Namespace(acao="rodar", regra=["x.json"]))


def test_a_rule_that_creates_variables_brings_their_dictionary_rows(tmp_path):
    (tmp_path / "dic.csv").write_text("variable,label\nnova,Nova\n", encoding="utf8")
    loaded = rules.load([_rule(tmp_path, dicionario="dic.csv")], tmp_path)
    target = rules.dictionary_supplement(loaded, tmp_path, tmp_path / "junto.csv")
    assert pl.read_csv(target)["variable"].to_list() == ["nova"]
    assert rules.dictionary_supplement(rules.load([_rule(tmp_path, "b.json")], tmp_path), tmp_path, tmp_path / "x.csv") is None
    with pytest.raises(rules.RuleError, match="CSV"):
        rules.load([_rule(tmp_path, "c.json", dicionario="falta.csv")], tmp_path)


def test_the_new_variables_of_30_11_have_rows_with_the_columns_of_the_panel_dictionary():
    from pathlib import Path

    root = Path(__file__).resolve().parents[1]
    new = pl.read_csv(root / "versionado/audits/contas_20261130/dicionario_variaveis_novas.csv", infer_schema_length=0)
    v17 = pl.read_parquet(root / "versionado/exports/v17_20261030/dicionario.parquet")
    assert new.columns == v17.columns and not set(new["variable"]) & set(v17["variable"])
    assert sorted(new["variable"]) == ["cash_and_investments", "net_debt_identified_with_investments", "short_term_investments"]


DERIVED = {"derivadas": {"ebitda_margin": {"fontes": ["revenue_ttm", "ebitda_ttm"]}, "revenue_ttm_yoy_panel": {"fontes": ["revenue_ttm"], "meses": [0, 12]}},
           "colunas_derivadas": {"ebitda_margin": {"fontes": ["revenue_ttm", "ebitda_ttm"]}, "revenue_ttm_yoy_panel": {"fontes": ["revenue_ttm"], "meses": [0, 12]}}}


def test_a_derived_variable_is_covered_only_where_a_source_changed_in_the_same_company_and_date(tmp_path):
    loaded = rules.load([_rule(tmp_path, variaveis=["ebitda*", "revenue_ttm"], **DERIVED)], tmp_path)
    assert rules.rule_of("ebitda_margin", loaded, "variaveis") is None  # a derived name is never direct, though ebitda* matches it
    cells = pl.DataFrame({"company_id": ["A", "A", "B", "A", "A", None], "reference_date": ["2025-06-30", "2025-09-30", "2025-06-30", "2026-06-30", "2026-09-30", None],
                          "variable": ["ebitda_margin", "ebitda_margin", "ebitda_margin", "revenue_ttm_yoy_panel", "revenue_ttm_yoy_panel", "revenue_ttm_yoy_panel"]})
    sources = pl.DataFrame({"company_id": ["A"], "reference_date": ["2025-06-30"], "variable": ["revenue_ttm"]})
    # same date for the margin; the yoy reads the date and 12 months before it; a row without company asks for a source changed anywhere
    assert rules.attach_cells(cells, loaded, sources)["regra"].to_list() == ["ebitda_dfc", None, None, "ebitda_dfc", None, "ebitda_dfc"]
    assert rules.attach_cells(cells, loaded, sources.clear())["regra"].null_count() == 6


def test_a_derived_column_needs_a_changed_source_column_in_the_same_row_and_a_companion_follows_its_column(tmp_path):
    loaded = rules.load([_rule(tmp_path, colunas=["*ebitda*", "revenue_ttm"], **DERIVED)], tmp_path)
    key = ["company_id", "reference_date"]
    old = pl.DataFrame({"company_id": ["A", "A", "B", "B", "C"], "reference_date": ["2025-06-30", "2025-09-30", "2025-06-30", "2026-06-30", "2025-06-30"],
                        "revenue_ttm": [10.0, 10.0, 10.0, 10.0, 10.0], "ebitda_ttm": [1.0] * 5, "ebitda_margin": [0.1] * 5, "revenue_ttm_yoy_panel": [0.0] * 5})
    # A: margin and revenue move on the same row; B: the 2026 yoy reads the 2025 revenue; C: the margin moves alone
    new = old.with_columns(pl.Series("revenue_ttm", [20.0, 10.0, 20.0, 10.0, 10.0]), pl.Series("ebitda_margin", [0.05, 0.1, 0.1, 0.1, 0.2]),
                           pl.Series("revenue_ttm_yoy_panel", [0.0, 0.0, 0.0, -0.5, 0.0]))
    changes = pl.DataFrame({"coluna": ["ebitda_margin", "revenue_ttm", "revenue_ttm", "revenue_ttm_yoy_panel", "ebitda_margin", "revenue_ttm__gap_cause", "net_margin_ttm__gap"],
                            "company_id": ["A", "A", "B", "B", "C", "C", "C"], "linhas": [1] * 7}, schema_overrides={"linhas": pl.UInt32})
    out = rules.attach_columns(changes, loaded, old, new, key)
    assert dict(zip(zip(out["coluna"], out["company_id"]), out["regra"])) == {
        ("ebitda_margin", "A"): "ebitda_dfc", ("revenue_ttm", "A"): "ebitda_dfc", ("revenue_ttm", "B"): "ebitda_dfc", ("revenue_ttm_yoy_panel", "B"): "ebitda_dfc",
        ("ebitda_margin", "C"): None, ("revenue_ttm__gap_cause", "C"): "ebitda_dfc", ("net_margin_ttm__gap", "C"): None}
    # a margin row of A that moves on a date where the revenue did not: the whole column of A is uncovered
    later = new.with_columns(pl.Series("ebitda_margin", [0.05, 0.3, 0.1, 0.1, 0.2]))
    margin = rules.attach_columns(changes, loaded, old, later, key).filter((pl.col("coluna") == "ebitda_margin") & (pl.col("company_id") == "A"))
    assert margin.filter(pl.col("regra").is_null())["linhas"].to_list() == [1]


def test_a_summary_row_follows_the_rules_only_when_every_variable_that_entered_or_left_is_covered_in_its_cell(tmp_path):
    loaded = rules.load([_rule(tmp_path, variaveis=["ebitda*"], derivadas={"ebitda_margin": {"fontes": ["ebitda_ttm"]}})], tmp_path)
    key = ["company_id", "reference_date"]
    day = "2025-06-30"
    old = pl.DataFrame({"company_id": ["A", "B", "C", "D", "E", "F"], "reference_date": [day] * 6,
                        "core_internal_gap_variables": [["revenue_ttm"], ["roe"], None, ["revenue_ttm"], ["revenue_ttm"], None], "core_internal_gap_count": [1, 1, 0, 1, 1, 0],
                        "variables_known_later": [[], [], [], [], ["ebitda_ttm"], ["ebitda_margin"]], "last_component_available_from": [None, None, None, None, "2025-08-01", "2025-08-01"]})
    new = old.with_columns(
        # A: ebitda_ttm enters and its cell changed; B: roa enters (no rule); C: ebitda_ttm enters with no changed cell; D: one covered and one uncovered enter together
        pl.Series("core_internal_gap_variables", [["ebitda_ttm", "revenue_ttm"], ["roa", "roe"], ["ebitda_ttm"], ["ebitda_ttm", "revenue_ttm", "roa"], ["revenue_ttm"], None]),
        pl.Series("core_internal_gap_count", [2, 2, 1, 3, 1, 0]),
        # E: the list keeps ebitda_ttm, whose cell changed; F: the list keeps the derived ebitda_margin, whose source did not change
        pl.Series("last_component_available_from", [None, None, None, None, "2025-09-01", "2025-09-01"]))
    cells = pl.DataFrame({"company_id": ["A", "D", "E"], "reference_date": [day] * 3, "variable": ["ebitda_ttm"] * 3, "mudou_valor": [True, True, False]})
    out = rules.summary_changes(old, new, loaded, key, cells)
    got = dict(zip(zip(out["coluna"], out["company_id"]), out["regra"]))
    assert got == {("core_internal_gap_count", c): r for c, r in {"A": "resumo", "B": None, "C": None, "D": None}.items()} | {
        ("core_internal_gap_variables", c): r for c, r in {"A": "resumo", "B": None, "C": None, "D": None}.items()} | {
        ("last_component_available_from", "E"): "resumo", ("last_component_available_from", "F"): None}


@pytest.mark.parametrize("changes", [{"derivadas": {"x": ["revenue_ttm"]}}, {"derivadas": {"x": {"fontes": []}}}, {"derivadas": {"x": {"fontes": ["a"], "meses": [-3]}}},
                                     {"colunas_derivadas": {"x": ["revenue_ttm"]}}])
def test_a_derived_entry_must_name_its_sources(tmp_path, changes):
    with pytest.raises(rules.RuleError, match="derivadas"):
        rules.load([_rule(tmp_path, **changes)], tmp_path)


def test_the_rewrite_gate_holds_a_derived_variable_to_its_source_and_counts_a_left_out_version_apart(tmp_path):
    key = {"company_id": ["A", "A", "B", "S"], "reference_date": ["2026-03-31"] * 4}
    docs = [["BR_A|DFP|2025-12-31|1|1"], ["BR_A|DFP|2025-12-31|1|1"], ["BR_B|DFP|2025-12-31|1|2"], ["BR_S|DFP|2025-12-31|1|50"]]
    old = pl.DataFrame({**key, "variable": ["revenue_ttm", "ebitda_margin", "ebitda_margin", "roe"], "value": [10.0, 0.5, 0.5, 0.1], "result_available_from": [None] * 4,
                        "component_documents": docs}, schema_overrides={"result_available_from": pl.String})
    old.write_parquet(tmp_path / "old.parquet")
    new = old.with_columns(pl.Series("value", [12.0, 0.4, 0.4, 0.2]), pl.Series("component_documents", docs[:3] + [["BR_S|DFP|2025-12-31|2|51"]]))
    new.write_parquet(tmp_path / "new.parquet")
    pl.DataFrame({"filing_date": ["2026-08-10"]}).write_parquet(tmp_path / "docs.parquet")
    loaded = rules.load([_rule(tmp_path, variaveis=["revenue_ttm"], **DERIVED)], tmp_path)
    withdrawn = [{"document_id": "50", "document_key": "BR_S|DFP|2025-12-31|1|50", "substituta": "BR_S|DFP|2025-12-31|2|51"}]
    gate = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", rules=loaded, allowed_out=tmp_path / "allowed.parquet",
                               withdrawn=withdrawn, sources_out=tmp_path / "fontes.parquet")
    # B's margin changed with no source changed: no rule explains it
    assert gate["reescritas"] == 1 and gate["exemplos"][0][0] == "B" and gate["reescritas_por_regra"] == {"ebitda_dfc": 2} and gate["reescritas_versoes_fora"] == 1
    assert pl.read_parquet(tmp_path / "allowed.parquet").filter(pl.col("company_id") == "S")["regra"].to_list() == [update.VERSIONS_OUT]
    assert sorted(pl.read_parquet(tmp_path / "fontes.parquet").drop("campo_unico").rows()) == [("A", "2026-03-31", "ebitda_margin", True), ("A", "2026-03-31", "revenue_ttm", True),
                                                                            ("B", "2026-03-31", "ebitda_margin", True)]


@pytest.mark.parametrize("before, after, counted_apart", [
    (["BR_S|DFP|2025-12-31|1|50"], ["BR_S|DFP|2025-12-31|1|50"], True),  # read the left-out version
    (["BR_S|ITR|2025-09-30|1|40"], ["BR_S|DFP|2025-12-31|2|51"], True),  # reads the restatement now, not before
    (["BR_S|DFP|2025-12-31|2|51"], ["BR_S|DFP|2025-12-31|2|51"], False),  # read the restatement on both sides: another cause
    (["BR_T|DFP|2025-12-31|1|60"], ["BR_T|DFP|2025-12-31|1|60"], False),  # another company
])
def test_only_a_cell_that_moved_from_the_left_out_version_to_its_restatement_is_counted_apart(tmp_path, before, after, counted_apart):
    row = {"company_id": ["S"], "reference_date": ["2026-03-31"], "variable": ["ebitda_ttm"], "result_available_from": [None]}
    pl.DataFrame({**row, "value": [1.0], "component_documents": [before]}, schema_overrides={"result_available_from": pl.String}).write_parquet(tmp_path / "old.parquet")
    pl.DataFrame({**row, "value": [2.0], "component_documents": [after]}, schema_overrides={"result_available_from": pl.String}).write_parquet(tmp_path / "new.parquet")
    pl.DataFrame({"filing_date": ["2026-08-10"]}).write_parquet(tmp_path / "docs.parquet")
    withdrawn = [{"document_id": "50", "document_key": "BR_S|DFP|2025-12-31|1|50", "substituta": "BR_S|DFP|2025-12-31|2|51"}]
    # ebitda_ttm is also a variable of the rule: the left-out version comes first
    gate = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", rules=rules.load([_rule(tmp_path)], tmp_path), withdrawn=withdrawn)
    assert gate["reescritas_versoes_fora"] == int(counted_apart) and gate["reescritas_por_regra"] == ({} if counted_apart else {"ebitda_dfc": 1})
    alone = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", withdrawn=withdrawn)
    assert alone["ok"] == counted_apart


@pytest.mark.parametrize("before, after, counted_apart", [
    (["BR_S|ITR|2021-09-30|2|51"], ["BR_S|ITR|2021-09-30|1|50"], True),  # read the restatement, reads the first version now
    (["BR_S|ITR|2021-09-30|2|51"], ["50"], True),  # some lineage cites the number alone
    (["BR_S|ITR|2021-09-30|2|51"], ["BR_S|ITR|2021-09-30|2|51"], False),  # another cause
    (["BR_S|ITR|2021-09-30|1|50"], ["BR_S|ITR|2021-09-30|1|50"], False),  # already read it
])
def test_only_a_cell_that_reads_a_first_version_that_entered_is_counted_apart(tmp_path, before, after, counted_apart):
    row = {"company_id": ["S"], "reference_date": ["2021-09-30"], "variable": ["revenue_quarter"]}
    pl.DataFrame({**row, "value": [1.0], "result_available_from": ["2022-03-10"], "component_documents": [before]}).write_parquet(tmp_path / "old.parquet")
    pl.DataFrame({**row, "value": [2.0], "result_available_from": ["2021-11-12"], "component_documents": [after]}).write_parquet(tmp_path / "new.parquet")
    pl.DataFrame({"filing_date": ["2026-11-24"]}).write_parquet(tmp_path / "docs.parquet")
    paths = (tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet")
    entered = ["BR_S|ITR|2021-09-30|1|50"]
    gate = update.rewrite_gate(*paths, first_versions=entered, allowed_out=tmp_path / "allowed.parquet")
    assert gate["ok"] == counted_apart and gate["reescritas_versao1"] == int(counted_apart)
    assert pl.read_parquet(tmp_path / "allowed.parquet")["regra"].to_list() == [update.FIRST_VERSIONS] * counted_apart
    # with a rule that does not name the variable the count is the same; without the list nothing is excused
    ruled = update.rewrite_gate(*paths, rules=rules.load([_rule(tmp_path, variaveis=["ebitda_ttm"])], tmp_path), first_versions=entered)
    assert ruled["reescritas_versao1"] == int(counted_apart) and ruled["reescritas_por_regra"] == {}
    assert not update.rewrite_gate(*paths)["ok"]


def test_a_first_version_the_calculation_weighs_explains_the_cell_and_what_reads_it(tmp_path):
    # rehearsal of 25/12/2026, 023310 on 2019-12-31: the first version is not the row read, but it leaves the basis of the fourth quarter unproven
    types = {"component_documents": pl.List(pl.String), "calculation_warnings": pl.List(pl.String), "reasons": pl.List(pl.String), "result_available_from": pl.String, "value": pl.Float64}
    entered = ["BR_S|DFP|2019-12-31|1|95"]

    def view(name, value, cited):
        cell = lambda variable, formula, text="{}", reasons=(): {"reasons": list(reasons), "company_id": "BR_S", "reference_date": "2019-12-31", "variable": variable, "value": value, "result_available_from": None,
                                                     "component_documents": ["BR_S|DFP|2019-12-31|2|99"], "formula": formula, "calculation_route": formula, "calculation_warnings": [],
                                                     "calculation_json": text}
        weighs = lambda document: json.dumps({"accounting_basis": {"revisions": [{"old_document": document}]}})
        unproven = ("accounting_basis_unproven_after_restatement",) if cited else ()
        rows = [cell("ebit_quarter", "annual_minus_nine_months", weighs(entered[0]) if cited else "{}", unproven), cell("ebitda_quarter", "weighted_sum(ebit_quarter,dda_quarter)"),
                cell("ebitda_margin", "ratio(ebitda_quarter,revenue_quarter)"), cell("capex", "annual_minus_nine_months", weighs(entered[0] + "8") if cited else "{}", unproven),
                cell("inventory", "reported", weighs(entered[0]), unproven), cell("cfo_quarter", "annual_minus_nine_months", weighs(entered[0]) if cited else "{}")]
        pl.DataFrame(rows, schema_overrides=types).write_parquet(tmp_path / name)
    view("old.parquet", 1.0, False)
    view("new.parquet", 2.0, True)
    pl.DataFrame({"filing_date": ["2026-11-24"]}).write_parquet(tmp_path / "docs.parquet")
    paths = (tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet")
    gate = update.rewrite_gate(*paths, first_versions=entered, allowed_out=tmp_path / "allowed.parquet")
    assert pl.read_parquet(tmp_path / "allowed.parquet")["variable"].to_list() == ["ebit_quarter", "ebitda_margin", "ebitda_quarter"]
    assert gate["reescritas_versao1"] == 3 and gate["reescritas"] == 3  # document 958 is not 95, the inventory weighed it before too, and the basis of the CFO is still proven


@pytest.mark.parametrize("read_with, left", [(2.0, 0), (3.0, 2)])
def test_a_cell_read_one_by_one_passes_only_with_the_values_it_was_read_with(tmp_path, read_with, left):
    for name, value in (("old", 1.0), ("new", 2.0)):
        pl.DataFrame([{"company_id": "S", "reference_date": "2025-06-30", "variable": v, "value": value, "result_available_from": "2025-08-01", "formula": f, "calculation_route": f}
                      for v, f in (("ebit_ttm", "mapped:ebit"), ("ebit_margin_ttm", "ebit_ttm/revenue_ttm"))]).write_parquet(tmp_path / f"{name}.parquet")
    pl.DataFrame({"filing_date": ["2026-11-24"]}).write_parquet(tmp_path / "docs.parquet")
    entry = {"company_id": "S", "reference_date": "2025-06-30", "variable": "ebit_ttm", "valor_antes": 1, "valor_depois": read_with, "leitura": "x"}
    gate = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", read_one_by_one=[entry])
    assert gate["reescritas"] == left and gate["reescritas_lidas"] == 2 - left


def test_the_file_of_cells_read_one_by_one_is_whole(tmp_path):
    root = Path(__file__).resolve().parents[1]
    assert {e["leitura"] for e in update.read_rewrites(root)} == json.loads((root / update.READ_FILE).read_text("utf8"))["leituras"].keys()
    assert update.read_rewrites(tmp_path) == []
    (tmp_path / update.READ_FILE).parent.mkdir(parents=True)
    (tmp_path / update.READ_FILE).write_text(json.dumps({"reescritas": [{"company_id": "S", "reference_date": "d", "variable": "v", "leitura": "x"}], "leituras": {"x": ""}}), encoding="utf8")
    with pytest.raises(ValueError, match="sem os dois valores"):
        update.read_rewrites(tmp_path)


def test_a_publication_tells_a_new_document_from_a_new_reading_of_the_same_documents(tmp_path):
    from marketdata.live import incremental

    def signatures(folder, accounts, documents, controls="x"):
        folder.mkdir()
        pl.DataFrame(documents).write_parquet(folder / "docs.parquet")
        pl.DataFrame(accounts).write_parquet(folder / "contas.parquet")
        pl.DataFrame({"company_id": ["A"], "conta": [controls]}).write_parquet(folder / "controles.parquet")
        return incremental.company_signatures({"documentos_pit": folder / "docs.parquet", "pit_current": folder / "contas.parquet", "controles": folder / "controles.parquet"})

    documents = {"company_id": ["A", "B"], "document_id": ["1", "2"]}
    before = signatures(tmp_path / "a", {"company_id": ["A", "B"], "conta": ["3.01", "3.01"]}, documents)
    # only the dictionary changed: both companies read one more account of the same documents
    after = signatures(tmp_path / "b", {"company_id": ["A", "A", "B", "B"], "conta": ["3.01", "1.01.02", "3.01", "1.01.02"]}, documents)
    assert release.input_changes(before, after) == ([], ["A", "B"])
    # a new document of B and a new company C
    later = signatures(tmp_path / "c", {"company_id": ["A", "B", "C"], "conta": ["3.01", "3.01", "3.01"]}, {"company_id": ["A", "B", "B", "C"], "document_id": ["1", "2", "3", "4"]})
    assert release.input_changes(before, later) == (["B", "C"], [])
    # only the account controls of A changed: a new input of A, as a document would be
    controls = signatures(tmp_path / "d", {"company_id": ["A", "B"], "conta": ["3.01", "3.01"]}, documents, controls="y")
    assert release.input_changes(before, controls) == (["A"], [])


def test_the_release_lineage_cites_a_document_number_by_its_full_key(tmp_path):
    pl.DataFrame({"company_id": ["A", "A"], "variable": ["revenue_ttm", "roe"], "value": [1.0, 2.0], "calculation_json": ["{}", "{}"],
                  "component_documents": [["35486", "BR_A|ITR|2014-03-31|1|40000"], ["BR_A|ITR|2014-03-31|1|40000"]]}).write_parquet(tmp_path / "long.parquet")
    pl.DataFrame({"document_id": [35486, 40000], "document_key": ["BR_A|DFP|2013-12-31|2|35486", "BR_A|ITR|2014-03-31|1|40000"]}).write_parquet(tmp_path / "docs.parquet")
    release._slim_lineage(tmp_path / "long.parquet", tmp_path / "slim.parquet", tmp_path / "docs.parquet")
    slim = pl.read_parquet(tmp_path / "slim.parquet")
    assert "calculation_json" not in slim.columns
    assert slim["component_documents"].to_list() == [["BR_A|DFP|2013-12-31|2|35486", "BR_A|ITR|2014-03-31|1|40000"], ["BR_A|ITR|2014-03-31|1|40000"]]
    pl.DataFrame({"document_id": [40000], "document_key": ["BR_A|ITR|2014-03-31|1|40000"]}).write_parquet(tmp_path / "docs.parquet")
    with pytest.raises(release.PublishError, match="35486"):
        release._slim_lineage(tmp_path / "long.parquet", tmp_path / "slim.parquet", tmp_path / "docs.parquet")


def _documents(path, rows):
    columns = ["document_id", "document_key", "company_id", "document_type", "reference_date", "filing_version", "filing_date"]
    pl.DataFrame([dict(zip(columns, r)) for r in rows], schema={c: (pl.Int32 if c == "filing_version" else pl.String) for c in columns}, orient="row").write_parquet(path)


# 011207: the proof of 2013-09 cites the DFP 2012 v1 (36116), filed on 2014-04-04 and replaced by v2 (36134) on 2014-04-07; the point-in-time list (CVM open data) keeps v2 only
V1 = ("36116", "BR_A|DFP|2012-12-31|1|36116", "BR_A", "DFP", "2012-12-31", 1, "2014-04-04")
V2 = ("36134", "BR_A|DFP|2012-12-31|2|36134", "BR_A", "DFP", "2012-12-31", 2, "2014-04-07")
ITR = ("36120", "BR_A|ITR|2013-09-30|1|36120", "BR_A", "ITR", "2013-09-30", 1, "2014-04-04")


def _replaced_case(tmp_path, knowledge="2014-04-04"):
    pl.DataFrame({"company_id": ["BR_A", "BR_A"], "reference_date": ["2013-09-30", "2013-06-30"], "variable": ["revenue_ttm", "revenue_ttm"], "value": [9178000.0, 1.0],
                  "knowledge_date": [knowledge, "2014-04-04"], "result_available_from": [None, None], "calculation_json": ["{}", "{}"],
                  "component_documents": [["36116", "36120"], ["BR_A|ITR|2013-09-30|1|36120"]]}).write_parquet(tmp_path / "long.parquet")
    _documents(tmp_path / "pit.parquet", [V2, ITR])
    _documents(tmp_path / "restated.parquet", [V1, V2, ITR])


def test_a_number_the_pit_list_lacks_is_a_replaced_version_found_in_the_restated_list_when_the_pit_has_a_later_one(tmp_path):
    _replaced_case(tmp_path)
    keys, replaced = release.cited_documents(tmp_path / "long.parquet", tmp_path / "pit.parquet", tmp_path / "restated.parquet")
    assert keys == {"36116": V1[1], "36120": ITR[1]}
    assert replaced == [{"chave": V1[1], "entrega": "2014-04-04", "substituta": V2[1]}]
    assert release.document_keys(tmp_path / "long.parquet", tmp_path / "pit.parquet", tmp_path / "restated.parquet") == keys
    assert release._slim_lineage(tmp_path / "long.parquet", tmp_path / "slim.parquet", tmp_path / "pit.parquet", fallback=tmp_path / "restated.parquet") == replaced
    assert pl.read_parquet(tmp_path / "slim.parquet")["component_documents"].to_list()[0] == [V1[1], ITR[1]]
    # (d) without the fallback, as before: the number stops the release, and a lineage the pit list covers is unchanged and has nothing replaced
    with pytest.raises(release.PublishError, match="36116"):
        release.document_keys(tmp_path / "long.parquet", tmp_path / "pit.parquet")
    _documents(tmp_path / "pit.parquet", [V1, V2, ITR])
    assert release.cited_documents(tmp_path / "long.parquet", tmp_path / "pit.parquet", tmp_path / "restated.parquet") == ({"36116": V1[1], "36120": ITR[1]}, [])


def test_a_number_in_the_restated_list_without_a_later_version_in_the_pit_or_without_exactly_one_key_stops_the_release(tmp_path):
    _replaced_case(tmp_path)
    # (b) the restated list has the key, but the point-in-time list has no later version of that document: a document the point-in-time run never saw
    _documents(tmp_path / "pit.parquet", [ITR])
    with pytest.raises(release.PublishError, match="36116"):
        release.cited_documents(tmp_path / "long.parquet", tmp_path / "pit.parquet", tmp_path / "restated.parquet")
    _documents(tmp_path / "pit.parquet", [V2[:5] + (1, V2[6]), ITR])  # same version number is not later
    with pytest.raises(release.PublishError, match="versão substituída"):
        release.cited_documents(tmp_path / "long.parquet", tmp_path / "pit.parquet", tmp_path / "restated.parquet")
    other = ("36200", "BR_B|DFP|2012-12-31|2|36200", "BR_B", "DFP", "2012-12-31", 2, "2014-04-07")
    _documents(tmp_path / "pit.parquet", [other, ITR])  # a later version of another company does not count
    with pytest.raises(release.PublishError, match="36116"):
        release.cited_documents(tmp_path / "long.parquet", tmp_path / "pit.parquet", tmp_path / "restated.parquet")
    # (c) the restated list lacks the number, or has more than one key for it
    _documents(tmp_path / "pit.parquet", [V2, ITR])
    _documents(tmp_path / "restated.parquet", [V2, ITR])
    with pytest.raises(release.PublishError, match="36116"):
        release.cited_documents(tmp_path / "long.parquet", tmp_path / "pit.parquet", tmp_path / "restated.parquet")
    _documents(tmp_path / "restated.parquet", [V1, V1[:1] + ("BR_A|DFP|2012-12-31|1|36116b",) + V1[2:], V2, ITR])
    with pytest.raises(release.PublishError, match="36116"):
        release.cited_documents(tmp_path / "long.parquet", tmp_path / "pit.parquet", tmp_path / "restated.parquet")
    # a replaced version without a filing date cannot date its cell
    _documents(tmp_path / "restated.parquet", [V1[:6] + (None,), V2, ITR])
    with pytest.raises(release.PublishError, match="36116"):
        release.cited_documents(tmp_path / "long.parquet", tmp_path / "pit.parquet", tmp_path / "restated.parquet")


def test_the_filing_date_of_a_replaced_version_counts_in_the_date_a_cell_is_known(tmp_path):
    # (e) the cell's knowledge_date is before v1's filing: known later by v1's date, and v1 is not reported missing
    _replaced_case(tmp_path, knowledge="2014-03-31")
    replaced = release._slim_lineage(tmp_path / "long.parquet", tmp_path / "slim.parquet", tmp_path / "pit.parquet", fallback=tmp_path / "restated.parquet")
    extra = {r["chave"]: r["entrega"] for r in replaced}
    known, cells, missing = tables.known_later(tmp_path / "slim.parquet", tmp_path / "pit.parquet", extra=extra)
    assert missing.len() == 0 and cells.height == 2
    assert known.select("reference_date", "known_from").rows() == [("2013-09-30", "2014-04-04")]
    # without it, v1 is a lineage document missing from the run's list, which stops the release (build)
    assert tables.known_later(tmp_path / "slim.parquet", tmp_path / "pit.parquet")[2].to_list() == [V1[1]]
    # later than the replacement: the shortcut of V17_SUBSTITUTED would ignore the date; extra does not
    known, _, _ = tables.known_later(tmp_path / "slim.parquet", tmp_path / "pit.parquet", extra={V1[1]: "2014-05-01"})
    assert known["known_from"].to_list() == ["2014-05-01"]


def test_each_changed_row_of_a_derived_column_goes_to_the_rule_whose_source_moved_and_a_row_without_one_stops(tmp_path):
    ebitda = rules.load([_rule(tmp_path, "e.json", id="ebitda", colunas=["ebitda_ttm"], colunas_derivadas={"ebitda_margin": {"fontes": ["ebitda_ttm"]}})], tmp_path)
    revenue = rules.load([_rule(tmp_path, "r.json", id="receita", colunas=["revenue_ttm"], colunas_derivadas={"ebitda_margin": {"fontes": ["revenue_ttm"]}})], tmp_path)
    key = ["company_id", "reference_date"]
    old = pl.DataFrame({"company_id": ["A"] * 3, "reference_date": ["2011-12-31", "2013-06-30", "2014-06-30"], "ebitda_ttm": [1483.0, 660.0, 700.0],
                        "revenue_ttm": [4633.0, 6302.0, 7000.0], "ebitda_margin": [0.3201, 0.1047, 0.1]})
    # 001686: the 2011 margin moves by the EBITDA, the 2013 one by the revenue; the 2014 one moves with no source
    new = old.with_columns(pl.Series("ebitda_ttm", [None, 660.0, 700.0]), pl.Series("revenue_ttm", [4633.0, 10300.0, 7000.0]), pl.Series("ebitda_margin", [None, 0.0641, 0.2]))
    changes = pl.DataFrame({"coluna": ["ebitda_margin", "ebitda_ttm", "revenue_ttm"], "company_id": ["A"] * 3, "linhas": [3, 1, 1]}, schema_overrides={"linhas": pl.UInt32})
    out = rules.attach_columns(changes, ebitda + revenue, old, new, key).filter(pl.col("coluna") == "ebitda_margin")
    assert sorted(zip(out["regra"].to_list(), out["linhas"].to_list()), key=str) == sorted([("ebitda", 1), ("receita", 1), (None, 1)], key=str)
    fixed = new.with_columns(pl.Series("ebitda_margin", [None, 0.0641, 0.1]))
    out = rules.attach_columns(changes.with_columns(pl.Series("linhas", [2, 1, 1], pl.UInt32)), ebitda + revenue, old, fixed, key).filter(pl.col("coluna") == "ebitda_margin")
    assert out["regra"].null_count() == 0 and out["linhas"].sum() == 2


def _marked(tmp_path, name, **changes):
    return _rule(tmp_path, name, **{"variaveis": ["*_ttm"], "colunas": ["*_ttm"], **changes})


def test_a_rule_with_marks_is_tried_first_and_causes_need_marks(tmp_path):
    loaded = rules.load([_marked(tmp_path, "amplo.json", id="amplo"), _marked(tmp_path, "conflito.json", id="conflito", marcas=["route_conflict_accumulated_route"])], tmp_path)
    assert [r["id"] for r in loaded] == ["conflito", "amplo"]
    # by name alone the rule with marks never covers a cell; with its marks it comes first
    assert rules.rule_of("revenue_ttm", loaded, "variaveis") == "amplo"
    assert rules.rule_of("revenue_ttm", loaded, "variaveis", {"conflito"}) == "conflito"
    assert rules.rule_of("revenue_ttm", loaded, "variaveis", rules.ANY_MARK) == "conflito"
    with pytest.raises(rules.RuleError, match="causas só valem"):
        rules.load([_marked(tmp_path, "x.json", id="x", causas=["route_disagreement"])], tmp_path)
    with pytest.raises(rules.RuleError, match="marcas tem de ser"):
        rules.load([_marked(tmp_path, "y.json", id="y", marcas="route")], tmp_path)


def test_the_rewrite_gate_counts_each_cell_under_the_rule_whose_marks_its_lineage_carries(tmp_path):
    key = {"company_id": ["A", "B", "C", "D"], "reference_date": ["2026-03-31"] * 4, "variable": ["revenue_ttm", "revenue_ttm", "ebit_ttm", "net_debt"]}
    old = pl.DataFrame({**key, "value": [1.0, 2.0, 3.0, 4.0], "result_available_from": [None] * 4, "component_documents": [["1"], ["2"], ["3"], ["4"]]},
                       schema_overrides={"result_available_from": pl.String})
    old.write_parquet(tmp_path / "old.parquet")
    new = old.with_columns(pl.col("value") + 1, pl.Series("calculation_json", ["{}"] * 4), pl.Series("reasons", [["route_conflict_accumulated_route"], [], [], []]),
                           pl.Series("component_documents", [["1"], ["2"], ["3"], ["162721"]]))
    new.write_parquet(tmp_path / "new.parquet")
    # C lost its mark in the final cell: the integration partition keeps it (the receipt names other rules)
    pl.DataFrame({"company_id": ["C"], "reference_date": ["2026-03-31"], "variable": ["ebit_ttm"], "contract_version": ["veiculo_20261208"]}).write_parquet(tmp_path / "recibo.parquet")
    (tmp_path / "particoes").mkdir()
    pl.DataFrame({"company_id": ["C"], "reference_date": ["2026-03-31"], "variable": ["ebit_ttm"], "value": [None], "reasons": [["dre_follower_without_value_on_leader_route"]]},
                 schema_overrides={"value": pl.Float64}).write_parquet(tmp_path / "particoes" / "C.parquet")
    pl.DataFrame({"filing_date": ["2026-08-10"]}).write_parquet(tmp_path / "docs.parquet")
    loaded = rules.load([_marked(tmp_path, "amplo.json", id="amplo"),
                         _marked(tmp_path, "conflito.json", id="conflito", marcas=["route_conflict_accumulated_route"]),
                         _marked(tmp_path, "dre.json", id="dre", marcas=["dre_follower_without_value_on_leader_route"]),
                         _rule(tmp_path, "doc.json", id="doc", variaveis=["net_debt"], colunas=["net_debt"], marcas=["162721"])], tmp_path)
    gate = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", rules=loaded, allowed_out=tmp_path / "allowed.parquet",
                               sources_out=tmp_path / "fontes.parquet", recipes=tmp_path / "recibo.parquet",
                               partitions=tmp_path / "particoes")
    assert gate["ok"] and gate["reescritas_por_regra"] == {"amplo": 1, "conflito": 1, "doc": 1, "dre": 1}
    allowed = pl.read_parquet(tmp_path / "allowed.parquet")
    assert dict(zip(allowed["company_id"], allowed["regra"])) == {"A": "conflito", "B": "amplo", "C": "dre", "D": "doc"}
    sources = pl.read_parquet(tmp_path / "fontes.parquet")
    assert dict(zip(sources["company_id"], sources["_marcas"].to_list())) == {"A": ["conflito"], "B": [], "C": ["dre"], "D": ["doc"]}
    # without the partitions, C falls to the broad rule
    again = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", rules=loaded)
    assert again["reescritas_por_regra"] == {"amplo": 2, "conflito": 1, "doc": 1}


def test_a_gap_row_and_a_panel_row_follow_the_marks_of_their_lineage_cell(tmp_path):
    loaded = rules.load([_marked(tmp_path, "dre.json", id="dre", marcas=["dre_single_route"], causas=["route_disagreement"],
                                 derivadas={"ebit_margin_ttm": {"fontes": ["ebit_ttm"]}}, colunas_derivadas={"ebit_margin_ttm": {"fontes": ["ebit_ttm"]}}),
                         _marked(tmp_path, "amplo.json", id="amplo", variaveis=["ebit_ttm"], colunas=["ebit_ttm"])], tmp_path)
    sources = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2026-03-31"] * 2, "variable": ["ebit_ttm"] * 2, "mudou_valor": [True, True],
                            "_marcas": [["dre"], []]})
    gaps = pl.DataFrame({"company_id": ["A", "B", "B", None], "reference_date": ["2026-03-31", "2026-03-31", "2026-03-31", None],
                         "variable": ["ebit_ttm", "ebit_ttm", "ebit_margin_ttm", "revenue_ttm"], "cause": [None, None, None, "route_disagreement"]})
    # A carries the marks; B does not (the broad rule takes it, and its margin has no marked source); the count row of revenue_ttm has the rule's cause
    assert rules.attach_cells(gaps, loaded, sources)["regra"].to_list() == ["dre", "amplo", None, "dre"]
    key = ["company_id", "reference_date"]
    old = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2026-03-31"] * 2, "ebit_ttm": [1.0, 1.0], "ebit_margin_ttm": [0.1, 0.1],
                        "ebit_ttm__gap_cause": [None, None]}, schema_overrides={"ebit_ttm__gap_cause": pl.String})
    new = old.with_columns(pl.col("ebit_ttm") + 1, pl.col("ebit_margin_ttm") + 1, pl.Series("ebit_ttm__gap_cause", ["x", None]))
    changes = pl.DataFrame({"coluna": ["ebit_ttm", "ebit_ttm", "ebit_margin_ttm", "ebit_margin_ttm", "ebit_ttm__gap_cause"], "company_id": ["A", "B", "A", "B", "A"],
                            "linhas": [1] * 5}, schema_overrides={"linhas": pl.UInt32})
    out = rules.attach_columns(changes, loaded, old, new, key, cells=sources)
    assert dict(zip(zip(out["coluna"], out["company_id"]), out["regra"])) == {
        ("ebit_ttm", "A"): "dre", ("ebit_ttm", "B"): "amplo", ("ebit_margin_ttm", "A"): "dre", ("ebit_margin_ttm", "B"): None, ("ebit_ttm__gap_cause", "A"): "dre"}


def test_a_restated_column_and_a_route_class_follow_the_marks_of_their_own_view(tmp_path):
    loaded = rules.load([_marked(tmp_path, "dre.json", id="dre", marcas=["dre_single_route"]), _marked(tmp_path, "amplo.json", id="amplo")], tmp_path)
    key = {"company_id": ["A", "B"], "reference_date": ["2026-03-31"] * 2, "variable": ["ebit_ttm"] * 2}
    old = pl.DataFrame({**key, "value": [1.0, 5.0], "result_available_from": [None, None], "calculation_route": ["Q", "Q"], "component_documents": [["1"], ["2"]]},
                       schema_overrides={"result_available_from": pl.String})
    old.write_parquet(tmp_path / "old.parquet")
    # A: the restated value changed by the rule; B: only the route changed, value the same
    old.with_columns(pl.Series("value", [2.0, 5.0]), pl.Series("calculation_route", ["Q", "A"]),
                     pl.Series("reasons", [["dre_single_route_changed_route"], ["dre_single_route_changed_route"]])).write_parquet(tmp_path / "new.parquet")
    cells = update.marked_changes(tmp_path / "old.parquet", tmp_path / "new.parquet", loaded, suffix="_restated")
    assert sorted(zip(cells["company_id"], cells["variable"], cells["mudou_valor"], cells["_marcas"].to_list())) == [
        ("A", "ebit_ttm_restated", True, ["dre"]), ("B", "ebit_ttm_restated", False, ["dre"])]
    assert update.marked_changes(tmp_path / "nao.parquet", tmp_path / "new.parquet", loaded).height == 0
    panel = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2026-03-31"] * 2, "ebit_ttm_restated": [1.0, 5.0], "ebit_ttm_restated__route_class": ["q", "q"]})
    new = panel.with_columns(pl.Series("ebit_ttm_restated", [2.0, 5.0]), pl.Series("ebit_ttm_restated__route_class", ["q", "a"]))
    changes = pl.DataFrame({"coluna": ["ebit_ttm_restated", "ebit_ttm_restated__route_class"], "company_id": ["A", "B"], "linhas": [1, 1]}, schema_overrides={"linhas": pl.UInt32})
    loaded = rules.load([_marked(tmp_path, "dre.json", id="dre", marcas=["dre_single_route"], colunas=["*_ttm_restated"]),
                         _marked(tmp_path, "amplo.json", id="amplo", colunas=["revenue_ttm"])], tmp_path)
    out = rules.attach_columns(changes, loaded, panel, new, ["company_id", "reference_date"], cells=cells)
    assert out["regra"].to_list() == ["dre", "dre"]


def test_a_gap_that_became_internal_next_to_a_value_a_rule_created_follows_that_rule(tmp_path):
    loaded = rules.load([_marked(tmp_path, "dre.json", id="dre", marcas=["dre_single_route"],
                                 derivadas={"ebit_ttm_yoy_panel": {"fontes": ["ebit_ttm"], "meses": [0, 12]}})], tmp_path)
    # the rule filled ebit_ttm of 2011-09, which gave a growth in 2012-09; the empty growth of 2012-12 became internal
    sources = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2011-09-30", "2012-09-30"], "variable": ["ebit_ttm", "ebit_ttm_yoy_panel"],
                            "mudou_valor": [True, True], "_marcas": [["dre"], []]})
    gate = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2012-12-31", "2014-06-30"], "variable": ["ebit_ttm_yoy_panel"] * 2,
                         "failure": [rules.NEIGHBOUR_FAILURE] * 2, "regra": [None, None]}, schema_overrides={"regra": pl.String})
    assert rules.neighbour_gaps(gate, loaded, sources)["regra"].to_list() == ["dre", None]


def test_series_companions_cause_and_own_marks_of_a_derived_column(tmp_path):
    loaded = rules.load([_marked(tmp_path, "vei.json", id="vei", marcas=["vehicle_"], causas=["vehicle_company_prior_year_stock"], colunas=["cfo_ttm"],
                                 colunas_derivadas={"cfo_ttm_yoy": {"fontes": ["cfo_ttm"], "meses": [0, 12]}, "roic_proxy": {"fontes": ["ebit_ttm"]}})], tmp_path)
    key = ["company_id", "reference_date"]
    cells = pl.DataFrame({"company_id": ["A", "B", "C"], "reference_date": ["2024-03-31", "2010-12-31", "2019-06-30"], "variable": ["cfo_ttm", "cfo_ttm", "roic_proxy"],
                          "mudou_valor": [True, True, True], "_marcas": [["vei"], ["vei"], ["vei"]]})
    old = pl.DataFrame({"company_id": ["A", "A", "B", "C"], "reference_date": ["2020-03-31", "2025-12-31", "2011-12-31", "2019-06-30"],
                        "cfo_ttm_yoy__gap": ["leading"] * 4, "cfo_ttm_yoy__gap_cause": ["basis_operand_restated"] * 4, "cfo_ttm_yoy": [0.1] * 4, "roic_proxy": [None] * 4},
                       schema_overrides={"roic_proxy": pl.Float64})
    new = old.with_columns(pl.Series("cfo_ttm_yoy__gap", ["never", "leading", "leading", "leading"]),
                           pl.Series("cfo_ttm_yoy__gap_cause", ["basis_operand_restated", "vehicle_company_prior_year_stock", "basis_operand_restated", "basis_operand_restated"]),
                           pl.Series("cfo_ttm_yoy", [0.1, 0.1, None, 0.1]), pl.Series("roic_proxy", [None, None, None, 0.07]))
    changes = pl.DataFrame({"coluna": ["cfo_ttm_yoy__gap", "cfo_ttm_yoy__gap_cause", "cfo_ttm_yoy", "roic_proxy"], "company_id": ["A", "A", "B", "C"], "linhas": [1] * 4},
                           schema_overrides={"linhas": pl.UInt32})
    out = rules.attach_columns(changes, loaded, old, new, key, cells=cells)
    # the operand of a gap whose new cause is the rule's follows it, even where no value of the series moved
    operand = rules.attach_columns(pl.DataFrame({"coluna": ["cfo_ttm_yoy__gap_operand"], "company_id": ["D"], "linhas": [1]}, schema_overrides={"linhas": pl.UInt32}), loaded,
                                   pl.DataFrame({"company_id": ["D"], "reference_date": ["2025-06-30"], "cfo_ttm_yoy__gap_operand": ["FY_DFP"], "cfo_ttm_yoy__gap_cause": ["x"]}),
                                   pl.DataFrame({"company_id": ["D"], "reference_date": ["2025-06-30"], "cfo_ttm_yoy__gap_operand": [None], "cfo_ttm_yoy__gap_cause": ["vehicle_company_prior_year_stock"]},
                                                schema_overrides={"cfo_ttm_yoy__gap_operand": pl.String}), key, cells=cells)
    assert operand["regra"].to_list() == ["vei"]
    # A: the class of the series moved (the rule changed cfo_ttm of A); the cause is the rule's; B: the source is 12 months before, outside the panel; C: own marks
    assert out["regra"].to_list() == ["vei", "vei", "vei", "vei"]


def test_the_rule_files_of_the_fifth_run_load_with_marks_first():
    from pathlib import Path

    names = ["acumulado_contraditado_20261209", "conflito_rotas_20261208", "dva_contradiz_20261211", "ebitda_divulgado_20261208", "identidade_lucro_20261208",
             "rota_dre_20261208", "veiculo_20261208_marcas", "versao_substituida_20261209"]
    loaded = rules.load([f"versionado/live/regras_release/{n}.json" for n in names], Path(__file__).resolve().parents[1])
    assert [r["id"] for r in loaded][-1] == "ebitda_divulgado_20261208" and all(rules.marked(r) for r in loaded[:-1])


def test_the_marks_of_a_company_whose_lists_are_all_empty_do_not_stop_the_batch(tmp_path):
    # rehearsal of 25/12/2026: nine integration partitions hold calculation_warnings as List(Null), and the first file of a batch gave its types to the others
    key = {"reference_date": ["2020-12-31"], "variable": ["ebit_ttm"]}
    pl.DataFrame({"company_id": ["A"], **key, "reasons": [["x"]], "calculation_warnings": [[]]}).write_parquet(tmp_path / "A.parquet")
    pl.DataFrame({"company_id": ["B"], **key, "reasons": [[]], "calculation_warnings": [["marca_da_regra"]], "formula": ["f"]}).write_parquet(tmp_path / "B.parquet")
    assert pl.read_parquet_schema(tmp_path / "A.parquet")["calculation_warnings"] == pl.List(pl.Null)
    cells = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2020-12-31"] * 2, "variable": ["ebit_ttm"] * 2})
    read = lambda order: dict(update._read_marks_source(tmp_path, order, cells).select("company_id", "_texto").iter_rows())
    texts = read(["A", "B"])
    assert "marca_da_regra" in texts["B"] and "f" in texts["B"].split() and "marca" not in texts["A"]  # B's formula too, a column A does not have
    assert texts == read(["B", "A"])
    assert update._read_marks_source(tmp_path, ["C"], cells) is None


@pytest.mark.parametrize("name", ["caixa_pela_dfc_20261223", "divida_outras_obrigacoes_20261223", "divida_pela_nota_20261224", "divida_pelas_filhas_20261223",
                                  "linha_documento_recente_20261224"])
def test_the_leverage_ratio_follows_the_net_debt_a_debt_or_cash_rule_changed(name):
    # rehearsal of 25/12/2026: the ratio is worked out after the balance and does not carry the rule's mark, only the net debt does (6,603 cells stopped the assembly)
    root = Path(__file__).resolve().parents[1]
    (rule,) = rules.load([f"versionado/live/regras_release/{name}.json"], root)
    ratios = {"net_debt_ebitda": "identified", **{f"net_debt_ebitda{e}_{kind}": kind for e in ("", "_estimated") for kind in ("identified", "with_leases", "without_leases")}}
    cell = lambda company, variable, marks: {"company_id": company, "reference_date": "2020-12-31", "variable": variable, "_marcas": marks}
    typed = {"_marcas": pl.List(pl.String)}
    frame = pl.DataFrame([cell(c, v, []) for c in "ABC" for v in ratios] + [cell("A", "roic", [])], schema_overrides=typed)
    for kind in ("identified", "with_leases", "without_leases"):
        sources = pl.DataFrame([cell("A", f"net_debt_{kind}", [rule["id"]]), cell("B", f"net_debt_{kind}", [])], schema_overrides=typed)
        covered = rules.attach_cells(frame, [rule], sources).filter(pl.col("regra").is_not_null())
        # not the ratios that read another net debt, nor B, whose net debt changed without the mark, nor C
        assert sorted(covered.select("company_id", "variable").rows()) == sorted(("A", v) for v, read in ratios.items() if read == kind)
    own = rules.attach_cells(pl.DataFrame([cell("C", "net_debt_ebitda", [rule["id"]])]), [rule], sources)
    assert own["regra"].to_list() == [rule["id"]]  # the ratio that does carry the mark is still covered
    assert rule["colunas_derivadas"] == rule["derivadas"]


def test_a_cell_takes_the_marks_of_what_its_formula_reads_along_the_chain(tmp_path):
    # rehearsal of 25/12/2026: averages, ratios and sums of quarters worked out after the rule do not carry its mark
    types = {"reasons": pl.List(pl.String), "calculation_warnings": pl.List(pl.String), "component_documents": pl.List(pl.String), "formula": pl.String,
             "calculation_route": pl.String, "result_available_from": pl.String}
    cell = lambda company, variable, value, formula=None, day="2020-12-31", mark=None, warnings=(), reasons=(): {
        "company_id": company, "reference_date": day, "variable": variable, "value": value, "formula": formula, "calculation_route": formula, "reasons": [mark] if mark else list(reasons),
        "calculation_warnings": list(warnings), "component_documents": [], "result_available_from": None}
    accepted, owners = rules.ACCEPTED, ("owners_equal_total_no_nci_proven",)

    def view(value, mark=None):
        rows = [cell("A", "assets_prior", value, "reported", mark=mark), cell("B", "assets_prior", value, "reported"), cell("A", "dda_quarter", value, "reported", "2020-06-30", mark),
                cell("A", "dda_ttm", value, accepted), cell("A", "net_income_total_ttm", value, "reported", mark=mark),
                cell("A", "net_income_owners_ttm", value, "reported", warnings=owners), cell("A", "stray", value, "reported"),
                # the total corrected, the split of the document no longer adds up to it (008575, 2020-09-30)
                cell("A", "net_income_owners_ytd", value, "reported", reasons=("accounting_reconciliation_divergence",)), cell("A", "net_income_total_ytd", value, "reported", mark=mark),
                cell("A", "unnamed_ratio", value, "ratio(assets_prior,cash)")]
        for company in "AB":
            rows += [cell(company, "assets_average", value, "average(assets,assets_prior)"), cell(company, "asset_turnover", value, "ratio(revenue_ttm,assets_average)")]
        return pl.DataFrame(rows, schema_overrides=types)
    view(1.0).write_parquet(tmp_path / "old.parquet")
    view(2.0, "marca_da_regra").write_parquet(tmp_path / "new.parquet")
    pl.DataFrame({"filing_date": ["2026-08-10"]}).write_parquet(tmp_path / "docs.parquet")
    loaded = rules.load([_rule(tmp_path, marcas=["marca_da_regra"], variaveis=["assets_*", "asset_*", "dda_*", "net_income_*", "stray"])], tmp_path)
    gate = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", rules=loaded, allowed_out=tmp_path / "ok.parquet",
                               sources_out=tmp_path / "moved.parquet")
    covered = {(r["company_id"], r["variable"]) for r in pl.read_parquet(tmp_path / "ok.parquet").iter_rows(named=True)}
    assert covered == {("A", v) for v in ("assets_prior", "assets_average", "asset_turnover", "dda_quarter", "dda_ttm", "net_income_total_ttm", "net_income_owners_ttm", "net_income_total_ytd", "net_income_owners_ytd")}
    assert gate["reescritas"] == 5  # company B, the cell that reads nothing of the rule, and the ratio the rule does not name
    marks = {(r["company_id"], r["variable"]): r["_marcas"] for r in pl.read_parquet(tmp_path / "moved.parquet").iter_rows(named=True)}
    assert marks["A", "asset_turnover"] == ["ebitda_dfc"] and marks["B", "asset_turnover"] == [] and marks["A", "stray"] == []
    restated = update.marked_changes(tmp_path / "old.parquet", tmp_path / "new.parquet", loaded, suffix="_restated")
    assert "asset_turnover_restated" in restated["variable"].to_list() and set(restated["company_id"]) == {"A"}


def test_empty_cells_whose_reasons_changed_and_the_scope_of_a_disclosed_value_follow_the_marks(tmp_path):
    key = {"company_id": ["A", "B"], "reference_date": ["2011-06-30", "2013-12-31"], "variable": ["cfo_ttm", "ebitda_ttm"]}
    old = pl.DataFrame({**key, "value": [None, 5.0], "result_available_from": [None, None], "reasons": [["missing"], []], "component_documents": [[], []]},
                       schema_overrides={"value": pl.Float64, "result_available_from": pl.String, "reasons": pl.List(pl.String), "component_documents": pl.List(pl.String)})
    old.write_parquet(tmp_path / "old.parquet")
    old.with_columns(pl.Series("reasons", [["missing", "twelve_month_flow_of_vehicle_company"], ["divulgado_sem_par"]])).write_parquet(tmp_path / "new.parquet")
    loaded = rules.load([_rule(tmp_path, "veiculo.json", id="veiculo", variaveis=["cfo_ttm"], colunas=["cfo_ttm"], marcas=["twelve_month_flow_of_vehicle_company"]),
                         _rule(tmp_path, "juiz.json", id="juiz", variaveis=["ebitda_ttm"], colunas=["ebitda_ttm", "ebitda_ttm__dda_scope"], marcas=["divulgado_sem_par"])], tmp_path)
    cells = update.marked_changes(tmp_path / "old.parquet", tmp_path / "new.parquet", loaded)
    assert sorted(zip(cells["company_id"], cells["mudou_valor"], cells["_marcas"].to_list())) == [("A", False, ["veiculo"]), ("B", False, ["juiz"])]
    panel = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2011-06-30", "2013-12-31"], "cfo_ttm__gap_cause": ["source_document_absent", None], "ebitda_ttm__dda_scope": [None, None]},
                         schema_overrides={"ebitda_ttm__dda_scope": pl.String})
    new = panel.with_columns(pl.Series("cfo_ttm__gap_cause", ["documentary_restriction_reviewed", None]), pl.Series("ebitda_ttm__dda_scope", [None, "divulgado_sem_par"]))
    changes = pl.DataFrame({"coluna": ["cfo_ttm__gap_cause", "ebitda_ttm__dda_scope"], "company_id": ["A", "B"], "linhas": [1, 1]}, schema_overrides={"linhas": pl.UInt32})
    assert rules.attach_columns(changes, loaded, panel, new, ["company_id", "reference_date"], cells=cells)["regra"].to_list() == ["veiculo", "juiz"]
    assert [rules.cell_name(c) for c in ("ebitda_ttm__source", "cfo_ttm_yoy__gap_operand", "revenue_ttm_yoy__prior_restated")] == ["ebitda_ttm", "cfo_ttm_yoy", "revenue_ttm_yoy__prior_restated"]


def test_a_rule_that_only_moves_dates_never_covers_a_changed_value(tmp_path):
    key = {"company_id": ["A", "B"], "reference_date": ["2018-06-30"] * 2, "variable": ["equity_controlling"] * 2}
    old = pl.DataFrame({**key, "value": [1.0, 1.0], "result_available_from": ["2018-07-24"] * 2, "component_documents": [["1"], ["1"]], "hypotheses_json": ["[]"] * 2})
    old.write_parquet(tmp_path / "old.parquet")
    late = '[{"hypothesis": "operand_surviving_version_filed_after_cutoff"}]'
    old.with_columns(pl.Series("value", [1.0, 2.0]), pl.lit("2019-09-16").alias("result_available_from"), pl.lit(late).alias("hypotheses_json")).write_parquet(tmp_path / "new.parquet")
    root = Path(__file__).resolve().parents[1]
    loaded = rules.load(["versionado/live/regras_release/data_tardia_herdada_20261224.json"], root)
    cells = update.marked_changes(tmp_path / "old.parquet", tmp_path / "new.parquet", loaded)
    assert cells.select("company_id", "mudou_valor", "_marcas").rows() == [("A", False, ["data_tardia_herdada_20261224"])]
    pl.DataFrame({"filing_date": ["2026-11-24"]}).write_parquet(tmp_path / "docs.parquet")
    gate = update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", rules=loaded)
    assert not gate["ok"] and gate["reescritas"] == 1
    # the variable enters the list of what was known later: the row is covered by the cell's own mark in A, and not in B, whose value changed too
    update.rewrite_gate(tmp_path / "old.parquet", str(tmp_path / "docs.parquet"), tmp_path / "new.parquet", rules=loaded, sources_out=tmp_path / "fontes.parquet")
    lists = {"variables_known_later": pl.List(pl.String)}
    panel = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2018-06-30"] * 2, "variables_known_later": [[], []]}, schema_overrides=lists)
    new = panel.with_columns(pl.Series("variables_known_later", [["equity_controlling"]] * 2))
    out = rules.summary_changes(panel, new, loaded, ["company_id", "reference_date"], pl.read_parquet(tmp_path / "fontes.parquet"))
    assert out.select("company_id", "regra").rows() == [("A", rules.SUMMARY_RULE), ("B", None)]
    with pytest.raises(rules.RuleError, match="so_data"):
        rules.load([_rule(tmp_path, "x.json", id="x", so_data=True)], tmp_path)


def test_a_marked_rule_of_the_sixth_run_that_names_a_variable_names_its_restated_column():
    from marketdata.services.panel_release import RESTATED_VARS

    root = Path(__file__).resolve().parents[1]
    names = json.loads((root / "config/fase_f/rodada6.json").read_text("utf8"))
    names = next(v for v in _walk(names, "regras_release_novas"))
    for rule in rules.load(names, root):
        if rules.marked(rule) and not rule.get("so_epoca"):  # a que só age na época não cita a reapresentada (rules.load confere)
            both = {**dict.fromkeys(rule["colunas"]), **rule.get("colunas_derivadas", {})}
            assert not [v for v in RESTATED_VARS if v in both and not any(fnmatchcase(v + "_restated", p) for p in both)], rule["id"]


def test_a_rule_of_the_point_in_time_view_only_names_no_restated_column(tmp_path):
    fields = {"id": "x", "marcas": ["m"], "so_epoca": True}
    ok = {"y": {"fontes": ["ebit_ttm", "ebit_ttm_restated"]}}
    assert rules.load([_rule(tmp_path, "x.json", **fields, colunas_derivadas=ok)], tmp_path)
    for wrong in ({"colunas": ["ebit_ttm_restated"]}, {"colunas_derivadas": {"y": {"fontes": ["ebit_ttm_restated"]}}}, {"so_epoca": False}):
        with pytest.raises(rules.RuleError, match="so_epoca"):
            rules.load([_rule(tmp_path, "x.json", **{**fields, **wrong})], tmp_path)


def _walk(node, name):
    if isinstance(node, dict):
        for key, value in node.items():
            if key == name:
                yield value
            yield from _walk(value, name)


@pytest.mark.parametrize("before, after, file, column, day, rule", [
    ({}, {"result_available_from": "2019-09-16", "hypotheses_json": "late"}, "data", "cfo_ttm__route_class", "2018-06-30", "data"),
    ({}, {"result_available_from": "2019-09-16", "hypotheses_json": "late"}, "data", "cfo_ttm__gap_cause", "2013-12-31", None),  # another date of the series
    ({"hypotheses_json": "late"}, {"hypotheses_json": "late", "calculation_route": "r2"}, "data", "cfo_ttm__route_class", "2018-06-30", None),  # the date is the same
    ({"hypotheses_json": "late"}, {"hypotheses_json": "late", "calculation_route": "r2", "result_available_from": "2019-09-16"}, "data", "cfo_ttm__route_class", "2018-06-30", None),
    ({"value": None, "reasons": ["x"], "hypotheses_json": "late"}, {"value": None, "reasons": ["y"], "hypotheses_json": "late"}, "data", "cfo_ttm__gap_cause", "2018-06-30", None),
    ({"value": None, "reasons": ["x"]}, {"value": None, "reasons": ["x", "vehicle"]}, "veiculo", "cfo_ttm__gap_cause", "2018-06-30", "veiculo"),
    ({"value": None, "reasons": ["x"]}, {"value": None, "reasons": ["x", "vehicle"]}, "veiculo", "cfo_ttm__gap_cause", "2013-12-31", None)])
def test_a_date_or_a_reason_that_moved_alone_answers_for_its_own_cell_only(tmp_path, before, after, file, column, day, rule):
    schema = {"value": pl.Float64, "reasons": pl.List(pl.String), "component_documents": pl.List(pl.String)}
    base = {"company_id": "A", "reference_date": "2018-06-30", "variable": "cfo_ttm", "value": 1.0, "result_available_from": "2018-07-24", "calculation_route": "r1", "reasons": [],
            "component_documents": [], "hypotheses_json": "[]"}
    for name, change in (("old", before), ("new", after)):
        pl.DataFrame([base | change], schema_overrides=schema).write_parquet(tmp_path / f"{name}.parquet")
    loaded = {"data": lambda: rules.load([_rule(tmp_path, "data.json", id="data", variaveis=["*"], colunas=["*"], marcas=["late"], so_data=True)], tmp_path),
              "veiculo": lambda: rules.load([_rule(tmp_path, "v.json", id="veiculo", variaveis=["cfo_ttm"], colunas=["cfo_ttm"], marcas=["vehicle"])], tmp_path)}[file]()
    cells = update.marked_changes(tmp_path / "old.parquet", tmp_path / "new.parquet", loaded)
    days = ["2013-12-31", "2018-06-30"]
    panel = pl.DataFrame({"company_id": ["A", "A"], "reference_date": days, column: ["a", "a"]})
    new = panel.with_columns(pl.Series(column, ["b" if d == day else "a" for d in days]))
    changes = pl.DataFrame({"coluna": [column], "company_id": ["A"], "linhas": [1]}, schema_overrides={"linhas": pl.UInt32})
    assert rules.attach_columns(changes, loaded, panel, new, ["company_id", "reference_date"], cells=cells)["regra"].to_list() == [rule]


def test_the_followers_of_the_agreement_rule_are_covered_through_their_leader():
    # 010472 in 2016-06 (26/12/2026): total net income kept by the agreement carries the mark, and the owners' net income, already on that route, does not
    rule = json.loads((Path(__file__).resolve().parents[1] / "versionado/live/regras_release/rota_dre_acordo_20261225.json").read_text("utf8"))
    rows = [("C", "2016-06-30", "net_income_total_ttm", [rule["id"]]), ("C", "2016-06-30", "net_income_owners_ttm", []), ("C", "2016-06-30", "round7__ebit_ttm", []),
            ("C", "2016-09-30", "net_income_owners_ttm", [rule["id"]]), ("D", "2016-06-30", "net_income_owners_ttm", [])]
    cells = pl.DataFrame(rows, schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "_marcas": pl.List(pl.String)}, orient="row")
    found = {r[:3]: r[3] for r in rules.attach_cells(cells, [rule], cells).select("company_id", "reference_date", "variable", "regra").iter_rows()}
    assert found[("C", "2016-06-30", "net_income_owners_ttm")] == rule["id"]
    assert found[("C", "2016-09-30", "net_income_owners_ttm")] == rule["id"]  # its own mark still counts
    assert found[("C", "2016-06-30", "round7__ebit_ttm")] is None  # its leader did not change
    assert found[("D", "2016-06-30", "net_income_owners_ttm")] is None
