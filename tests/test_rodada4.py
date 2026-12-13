"""Rodada 4 (data/audits/rodada4_20261205): as funções puras da cadeia do painel e da base viva, com dados sintéticos (nada lê C:/ nem os releases de data/live; o arquivo
de regra da rodada4 e quebras_excecoes.json, versionados, são lidos)."""
import importlib.util
import json
import sys
from pathlib import Path

import polars as pl
import pytest

from marketdata.utils.paths import localizar

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "versionado/audits/rodada4_20261205"
RULE = {"id": "quebras_excecoes_20261205", "colunas": ["revenue_ttm", "revenue_ttm_restated", "round7__revenue_ttm"], "variaveis": ["revenue_ttm", "round7__revenue_ttm"],
        "colunas_derivadas": {"asset_turnover_ttm": {"fontes": ["revenue_ttm"], "meses": [0]}, "revenue_ttm_yoy": {"fontes": ["revenue_ttm"], "meses": [0, 12]}},
        "derivadas": {"asset_turnover_ttm": {"fontes": ["revenue_ttm"], "meses": [0]}}}


@pytest.fixture(scope="module")
def mods():
    """comum, base_comum e conferir_calculo carregados da pasta; sys.modules (outras pastas têm comum.py) e sys.path voltam como estavam."""
    names = ("comum", "base_comum")
    saved, path = {n: sys.modules.pop(n, None) for n in names}, list(sys.path)
    sys.path.insert(0, str(FOLDER))
    try:
        out = {}
        for name in ("comum", "base_comum", "conferir_calculo"):
            spec = importlib.util.spec_from_file_location(name if name in names else f"{name}_rodada4", FOLDER / f"{name}.py")
            module = importlib.util.module_from_spec(spec)
            if name in names:
                sys.modules[name] = module
            spec.loader.exec_module(module)
            out[name] = module
        yield out
    finally:
        sys.path[:] = path
        for n in names:
            sys.modules.pop(n, None)
            if saved[n] is not None:
                sys.modules[n] = saved[n]


# --- insumos -------------------------------------------------------------------------------------------------------------------------------------

def test_exceptions_file_matches_the_proof(mods):
    c = mods["comum"]
    found, problems = c.new_exceptions(json.loads((ROOT / "versionado/live/quebras_excecoes.json").read_text("utf8")))
    assert problems == [] and len(found) == 5


def test_new_exceptions_reject_other_values_and_single_view(mods):
    c = mods["comum"]
    entries = [{**{k: v for k, v in e.items()}, "proof": c.PROOF} for e in c.NEW_EXCEPTIONS]
    ok = {"versao": c.EXCEPTIONS_VERSION, "excecoes": entries}
    assert c.new_exceptions(ok)[1] == []
    wrong = json.loads(json.dumps(ok))
    wrong["excecoes"][0]["value"] = 9178001
    assert c.new_exceptions(wrong)[1]
    view = json.loads(json.dumps(ok))
    view["excecoes"][1]["visoes"] = ["pit"]
    assert c.new_exceptions(view)[1]
    both = json.loads(json.dumps(ok))
    both["excecoes"][1].pop("visoes")
    assert c.new_exceptions(both)[1]
    assert c.new_exceptions({**ok, "versao": "quebras_excecoes_20261130"})[1]


def test_rule_file_loads(mods):
    from marketdata.live import rules

    rule = rules.load([mods["comum"].RULE_FILE], ROOT)[0]
    assert rule["id"] == mods["comum"].RULE_ID and "revenue_ttm" in rule["variaveis"]


def test_unit_factor(mods):
    c = mods["comum"]
    assert c.unit_factor(314676000.0) == 1.0
    assert c.unit_factor(314676.0) == 1e-3
    for bad in (None, float("nan"), 314677.0):
        with pytest.raises(SystemExit):
            c.unit_factor(bad)


def test_schema_and_dropped_checks(mods):
    c, b = mods["comum"], mods["base_comum"]
    assert c.schema_check(["company_id", "ticker", "x"], ["company_id", "x"], ["ticker"])["ok"]
    assert not c.schema_check(["company_id", "ticker", "x"], ["company_id"], ["ticker"])["ok"]
    assert not c.schema_check(["company_id", "ticker", "x"], ["company_id", "x", "y"], ["ticker"])["ok"]
    assert not c.schema_check(["a", "b", "ticker"], ["b", "a"], ["ticker"])["ok"]
    assert b.dropped_check(["k", "v10d_ticker", "x"], ["k", "x"], ["v10d_ticker"])["ok"]
    assert b.dropped_check(["k", "x"], ["k", "x"], ["v10d_ticker"])["ok"]  # declarada só se existia
    assert not b.dropped_check(["k", "v10d_ticker", "x"], ["k"], ["v10d_ticker"])["ok"]


# --- células do painel -----------------------------------------------------------------------------------------------------------------------------

