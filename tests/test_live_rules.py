"""Rule releases: the rule file, the rewrite gate with rules, and the check that holds every other company to the rules' columns and variables."""
import json

import polars as pl
import pytest

from marketdata.live import release, rules, update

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
    new = pl.read_csv(root / "data/audits/contas_20261130/dicionario_variaveis_novas.csv", infer_schema_length=0)
    v17 = pl.read_parquet(root / "data/exports/v17_20261030/dicionario.parquet")
    assert new.columns == v17.columns and not set(new["variable"]) & set(v17["variable"])
    assert sorted(new["variable"]) == ["cash_and_investments", "net_debt_identified_with_investments", "short_term_investments"]
