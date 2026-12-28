"""O nome da prova quando a mudança vem de um documento (marketdata/cadeia_base/provas_documento.py): só o documento, ou a regra de conta, que alcança a célula."""
import polars as pl
import pytest

from marketdata.cadeia_base.provas_documento import RESTATED, Provas, account_rules, quarters

CO, REF = "BR_CVM_000001", "2020-09-30"
KNOWN_LATER, COMPANIONS = "variables_known_later", ("__gap", "__gap_cause", "__route_class")
key = lambda kind, ref, version, n, co=CO: f"{co}|{kind}|{ref}|{version}|{n}"
OLD, FIRST = key("DFP", "2019-12-31", 2, 20), key("DFP", "2019-12-31", 1, 10)
ITR = [key("ITR", d, 1, i) for i, d in enumerate(("2020-03-31", "2020-06-30", REF), 1)]


def line(ref, variable, value, docs, reasons=(), consolidated=True):
    return dict(company_id=CO, reference_date=ref, variable=variable, value=value, reasons=list(reasons), consolidated=consolidated, component_documents=docs)


def build(tmp_path, a, b, docs_a, docs_b, receipt=None, rules=(), marks=None, gaps=(None, None), statements=(None, None)):
    schema = {"company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "value": pl.Float64, "reasons": pl.List(pl.String), "consolidated": pl.Boolean,
              "component_documents": pl.List(pl.String)}
    sides = {}
    for s, lines, docs, gap, statement in (("a", a, docs_a, *[x[0] for x in (gaps, statements)]), ("b", b, docs_b, *[x[1] for x in (gaps, statements)])):
        folder = tmp_path / s
        folder.mkdir()
        pl.DataFrame({"document_key": docs}).write_parquet(folder / "d.parquet")
        pl.DataFrame(lines, schema=schema).write_parquet(folder / "l.parquet")
        pl.DataFrame({"company_id": [CO], "reference_date": [REF], "observation_document": [statement], "x_ttm__gap": [gap]},
                     schema_overrides={"observation_document": pl.String, "x_ttm__gap": pl.String}).write_parquet(folder / "p.parquet")
        sides[s] = {"documentos": folder / "d.parquet", "linhagem": folder / "l.parquet", "painel": folder / "p.parquet"}
    return Provas(sides, receipt or {}, list(rules), ["net_income_total_ttm", "x_ttm"], ["x_ttm"], marks)


def name(p, column="net_income_total_ttm", own=("net_income_total_ttm",)):
    return p.nome(CO, REF, column, own, COMPANIONS, KNOWN_LATER)


def test_quarters_are_the_four_ends_of_the_twelve_months():
    assert quarters("2020-03-31") == ["2020-03-31", "2019-12-31", "2019-09-30", "2019-06-30"]


def test_a_document_names_the_cell_only_when_the_cell_cites_it(tmp_path):
    lines = lambda doc: [line(REF, "net_income_total_ttm", 1.0, [doc, ITR[2]])]
    p = build(tmp_path, lines(OLD), lines(FIRST), [OLD, *ITR], [OLD, FIRST, *ITR])
    assert name(p) == ([f"documento_novo:{FIRST}"], "documento_da_celula")
    assert name(p, KNOWN_LATER) == ([f"documento_novo:{FIRST}"], "documento_da_regressora")
    assert name(p, KNOWN_LATER, ["x_ttm"]) == ([], None)  # a marca da linha não serve para a regressora que não o cita
    assert name(p.alheias()) == ([], None)


def test_a_new_document_the_cell_does_not_cite_proves_nothing(tmp_path):
    p = build(tmp_path, [line(REF, "net_income_total_ttm", 1.0, ITR)], [line(REF, "net_income_total_ttm", 2.0, ITR)], [OLD, *ITR], [OLD, FIRST, *ITR])
    assert name(p) == ([], None)


