"""Base viva sobre o painel da rodada3 (data/audits/base_rodada3_20261201): a classificação das células do painel e da formação, a prova da Smart Fit (troca de
demonstração e entrada nova), o filtro das correções da v17, as camadas (montar.py) e as checagens da trava depois da trava-mestra, com dados sintéticos (nada lê C:/ nem
data/live; as pastas que a trava lê são trocadas por tmp_path)."""
import importlib.util
import sys
from pathlib import Path

import polars as pl
import pytest

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "versionado/audits/base_rodada3_20261201"
MONTAR = ROOT / "versionado/research/base_viva_rodada3_20261201/montar.py"
RULES = [{"id": "r1", "colunas": ["ebitda", "ebitda_margin"], "variaveis": ["ebitda"], "colunas_derivadas": {"ebitda_margin": {"fontes": ["ebitda"]}}, "derivadas": {}}]


@pytest.fixture(scope="module")
def mods():
    """comum, comparar_formacao, trava e montar.py carregados da pasta; a entrada ``comum`` de sys.modules (outras pastas têm um comum.py) e sys.path voltam como estavam."""
    saved, path = sys.modules.pop("comum", None), list(sys.path)
    sys.path.insert(0, str(FOLDER))
    try:
        out = {}
        for name, file in (("comum", FOLDER / "comum.py"), ("comparar_formacao", FOLDER / "comparar_formacao.py"), ("trava", FOLDER / "trava.py"), ("montar", MONTAR)):
            spec = importlib.util.spec_from_file_location(name if name == "comum" else f"{name}_rodada3", file)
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
    old = pl.DataFrame({"company_id": ["A", "A", sf, sf, sf], "reference_date": ["2024-03-31", "2024-06-30", "2024-03-31", "2024-06-30", "2024-12-31"],
                        "ebitda": [10.0, 20.0, 5.0, 6.0, 1.0], "ebitda_margin": [0.1, 0.2, 0.5, 0.6, 0.1], "foo": [1.0, 1000.0, 7.0, 8.0, 2.0]})
    new = pl.DataFrame({"company_id": ["A", "A", sf, sf, sf, sf], "reference_date": ["2024-03-31", "2024-06-30", "2024-03-31", "2024-06-30", "2024-12-31", "2024-09-30"],
                        "ebitda": [12.0, 20.0, 5.0, 6.0, 1.5, 9.0], "ebitda_margin": [0.12, 0.3, 0.5, 0.6, 0.1, 0.9], "foo": [1.0, 1000.0000000001, 7.5, 8.5, 3.0, 9.0],
                        "caixa": [1.0, 2.0, 3.0, 4.0, 5.0, 6.0]})
    sources = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "mudou_valor": pl.Boolean})
    out_rows = pl.DataFrame({"company_id": [sf], "reference_date": ["2024-03-31"]})
    # a referência 2023-06-30 cita um documento novo: prova 2024-06-30 (12 meses depois); 2024-12-31 fica sem prova
    proven = pl.DataFrame({"company_id": [sf], "reference_date": ["2023-06-30"], "prova": ["linhagem da rodada3 (revenue_ttm) cita DOC|2"]})
    return old, new, sources, out_rows, proven


