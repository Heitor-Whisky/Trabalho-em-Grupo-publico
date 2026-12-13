"""Obra de concessão em ativo contratual contada no capex, com marca (decisão do pesquisador de 09/12/2026, cartão M)."""
import json
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.analytics import concession_works as works
from marketdata.analytics.advanced_indicators import AdvancedIndicators
from marketdata.analytics.comparability_policy import result_metadata
from marketdata.analytics.knowledge_quarters import Cell, KnowledgeQuarters
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
from marketdata.live import concession
from marketdata.services.advanced_research import absence_probes
from marketdata.services.panel_release import concession_works_labels, delivery_column
from test_knowledge_quarters import docs, row

ROOT = Path(__file__).resolve().parents[1]
RULE = concession.settings(ROOT)
POLICY = concession.policy(RULE)
PPE, INTANGIBLE = "Aquisição de imobilizado", "Aquisição de intangível"
CONTRACT = "Concessão Serviço Público (Ativo Contratual)"
END = "2023-03-31"


def component(name):
    return dict(kind="flow", statements=["DFC_MI"], code=None, prefix="6.02.", sign=-1, nonnegative=True, names=[name], source="teste",
                description_normalization="nfd_lower_accent_whitespace_v2")


def dictionary(**keys):
    return dict(components={"capex_ppe": component(PPE), "capex_intangible": component(INTANGIBLE), "capex_combined": component("Imobilizado e intangível"),
                            "capex_extended_items": component("Adições de ativo contratual") | {"sum_disjoint": True},
                            "capex_extended_combined": component("Linha combinada do ampliado")}, **keys)


def line(code, name, value, end=END, start="2023-01-01", ref=None, receipt=None):
    made = row(end, start, value, receipt=receipt, ref=ref, statement_type="DFC_MI", account_code=code, account_name=name)
    return made | {"canonical_id": f"{made['document_key']}|{start}|{end}|{code}"}


def indicators(rows, engine_class=SemanticKnowledgeQuarters, **keys):
    documents = docs(rows)
    return AdvancedIndicators(engine_class(rows, documents, documents[-1]), dictionary(**keys))


def quarter(extra, **keys):
    rows = [line("6.02.01", PPE, -10), line("6.02.02", INTANGIBLE, -2)] + [line(f"6.02.0{n + 3}", name, value) for n, (name, value) in enumerate(extra)]
    return indicators(rows, **keys).capex(END, False)


@pytest.mark.parametrize("label,expected", [
    (CONTRACT, works.WORKS), ("Adições de ativo contratual", works.WORKS), ("Aquisições no ativo de contrato", works.WORKS),
    ("Em ativos de contrato - infraestrutura de distribuição e gás", works.WORKS), ("Aquisições no ativo contratual - Distribuidoras", works.WORKS),
    ("Adições Ativo Contrato", works.WORKS),
    ("Adições para ativo contratual e intangível da concessão", works.MIXED), ("Adições para ativo contratual e imobilizado", works.MIXED),
    ("Adições para ativo contratual, financeiro e intangível da concessão", works.MIXED),
    ("Concessão serviço público (Ativo contratual e financeiro)", works.MIXED),
    ("Aplicações no imobilizado, intangível e ativo contratual - Infra-estrutura em construção", works.MIXED),
    ("Infraestrutura da transmissão - ativo contratual", works.TRANSMISSION), ("Aquisições no ativo contratual - Transmissoras", works.TRANSMISSION),
    ("Ativo de Contrato - Direito de Uso", works.OUT), ("Recebimento de ativo contratual", works.OUT),
    (INTANGIBLE, None), ("Concessão serviço público (Ativo financeiro)", None), ("Pagamento de obrigações contratuais", None)])
def test_only_the_line_that_is_just_the_contract_asset_counts(label, expected):
    assert works.classify(label, POLICY) == expected