def _panels():
    keys = [("BR_CVM_011207", "2013-09-30"), ("BR_CVM_011207", "2014-09-30"), ("BR_CVM_022012", "2019-06-30"), ("BR_CVM_099999", "2015-12-31")]
    old = pl.DataFrame({"company_id": [k[0] for k in keys], "reference_date": [k[1] for k in keys], "ticker": ["A", "A", "B", "C"],
                        "revenue_ttm": [None, 100.0, 1.0, 50.0], "revenue_ttm_restated": [None, 100.0, 314676.0, 50.0], "round7__revenue_ttm": [None, 100.0, 1.0, 50.0],
                        "revenue_ttm__gap": [True, False, False, False], "asset_turnover_ttm": [None, 0.5, 0.1, 0.2], "outra": [1.0, 2.0, 3.0, 4.0]})
    new = old.drop("ticker").with_columns(
        pl.when(pl.col("reference_date") == "2013-09-30").then(9178.0).otherwise(pl.col("revenue_ttm")).alias("revenue_ttm"),
        pl.when(pl.col("reference_date") == "2013-09-30").then(9178.0).otherwise(pl.col("round7__revenue_ttm")).alias("round7__revenue_ttm"),
        pl.when(pl.col("reference_date") == "2013-09-30").then(False).otherwise(pl.col("revenue_ttm__gap")).alias("revenue_ttm__gap"),
        pl.when(pl.col("reference_date") == "2013-09-30").then(0.9).otherwise(pl.col("asset_turnover_ttm")).alias("asset_turnover_ttm"))
    return old, new


def test_panel_cells_classes(mods):
    c = mods["comum"]
    old, new = _panels()
    keys = pl.DataFrame([{"company_id": e["company_id"], "reference_date": e["reference_date"]} for e in c.NEW_EXCEPTIONS]).unique()
    cells = c.panel_cells(old.drop("ticker"), new, RULE, keys, 1e-3)
    got = {(r["company_id"], r["reference_date"], r["coluna"]): r["classe"] for r in cells.iter_rows(named=True)}
    assert got[("BR_CVM_011207", "2013-09-30", "revenue_ttm")] == c.DIRECT
    assert got[("BR_CVM_011207", "2013-09-30", "round7__revenue_ttm")] == c.FOLLOW
    assert got[("BR_CVM_011207", "2013-09-30", "revenue_ttm__gap")] == c.COMPANION
    assert got[("BR_CVM_011207", "2013-09-30", "asset_turnover_ttm")] == c.DERIVED
    assert set(got) == {("BR_CVM_011207", "2013-09-30", k) for k in ("revenue_ttm", "round7__revenue_ttm", "revenue_ttm__gap", "asset_turnover_ttm")}


def test_panel_cells_reject_direct_change_outside_keys_wrong_value_and_other_columns(mods):
    c = mods["comum"]
    old, new = _panels()
    keys = pl.DataFrame([{"company_id": e["company_id"], "reference_date": e["reference_date"]} for e in c.NEW_EXCEPTIONS]).unique()
    bad = new.with_columns(pl.when(pl.col("company_id") == "BR_CVM_099999").then(51.0).when(pl.col("company_id") == "BR_CVM_022012").then(2.0)
                           .otherwise(pl.col("revenue_ttm")).alias("revenue_ttm"),
                           pl.when(pl.col("company_id") == "BR_CVM_099999").then(5.0).otherwise(pl.col("outra")).alias("outra"))
    cells = c.panel_cells(old.drop("ticker"), bad, RULE, keys, 1e-3)
    got = {(r["company_id"], r["coluna"]): r["classe"] for r in cells.iter_rows(named=True) if r["reference_date"] != "2013-09-30"}
    assert got[("BR_CVM_099999", "revenue_ttm")] == c.NO_CAUSE
    assert got[("BR_CVM_099999", "outra")] == c.NO_CAUSE
    assert got[("BR_CVM_022012", "revenue_ttm")] == c.NO_CAUSE  # na chave, mas fora do valor provado (314.676 em R$ mil)


def test_panel_cells_noise_and_new_keys(mods):
    c = mods["comum"]
    old, new = _panels()
    keys = pl.DataFrame(schema={"company_id": pl.String, "reference_date": pl.String})
    noisy = old.drop("ticker").with_columns((pl.col("outra") + 1e-12).alias("outra"))
    assert set(c.panel_cells(old.drop("ticker"), noisy, RULE, keys, 1.0)["classe"].to_list()) == {c.NOISE}
    with pytest.raises(SystemExit):
        c.panel_cells(old.drop("ticker"), noisy.head(3), RULE, keys, 1.0)


def test_expected_check(mods):
    c = mods["comum"]
    rows = [(e["company_id"], e["reference_date"]) for e in c.EXPECTED]
    frame = lambda values: pl.DataFrame({"company_id": [r[0] for r in rows], "reference_date": [r[1] for r in rows],
                                         **{col: [values.get((r[0], r[1], col)) for r in rows] for col in ("revenue_ttm", "revenue_ttm_restated")}}).unique(maintain_order=True)
    after = {(e["company_id"], e["reference_date"], e["coluna"]): e["valor"] / 1000 for e in c.EXPECTED}
    before = {k: (v if not e["muda"] else None) for (k, v), e in zip(after.items(), c.EXPECTED)}
    old, new = frame(before), frame(after)
    out = c.expected_check(new.unique(["company_id", "reference_date"]), old.unique(["company_id", "reference_date"]), 1e-3)
    assert all(e["ok"] for e in out)
    unchanged = c.expected_check(old.unique(["company_id", "reference_date"]), old.unique(["company_id", "reference_date"]), 1e-3)
    assert not all(e["ok"] for e in unchanged)


def test_single_ttm(mods):
    c = mods["comum"]
    assert c.single_ttm({"pit": ["a"], "restated": ["b"]})["ok"]
    assert not c.single_ttm({"pit": ["a", "b"], "restated": ["b"]})["ok"]
    assert not c.single_ttm({})["ok"]