@pytest.mark.parametrize("reasons, cited, expected", [([RESTATED], OLD, [f"versao1:{FIRST}"]), (["outro"], OLD, []), ([RESTATED], key("DFP", "2018-12-31", 2, 5), [])])
def test_the_first_version_empties_a_sum_that_uses_the_restated_document(tmp_path, reasons, cited, expected):
    a = [line(REF, "net_income_total_ttm", 1.0, ITR), line("2019-12-31", "net_income_total_quarter", 1.0, [cited])]
    b = [line(REF, "net_income_total_ttm", None, ITR, reasons), a[1]]
    p = build(tmp_path, a, b, [OLD, *ITR], [OLD, *ITR], receipt={"versao1": {"versoes": [FIRST]}})
    assert name(p)[0] == expected
    assert name(p.alheias())[0] == []


@pytest.mark.parametrize("account, consolidated, found", [("3.11", True, True), ("3.05", True, False), ("3.11", False, False)])
def test_an_account_rule_names_the_cell_of_its_own_account(tmp_path, account, consolidated, found):
    rule = {"rule_id": "PROVA_20_x", "match": {"company_id": CO, "document_id": "20", "account_code": account, "consolidated": consolidated}}
    a = [line(REF, "net_income_total_ttm", None, [OLD], [RESTATED])]
    p = build(tmp_path, a, [line(REF, "net_income_total_ttm", 1.0, [OLD])], [OLD], [OLD], rules=[("regra_x", rule)])
    assert name(p)[0] == (["regra_x:PROVA_20_x"] if found else [])


@pytest.mark.parametrize("marks, before, expected", [({(CO, "2020-03-31", "x_ttm"): {"regra_x"}}, None, ["regra_x"]), ({}, None, []),
                                                     ({(CO, "2020-03-31", "x_ttm"): {"regra_x"}}, 3.0, [])])
def test_a_gap_becomes_the_start_of_the_series_when_every_earlier_value_left_with_a_name(tmp_path, marks, before, expected):
    first = line("2019-12-31", "x_ttm", before, [OLD])
    a = [first, line("2020-03-31", "x_ttm", 1.0, [ITR[0]]), line(REF, "x_ttm", None, ITR)]
    b = [first, line("2020-03-31", "x_ttm", None, [ITR[0]]), line(REF, "x_ttm", None, ITR)]
    p = build(tmp_path, a, b, [OLD, *ITR], [OLD, *ITR], marks=marks, gaps=("internal", "leading"))
    assert name(p, "x_ttm__gap")[0] == expected


def test_the_statement_in_force_has_to_be_the_new_document(tmp_path):
    p = build(tmp_path, [], [], [OLD], [OLD, FIRST], statements=(None, FIRST))
    assert p.demonstracao(CO, None, REF) == [f"documento_novo:{FIRST}"]
    assert p.demonstracao(CO, REF, REF) == [] and p.alheias().demonstracao(CO, None, REF) == []
    q = tmp_path / "q"
    q.mkdir()
    assert build(q, [], [], [OLD], [OLD, FIRST], statements=(None, OLD)).demonstracao(CO, None, REF) == []


def test_only_the_account_rules_of_this_release_count(tmp_path):
    import json

    (tmp_path / "regras_release").mkdir()
    (tmp_path / "regras_release/nova.json").write_text(json.dumps({"marcas": ["PROVA_"]}))
    rules = [{"rule_id": i, "review_status": s, "match": {}} for i, s in (("PROVA_1", "approved"), ("PROVA_2", "draft"), ("ANTIGA_1", "approved"))]
    (tmp_path / "regras_curadas.json").write_text(json.dumps({"rules": rules}))
    found = account_rules({"regras": [{"id": "nova", "arquivo": "versionado/live/regras_release/nova.json"}]}, tmp_path)
    assert [(n, r["rule_id"]) for n, r in found] == [("nova", "PROVA_1")]
    assert account_rules({"regras": []}, tmp_path) == []