def test_the_contract_asset_line_counts_in_capex_and_in_intangible_capex_with_the_mark():
    capex, ppe, intangible = quarter([(CONTRACT, -100)], capex_concession_works=POLICY)
    assert (capex.value, ppe.value, intangible.value) == (112, 10, 102)
    assert capex.calculation["scope_assumption"]["hypothesis"] == works.HYPOTHESIS and capex.calculation["scope_assumption"]["concession_works"] == "100"
    assert any(o.endswith("6.02.03") for o in capex.origins)
    meta = result_metadata(capex, indicators([line("6.02.01", PPE, -10)]).engine)
    assert works.HYPOTHESIS in meta["hypotheses_json"] and meta["hypothesis_dependent"] and meta["evidence_class"] == "scope_hypothesis"
    # sem a chave no dicionário nada muda
    assert [c.value for c in quarter([(CONTRACT, -100)])] == [12, 10, 2]


@pytest.mark.parametrize("label", ["Adições para ativo contratual e intangível da concessão", "Adições para ativo contratual, financeiro e intangível da concessão",
                                   "Infraestrutura da transmissão - ativo contratual", "Ativo de Contrato - Direito de Uso"])
def test_mixed_transmission_and_non_concession_lines_do_not_count(label):
    capex, _, intangible = quarter([(label, -100)], capex_concession_works=POLICY)
    assert (capex.value, intangible.value) == (12, 2)
    assert "scope_assumption" not in capex.calculation and works.NOT_COUNTED not in capex.calculation


def test_a_company_without_the_line_does_not_change():
    with_rule, without = quarter([], capex_concession_works=POLICY), quarter([])
    assert [c.value for c in with_rule] == [c.value for c in without] == [12, 10, 2]
    assert [c.calculation for c in with_rule] == [c.calculation for c in without] and [c.origins for c in with_rule] == [c.origins for c in without]


def test_the_distribution_line_counts_beside_a_transmission_line():
    capex, _, _ = quarter([("Aquisições no ativo contratual - Distribuidoras", -100), ("Aquisições no ativo contratual - Transmissoras", -40)],
                          capex_concession_works=POLICY)
    assert capex.value == 112


def test_the_line_without_proof_leaves_the_cell_as_it_is_with_the_cause():
    # sinal trocado: uma "adição" com entrada de caixa não é provada como obra
    capex, _, intangible = quarter([(CONTRACT, 100)], capex_concession_works=POLICY)
    assert (capex.value, intangible.value) == (12, 2) and "scope_assumption" not in capex.calculation
    assert "unexpected_component_sign:capex_concession_works" in capex.calculation[works.NOT_COUNTED]["reasons"]
    # duas linhas só de ativo contratual no mesmo documento: o motor não escolhe nem soma em silêncio
    capex, _, _ = quarter([(CONTRACT, -100), ("Adições de ativo contratual", -30)], capex_concession_works=POLICY)
    assert capex.value == 12 and "overlapping_semantic_sources" in capex.calculation[works.NOT_COUNTED]["reasons"]
    # o capex vazio continua vazio, com a causa dele
    rows = [line("6.02.02", INTANGIBLE, -2), line("6.02.03", CONTRACT, -100)]
    capex, _, _ = indicators(rows, capex_concession_works=POLICY).capex(END, False)
    assert capex.value is None and "mapping_or_source_unavailable:capex_ppe" in capex.reasons


def test_the_line_the_capex_already_reads_is_not_added_twice():
    a = indicators([line("6.02.01", PPE, -10)], capex_concession_works=POLICY)
    cell, line_cell = Cell(Decimal(12), origins={"x", "w"}, calculation={}), Cell(Decimal(100), origins={"w"})
    assert a.add_concession_works(cell, line_cell) is cell and cell.calculation[works.NOT_COUNTED]["reasons"] == [works.ALREADY_IN_CAPEX]


def test_the_assumed_zero_of_intangible_capex_gets_the_works():
    # Coelba, DFP 2019: imobilizado zero, nenhuma linha de intangível e a obra em "Concessão Serviço Público (Ativo Contratual)"
    absence = {"enabled": True, "version": "t", "hypothesis": "no_intangible_capex_line_in_document_window_assumed_zero", "statements": ["DFC_MI"],
               "prefix": "6.02.", "pattern": "intang|software|licenc"}
    rows = [line("6.02.01", PPE, 0), line("6.02.03", CONTRACT, -2140982)]
    assert indicators(rows, capex_intangible_absence=absence).capex(END, False)[0].value == 0
    capex, _, intangible = indicators(rows, capex_intangible_absence=absence, capex_concession_works=POLICY).capex(END, False)
    assert capex.value == intangible.value == 2140982 and capex.calculation["scope_assumption"]["hypothesis"] == works.HYPOTHESIS


