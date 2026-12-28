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


def test_a_missing_document_proves_its_own_absence_only_when_the_release_withdrew_it(tmp_path):
    lines = lambda doc: [line(REF, "net_income_total_ttm", 1.0, [doc, ITR[2]])]
    for folder, receipt, expected in (("sumiu", {}, []), ("retirado", {"versoes_fora": {"versoes": [OLD]}}, [f"documento_retirado:{OLD}"])):
        (tmp_path / folder).mkdir()
        p = build(tmp_path / folder, lines(OLD), lines(FIRST), [OLD, FIRST, *ITR], [FIRST, *ITR], receipt=receipt, statements=(OLD, None))
        assert name(p)[0] == expected and p.demonstracao(CO, REF, None) == expected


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


@pytest.mark.parametrize("account, consolidated, end, found", [("3.11", True, "2019-12-31", True), ("3.05", True, "2019-12-31", False),
                                                                   ("3.11", False, "2019-12-31", False), ("3.11", True, "2018-12-31", False)])
def test_an_account_rule_names_the_cell_of_its_own_account(tmp_path, account, consolidated, end, found):
    rule = {"rule_id": "PROVA_20_x", "match": {"company_id": CO, "document_id": "20", "account_code": account, "consolidated": consolidated, "end_date": end}}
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
    assert p.alheias().demonstracao(CO, None, REF) == []
    q = tmp_path / "q"
    q.mkdir()
    assert build(q, [], [], [OLD], [OLD, FIRST], statements=(None, OLD)).demonstracao(CO, None, REF) == []
    for folder, before, expected in (("mesma", FIRST, []), ("outra_versao", OLD, [f"documento_novo:{FIRST}"])):  # a mesma data, com outra versão da demonstração
        (tmp_path / folder).mkdir()
        assert build(tmp_path / folder, [], [], [OLD], [OLD, FIRST], statements=(before, FIRST)).demonstracao(CO, REF, REF) == expected


def test_a_scenario_reason_that_is_a_property_of_the_statement_moves_with_it():
    from marketdata.cadeia_base.trava import own_reasons_proven

    own = {"flags": {"salto_ativo": ["salto_ativo"], "volume_baixo": ["volume_baixo"]}, "maturidade": {}, "marcas": {}, "escopo": {}}
    row = {"company_id": CO, "formation_date": "2020-12-31", "reference_date": "2020-06-30", "reference_date@b": REF, "exclusion_reasons": ["stale_statement", "salto_ativo", "volume_baixo"],
           "exclusion_reasons@b": []}
    reasons, statement = set(row["exclusion_reasons"]), [f"documento_novo:{FIRST}"]
    proofs = []
    assert own_reasons_proven(own, row, reasons, proofs, statement) == {"stale_statement", "salto_ativo"}  # o volume é do mercado
    assert sorted(proofs) == [f"{r}:demonstracao:documento_novo:{FIRST}" for r in ("salto_ativo", "stale_statement")]
    assert own_reasons_proven(own, row, reasons, [], []) == set() == own_reasons_proven(own | {"demonstracao": False}, row, reasons, [], statement)
    assert own_reasons_proven(own, row | {"exclusion_reasons@b": ["stale_statement"]}, {"stale_statement"}, [], statement) == set()  # os dois lados o têm
    same = row | {"reference_date": REF, "exclusion_reasons": ["stale_statement", "salto_ativo", "entrega_atrasada"]}  # a mesma data, outra versão
    own["flags"]["entrega_atrasada"] = ["entrega_atrasada"]
    assert own_reasons_proven(own, same, set(same["exclusion_reasons"]), [], statement) == {"entrega_atrasada"}