def test_panel_cells_classes(mods):
    c = mods["comum"]
    old, new, sources, out_rows, proven = _panels(c)
    cells, added, new_keys = c.panel_cells(old, new, RULES, sources, [c.SMARTFIT], out_rows, proven)
    got = {(r["company_id"], r["reference_date"], r["coluna"]): (r["classe"], r["regra"]) for r in cells.iter_rows(named=True)}
    assert got == {("A", "2024-03-31", "ebitda"): (c.RULE, "r1"),  # direta
                   ("A", "2024-03-31", "ebitda_margin"): (c.RULE, "r1"),  # derivada: a fonte mudou na mesma data
                   ("A", "2024-06-30", "ebitda_margin"): (c.NO_CAUSE, None),  # derivada sem fonte mudada
                   ("A", "2024-06-30", "foo"): (c.NOISE_CLASS, None),  # abaixo de 1e-9 com piso 1: o release não a contou
                   (c.SMARTFIT, "2024-03-31", "foo"): (c.SF_OUT, None), (c.SMARTFIT, "2024-06-30", "foo"): (c.SF_NEW, None),
                   (c.SMARTFIT, "2024-12-31", "ebitda"): (c.RULE, "r1"),  # Smart Fit sem prova: a regra vale para ela como para qualquer companhia
                   (c.SMARTFIT, "2024-12-31", "foo"): (c.NO_CAUSE, None)}  # Smart Fit sem prova nem regra: sem causa
    proofs = {(r["company_id"], r["reference_date"], r["coluna"]): r["prova"] for r in cells.iter_rows(named=True)}
    assert proofs[(c.SMARTFIT, "2024-06-30", "foo")] == "linhagem da rodada3 (revenue_ttm) cita DOC|2"
    assert proofs[(c.SMARTFIT, "2024-03-31", "foo")] == c.SF_OUT_PROOF and proofs[(c.SMARTFIT, "2024-12-31", "foo")] is None
    assert added == ["caixa"] and new_keys.rows() == [(c.SMARTFIT, "2024-09-30")]


def test_panel_cells_derived_rule_by_row_on_a_large_shuffled_panel(mods):
    """A regra derivada vai para a célula certa mesmo com muitas linhas fora de ordem (a junção é feita no próprio quadro, não por série solta)."""
    c = mods["comum"]
    n = 3000
    companies = [f"C{i:04d}" for i in range(n)]
    old = pl.DataFrame({"company_id": companies, "reference_date": ["2024-03-31"] * n, "ebitda": [1.0] * n, "ebitda_margin": [0.1] * n}).sample(fraction=1.0, shuffle=True, seed=3)
    moved = set(companies[::7])
    new = old.with_columns(pl.when(pl.col("company_id").is_in(sorted(moved))).then(pl.lit(2.0)).otherwise(pl.col("ebitda")).alias("ebitda"),
                           pl.lit(0.2).alias("ebitda_margin")).sample(fraction=1.0, shuffle=True, seed=5)
    sources = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "mudou_valor": pl.Boolean})
    empty = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String})
    cells, _, _ = c.panel_cells(old, new, RULES, sources, [c.SMARTFIT], empty, pl.DataFrame(schema=c.PROOF_SCHEMA))
    margin = cells.filter(pl.col("coluna") == "ebitda_margin")
    assert set(margin.filter(pl.col("classe") == c.RULE)["company_id"]) == moved
    assert set(margin.filter(pl.col("classe") == c.NO_CAUSE)["company_id"]) == set(companies) - moved


def test_smartfit_proof_documents_and_references(mods):
    c = mods["comum"]
    sf = c.SMARTFIT
    entries = [{"document_id": "1", "document_key": f"{sf}|DFP|2022-12-31|1|1", "substituta": f"{sf}|DFP|2022-12-31|2|2"}]
    new_docs = pl.DataFrame({"company_id": [sf, sf, sf, "A"], "document_key": [f"{sf}|DFP|2022-12-31|2|2", f"{sf}|ITR|2026-09-30|1|9", f"{sf}|ITR|2024-03-31|1|5", "A|X|1"],
                             "document_id": ["2", "9", "5", "77"]})
    old_docs = pl.DataFrame({"document_key": [f"{sf}|DFP|2022-12-31|2|2", f"{sf}|ITR|2024-03-31|1|5", "A|X|1"]})
    docs = c.proof_documents(new_docs, old_docs, entries)
    assert docs == {f"{sf}|DFP|2022-12-31|2|2", "2", f"{sf}|ITR|2026-09-30|1|9", "9"}  # a substituta e o documento ausente do bloco8_3; nada de outra companhia
    panel = pl.DataFrame({"company_id": [sf, sf, sf], "reference_date": ["2022-12-31", "2024-03-31", "2026-09-30"], "observation_document": ["2", "5", "x"]})
    lineage = pl.DataFrame({"company_id": [sf, sf], "reference_date": ["2026-09-30", "2024-03-31"], "variable": ["revenue_ttm", "assets"],
                            "observation_document": ["x", "5"], "component_documents": [[f"{sf}|ITR|2026-09-30|1|9"], ["5"]]})
    proven = c.proven_references(panel, lineage, docs)
    assert proven.rows() == [(sf, "2022-12-31", "painel da rodada3 observa 2"), (sf, "2026-09-30", f"linhagem da rodada3 (revenue_ttm) cita {sf}|ITR|2026-09-30|1|9")]
    frame = pl.DataFrame({"company_id": [sf, sf, sf], "reference_date": ["2023-12-31", "2024-03-31", "2027-09-30"], "x": [1, 2, 3]})
    out = c.attach_proof(frame, proven)
    assert out["x"].to_list() == [1, 2, 3] and out["@prova_sf"].to_list() == ["painel da rodada3 observa 2", None, proven["prova"][1]]