def test_the_line_that_changes_code_between_the_itr_and_the_dfp_is_one_concept():
    # 015539: a obra está na 6.02.11 do ITR e na 6.02.07 da DFP
    rows = [line("6.02.07", CONTRACT, -400, "2022-12-31", "2022-01-01", receipt="2023-03-01"),
            line("6.02.07", CONTRACT, -50, "2022-03-31", "2022-01-01", ref="2022-12-31", receipt="2023-03-01"),  # a ponte entre os dois documentos
            line("6.02.11", CONTRACT, -50, "2022-03-31", "2022-01-01", ref=END, receipt="2023-05-10"),
            line("6.02.11", CONTRACT, -80, END, "2023-01-01", receipt="2023-05-10")]
    a = indicators(rows, capex_concession_works=POLICY)
    assert a.concession_works(END, False).value == 80 and a.concession_works(END, True).value == 430
    assert a.concession_works("2023-06-30", True) is None  # nenhum documento conhecido traz a linha nessa data


def swap_year(contract=((-90, "2019-03-31", "2019-01-01"),)):
    """O ano da troca: a DFP 2018 traz a obra dentro do intangível (300) e não tem a linha nova; o ITR do 1T19 traz a linha nova (90) e o
    comparativo do 1T18 na base antiga, sem ela. A coluna do 1T18 na DFP é só a ponte entre os dois documentos."""
    old, new = dict(ref="2018-12-31", receipt="2019-02-20"), dict(ref="2019-03-31", receipt="2019-05-10")
    rows = [line("6.02.01", PPE, -40, "2018-12-31", "2018-01-01", **old), line("6.02.02", INTANGIBLE, -300, "2018-12-31", "2018-01-01", **old),
            line("6.02.01", PPE, -8, "2018-03-31", "2018-01-01", **old), line("6.02.02", INTANGIBLE, -62, "2018-03-31", "2018-01-01", **old),
            line("6.02.01", PPE, -8, "2018-03-31", "2018-01-01", **new), line("6.02.02", INTANGIBLE, -62, "2018-03-31", "2018-01-01", **new),
            line("6.02.01", PPE, -10, "2019-03-31", "2019-01-01", **new), line("6.02.02", INTANGIBLE, -1, "2019-03-31", "2019-01-01", **new)]
    return rows + [line("6.02.11", CONTRACT, value, end, start, **new) for value, end, start in contract]


def test_in_the_year_of_the_change_the_line_absent_before_its_first_appearance_counts_as_zero_with_the_mark():
    # decisão do pesquisador de 09/12/2026, cartão "Linha ausente antes vale zero"
    end = "2019-03-31"
    a = indicators(swap_year(), capex_concession_works=POLICY)
    assert a.concession_works(end, True).value == 90  # anual de 2018 (0) + acumulado de 2019 (90) - acumulado de 2018 (0)
    capex, ppe, intangible = a.capex(end, True)
    # sem dupla contagem: a obra de 2018 entra uma vez, pelo intangível da base antiga (300 - 62), e a de 2019 uma vez, pela linha nova
    assert (capex.value, ppe.value, intangible.value) == (42 + 239 + 90, 42, 239 + 90)
    marks = {h["hypothesis"]: h for h in json.loads(result_metadata(capex, a.engine)["hypotheses_json"]) if h.get("window") != ["2018-01-01", "2018-03-31"]}
    assert set(marks) == {works.HYPOTHESIS, works.ABSENT_BEFORE}
    zero = marks[works.ABSENT_BEFORE]
    assert zero["window"] == ["2018-01-01", "2018-12-31"] and zero["first_appearance"] == end and zero["documents"] == ["2018-12-31|1|2019-02-20"]
    assert zero["first_documents"] == ["2019-03-31|1|2019-05-10"] and zero["version"] == RULE["version"]
    # o trimestre do próprio documento não precisa do zero: leva só a marca da obra
    quarter_capex = a.capex(end, False)[0]
    assert quarter_capex.value == 101 and works.ABSENT_BEFORE not in result_metadata(quarter_capex, a.engine)["hypotheses_json"]
    # companhia sem a linha: nada muda, com a regra ou sem ela
    without = [c.value for c in indicators(swap_year(()), capex_concession_works=POLICY).capex(end, True)]
    assert without == [c.value for c in indicators(swap_year(())).capex(end, True)] == [281, 42, 239]
    assert works.ABSENT_BEFORE not in json.dumps([c.calculation for c in indicators(swap_year(()), capex_concession_works=POLICY).capex(end, True)])