def test_queue_check(mods):
    c = mods["comum"]
    revee = [{"company_id": c.REVEE, "reference_date": f"2024-0{i}-30", "document_id": f"doc{i}", "detector": "escala_suspeita", "estado": "revisado_sem_mudanca"}
             for i in range(1, 5)]
    other = {"company_id": "BR_CVM_000001", "reference_date": "2020-03-31", "document_id": "x", "detector": "escala_suspeita"}
    old = pl.DataFrame([{k: d[k] for k in c.FINDING} for d in revee] + [other])
    new = pl.DataFrame([other])
    receipt = {"curadoria": {"fora_por_decisao": 4, "decisoes_sem_achado": []}}
    assert c.queue_check(old, new, receipt, revee)["ok"]
    assert not c.queue_check(old, old, receipt, revee)["ok"]
    assert not c.queue_check(old, new, {"curadoria": {"fora_por_decisao": 4, "decisoes_sem_achado": ["d"]}}, revee)["ok"]
    gained = pl.concat([new, pl.DataFrame([{**other, "reference_date": "2021-03-31"}])])
    assert not c.queue_check(old, gained, receipt, revee)["ok"]


def test_queue_check_does_not_depend_on_the_key_matching(mods):
    """Auditoria da rodada4, defeito 2: com a chave da fila diferente da do registro (documento só com o número), a Revee na fila nova não podia passar por não casar."""
    c = mods["comum"]
    revee = [{"company_id": c.REVEE, "reference_date": f"2024-0{i}-30", "document_id": f"CVM-doc{i}", "detector": "escala_suspeita", "estado": "regra"}
             for i in range(1, 5)]
    other = {"company_id": "BR_CVM_000001", "reference_date": "2020-03-31", "document_id": "x", "detector": "escala_suspeita"}
    queue = pl.DataFrame([{**{k: d[k] for k in c.FINDING}, "document_id": f"doc{i}"} for i, d in enumerate(revee, 1)] + [other])
    receipt = {"curadoria": {"fora_por_decisao": 11, "decisoes_sem_achado": []}}
    out = c.queue_check(queue, queue, receipt, revee)
    assert not out["ok"] and out["revee_na_fila_anterior"] == 0 and out["revee_escala_suspeita_na_fila_nova"] == 4
    # Revee fora da fila nova, mas a anterior não casava pela chave: também não prova a saída
    assert not c.queue_check(queue, pl.DataFrame([other]), receipt, revee)["ok"]
    # document_id nulo no registro casa com nulo na fila (e não com o texto "None")
    nulls = [{**d, "document_id": None} for d in revee]
    old = pl.DataFrame([{k: d[k] for k in c.FINDING} for d in nulls] + [other], schema=dict.fromkeys(c.FINDING, pl.String))
    assert c.queue_check(old, pl.DataFrame([other]), receipt, nulls)["ok"]


# --- cálculo ------------------------------------------------------------------------------------------------------------------------------------

def test_calc_change(mods):
    c = mods["comum"]
    a = json.dumps({"route": "soma", "contas": ["3.01", "3.02"], "ttm_policy_sha256": "x"})
    assert c.calc_change(a, a) == "igual"
    assert c.calc_change(a, json.dumps({"contas": ["3.02", "3.01"], "route": "soma", "ttm_policy_sha256": "x"})) == "so_ordem"
    assert c.calc_change(a, json.dumps({"route": "soma", "contas": ["3.02", "3.01"], "ttm_policy_sha256": "y"})) == "so_identidade"
    assert c.calc_change(a, json.dumps({"route": "acumulado", "contas": ["3.01", "3.02"], "ttm_policy_sha256": "x"})) == "conteudo"
    assert c.calc_change("não é json", "outro") == "conteudo"
    # auditoria, defeito 5: um contract dicionário é comparado por dentro; só os campos-folha de hash e versão saem
    x = {"route": "soma", "contract": {"version": 1, "ttm_policy_sha256": "x", "accepted_quarters": {"flows": ["Q1", "Q2"]}}}
    y = {"route": "soma", "contract": {"version": 2, "ttm_policy_sha256": "y", "accepted_quarters": {"flows": ["Q1", "Q2"]}}}
    z = {"route": "soma", "contract": {"version": 2, "ttm_policy_sha256": "y", "accepted_quarters": {"flows": ["Q1"]}}}
    assert c.calc_change(json.dumps(x), json.dumps(y)) == "so_identidade"
    assert c.calc_change(json.dumps(x), json.dumps(z)) == "conteudo"
    assert c.calc_change(json.dumps({"r": 1, "contract": "abc"}), json.dumps({"r": 1, "contract": "def"})) == "so_identidade"
    assert c.calc_change(None, a) == "conteudo"


def test_conferir_calculo_verdict(mods):
    calc = mods["conferir_calculo"]
    k = ("BR_CVM_011207", "2013-09-30")
    j = lambda **kw: json.dumps(kw, sort_keys=True)
    old = pl.DataFrame({"company_id": [k[0], k[0], "BR_CVM_000001", "BR_CVM_000001", "BR_CVM_000002"],
                        "reference_date": [k[1], k[1], "2015-03-31", "2015-03-31", "2015-03-31"],
                        "variable": ["revenue_ttm", "asset_turnover_ttm", "revenue_ttm", "ebit_ttm", "revenue_ttm"],
                        "value": ["1", "0.1", "5", "7", "9"],
                        "calculation_json": [j(r="a", c=[1, 2]), j(r="a"), j(r="a", c=[1, 2]), j(r="a"), j(r="a")]})
    new = old.with_columns(
        pl.Series("value", ["9178000", "0.9", "5", "7", "10"]),
        pl.Series("calculation_json", [j(r="b", c=[1, 2]), j(r="a"), j(r="a", c=[2, 1]), j(r="z"), j(r="a")]))
    d = calc.verdict(calc.classify(old, new, [RULE]), tuple(RULE["variaveis"]))
    got = {(r["company_id"], r["variable"]): (r["calculo"], r["situacao"]) for r in d.iter_rows(named=True)}
    assert got[(k[0], "revenue_ttm")][1] == "esperada"  # chave de exceção
    assert got[(k[0], "asset_turnover_ttm")][1] == "esperada"  # derivada da fonte mudada
    assert got[("BR_CVM_000001", "revenue_ttm")] == ("so_ordem", "esperada")
    assert got[("BR_CVM_000001", "ebit_ttm")] == ("conteudo", "inesperada")
    assert got[("BR_CVM_000002", "revenue_ttm")][1] == "inesperada"  # valor direto fora das chaves