def test_attach_proof_keeps_rows_aligned(mods):
    c = mods["comum"]
    n = 5000
    frame = pl.DataFrame({"company_id": [f"C{i % 50}" for i in range(n)], "reference_date": [f"20{10 + i % 12}-12-31" for i in range(n)], "i": list(range(n))}).sample(
        fraction=1.0, shuffle=True, seed=11)
    proven = pl.DataFrame({"company_id": ["C3", "C7"], "reference_date": ["2015-12-31", "2020-12-31"], "prova": ["p3", "p7"]})
    out = c.attach_proof(frame, proven)
    assert out["i"].to_list() == frame["i"].to_list()
    expected = {("C3", "2015-12-31"): "p3", ("C3", "2016-12-31"): "p3", ("C7", "2020-12-31"): "p7", ("C7", "2021-12-31"): "p7"}
    assert all(expected.get((r["company_id"], r["reference_date"])) == r["@prova_sf"] for r in out.iter_rows(named=True))


def test_panel_cells_refuses_new_key_outside_the_new_entry(mods):
    c = mods["comum"]
    old, new, sources, out_rows, proven = _panels(c)
    stray = new.filter(pl.col("company_id") == "A").head(1).with_columns(pl.lit("2024-12-31").alias("reference_date"))
    with pytest.raises(SystemExit, match="entrada nova"):
        c.panel_cells(old, pl.concat([new, stray]), RULES, sources, [c.SMARTFIT], out_rows, proven)
    with pytest.raises(SystemExit, match="ausente"):
        c.panel_cells(old, new.filter(pl.col("company_id") == "A"), RULES, sources, [c.SMARTFIT], out_rows, proven)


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


# --- montar.py: as camadas ------------------------------------------------------------------------------------------------------------------------

def test_keyed_diff_refuses_a_new_or_removed_column(mods):
    m = mods["montar"]
    old = pl.DataFrame({"company_id": ["A"], "reference_date": ["2024-03-31"], "variable": ["x"], "value": [1.0]})
    with pytest.raises(SystemExit, match="colunas"):
        m.keyed_diff(old, old.with_columns(pl.lit("y").alias("nova")), ["company_id", "reference_date", "variable"])
    with pytest.raises(SystemExit, match="colunas"):
        m.keyed_diff(old, old.drop("value"), ["company_id", "reference_date", "variable"])
    assert m.keyed_diff(old, old.with_columns(pl.lit(2.0).alias("value")), ["company_id", "reference_date", "variable"])["@valor"].to_list() == [True]


def test_layer_classify_cells_needs_smartfit_proof(mods):
    c, m = mods["comum"], mods["montar"]
    sf = c.SMARTFIT
    cell = ["company_id", "reference_date", "variable"]
    old = pl.DataFrame({"company_id": [sf, sf, sf], "reference_date": ["2023-03-31", "2024-03-31", "2025-06-30"], "variable": ["assets"] * 3, "value": [1.0, 2.0, 3.0]})
    new = old.with_columns(pl.col("value") + 1)
    tracked = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "mudou_valor": pl.Boolean})
    out_rows = pl.DataFrame({"company_id": [sf], "reference_date": ["2023-03-31"]})
    proven = pl.DataFrame({"company_id": [sf], "reference_date": ["2024-03-31"], "prova": ["painel da rodada3 observa 9"]})
    got = m.classify_cells(m.keyed_diff(old, new, cell), "metadados", RULES, tracked, out_rows, proven)
    assert {r["reference_date"]: (r["classe"], r["prova"]) for r in got.iter_rows(named=True)} == {
        "2023-03-31": (c.SF_OUT, c.SF_OUT_PROOF), "2024-03-31": (c.SF_NEW, "painel da rodada3 observa 9"), "2025-06-30": (c.NO_CAUSE, None)}