def test_the_line_that_first_appears_in_the_middle_of_the_year_gives_the_quarter_the_whole_accumulated():
    # o 1T19 não traz a linha; o acumulado do 2T19 traz. Trimestre isolado = acumulado atual - acumulado anterior sem a linha = 200 - 0
    def rows(intangible_before):
        first, second = dict(ref="2019-03-31", receipt="2019-05-10"), dict(ref="2019-06-30", receipt="2019-08-10")
        return [line("6.02.01", PPE, -10, "2019-03-31", "2019-01-01", **first), line("6.02.02", INTANGIBLE, intangible_before, "2019-03-31", "2019-01-01", **first),
                line("6.02.01", PPE, -10, "2019-03-31", "2019-01-01", **second), line("6.02.02", INTANGIBLE, intangible_before, "2019-03-31", "2019-01-01", **second),
                line("6.02.01", PPE, -25, "2019-06-30", "2019-01-01", **second), line("6.02.02", INTANGIBLE, -2, "2019-06-30", "2019-01-01", **second),
                line("6.02.11", CONTRACT, -200, "2019-06-30", "2019-01-01", **second)]
    a = indicators(rows(-1), capex_concession_works=POLICY)
    capex, _, intangible = a.capex("2019-06-30", False)
    assert (a.concession_works("2019-06-30", False).value, capex.value, intangible.value) == (200, 15 + 1 + 200, 1 + 200)
    assert works.ABSENT_BEFORE in result_metadata(capex, a.engine)["hypotheses_json"]
    # se o acumulado novo reclassificou a obra do 1T (que o 1T19 trazia no intangível: 80), o intangível do trimestre sai negativo, o
    # capex fica vazio como hoje e a obra não entra: o mesmo período não é contado duas vezes
    capex, _, intangible = indicators(rows(-80), capex_concession_works=POLICY).capex("2019-06-30", False)
    assert capex.value is None and intangible.value is None and "unexpected_component_sign:capex_intangible" in capex.reasons


def test_the_line_that_disappears_after_having_appeared_is_not_zero():
    # a linha aparece no 1T21, some na DFP 2021 e volta no 1T22: a ausência é posterior à primeira aparição e a obra fica sem prova
    first, annual, last = dict(ref="2021-03-31", receipt="2021-05-10"), dict(ref="2021-12-31", receipt="2022-02-20"), dict(ref="2022-03-31", receipt="2022-05-10")
    base = [line("6.02.01", PPE, -8, "2021-03-31", "2021-01-01", **first), line("6.02.02", INTANGIBLE, -1, "2021-03-31", "2021-01-01", **first),
            line("6.02.01", PPE, -40, "2021-12-31", "2021-01-01", **annual), line("6.02.02", INTANGIBLE, -4, "2021-12-31", "2021-01-01", **annual),
            line("6.02.01", PPE, -8, "2021-03-31", "2021-01-01", **annual), line("6.02.02", INTANGIBLE, -1, "2021-03-31", "2021-01-01", **annual),
            line("6.02.01", PPE, -8, "2021-03-31", "2021-01-01", **last), line("6.02.02", INTANGIBLE, -1, "2021-03-31", "2021-01-01", **last),
            line("6.02.01", PPE, -10, "2022-03-31", "2022-01-01", **last), line("6.02.02", INTANGIBLE, -1, "2022-03-31", "2022-01-01", **last)]
    contract = [line("6.02.11", CONTRACT, -50, "2021-03-31", "2021-01-01", **first), line("6.02.11", CONTRACT, -50, "2021-03-31", "2021-01-01", **last),
                line("6.02.11", CONTRACT, -90, "2022-03-31", "2022-01-01", **last)]
    a = indicators(base + contract, capex_concession_works=POLICY)
    line_cell = a.concession_works("2022-03-31", True)
    assert line_cell.value is None and works.ABSENT_BEFORE not in json.dumps(line_cell.calculation)
    capex, _, intangible = a.capex("2022-03-31", True)
    assert (capex.value, intangible.value) == (46, 4) and "scope_assumption" not in capex.calculation
    assert "missing_or_restricted_component" in capex.calculation[works.NOT_COUNTED]["reasons"]
    # a janela que nenhum documento publicou também não vale zero: sem a DFP 2021 a obra fica sem prova
    rows = [r for r in base + contract if r["reference_date"] != "2021-12-31"]
    assert indicators(rows, capex_concession_works=POLICY).concession_works("2022-03-31", True).value is None