def test_conferir_calculo_direct_content_outside_keys(mods):
    """Auditoria da rodada4, defeito 4: rules.attach dá a regra a toda célula de variável direta; conteudo novo de revenue_ttm fora das chaves não pode sair esperada."""
    calc = mods["conferir_calculo"]
    j = lambda **kw: json.dumps(kw, sort_keys=True)
    old = pl.DataFrame({"company_id": ["BR_CVM_000003", "BR_CVM_000003", "BR_CVM_011207"], "reference_date": ["2016-03-31", "2016-03-31", "2013-09-30"],
                        "variable": ["revenue_ttm", "round7__revenue_ttm", "revenue_ttm"], "value": ["5", "5", "9178000"],
                        "calculation_json": [j(r="a", d=[1]), j(r="a"), j(r="a")]})
    new = old.with_columns(pl.Series("calculation_json", [j(r="b", d=[2]), j(r="b"), j(r="b")]))
    d = calc.verdict(calc.classify(old, new, [RULE]), tuple(RULE["variaveis"]))
    got = {(r["company_id"], r["variable"]): r["situacao"] for r in d.iter_rows(named=True)}
    assert got[("BR_CVM_000003", "revenue_ttm")] == "inesperada"
    assert got[("BR_CVM_000003", "round7__revenue_ttm")] == "inesperada"
    assert got[("BR_CVM_011207", "revenue_ttm")] == "esperada"  # chave de exceção


def test_conferir_calculo_trail_fields(mods):
    """result_available_from e component_documents: mudança sem valor segue a regra do conteudo; só a ordem dos documentos não conta."""
    calc = mods["conferir_calculo"]
    old = pl.DataFrame({"company_id": ["BR_CVM_000001", "BR_CVM_000002", "BR_CVM_011207"], "reference_date": ["2015-03-31", "2015-03-31", "2013-09-30"],
                        "variable": ["ebit_ttm", "ebit_ttm", "revenue_ttm"], "value": ["7", "8", "9178000"], "calculation_json": ["{}", "{}", "{}"],
                        "result_available_from": ["2015-05-10", "2015-05-10", "2013-11-10"], "component_documents": [["a", "b"], ["a", "b"], ["a"]]})
    new = old.with_columns(pl.Series("result_available_from", ["2015-06-10", "2015-05-10", "2013-12-10"]),
                           pl.Series("component_documents", [["a", "b"], ["b", "a"], ["a"]]))
    schema = {c: old.schema[c] for c in calc.TRAIL_FIELDS}
    old, new = (f.with_columns(*calc.trail_text(schema)) for f in (old, new))
    d = calc.verdict(calc.classify(old, new, [RULE]), tuple(RULE["variaveis"]))
    got = {(r["company_id"], r["variable"]): r["situacao"] for r in d.iter_rows(named=True)}
    assert got == {("BR_CVM_000001", "ebit_ttm"): "inesperada", ("BR_CVM_011207", "revenue_ttm"): "esperada"}


def test_cells_name_and_keep_approved(mods, tmp_path, monkeypatch):
    c = mods["comum"]
    assert c.cells_name("conferencia_painel.json") == "celulas_painel.csv"
    assert c.cells_name("conferencia_painel_registrado.json") == "celulas_painel_registrado.csv"
    monkeypatch.setattr(c, "O", tmp_path)
    assert c.keep_approved("preflight.json", {"tudo_ok": False}) == "preflight.json"  # nada gravado antes
    (tmp_path / "preflight.json").write_text(json.dumps({"tudo_ok": True}), encoding="utf8")
    assert c.keep_approved("preflight.json", {"tudo_ok": False}) == "preflight_reprovado.json"
    assert c.keep_approved("preflight.json", {"tudo_ok": True}) == "preflight.json"
    (tmp_path / "base_viva").mkdir()
    (tmp_path / "base_viva/preflight.json").write_text(json.dumps({"tudo_ok": True}), encoding="utf8")
    assert c.keep_approved("base_viva/preflight.json", {"tudo_ok": False}) == "base_viva/preflight_reprovado.json"


# --- base ---------------------------------------------------------------------------------------------------------------------------------------

def test_retire_corrections(mods):
    c = mods["comum"]
    corrections = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2013-09-30", "2014-09-30"], "variable": ["revenue_ttm", "cfo_ttm"], "valor": ["", "1"]})
    cells = pl.DataFrame({"company_id": ["A"], "reference_date": ["2013-09-30"], "coluna": ["revenue_ttm"], "classe": [c.DIRECT]})
    kept, removed = c.retire_corrections(corrections, cells)
    assert kept["company_id"].to_list() == ["B"] and removed["classe"].to_list() == [c.DIRECT]