# --- trava.py: as checagens depois da trava-mestra ----------------------------------------------------------------------------------------------

def _lock_cells(rows):
    columns = ["company_id", "formation_date", "coluna", "mudanca", "valor_a", "valor_b", "variacao_relativa", "causa", "situacao"]
    return pl.DataFrame([dict(zip(columns, r)) for r in rows], schema={c: pl.String for c in columns})


def test_noise_only_value_to_value_and_metadata_never_moves_a_value(mods):
    t, c = mods["trava"], mods["comum"]
    table = _lock_cells([("A", "2024-06-30", "roa_pct", "valor_valor", "1.0", "1.000000001", "1e-9", c.NOISE_CLASS, "com_causa"),
                         ("A", "2024-06-30", "ln_assets", "valor_na", "1.0", None, None, c.NOISE_CLASS, "com_causa"),  # ruído não pode levar a NA
                         ("A", "2024-06-30", "complete_basico", "valor_valor", "true", "false", None, c.NOISE_CLASS, "com_causa"),  # nem trocar um booleano
                         ("B", "2024-06-30", "roa_pct", "valor_valor", "1.0", "2.0", "0.5", "camadas_linhagem_metadado", "com_causa"),  # metadado não move valor
                         ("C", "2024-06-30", "roa_pct", "valor_valor", "1.0", "2.0", "0.5", "camadas_linhagem_metadado", "com_causa"),  # salvo com a formação
                         ("D", "2024-06-30", "flag", "valor_valor", "true", "false", None, "camadas_marcas_metadado", "com_causa")])  # booleano: não é valor
    rows = pl.DataFrame({"company_id": ["C"], "formation_date": ["2024-06-30"]})
    out = t.cell_checks(table, rows)
    assert (out["ruido_fora_de_valor_valor"], out["metadado_com_valor_sem_formacao"], out["ok"]) == (2, 1, False)
    assert [r[0] for r in out["exemplos_metadado"]] == ["B"]
    cells = pl.DataFrame({"tabela": ["painel_formacao.parquet"] * 3, "company_id": ["C", "E", "F"], "formation_date": ["2024-06-30"] * 3,
                          "classe": [c.RULE, c.NOISE_CLASS, c.SF_NEW]})
    assert t.formation_rows(cells).sort("company_id").rows() == [("C", "2024-06-30"), ("F", "2024-06-30")]  # ruído não conta


def test_correction_cells_only_the_removed_variable_and_the_notes(mods):
    t = mods["trava"]
    removed = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2024-03-31", "2024-06-30"], "variable": ["revenue_ttm", "asset_turnover_ttm"], "x": ["1", "2"]})
    got = sorted(t.correction_cells(removed).rows())
    assert got == [("A", "2024-03-31", "revenue_ttm"), ("A", "2024-03-31", "value_corrections"), ("A", "2024-06-30", "asset_turnover_ttm"),
                   ("A", "2024-06-30", "value_corrections")]  # nem cfo_ttm nem cfo_assets_ttm


def test_noise_only_limits(mods):
    t = mods["trava"]
    columns = ["arquivo", "variable", "signal_date", "coluna", "mudanca", "valor_a", "valor_b", "variacao_relativa", "situacao"]
    limits = pl.DataFrame([dict(zip(columns, r)) for r in [
        ("l", "roa_pct", "2024-06-30", "lower", "valor_valor", "1.0", "1.05", "0.0476", "com_causa"),  # só ruído na data, 5%: reprova
        ("l", "roa_pct", "2024-06-30", "upper", "valor_valor", "1.0", "1.000000001", "1e-9", "com_causa"),  # só ruído, no limite do ruído
        ("l", "ln_assets", "2024-06-30", "lower", "valor_valor", "1.0", "1.05", "0.0476", "com_causa"),  # outra causa na data
        ("l", "roa_pct", "2024-09-30", "(linha)", "linha_nova", None, None, None, "com_causa")]], schema={c: pl.String for c in columns})
    drivers = pl.DataFrame({"variable": ["ln_assets"], "signal_date": ["2024-06-30"]})
    assert t.noise_only_limits(limits, drivers).select("variable", "coluna").rows() == [("roa_pct", "lower")]