def test_the_works_that_used_the_zero_must_come_from_the_documents_the_capex_reads():
    # a obra do comparativo reclassificado (ITR novo) contra o capex da mesma janela lido de outro documento (base antiga): não entra
    rows = swap_year(((-90, "2019-03-31", "2019-01-01"), (-60, "2018-03-31", "2018-01-01")))
    a = indicators(rows, capex_concession_works=POLICY)
    old_ppe, new_contract = rows[2]["canonical_id"], rows[-1]["canonical_id"]
    zero = {"method": "x", "weights": [1, -1], "operand_status": [], "inputs": [{"method": works.ABSENT_BEFORE}, {"method": "reported"}]}
    cell = Cell(Decimal(12), origins={old_ppe}, calculation={})
    assert a.add_concession_works(cell, Cell(Decimal(30), origins={new_contract}, calculation=zero)) is cell
    assert cell.calculation[works.NOT_COUNTED]["reasons"] == [works.OTHER_DOCUMENT]
    # do mesmo documento, ou sem o zero da ausência, a obra entra
    assert a.add_concession_works(Cell(Decimal(12), origins={rows[4]["canonical_id"]}, calculation={}), Cell(Decimal(30), origins={new_contract}, calculation=zero)).value == 42
    assert a.add_concession_works(Cell(Decimal(12), origins={old_ppe}, calculation={}), Cell(Decimal(30), origins={new_contract}, calculation={"method": "reported"})).value == 42


def test_the_extended_capex_never_counts_the_works_twice():
    extended = {"enabled": True, "absence": {"enabled": True, "version": "t", "hypothesis": "no_extended_capex_line_in_document_window_assumed_zero",
                                             "statements": ["DFC_MI"], "prefix": "6.02.", "pattern": "propriedade|biologic|contrat"}}
    base = [line("6.02.01", PPE, -10), line("6.02.02", INTANGIBLE, -2)]
    # o catálogo do ampliado já lê o rótulo: a obra entra uma vez só
    capex, _, _, wide = indicators(base + [line("6.02.03", "Adições de ativo contratual", -100)], capex_extended=extended,
                                   capex_concession_works=POLICY).capex_cells(END, False)
    assert capex.value == wide.value == 112
    # o catálogo não lê o rótulo: hoje o ampliado fica vazio, e continua vazio
    capex, _, _, wide = indicators(base + [line("6.02.03", CONTRACT, -100)], capex_extended=extended, capex_concession_works=POLICY).capex_cells(END, False)
    assert capex.value == 112 and wide.value is None and "capex_extended_items_unresolved" in wide.reasons
    # o ampliado lê outro item e não a obra: a obra entra nele também
    extended["absence"]["pattern"] = "propriedade|biologic"
    capex, _, _, wide = indicators(base + [line("6.02.03", CONTRACT, -100)], capex_extended=extended, capex_concession_works=POLICY).capex_cells(END, False)
    assert capex.value == wide.value == 112 and wide.calculation["scope_assumption"]["hypothesis"] == works.HYPOTHESIS
    assert indicators(base, capex_concession_works=POLICY).capex_cells(END, False)[3] is None  # ampliado desligado


def test_the_rule_needs_the_semantic_engine():
    with pytest.raises(ValueError, match="motor semântico"):
        indicators([line("6.02.01", PPE, -10), line("6.02.03", CONTRACT, -100)], KnowledgeQuarters, capex_concession_works=POLICY).capex(END, False)


