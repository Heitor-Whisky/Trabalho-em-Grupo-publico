"""Base viva sobre o painel da rodada3 (data/audits/base_rodada3_20261201): a classificação das células do painel e da formação, a prova da troca de demonstração da Smart Fit
e o filtro das correções da v17, com dados sintéticos (nada lê C:/ nem data/live)."""
import importlib.util
import sys
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "data/audits/base_rodada3_20261201"
RULES = [{"id": "r1", "colunas": ["ebitda", "ebitda_margin"], "variaveis": ["ebitda"], "colunas_derivadas": {"ebitda_margin": {"fontes": ["ebitda"]}}, "derivadas": {}}]


@pytest.fixture(scope="module")
def mods():
    """comum e comparar_formacao carregados da pasta; a entrada ``comum`` de sys.modules (outras pastas têm um comum.py) e sys.path voltam como estavam."""
    saved, path = sys.modules.pop("comum", None), list(sys.path)
    sys.path.insert(0, str(FOLDER))
    try:
        out = {}
        for name in ("comum", "comparar_formacao"):
            spec = importlib.util.spec_from_file_location(name if name == "comum" else f"{name}_rodada3", FOLDER / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            if name == "comum":
                sys.modules["comum"] = module
            spec.loader.exec_module(module)
            out[name] = module
        yield out
    finally:
        sys.path[:] = path
        sys.modules.pop("comum", None)
        if saved is not None:
            sys.modules["comum"] = saved


def _panels(c):
    sf = c.SMARTFIT
    old = pl.DataFrame({"company_id": ["A", "A", sf, sf], "reference_date": ["2024-03-31", "2024-06-30", "2024-03-31", "2024-06-30"],
                        "ebitda": [10.0, 20.0, 5.0, 6.0], "ebitda_margin": [0.1, 0.2, 0.5, 0.6], "foo": [1.0, 1000.0, 7.0, 8.0]})
    new = pl.DataFrame({"company_id": ["A", "A", sf, sf, sf], "reference_date": ["2024-03-31", "2024-06-30", "2024-03-31", "2024-06-30", "2024-09-30"],
                        "ebitda": [12.0, 20.0, 5.0, 6.0, 9.0], "ebitda_margin": [0.12, 0.3, 0.5, 0.6, 0.9], "foo": [1.0, 1000.0000000001, 7.5, 8.5, 9.0],
                        "caixa": [1.0, 2.0, 3.0, 4.0, 5.0]})
    sources = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "mudou_valor": pl.Boolean})
    out_rows = pl.DataFrame({"company_id": [sf], "reference_date": ["2024-03-31"]})
    return old, new, sources, out_rows


def test_panel_cells_classes(mods):
    c = mods["comum"]
    old, new, sources, out_rows = _panels(c)
    cells, added, new_keys = c.panel_cells(old, new, RULES, sources, [c.SMARTFIT], out_rows)
    got = {(r["company_id"], r["reference_date"], r["coluna"]): (r["classe"], r["regra"]) for r in cells.iter_rows(named=True)}
    assert got == {("A", "2024-03-31", "ebitda"): (c.RULE, "r1"),  # direta
                   ("A", "2024-03-31", "ebitda_margin"): (c.RULE, "r1"),  # derivada: a fonte mudou na mesma data
                   ("A", "2024-06-30", "ebitda_margin"): (c.NO_CAUSE, None),  # derivada sem fonte mudada
                   ("A", "2024-06-30", "foo"): (c.NOISE_CLASS, None),  # abaixo de 1e-9 com piso 1: o release não a contou
                   (c.SMARTFIT, "2024-03-31", "foo"): (c.SF_OUT, None), (c.SMARTFIT, "2024-06-30", "foo"): (c.SF_NEW, None)}
    assert added == ["caixa"] and new_keys.rows() == [(c.SMARTFIT, "2024-09-30")]