def test_limit_proven(mods):
    c = mods["comum"]
    a = {("X", "d"): 1.0, ("Y", "d"): 2.0, ("Z", "d"): 3.0, ("W", "d"): 10.0}
    b = {**a, ("W", "d"): None}
    qa, qb = (0.0, 1.0)
    rec = lambda v: (min(x for x in v.values() if x is not None), max(x for x in v.values() if x is not None))
    assert c.limit_proven(a, b, rec(a), rec(b), (qa, qb), {("W", "d")})["provada"]
    assert not c.limit_proven(a, b, rec(a), rec(b), (qa, qb), set())["provada"]
    assert not c.limit_proven(a, b, rec(a), (0.0, 99.0), (qa, qb), {("W", "d")})["provada"]


def test_panel_sources_and_formation_cells(mods):
    b, c = mods["base_comum"], mods["comum"]
    sources = b.panel_sources(["company_id", "formation_date", "revenue_ttm", "v10d_market_value", "market_value", "selecao"], ["revenue_ttm", "market_value"])
    assert sources == {"company_id": None, "formation_date": None, "revenue_ttm": "revenue_ttm", "v10d_market_value": "market_value", "market_value": None,
                       "selecao": None}
    cells = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2013-09-30", "2013-09-30"], "coluna": ["revenue_ttm", "outra"], "antes": ["", "1"],
                          "depois": ["9178", "2"], "classe": [c.DIRECT, c.NO_CAUSE], "regra": [c.RULE_ID, None]})
    diff = pl.DataFrame({"company_id": ["A", "A", "A", "A"], "formation_date": ["2013-12-31"] * 4, "reference_date": ["2013-09-30"] * 4,
                         "coluna": ["revenue_ttm", "revenue_ttm", "selecao", "outra"], "antes": [None, None, "x", "1"], "depois": ["9178", "9179", "y", "2"]})
    out = b.classify_formation_cells(diff, cells.with_columns(pl.col("antes").replace("", None)), {**sources, "outra": "outra"}, "painel_formacao.parquet")
    assert out["classe"].to_list() == [c.DIRECT, c.NO_CAUSE, c.NO_CAUSE, c.NO_CAUSE]
    assert out["prova"].to_list()[1:] == ["cópia infiel da célula do painel", "coluna fora do painel", "célula do painel sem causa"]


def test_field_diff_and_layer_classes(mods):
    b = mods["base_comum"]
    key = ["company_id", "reference_date", "variable"]
    old = pl.DataFrame({"company_id": ["A", "A", "B", "C"], "reference_date": ["2013-09-30", "2013-09-30", "2015-03-31", "2015-03-31"],
                        "variable": ["revenue_ttm", "asset_turnover_ttm", "revenue_ttm", "ebit_ttm"], "value": [None, 0.1, 5.0, 7.0],
                        "component_documents": [["d1"], ["d1"], ["d1", "d2"], ["d3"]], "calculation_route": ["lacuna", "x", "soma", "soma"]})
    new = old.with_columns(pl.Series("value", [9178.0, 0.9, 5.0, 8.0]), pl.Series("component_documents", [["d1", "d4"], ["d1"], ["d2", "d1"], ["d3"]]),
                           pl.Series("calculation_route", ["acumulado", "x", "soma", "soma"]))
    diff = b.field_diff(old, new, key)
    covered = pl.DataFrame({"company_id": ["A", "A"], "reference_date": ["2013-09-30", "2013-09-30"], "variable": ["revenue_ttm", "asset_turnover_ttm"]})
    out = b.classify_layer(diff, covered, b.exception_keys().filter(pl.col("company_id") == "BR_CVM_011207").with_columns(pl.lit("A").alias("company_id")), "metadados")
    got = {(r["company_id"], r["variable"], r["campo"]): r["classe"] for r in out.iter_rows(named=True)}
    assert got[("A", "revenue_ttm", "value")] == b.LAYER_RULE
    assert got[("A", "revenue_ttm", "calculation_route")] == b.LAYER_META
    assert got[("A", "asset_turnover_ttm", "value")] == b.LAYER_RULE
    assert got[("B", "revenue_ttm", "component_documents")] == b.LAYER_ORDER
    assert got[("C", "ebit_ttm", "value")] == mods["comum"].NO_CAUSE
    with pytest.raises(SystemExit):
        b.field_diff(old, new.drop("calculation_route"), key)


def test_classify_marks(mods):
    b, c = mods["base_comum"], mods["comum"]
    diff = pl.DataFrame({"company_id": ["BR_CVM_011207", "BR_CVM_011207", "BR_CVM_000001", "BR_CVM_000001"], "formation_date": ["2013-12-31"] * 4,
                         "campo": ["ttm_quebra_apresentacao", "capitalizacao_viva_corrigida", "ttm_rotas_divergentes", "revisao_conhecida_nao_usada"],
                         "antes": ["true", "false", "true", "false"], "depois": ["false", "true", "false", "true"]})
    refs = pl.DataFrame({"company_id": ["BR_CVM_011207", "BR_CVM_000001"], "formation_date": ["2013-12-31", "2013-12-31"], "reference_date": ["2013-09-30", "2013-09-30"]})
    inherited = pl.DataFrame({"company_id": ["BR_CVM_000001"], "formation_date": ["2013-12-31"]})
    out = b.classify_marks(diff, refs, b.exception_keys(), inherited)
    assert out["classe"].to_list() == [b.LAYER_INHERITED, c.NO_CAUSE, c.NO_CAUSE, b.LAYER_INHERITED]