def test_limit_drivers_leave_the_noise_out(mods, tmp_path, monkeypatch):
    t, c = mods["trava"], mods["comum"]
    for side in ("a", "b"):
        (tmp_path / side).mkdir()
        pl.DataFrame({"company_id": ["A", "B"], "formation_date": ["2024-06-30", "2024-06-30"], "signal_date": ["2024-06-30", "2024-06-30"]}).write_parquet(
            tmp_path / side / "base_principal.parquet")
    monkeypatch.setattr(t, "B", tmp_path / "b")
    monkeypatch.setattr(t, "OLD_BASE", tmp_path / "a")
    noise = tmp_path / "ruido.csv"
    pl.DataFrame({"company_id": ["A"], "formation_date": ["2024-06-30"], "coluna": ["roa_ttm"]}).write_csv(noise)
    rule = tmp_path / "regra.csv"
    pl.DataFrame({"company_id": ["B"], "formation_date": ["2024-06-30"], "coluna": ["assets"]}).write_csv(rule)
    long = lambda p: {"kind": "long", "path": str(p), "key": ["company_id", "formation_date"], "column_field": "coluna"}
    lock = {"a": str(tmp_path / "a"), "b": str(tmp_path / "b"), "tolerance": {}, "column_map": {"roa_pct": ["roa_ttm"], "ln_assets": ["assets"]},
            "causes": [{"name": "regra_x", "source": long(rule)}, {"name": c.NOISE_CLASS, "source": long(noise)}]}
    table = _lock_cells([("A", "2024-06-30", "roa_pct", "valor_valor", "1", "1.000000001", "1e-9", c.NOISE_CLASS, "com_causa")])
    lines = pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.String, "situacao": pl.String})
    got = t.limit_drivers(lock, tmp_path / "trava.json", table, lines, ["roa_pct", "ln_assets"])
    assert got.rows() == [("ln_assets", "2024-06-30")]  # a célula de ruído do roa_pct não é causa de limite


def test_base_rows_only_columns_that_decide_the_sample(mods, tmp_path, monkeypatch):
    t, c = mods["trava"], mods["comum"]
    (tmp_path / "a").mkdir()
    (tmp_path / "b").mkdir()
    (tmp_path / "causas").mkdir()
    keys = ["A", "B", "C", "D", "E"]
    pl.DataFrame({"company_id": ["Z"], "formation_date": ["2024-06-30"], "reference_date": ["2024-03-31"]}).write_parquet(tmp_path / "a/base_principal.parquet")
    pl.DataFrame({"company_id": ["Z", *keys], "formation_date": ["2024-06-30"] * 6, "reference_date": ["2024-03-31"] * 6}).write_parquet(tmp_path / "b/base_principal.parquet")
    monkeypatch.setattr(t, "OLD_BASE", tmp_path / "a")
    monkeypatch.setattr(t, "B", tmp_path / "b")
    monkeypatch.setattr(t, "CAUSES", tmp_path / "causas")
    by_row = pl.DataFrame({"company_id": keys, "formation_date": ["2024-06-30"] * 5, "@origem": ["roa_ttm", "roa_ttm", "cash", "flag", "x"],
                           "criterio": [f"formacao:{c.RULE}", f"formacao:{c.NOISE_CLASS}", f"formacao:{c.RULE}", f"camadas_marcas:{c.RULE}", "smartfit_troca_de_referencia"]})
    by_statement = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "@origem": pl.String, "criterio": pl.String})

    class Lock:
        day = staticmethod(lambda f: f.with_columns(pl.col(x).cast(pl.String).str.slice(0, 10) for x in f.columns if x.endswith("_date")))

    out = t.base_rows(Lock, by_row, by_statement, {"roa_ttm", "flag"})
    written = pl.read_csv(out["nova"]["arquivo"], infer_schema_length=0)
    assert sorted(written["company_id"].unique()) == ["A", "E"] and out["nova"]["com_causa"] == 2  # nem ruído, nem marca, nem coluna fora da amostra
    assert written.columns == ["company_id", "formation_date", "coluna_origem", "criterio"]