def test_a_known_revision_lit_only_by_a_new_document_is_proved_by_it(tmp_path, monkeypatch):
    from marketdata.cadeia_base import recalcular_marcas as marks
    from marketdata.live import base

    later = key("DFP", "2019-12-31", 3, 30)
    row = {"company_id": CO, "formation_date": "2020-12-31", "reference_date": REF, "reference_date@b": REF}
    docs = pl.DataFrame([dict(document_key=k, company_id=CO, document_type=k.split("|")[1], reference_date=k.split("|")[2], filing_version=int(k.split("|")[3]),
                              filing_date="2020-10-30") for k in (FIRST, later, *ITR)])
    docs.write_parquet(tmp_path / "d.parquet")
    pl.DataFrame({k: [row[k]] for k in ("company_id", "formation_date", "reference_date")}).write_parquet(tmp_path / "f.parquet")
    lineage = pl.DataFrame({"company_id": [CO], "reference_date": [REF], "variable": ["net_income_total_ttm"], "component_documents": [[FIRST, *ITR]]})
    monkeypatch.setattr(marks, "SIDES", {"b": {"documentos": tmp_path / "d.parquet"}}, raising=False)
    full = {"b": base.known_revisions(tmp_path / "f.parquet", lineage, tmp_path / "d.parquet")}
    assert full["b"]["documento_usado"].to_list() == [FIRST]
    assert marks.lit_by_new_documents("b", row, full, {"b": lineage}, {"b": {FIRST}}) == [FIRST]
    assert marks.lit_by_new_documents("b", row, full, {"b": lineage}, {"b": {later}}) == []  # o documento que acende já existia no outro release


def test_only_the_account_rules_of_this_release_count(tmp_path):
    import json

    (tmp_path / "regras_release").mkdir()
    (tmp_path / "regras_release/nova.json").write_text(json.dumps({"marcas": ["PROVA_"]}))
    rules = [{"rule_id": i, "review_status": s, "match": {}} for i, s in (("PROVA_1", "approved"), ("PROVA_2", "draft"), ("ANTIGA_1", "approved"))]
    (tmp_path / "regras_curadas.json").write_text(json.dumps({"rules": rules}))
    found = account_rules({"regras": [{"id": "nova", "arquivo": "versionado/live/regras_release/nova.json"}]}, tmp_path)
    assert [(n, r["rule_id"]) for n, r in found] == [("nova", "PROVA_1")]
    assert account_rules({"regras": []}, tmp_path) == []


@pytest.mark.parametrize("case, expected", [("certo", ["rota_unica:regra_x@net_income_total_ttm"]), ("valor_mudou", []), ("sem_aviso", []), ("sem_regra", []),
                                            ("lucro_na_mesma_rota", []), ("outra_rota", [])])
def test_the_single_income_statement_route_carries_the_rule_of_the_corrected_account(tmp_path, monkeypatch, case, expected):
    from marketdata.cadeia_base import recalcular_marcas as marks
    from marketdata.services.dre_route import WARNING

    accepted, consecutive = "sum_four_accepted_observation_quarters", "sum_four_consecutive_quarters_at_current_cutoff"
    income_b = accepted if case == "lucro_na_mesma_rota" else consecutive
    cells = {"a": [("revenue_ttm", 10.0, accepted, [] if case == "sem_aviso" else [WARNING]),
                   ("net_income_total_ttm", 1.0, "mapped:net_income" if case == "outra_rota" else accepted, [])],
             "b": [("revenue_ttm", 11.0 if case == "valor_mudou" else 10.0, "mapped:revenue", []), ("net_income_total_ttm", 1.0, income_b, [])]}
    for side, rows in cells.items():
        pl.DataFrame([(CO, REF, *r) for r in rows], orient="row", schema={
            "company_id": pl.String, "reference_date": pl.String, "variable": pl.String, "value": pl.Float64, "calculation_route": pl.String,
            "calculation_warnings": pl.List(pl.String)}).write_parquet(tmp_path / f"{side}.parquet")
    monkeypatch.setattr(marks, "SIDES", {s: {"linhagem": tmp_path / f"{s}.parquet"} for s in cells}, raising=False)
    names = object.__new__(marks.Names)
    names.route_cache, names.marks = {}, {} if case == "sem_regra" else {(CO, REF, "net_income_total_ttm"): {"regra_x"}}
    assert names.single_route(CO, REF, "revenue_ttm") == expected
    assert names.single_route(CO, REF, "assets_average") == []