def test_gretl_removed_and_order(mods):
    b = mods["base_comum"]
    assert b.gretl_removed(["a", "ticker_v10d", "b"], ["a", "b"], ["ticker_v10d"])["ok"]
    assert not b.gretl_removed(["a", "ticker_v10d", "b"], ["a"], ["ticker_v10d"])["ok"]
    assert not b.gretl_removed(["a", "b"], ["a", "b", "c"], [])["ok"]
    assert b.is_order_only("x|y", "y|x") and not b.is_order_only("x|y", "x|z") and not b.is_order_only("x", "x")
    assert [b.cell_kind(k) for k in (b.NOISE if hasattr(b, "NOISE") else "ruido", "metadado_da_regra", "excecao")] == ["ruido", "metadado", "forte"]


def test_same_but_dropped(mods):
    b = mods["base_comum"]
    old = pl.DataFrame({"company_id": ["a", "b"], "v10d_ticker": ["X3", None], "ticker": ["Y3", "Z4"]})
    assert b.same_but_dropped(old, old.drop("v10d_ticker"), ["v10d_ticker"])["ok"]
    assert b.same_but_dropped(old.drop("v10d_ticker"), old.drop("v10d_ticker"), ["v10d_ticker"])["ok"]  # a coluna declarada que não existia não é exigida
    assert not b.same_but_dropped(old, old.drop("v10d_ticker").reverse(), ["v10d_ticker"])["ok"]  # outra ordem de linhas
    assert not b.same_but_dropped(old, old.drop("ticker"), ["v10d_ticker"])["ok"]  # outra coluna saiu
    changed = old.drop("v10d_ticker").with_columns(pl.lit("W3").alias("ticker"))
    assert not b.same_but_dropped(old, changed, ["v10d_ticker"])["ok"]


def test_curated_report_check(mods):
    b = mods["base_comum"]
    old = {"unit_sem_linha": [["BR_CVM_1", "2015-03"]], "capitalizacao_viva_sem_linha": [["BR_CVM_2", "2020-06"]], "ttm_perimetro_misto_celulas": 10,
           "ttm_quebra_apresentacao_celulas": 5}
    log = pl.DataFrame({"company_id": ["BR_CVM_3", "BR_CVM_4"], "ano_mes": ["2012-03", "2012-04"], "origem": ["unica:B:recuo_fre", "unica:C:NA"]})
    new = {**old, "capitalizacao_viva_sem_linha": [("BR_CVM_2", "2020-06"), ("BR_CVM_3", "2012-03")], "ttm_quebra_apresentacao_celulas": 4}
    out = b.curated_report_check(new, old, log)
    assert out["ok"] and out["capitalizacao_viva_ganhou"] == 1 and out["contagens_ttm"]["ttm_quebra_apresentacao_celulas"] == [5, 4]
    assert b.curated_report_check({k: v for k, v in old.items() if not k.startswith("ttm_")}, old, log)["ok"]  # as contagens de TTM ficam fora dos dois lados
    assert not b.curated_report_check({**new, "capitalizacao_viva_sem_linha": [("BR_CVM_9", "2020-06")]}, old, log)["ok"]  # perdeu e ganhou fora do log
    assert not b.curated_report_check({**new, "unit_sem_linha": []}, old, log)["ok"]


def test_panel_cells_direct_column_at_key_outside_expected(mods):
    c = mods["comum"]
    old, new = _panels()
    keys = pl.DataFrame([{"company_id": "BR_CVM_011207", "reference_date": "2011-09-30"}])
    extra = pl.DataFrame({"company_id": ["BR_CVM_011207"], "reference_date": ["2011-09-30"]})
    o = pl.concat([old.drop("ticker"), old.drop("ticker").head(1).with_columns(extra)], how="vertical_relaxed")
    n = pl.concat([new, new.head(1).with_columns(extra)], how="vertical_relaxed")
    n = n.with_columns(pl.when(pl.col("reference_date") == "2011-09-30").then(101655.0).otherwise(pl.col("revenue_ttm")).alias("revenue_ttm"))
    cells = c.panel_cells(o, n, RULE, keys, 1e-3).filter((pl.col("reference_date") == "2011-09-30") & (pl.col("coluna") == "revenue_ttm"))
    assert cells["classe"].to_list() == [c.NO_CAUSE] and "fora das células provadas" in cells["prova"][0]


def test_camadas_proves_the_trail_equal_to_the_published_lineage_with_the_same_fallback_as_the_release(mods, tmp_path, monkeypatch):
    """camadas.same_trail troca os números da trilha pela chave completa com a mesma reserva da publicação (a lista do reapresentado, para uma versão substituída
    que a lista do PIT não tem): sem ela, a 36116 da prova da 011207 pararia o passo 11."""
    from marketdata.live import release

    spec = importlib.util.spec_from_file_location("camadas_rodada4", FOLDER / "camadas.py")
    camadas = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(camadas)
    columns = ["document_id", "document_key", "company_id", "document_type", "reference_date", "filing_version", "filing_date"]
    rows = {"v1": ("36116", "BR_CVM_011207|DFP|2012-12-31|1|36116", "BR_CVM_011207", "DFP", "2012-12-31", 1, "2014-04-04"),
            "v2": ("36134", "BR_CVM_011207|DFP|2012-12-31|2|36134", "BR_CVM_011207", "DFP", "2012-12-31", 2, "2014-04-07"),
            "itr": ("36120", "BR_CVM_011207|ITR|2013-09-30|1|36120", "BR_CVM_011207", "ITR", "2013-09-30", 1, "2014-04-04")}
    write = lambda path, names: pl.DataFrame([dict(zip(columns, rows[n])) for n in names], schema={c: (pl.Int32 if c == "filing_version" else pl.String) for c in columns},
                                             orient="row").write_parquet(path)
    write(tmp_path / "pit.parquet", ["v2", "itr"])
    write(tmp_path / "restated.parquet", ["v1", "v2", "itr"])
    (tmp_path / "run_restated.json").write_text(json.dumps({"documents": str(tmp_path / "restated.parquet")}), encoding="utf8")
    pl.DataFrame({"company_id": ["BR_CVM_011207"], "reference_date": ["2013-09-30"], "variable": ["revenue_ttm"], "value": [9178000.0], "calculation_json": ["{}"],
                  "component_documents": [["36116", "36120"]]}).write_parquet(tmp_path / "trilha.parquet")
    release._slim_lineage(tmp_path / "trilha.parquet", tmp_path / "linhagem.parquet", tmp_path / "pit.parquet", fallback=tmp_path / "restated.parquet")
    for name, value in {"TRAIL": "trilha.parquet", "LINEAGE": "linhagem.parquet", "DOCUMENTS": "pit.parquet", "RUN_RESTATED": "run_restated.json"}.items():
        monkeypatch.setattr(camadas, name, tmp_path / value)
    assert camadas.same_trail() == {"celulas": 1, "documentos_citados_so_pelo_numero": 2}
    write(tmp_path / "restated.parquet", ["v2", "itr"])  # sem a versão substituída na reserva, para como a publicação
    with pytest.raises(release.PublishError, match="36116"):
        camadas.same_trail()