def test_panel_cells_refuses_new_key_outside_the_new_entry(mods):
    c = mods["comum"]
    old, new, sources, out_rows = _panels(c)
    stray = new.filter(pl.col("company_id") == "A").head(1).with_columns(pl.lit("2024-12-31").alias("reference_date"))
    with pytest.raises(SystemExit, match="entrada nova"):
        c.panel_cells(old, pl.concat([new, stray]), RULES, sources, [c.SMARTFIT], out_rows)
    with pytest.raises(SystemExit, match="ausente"):
        c.panel_cells(old, new.filter(pl.col("company_id") == "A"), RULES, sources, [c.SMARTFIT], out_rows)


def _cells(c):
    return pl.DataFrame({"company_id": ["A", "A", "B"], "reference_date": ["2024-03-31", "2024-06-30", "2024-03-31"], "coluna": ["revenue_ttm", "foo", "bar"],
                         "antes": ["10.0", "1.0", "3"], "depois": [None, "1.0000000000001", "4"], "classe": [c.RULE, c.NOISE_CLASS, c.RULE], "regra": ["r1", None, "r1"]})


def test_split_corrections_removes_only_rule_cells(mods):
    c = mods["comum"]
    corrections = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2024-03-31", "2023-12-31"], "variable": ["revenue_ttm", "revenue_ttm"],
                                "action": ["set_na", "set_na"], "reason": ["mistura de bases", "outra"]})
    kept, removed = c.split_corrections(corrections, _cells(c))
    assert kept.columns == corrections.columns and kept.rows() == [("A", "2023-12-31", "revenue_ttm", "set_na", "outra")]
    assert removed.columns == c.REMOVED_COLUMNS
    assert removed.select("variable", "valor_painel_bloco8_3", "valor_painel_rodada3", "classe", "regra").rows() == [("revenue_ttm", "10.0", None, c.RULE, "r1")]


def test_split_corrections_stops_on_a_cell_changed_without_rule(mods):
    c = mods["comum"]
    corrections = pl.DataFrame({"company_id": ["A"], "reference_date": ["2024-06-30"], "variable": ["foo"], "action": ["set_na"], "reason": ["x"]})
    with pytest.raises(SystemExit, match="sem regra"):
        c.split_corrections(corrections, _cells(c))


def test_panel_sources_maps_market_copies(mods):
    f = mods["comparar_formacao"]
    out = f.panel_sources(["company_id", "formation_date", "reference_date", "ebitda", "market_value", "v10d_market_value", "retorno"],
                          ["company_id", "reference_date", "ebitda", "market_value"])
    assert out == {"company_id": None, "formation_date": None, "reference_date": "reference_date", "ebitda": "ebitda", "market_value": None,
                   "v10d_market_value": "market_value", "retorno": None}


def test_classify_cells(mods):
    c, f = mods["comum"], mods["comparar_formacao"]
    diff = pl.DataFrame({"company_id": ["A", "A", "A", "B", c.SMARTFIT], "formation_date": ["2024-06-30"] * 3 + ["2024-06-30", "2024-06-30"],
                         "reference_date": ["2024-03-31", "2024-03-31", "2024-03-31", "2024-03-31", "2023-12-31"], "coluna": ["revenue_ttm", "retorno", "ebitda", "bar", "foo"],
                         "antes": ["10.0", "1", "2", "3", "5"], "depois": [None, "2", "3", "5", "6"]})
    sources = {"revenue_ttm": "revenue_ttm", "retorno": None, "ebitda": "ebitda", "bar": "bar", "foo": "foo"}
    rows = pl.DataFrame({"company_id": [c.SMARTFIT], "formation_date": ["2024-06-30"]})
    out = f.classify_cells(diff, _cells(c), sources, rows, f.PANEL_TABLE)
    got = {(r["company_id"], r["coluna"]): (r["classe"], r["regra"], r["prova"]) for r in out.iter_rows(named=True)}
    assert got[("A", "revenue_ttm")][:2] == (c.RULE, "r1")  # cópia fiel de célula classificada
    assert got[("A", "retorno")] == (c.NO_CAUSE, None, "coluna fora do painel")
    assert got[("A", "ebitda")] == (c.NO_CAUSE, None, "célula do painel igual nos dois releases")
    assert got[("B", "bar")] == (c.NO_CAUSE, None, "cópia infiel da célula do painel")  # o painel foi de 3 a 4, a formação de 3 a 5
    assert got[(c.SMARTFIT, "foo")][:2] == (c.SF_OUT, c.REFERENCE_CHANGE)
    assert out.columns == list(f.CELL_COLUMNS)