def test_sample_columns(mods):
    t = mods["trava"]
    cfg = {"features": [{"name": "roa_pct"}, {"name": "ln_assets", "required": True}, {"name": "mom_pct", "required": False}],
           "feature_sets": {"basico": ["ln_assets", "roa_pct"], "amplo": ["roa_pct", "ln_assets", "mom_pct"]}, "positive_denominators": ["assets"],
           "exclusion_flags": [{"column": ["f1", "f2"]}]}
    columns = ["roa_pct", "ln_assets", "mom_pct", "complete_basico", "complete_amplo", "assets", "f1", "statement_age_days"]
    assert t.sample_columns(cfg, columns) == ["roa_pct", "ln_assets", "complete_basico", "assets", "f1", "statement_age_days"]


def test_marks_match(mods):
    t = mods["trava"]
    marks_names = t.PLAN_MARKS
    marks = pl.DataFrame({"company_id": ["A"], "formation_date": ["2024-06-30"], **{n: ["true"] for n in marks_names}})
    base = pl.DataFrame({"company_id": ["A", "B"], "formation_date": ["2024-06-30", "2024-06-30"], **{n: [True, False] for n in marks_names}})
    assert t.marks_match(base, marks, "x")["ok"]  # linha ausente de marcas.csv é falsa
    wrong = base.with_columns(pl.lit(True).alias(marks_names[0]))
    assert t.marks_match(wrong, marks, "x")["diferentes"][marks_names[0]] == 1
    assert not t.marks_match(base.drop(marks_names[1]), marks, "x")["ok"]


def _audited(tmp_path, a_rows, b_rows):
    for side, rows in (("a", a_rows), ("b", b_rows)):
        (tmp_path / side).mkdir(exist_ok=True)
        pl.DataFrame(rows, schema={"company_id": pl.String, "formation_date": pl.String, "reference_date": pl.String, "roa_pct": pl.Float64, "ln_assets": pl.Float64},
                     orient="row").write_parquet(tmp_path / side / "observacoes_auditadas.parquet")


class _Lock:
    TOLERANCE = {"relative": 1e-12, "absolute": 1e-14}
    SOURCE_COLUMNS = {}
    day = staticmethod(lambda f: f.with_columns(pl.col(x).cast(pl.String).str.slice(0, 10) for x in f.columns if x.endswith("_date")))


def test_audited_rows_noise_and_metadata_limits(mods, tmp_path, monkeypatch):
    t, c = mods["trava"], mods["comum"]
    monkeypatch.setattr(t, "OLD_BASE", tmp_path / "a")
    monkeypatch.setattr(t, "B", tmp_path / "b")
    monkeypatch.setattr(t, "MARCAS_5C", False)
    a = [("A", "2024-06-30", "2024-03-31", 1.0, 5.0), ("B", "2024-06-30", "2024-03-31", 1.0, 5.0), ("C", "2024-06-30", "2024-03-31", 1.0, 5.0),
         ("D", "2024-06-30", "2024-03-31", 1.0, 5.0)]
    b = [("A", "2024-06-30", "2024-03-31", 1.000000001, 5.0),  # ruído no limite: passa
         ("B", "2024-06-30", "2024-03-31", 2.0, 5.0),  # ruído não libera 1 -> 2
         ("C", "2024-06-30", "2024-03-31", None, 5.0),  # ruído não libera valor -> NA
         ("D", "2024-06-30", "2024-03-31", 2.0, 6.0)]  # metadado não libera valor (roa_pct); ln_assets tem regra
    _audited(tmp_path, a, b)
    noise = f"formacao:{c.NOISE_CLASS}"
    by_row = pl.DataFrame({"company_id": ["A", "B", "C", "D"], "formation_date": ["2024-06-30"] * 4, "@origem": ["roa_ttm", "roa_ttm", "roa_ttm", "assets"],
                           "criterio": [noise, noise, noise, f"formacao:{c.RULE}"]})
    by_statement = pl.DataFrame({"company_id": ["D"], "reference_date": ["2024-03-31"], "@origem": ["roa_ttm"], "criterio": ["camadas_metadados:metadado_da_regra"]})
    column_map = {"roa_pct": ["roa_ttm"], "ln_assets": ["assets"]}
    empty_rows = pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.String})
    out = t.audited_rows(_Lock, column_map, by_row, by_statement, empty_rows)
    assert out["por_criterio"] == {noise: 1, f"formacao:{c.RULE}": 1, "sem_causa": 3} and not out["ok"]
    assert sorted(r[0] for r in out["exemplos_sem_causa"]) == ["B", "C", "D"]
    with_formation = pl.DataFrame({"company_id": ["D"], "formation_date": ["2024-06-30"]})
    assert t.audited_rows(_Lock, column_map, by_row, by_statement, with_formation)["por_criterio"]["camadas_metadados:metadado_da_regra"] == 1