# --- retomada depois do staging da capunica apagado (06/12/2026) ------------------------------------------------------------------------------------

def _refazer():
    spec = importlib.util.spec_from_file_location("refazer_formacao_capunica_rodada4", FOLDER / "refazer_formacao_capunica.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_chain_reads_the_rebuilt_capunica_formation_and_never_the_deleted_staging(mods):
    c, b = mods["comum"], mods["base_comum"]
    assert c.norm(c.OLD_FORMATION).endswith("/vivo_capunica_refeita/formacao") and not c._inside(c.OLD_FORMATION, c.DELETED_CAPUNICA)
    assert c.STALE_STAGING in c.norm(c.OLD_FORMATION) and c.STALE_STAGING in c.norm(c.DELETED_CAPUNICA / "formacao/B/resultado/painel_formacao.parquet")
    assert c.CAP_LOG == c.CAPUNICA / "marcas/log_marca.csv"
    assert b.O / b.REFEITA in b.BASE_IDENTITY and b.REFEITA_SCRIPT in b.BASE_IDENTITY
    with pytest.raises(SystemExit, match="escrita recusada"):
        c.assert_writable(c.OLD_FORMATION / "A/resultado")
    for script in FOLDER.glob("*.py"):
        code = "\n".join(line.split("#")[0] for line in script.read_text("utf8").splitlines())
        assert '"vivo_capunica/' not in code and "vivo_capunica/formacao\"" not in code, script.name


def test_the_versioned_mark_log_is_the_one_the_capunica_recorded(mods):
    c, b = mods["comum"], mods["base_comum"]
    assert c.sha(localizar(c.CAP_LOG, ROOT)) == json.loads(localizar(b.CAP_MARKS, ROOT).read_text("utf8"))["sha256"]["log_marca.csv"]


def test_capunica_source_maps_the_deleted_staging(mods):
    c = mods["comum"]
    cited = "C:\\motor_execucoes\\vivo_capunica\\formacao\\B\\resultado\\painel_formacao.parquet"
    assert c.capunica_source(cited) == c.OLD_FORMATION / "B/resultado/painel_formacao.parquet"
    assert c.capunica_source("c:/Motor_Execucoes/vivo_capunica/formacao/B/resultado/retornos_formacao.parquet") == c.OLD_FORMATION / "B/resultado/retornos_formacao.parquet"
    assert c.capunica_source("C:\\motor_execucoes\\vivo_capunica\\marcas\\marcas.csv") == c.OLD_MARKS
    assert c.capunica_source("C:/motor_execucoes/rodada3_base/correcoes_valor_rodada3.csv") == Path("C:/motor_execucoes/rodada3_base/correcoes_valor_rodada3.csv")
    assert c.capunica_source("C:/motor_execucoes/vivo_capunica_base/x.csv") == Path("C:/motor_execucoes/vivo_capunica_base/x.csv")


def _capunica_config(tmp_path):
    files = {n: tmp_path / n for n in ("painel.parquet", "auditoria.parquet", "unica.parquet", "precos.parquet")}
    for n, p in files.items():
        p.write_text(n, encoding="utf8")
    digest = lambda p: (__import__("hashlib").sha256(Path(p).read_bytes()).hexdigest() if Path(p).is_file() else None)
    cfg = {"inputs": {"panel": str(files["painel.parquet"]), "market_capitalization": str(files["auditoria.parquet"]), "prices": [str(files["precos.parquet"])]},
           "output": "C:/motor_execucoes/rodada3_formacao/A/resultado", "maximum_statement_age_days": 200}
    manifest = {"inputs": {str(files[n]): digest(files[n]) for n in ("painel.parquet", "auditoria.parquet", "precos.parquet")}, "code_identity": {"m.py": "1"}}
    recorded = {"insumos_conferidos": 3, "codigo_identidade_rodada3": {"m.py": "1"},
                "capitalizacao": {"antes": str(files["auditoria.parquet"]), "antes_sha256": digest(files["auditoria.parquet"]), "depois": str(files["unica.parquet"]),
                                  "depois_sha256": digest(files["unica.parquet"])}}
    return cfg, manifest, recorded, files, digest


def test_refazer_configure_reproduces_the_capunica_configuration(mods, tmp_path):
    r = _refazer()
    cfg, manifest, recorded, files, digest = _capunica_config(tmp_path)
    unica = str(files["unica.parquet"])
    new, info, problems = r.configure(cfg, manifest, recorded, unica, digest(unica), "C:/motor_execucoes/vivo_capunica_refeita/formacao/A/resultado", digest)
    assert problems == [] and info["insumos_conferidos"] == 3 and info["capitalizacao"]["mesmo_caminho_que_a_capunica"]
    assert new["inputs"]["market_capitalization"] == unica and new["output"].endswith("vivo_capunica_refeita/formacao/A/resultado")
    assert {k: v for k, v in new.items() if k not in ("inputs", "output")} == {k: v for k, v in cfg.items() if k not in ("inputs", "output")}
    # outra capitalização, um insumo mudado ou outro código param
    assert r.configure(cfg, manifest, recorded, unica, "0" * 64, "x", digest)[2]
    files["precos.parquet"].write_text("outro", encoding="utf8")
    assert any("insumos" in p for p in r.configure(cfg, manifest, recorded, unica, digest(unica), "x", digest)[2])
    files["precos.parquet"].write_text("precos.parquet", encoding="utf8")
    assert r.configure(cfg, {**manifest, "code_identity": {"m.py": "2"}}, recorded, unica, digest(unica), "x", digest)[2]


def test_refazer_manifest_check(mods):
    r = _refazer()
    old = {"config": {"inputs": {"market_capitalization": "C:/a/auditoria.parquet", "panel": "C:/p.parquet"}, "output": "C:/r3/A/resultado"},
           "inputs": {"C:/a/auditoria.parquet": "aa", "C:/p.parquet": "pp"}, "market_signals": {"filled": {"market_value": 17118, "beta_capm": 5}},
           "rows": 18936, "code": "c1", "code_identity": {"marketdata/services/formation_panel.py": "c1", "marketdata/api.py": "x"}}
    new = json.loads(json.dumps(old))
    new["config"]["inputs"]["market_capitalization"] = "C:/u/unica.parquet"
    new["config"]["output"] = "C:/refeita/A/resultado"
    new["inputs"] = {"C:/u/unica.parquet": "uu", "C:/p.parquet": "pp"}
    new["market_signals"]["filled"]["market_value"] = 17225
    new["code"] = "c2"
    new["code_identity"]["marketdata/services/formation_panel.py"] = "c2"
    recorded = {"manifesto": {"market_value_preenchido": {"depois": 17225}}}
    assert r.manifest_check(old, new, recorded, "uu")["ok"]
    assert not r.manifest_check(old, new, recorded, "outro")["ok"]
    other = json.loads(json.dumps(new))
    other["rows"] = 18937
    assert not r.manifest_check(old, other, recorded, "uu")["ok"]
    code = json.loads(json.dumps(new))
    code["code_identity"]["marketdata/api.py"] = "y"
    assert r.manifest_check(old, code, recorded, "uu")["codigo_fora_do_admitido"] == ["code_identity.marketdata/api.py"]
    assert not r.manifest_check(old, new, {"manifesto": {"market_value_preenchido": {"depois": 17224}}}, "uu")["ok"]


def test_refazer_cells_check_redoes_the_capunica_comparison(mods):
    r = _refazer()
    old = pl.DataFrame({"company_id": ["X", "X", "Y"], "formation_date": ["2011-06-30", "2011-09-30", "2011-06-30"], "market_value": [None, 2.0, 3.0],
                        "roe": [1.0, 1.0, 1.0]})
    new = old.with_columns(pl.when(pl.col("company_id") == "X").then(pl.Series([30355026930.0, 28918283460.000004, 0.0])).otherwise(pl.col("market_value"))
                           .alias("market_value"))
    recorded = pl.DataFrame({"tabela": ["painel_formacao.parquet"] * 2, "company_id": ["X", "X"], "formation_date": ["2011-06-30", "2011-09-30"],
                             "coluna": ["market_value"] * 2, "classe": ["capitalizacao_unica:B:recuo_fre", "capitalizacao_unica:A:erro_provado"],
                             "mudanca": ["na_valor", "valor_valor"], "antes": [None, "2.0"], "depois": ["30355026930.0", "28918283460.000004"]})
    out = r.cells_check(old, new, recorded)
    assert out["ok"] and out["celulas"] == 2 and out["colunas"] == ["market_value"]
    assert out["por_classe_gravada"] == {"capitalizacao_unica:A:erro_provado": 1, "capitalizacao_unica:B:recuo_fre": 1}
    assert not r.cells_check(old, new.with_columns(pl.lit(2.0).alias("roe")), recorded)["ok"]  # célula fora da gravada
    assert not r.cells_check(old, new, recorded.with_columns(pl.lit("28918283460.0").alias("depois")))["ok"]  # depois diferente do gravado
    assert not r.cells_check(old, new, recorded.with_columns(pl.lit("0").alias("antes")))["ok"]  # vazio contra valor
    assert not r.cells_check(old, old, recorded)["ok"]  # célula gravada que não muda


def test_refazer_files_check(mods):
    r = _refazer()
    old = {"painel_formacao.parquet": "p1", "manifest.json": "m1", **{f"f{i}": str(i) for i in range(8)}}
    new = {**old, "painel_formacao.parquet": "p2", "manifest.json": "m2"}
    assert r.files_check(old, new, 8)["ok"]
    assert not r.files_check(old, {**new, "f0": "x"}, 8)["ok"]
    assert not r.files_check(old, {**new, "novo.csv": "n"}, 8)["ok"]
    assert not r.files_check(old, new, 9)["ok"]