def test_prove_reference_changes(mods):
    c, f = mods["comum"], mods["comparar_formacao"]
    sf = c.SMARTFIT
    entries = [{"document_id": 124210, "document_key": "DFP|2022|1", "substituta": "DFP|2022|2"}]
    documents = pl.DataFrame({"document_key": ["DFP|2022|2"], "filing_date": ["2023-05-10"]})
    old_panel = pl.DataFrame({"company_id": [sf, sf], "reference_date": ["2022-09-30", "2022-12-31"], "observation_document": ["ITR|2022|1", "DFP|2022|1"],
                              "knowledge_date": ["2022-11-10", "2023-03-20"]})
    new_panel = old_panel.with_columns(pl.when(pl.col("reference_date") == "2022-12-31").then(pl.lit("DFP|2022|2")).otherwise(pl.col("observation_document"))
                                       .alias("observation_document"),
                                       pl.when(pl.col("reference_date") == "2022-12-31").then(pl.lit("2023-05-10")).otherwise(pl.col("knowledge_date")).alias("knowledge_date"))

    def chooser(panel, when, maximum_age):  # o seletor da formação, imitado: no painel novo a DFP ainda não foi entregue em 31/03/2023
        late = "DFP|2022|2" in panel["observation_document"].to_list()
        return {sf: "2022-09-30" if late else "2022-12-31"}

    changed = pl.DataFrame({"company_id": [sf, "A"], "formation_date": ["2023-03-31", "2023-03-31"], "referencia_antes": ["2022-12-31", "2022-12-31"],
                            "referencia_depois": ["2022-09-30", "2022-09-30"]})
    out = f.prove_reference_changes(changed, old_panel, new_panel, documents, entries, 200, chooser=chooser)
    assert out["provada"].to_list() == [True, False]
    assert out["prova"][1] == "troca de demonstração fora da Smart Fit"
    late = f.prove_reference_changes(changed.head(1).with_columns(pl.lit("2023-06-30").alias("formation_date")), old_panel, new_panel, documents, entries, 200,
                                     chooser=chooser)
    assert late["provada"].to_list() == [False]  # entregue antes da formação: a troca não vem da versão retirada
    other = f.prove_reference_changes(changed.head(1), old_panel, new_panel, documents, [{**entries[0], "substituta": "DFP|2022|3"}], 200, chooser=chooser)
    assert other["provada"].to_list() == [False]  # o painel novo não lê a substituta declarada


def test_table_diff_and_new_columns(mods):
    f = mods["comparar_formacao"]
    key = ["company_id", "formation_date"]
    old = pl.DataFrame({"company_id": ["A", "B", "C"], "formation_date": ["2024-06-30"] * 3, "x": [1.0, None, 3.0], "d": ["2024-03-31 00:00:00", "2024-03-31", "z"]})
    new = pl.DataFrame({"company_id": ["A", "B", "D"], "formation_date": ["2024-06-30"] * 3, "x": [1.0, 2.0, 4.0], "d": ["2024-03-31", "2024-03-31", "z"]})
    only_old, only_new, cells = f.table_diff(old, new, key, ["x", "d"])
    assert only_old["company_id"].to_list() == ["C"] and only_new["company_id"].to_list() == ["D"]
    assert cells.select("company_id", "coluna", "antes", "depois").rows() == [("B", "x", None, "2.0")]  # data à meia-noite = o dia
    frame = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2024-03-31", "2024-03-31"], "caixa": [1.0, 2.0], "outra": [1.0, 1.0]})
    panel = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2024-03-31", "2024-03-31"], "caixa": [1.0, 2.5]})
    assert f.new_column_mismatches(frame, ["caixa", "outra"], {"caixa": "caixa", "outra": "outra"}, panel, ["caixa"]) == {"caixa": 1, "outra": -1}