def test_the_rule_file_is_checked_and_becomes_a_dictionary_key(tmp_path):
    assert set(RULE) == concession.KEYS and POLICY["enabled"] and POLICY["hypothesis"] == works.HYPOTHESIS
    assert works.ABSENT_BEFORE not in RULE["decisao"]  # o texto da decisão vai para a linhagem de toda célula com obra: não pode trazer a marca da ausência
    assert concession.settings(tmp_path) is None
    for change in ({"extra": 1}, {"version": ""}, {"statements": []}, {"prefix": ""}, {"mixed_pattern": ""}, {"pattern": "("}):
        with pytest.raises(ValueError, match="capex_obra_concessao"):
            concession.validate(RULE | change)
    old = {"version": "d1", "components": {}}
    new = concession.with_rule(old, RULE)
    assert new == {"version": "d1-" + RULE["version"], "components": {}, works.KEY: POLICY} and works.KEY not in old
    assert concession.with_rule(new | {"version": "d1"}, RULE)[works.KEY] == POLICY
    with pytest.raises(ValueError, match="diferente"):
        concession.with_rule(old | {works.KEY: POLICY | {"prefix": "6.03."}}, RULE)
    # as linhas da regra entram na projeção das contas candidatas, e já estavam nela pelo padrão do capex ampliado da v10d ("contrat")
    assert POLICY in absence_probes(new)
    current = json.loads((ROOT / "versionado/audits/contas_20261130/current_dictionary_20261130.json").read_text("utf8"))
    assert "contrat" in current["capex_extended"]["absence"]["pattern"].split("|") and current["capex_extended"]["absence"]["prefix"] == RULE["prefix"]
    assert set(RULE["statements"]) <= set(current["capex_extended"]["absence"]["statements"]) and works.KEY not in current


def test_the_panel_gets_the_mark(tmp_path):
    key = {"company_id": ["A", "B", "C", "A"], "reference_date": ["2023-12-31"] * 4}
    lineage = pl.DataFrame(key | {"variable": ["capex_ttm"] * 3 + ["capex_quarter"], "value": [1.0, 2.0, 3.0, 4.0],
                                  "hypotheses_json": [json.dumps([{"hypothesis": works.HYPOTHESIS}]), "[]", "[]", "[]"],
                                  "calculation_json": ["{}", json.dumps({works.NOT_COUNTED: {"reasons": ["x"]}}), "{}", "{}"]})
    lineage.write_parquet(tmp_path / "analytical_long.parquet")
    panel = pl.DataFrame({"company_id": ["A", "B", "C", "D"], "reference_date": ["2023-12-31"] * 4})
    out = concession_works_labels(panel, tmp_path)
    assert out["capex_ttm__concession_works"].to_list() == ["inclui_obra_de_concessao", "obra_de_concessao_sem_prova", "sem_linha_de_obra", None]
    assert out["capex_quarter__concession_works"].to_list() == ["sem_linha_de_obra", None, None, None]
    assert delivery_column("capex_ttm__concession_works")
    lineage.with_columns(pl.lit("[]").alias("hypotheses_json"), pl.lit("{}").alias("calculation_json")).write_parquet(tmp_path / "analytical_long.parquet")
    assert concession_works_labels(panel, tmp_path).columns == panel.columns  # rodada sem a regra: o painel não muda


def test_the_preparation_stops_before_the_folders_when_the_dictionary_disagrees_with_the_rule(tmp_path, monkeypatch):
    from marketdata.live import update

    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    (tmp_path / update.BASE).mkdir(parents=True)
    (tmp_path / update.CURRENT_DICTIONARY).parent.mkdir(parents=True)
    (tmp_path / update.CURRENT_DICTIONARY).write_text(json.dumps({"version": "v10d"}), encoding="utf8")
    (tmp_path / update.BASE / update.CURRENT_CONFIG).write_text(json.dumps({"dictionary": "C:\\x\\v10d.json"}), encoding="utf8")
    (tmp_path / concession.RULE).parent.mkdir(parents=True)
    (tmp_path / concession.RULE).write_text(json.dumps(RULE), encoding="utf8")
    (tmp_path / "novo.json").write_text(json.dumps({"version": "novo", works.KEY: POLICY | {"prefix": "6.03."}}), encoding="utf8")
    with pytest.raises(ValueError, match="diferente"):
        update.prepare("x", root=tmp_path, dictionary=tmp_path / "novo.json")
    assert not (tmp_path / "motor").exists()