def test_audited_rows_refuses_a_row_on_one_side(mods, tmp_path, monkeypatch):
    t = mods["trava"]
    monkeypatch.setattr(t, "OLD_BASE", tmp_path / "a")
    monkeypatch.setattr(t, "B", tmp_path / "b")
    monkeypatch.setattr(t, "MARCAS_5C", False)
    row = ("A", "2024-06-30", "2024-03-31", 1.0, 5.0)
    _audited(tmp_path, [row], [row, ("B", "2024-06-30", "2024-03-31", 1.0, 5.0)])
    empty = pl.DataFrame(schema={"company_id": pl.String, "formation_date": pl.String, "@origem": pl.String, "criterio": pl.String})
    out = t.audited_rows(_Lock, {}, empty, empty.rename({"formation_date": "reference_date"}), empty.select("company_id", "formation_date"))
    assert out["linhas_so_num_lado"] == 1 and not out["ok"]


def test_summary_columns_are_covered_row_by_row(mods):
    """A Smart Fit em 2017: a regra do EBITDA deu valor a uma variável conhecida depois, e a coluna de resumo mudou só por isso; a linha passa como resumo mesmo com outra
    linha da companhia (2022, sem fonte mudada) sem causa, que continua sem causa. Na versão por companhia (rules.summary_changes) as duas ficariam sem causa."""
    c = mods["comum"]
    sf = c.SMARTFIT
    rules = [{"id": "ebitda", "colunas": ["dda"], "variaveis": ["dda"], "colunas_derivadas": {}, "derivadas": {}}]
    keys = {"company_id": [sf, sf, sf], "reference_date": ["2017-03-31", "2022-12-31", "2023-03-31"]}
    old = pl.DataFrame({**keys, "dda": [None, 1.0, 2.0], "variables_known_later": [[], [], []], "last_component_available_from": [None, None, None]},
                       schema_overrides={"dda": pl.Float64, "variables_known_later": pl.List(pl.String), "last_component_available_from": pl.String})
    new = pl.DataFrame({**keys, "dda": [5.0, 1.0, 2.0], "variables_known_later": [["dda"], ["outra"], []], "last_component_available_from": ["2018-05-30", "2023-05-30", None]},
                       schema_overrides={"variables_known_later": pl.List(pl.String), "last_component_available_from": pl.String})
    sources = pl.DataFrame({"company_id": [sf], "reference_date": ["2017-03-31"], "variable": ["dda"], "mudou_valor": [True]})
    covered = c.summary_rows_covered(old, new, rules, c.PK, sources)
    assert sorted(covered.rows()) == [("last_component_available_from", sf, "2017-03-31"), ("variables_known_later", sf, "2017-03-31")]
    from marketdata.live import rules as rule_files
    assert rule_files.summary_changes(old, new, rules, c.PK, sources)["regra"].is_null().all()  # por companhia, nada passa
    none = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String})
    proof = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String, "prova": pl.String})
    cells, _, _ = c.panel_cells(old, new, rules, sources, [sf], none, proof)
    got = {(r["reference_date"], r["coluna"]): r["classe"] for r in cells.iter_rows(named=True)}
    assert got == {("2017-03-31", "dda"): c.RULE, ("2017-03-31", "variables_known_later"): c.SUMMARY, ("2017-03-31", "last_component_available_from"): c.SUMMARY,
                   ("2022-12-31", "variables_known_later"): c.NO_CAUSE, ("2022-12-31", "last_component_available_from"): c.NO_CAUSE}
