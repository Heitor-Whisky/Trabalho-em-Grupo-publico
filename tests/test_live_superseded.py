"""Version superseded by the cutoff (marketdata/live/superseded.py, 09/12/2026): the list the preparation writes for the accepted quarters."""
import json

import polars as pl
import pytest

from marketdata.live import superseded as sup

RULE = {"version": "r", "decisao": "teste", "statements": ["DRE", "DFC_MI"], "only_when_changed": True}


def _key(doc_type, ref, version, number):
    return f"C|{doc_type}|{ref}|{version}|{number}"


def _doc(doc_type, ref, version, number, filed):
    return {"document_key": _key(doc_type, ref, version, number), "document_id": str(number), "company_id": "C", "document_type": doc_type,
            "reference_date": ref, "filing_version": version, "filing_date": filed}


def _acc(key, value, statement="DRE", code="3.11", order="ÚLTIMO", start="2023-01-01"):
    doc_type, ref, number = key.split("|")[1], key.split("|")[2], key.split("|")[4]
    return {"company_id": "C", "document_id": number, "document_key": key, "document_type": doc_type, "reference_date": ref, "statement_type": statement,
            "consolidated": True, "currency": "REAL", "scale": "MIL", "account_code": code, "start_date": start, "end_date": ref,
            "exercise_order": order, "equity_column": None, "quality_status": "available", "analytic_value": value}


D1, D2, D3 = _key("DFP", "2023-12-31", 1, 135157), _key("DFP", "2023-12-31", 2, 135900), _key("DFP", "2023-12-31", 3, 140000)
I1, I2 = _key("ITR", "2023-09-30", 1, 130000), _key("ITR", "2023-09-30", 2, 131000)
DOCS = pl.DataFrame([_doc("DFP", "2023-12-31", 1, 135157, "2024-03-26"), _doc("DFP", "2023-12-31", 2, 135900, "2024-04-03"),
                     _doc("DFP", "2023-12-31", 3, 140000, "2024-08-01"), _doc("ITR", "2023-09-30", 1, 130000, "2023-11-10"),
                     _doc("ITR", "2023-09-30", 2, 131000, "2023-12-01"), _doc("ITR", "2024-03-31", 1, 137000, "2024-05-10")])


def _accounts(rows):
    return pl.DataFrame(rows, schema_overrides={"equity_column": pl.String})


def _found(rows, rule=RULE, docs=DOCS):
    return {r["document_key"]: r for r in sup.superseded(docs, _accounts(rows), rule).iter_rows(named=True)}


def test_the_first_later_version_that_changes_a_flow_number_supersedes_and_an_equal_one_does_not():
    rows = [_acc(D1, -175.3), _acc(D2, -175.3), _acc(D3, 217.4),  # the second version repeats the tax, the third changes it
            _acc(I1, 10.0), _acc(I2, 10.0)]  # the ITR was refiled with the same numbers
    found = _found(rows)
    assert set(found) == {D1, D2, I1}  # the last version of each document and the single-version ITR are not listed
    assert (found[D1]["next_document_key"], found[D1]["next_filing_date"], found[D1]["later_versions"], found[D1]["later_versions_equal"]) == (D3, "2024-08-01", 2, 1)
    assert found[D2]["next_filing_date"] == "2024-08-01" and found[I1]["next_filing_date"] is None and found[I1]["later_versions_equal"] == 1
    guard = sup.guard(sup.superseded(DOCS, _accounts(rows), RULE), RULE)
    assert guard["superseded"] == {D1: "2024-08-01", D2: "2024-08-01"} and guard["version"].startswith("r-") and guard["rule_version"] == "r"
    # the version follows the list
    assert sup.guard(sup.superseded(DOCS, _accounts(rows[:2] + [_acc(D3, -175.3)] + rows[3:]), RULE), RULE)["version"] != guard["version"]


def test_only_the_compared_statements_of_the_current_exercise_count():
    same = [_acc(D1, 5.0), _acc(D2, 5.0), _acc(D3, 5.0)]
    assert _found(same + [_acc(D1, 1.0, statement="BPA", code="1"), _acc(D2, 2.0, statement="BPA", code="1")])[D1]["next_filing_date"] is None
    assert _found(same + [_acc(D1, 1.0, order="PENÚLTIMO"), _acc(D2, 2.0, order="PENÚLTIMO")])[D1]["next_filing_date"] is None
    assert _found(same + [_acc(D1, 1.0, statement="DFC_MI", code="6.01"), _acc(D2, 2.0, statement="DFC_MI", code="6.01")])[D1]["next_filing_date"] == "2024-04-03"
    assert _found(same + [_acc(D2, 2.0, code="3.99")])[D1]["next_filing_date"] == "2024-04-03"  # a line only the later version has


def test_a_later_version_without_accounts_counts_and_one_without_a_filing_date_is_not_dated():
    found = _found([_acc(D1, 5.0), _acc(D3, 5.0)])  # the second version was not read: no proof that its numbers are the same
    assert found[D1]["next_document_key"] == D2 and found[D1]["next_filing_date"] == "2024-04-03" and found[D1]["later_versions_equal"] == 1
    undated = DOCS.with_columns(pl.when(pl.col("document_key") == D2).then(None).otherwise(pl.col("filing_date")).alias("filing_date"))
    found = _found([_acc(D1, 5.0), _acc(D2, 6.0), _acc(D3, 7.0)], docs=undated)
    assert found[D1]["next_filing_date"] == "2024-08-01" and found[D1]["later_versions_without_date"] == 1


def test_without_only_when_changed_any_later_version_supersedes():
    rule = RULE | {"only_when_changed": False}
    found = _found([_acc(D1, 5.0), _acc(D2, 5.0), _acc(I1, 1.0), _acc(I2, 1.0)], rule)
    assert found[D1]["next_filing_date"] == "2024-04-03" and found[I1]["next_filing_date"] == "2023-12-01"
    assert sup.guard(sup.superseded(DOCS, _accounts([_acc(D1, 5.0)]), rule), rule)["superseded"] == {D1: "2024-04-03", D2: "2024-08-01", I1: "2023-12-01"}


def test_the_registered_rule_is_valid_and_a_malformed_one_is_refused(tmp_path):
    from pathlib import Path

    from marketdata.live import update
    root = Path(__file__).resolve().parents[1]
    rule = sup.settings(root)
    assert rule["only_when_changed"] is True and set(rule["statements"]) == {"DRE", "DFC_MI", "DFC_MD", "DVA"}
    assert rule["reread_in_force"] is True and rule["block_both_sides_when_later_differs"] is True
    assert update.SUPERSEDED == sup.RULE and update.SUPERSEDED in update.CONTRACT_RULES and sup.settings(tmp_path) is None
    for bad in ({"version": ""}, {"only_when_changed": "sim"}, {"statements": []}, {"extra": 1}):
        with pytest.raises(ValueError):
            sup.validate(RULE | bad)


def test_the_preparation_writes_the_guard_in_both_views(tmp_path):
    from marketdata.live import update

    run = update.Run("x", tmp_path)
    run.base.mkdir(parents=True)
    (tmp_path / update.DOCUMENTS).parent.mkdir(parents=True)
    rows = [_acc(D1, -175.3), _acc(D2, 217.4), _acc(I1, 10.0), _acc(I2, 10.0)]
    _accounts(rows).write_parquet(run.base / "current_candidate_accounts_v17.parquet")
    DOCS.write_parquet(tmp_path / update.DOCUMENTS)
    flows = [{"quarter": "revenue_quarter", "ttm": "revenue_ttm", "kind": "additive_flow"}]
    for name in update.CONTRACTS:
        (run.base / name).write_text(json.dumps({"accepted_quarters": {"version": "a", "flows": flows}}), encoding="utf8")
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert receipt["versoes_substituidas"] is None and not (inputs / "versoes_substituidas.csv").exists()  # without the rule file nothing is written
    (tmp_path / update.SUPERSEDED).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / update.SUPERSEDED).write_text(json.dumps(RULE), encoding="utf8")
    receipt = update._revenue_breaks(run, {}, [], inputs)
    assert receipt["versoes_substituidas"] == {"documentos_com_versao_posterior": 3, "na_trava": 2, "so_com_versoes_posteriores_iguais": 1,
                                               "versao_posterior_sem_data_de_entrega": 0}
    assert pl.read_csv(inputs / "versoes_substituidas.csv").height == 3
    for name in update.CONTRACTS:
        for target in (inputs / name, inputs / update._restated_name(name)):
            guard = json.loads(target.read_text("utf8"))["accepted_quarters"]["superseded_version_guard"]
            assert guard["superseded"] == {D1: "2024-04-03", D2: "2024-08-01"} and guard["version"] == receipt["contratos"][name]["versao_substituida"]


def _with_id(row):
    return row | {"account_name": row.get("account_name", "Conta"), "canonical_id": "|".join([row["document_key"], row["statement_type"], row["account_code"], row["start_date"], row["exercise_order"]])}


def test_the_rows_to_read_again_list_each_later_version_only_where_a_value_changes_or_goes_missing():
    reread_rule = RULE | {"reread_in_force": True}
    rows = [_with_id(r) for r in [
        _acc(D1, 100.0, code="3.05"), _acc(D2, 100.0, code="3.05"), _acc(D3, 80.0, code="3.05"),  # changes in the third version only
        _acc(D1, 7.0), _acc(D2, 7.0), _acc(D3, 7.0),  # the same in every version: not listed
        _acc(D1, 5.0, code="3.08"), _acc(D2, 6.0, code="3.08"),  # gone from the third version
        _acc(D1, 9.0, order="PENÚLTIMO", start="2022-01-01"), _acc(D2, 9.5, order="PENÚLTIMO", start="2022-01-01"), _acc(D3, 9.5, order="PENÚLTIMO", start="2022-01-01"),
        _acc(D1, 1.0, statement="BPA", code="1"), _acc(D3, 2.0, statement="BPA", code="1"),  # not a compared statement
        _acc(I1, 10.0), _acc(I2, 10.0)]]
    rows += [_with_id(_acc(D1, 3.0, code="3.09")), _with_id(_acc(D2, 4.0, code="3.09") | {"account_name": "Outra"})]  # the name of the account changed
    accounts = _accounts(rows)
    found = sup.superseded(DOCS, accounts, reread_rule)
    reread = sup.in_force(DOCS, accounts, found, reread_rule)
    assert reread["versions"] == {D1: [["2024-04-03", D2], ["2024-08-01", D3]], D2: [["2024-08-01", D3]]} and reread["undated"] == []
    ident = lambda key, code, start="2023-01-01", order="ÚLTIMO": "|".join([key, "DRE", code, start, order])
    assert reread["rows"][ident(D1, "3.05")] == {"document_key": D1, "value": "100", "later": [["100", ident(D2, "3.05")], ["80", ident(D3, "3.05")]]}
    assert reread["rows"][ident(D1, "3.08")]["later"] == [["6", ident(D2, "3.08")], [None, None]]
    assert reread["rows"][ident(D2, "3.08")]["later"] == [[None, None]]
    assert reread["rows"][ident(D1, "3.11", "2022-01-01", "PENÚLTIMO")]["later"][0][0] == "9.5"  # the comparative column counts: a quarter may read it
    assert reread["rows"][ident(D1, "3.09")]["later"] == [[None, None], [None, None]]
    assert set(reread["rows"]) == {ident(D1, "3.05"), ident(D2, "3.05"), ident(D1, "3.08"), ident(D2, "3.08"), ident(D1, "3.09"), ident(D2, "3.09"),
                                   ident(D1, "3.11", "2022-01-01", "PENÚLTIMO")}
    guard = sup.guard(found, reread_rule, reread)
    assert guard["reread_in_force"] == reread and guard["version"] != sup.guard(found, reread_rule)["version"]
    assert "reread_in_force" not in sup.guard(found, RULE)
    # a later version without a filing date: nothing proves which version was in force
    undated = DOCS.with_columns(pl.when(pl.col("document_key") == D2).then(None).otherwise(pl.col("filing_date")).alias("filing_date"))
    reread = sup.in_force(undated, accounts, sup.superseded(undated, accounts, reread_rule), reread_rule)
    assert reread["undated"] == [D1] and D1 not in reread["versions"]
    with pytest.raises(ValueError):
        sup.validate(RULE | {"reread_in_force": "sim"})
    # the rule of the two sides restated (decision of 09/12/2026): a mark in the guard, only with the rows to read again
    both = reread_rule | {"block_both_sides_when_later_differs": True}
    reread = sup.in_force(DOCS, accounts, found, reread_rule)
    marked = sup.guard(found, sup.validate(both), reread)
    assert marked["reread_in_force"] == reread | {"block_both_sides_when_later_differs": True} and marked["version"] != guard["version"]
    assert "block_both_sides_when_later_differs" not in reread and sup.guard(found, both | {"block_both_sides_when_later_differs": False}, reread) == guard
    for bad in (RULE | {"block_both_sides_when_later_differs": True}, reread_rule | {"block_both_sides_when_later_differs": "sim"},
                RULE | {"reread_in_force": False, "block_both_sides_when_later_differs": True}):
        with pytest.raises(ValueError):
            sup.validate(bad)


def test_the_preparation_writes_the_rows_to_read_again_when_the_rule_asks(tmp_path):
    from marketdata.live import update

    run = update.Run("x", tmp_path)
    run.base.mkdir(parents=True)
    (tmp_path / update.DOCUMENTS).parent.mkdir(parents=True)
    current = [_with_id(r) for r in [_acc(D1, -175.3), _acc(D2, 217.4), _acc(I1, 10.0), _acc(I2, 10.0)]]
    # the income of the owners is only in the basic table, and there the ITR changes: with the current table alone it would look refiled with the same numbers
    basic = current[:2] + [_with_id(r) for r in [_acc(I1, 8.0, code="3.11.01") | {"account_name": "Atribuído a Sócios da Controladora"}, _acc(I2, 9.0, code="3.11.01") | {"account_name": "Atribuído a Sócios da Controladora"}]]
    _accounts(current).write_parquet(run.base / "current_candidate_accounts_v17.parquet")
    DOCS.write_parquet(tmp_path / update.DOCUMENTS)
    for name in update.CONTRACTS:
        (run.base / name).write_text(json.dumps({"accepted_quarters": {"version": "a", "flows": [{"quarter": "revenue_quarter", "ttm": "revenue_ttm", "kind": "additive_flow"}]}}), encoding="utf8")
    inputs = tmp_path / "insumos"
    inputs.mkdir()
    (tmp_path / update.SUPERSEDED).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / update.SUPERSEDED).write_text(json.dumps(RULE | {"reread_in_force": True}), encoding="utf8")
    with pytest.raises(ValueError, match="faltam tabelas"):  # every account table the engine reads, or nothing
        update._revenue_breaks(run, {}, [], inputs)
    for suffix in update.VARIANTS.values():
        for stage in update.STAGES:
            _accounts(basic if stage == "basic" else current).write_parquet(run.base / f"{stage}_candidate_accounts_v17{suffix}.parquet")
    receipt = update._revenue_breaks(run, {}, [], inputs)
    # the third version of the DFP has no rows read; each row of the accounts that change has the list of its account and window
    assert receipt["versoes_substituidas"]["releitura"] == {"documentos": 3, "linhas_que_mudam": 3, "sem_data": 0, "linhas_com_lista_de_prova": 6, "listas_de_prova": 2}
    assert receipt["versoes_substituidas"]["na_trava"] == 3
    guard = json.loads((inputs / update.CONTRACTS[0]).read_text("utf8"))["accepted_quarters"]["superseded_version_guard"]
    assert list(guard["reread_in_force"]["versions"]) == [D1, D2, I1] and len(guard["reread_in_force"]["rows"]) == 3
    assert guard["superseded"][I1] == "2023-12-01"
    proofs = guard["reread_in_force"]["proofs"]
    # the DFP's list has the two versions with rows. The ITR's two lists (the income of the owners is only in the basic table) are empty: no row
    # is filed after 01/12/2023, the first later version of the company, so none can prove a side; the two empty lists are kept once
    assert [[r[:2] for r in rows] for rows in proofs["lists"]] == [[["2024-03-26", "-175.3"], ["2024-04-03", "217.4"]], []]
    assert sorted(proofs["of"].values()) == [0, 0, 1, 1, 1, 1]
    assert len(proofs["of"]) == 6  # the nine months of the account that changes in the DFP have their list too: they can be the side that did not change


def test_the_rows_of_every_table_are_joined_and_a_value_that_differs_between_tables_is_refused(tmp_path):
    rule = RULE | {"reread_in_force": True}
    a = [_with_id(r) for r in [_acc(D1, 1.0), _acc(I1, 10.0), _acc(_key("ITR", "2024-03-31", 1, 137000), 3.0), _acc(D1, 1.0, statement="BPA", code="1")]]
    b = [_with_id(r) for r in [_acc(D1, 1.0), _acc(D2, 2.0, code="3.11.01")]]
    _accounts(a).write_parquet(tmp_path / "a.parquet")
    _accounts(b).write_parquet(tmp_path / "b.parquet")
    rows = sup.flow_rows([tmp_path / "a.parquet", tmp_path / "b.parquet"], DOCS, rule)
    assert sorted(rows["document_key"].to_list()) == [D1, D2, I1]  # one row per canonical_id; the single-version ITR and the balance sheet are left out
    _accounts([b[0] | {"analytic_value": 5.0}]).write_parquet(tmp_path / "c.parquet")
    with pytest.raises(ValueError, match="valores diferentes"):
        sup.flow_rows([tmp_path / "a.parquet", tmp_path / "c.parquet"], DOCS, rule)



def test_the_proof_lists_follow_the_account_by_section_and_name_and_not_by_code(tmp_path):
    # 015539 (conference of 09/12/2026, part H): the annual of 2018 was refiled, the nine months of the ITR were not; the ITR of the third
    # quarter of 2019 brings the nine months of 2018 again, with the acquisition of intangibles in another code
    rule = RULE | {"reread_in_force": True}
    docs = pl.DataFrame([_doc("DFP", "2018-12-31", 1, 80000, "2019-03-01"), _doc("DFP", "2018-12-31", 2, 82332, "2019-04-23"),
                         _doc("ITR", "2018-09-30", 1, 78227, "2018-11-10"), _doc("ITR", "2019-09-30", 1, 88000, "2019-10-21"),
                         _doc("ITR", "2019-09-30", 2, 88731, "2019-10-21"), _doc("ITR", "2021-09-30", 1, 99000, "2021-11-10")])
    a1, a2, nine = _key("DFP", "2018-12-31", 1, 80000), _key("DFP", "2018-12-31", 2, 82332), _key("ITR", "2018-09-30", 1, 78227)
    n1, n2, far = _key("ITR", "2019-09-30", 1, 88000), _key("ITR", "2019-09-30", 2, 88731), _key("ITR", "2021-09-30", 1, 99000)
    dfc = lambda key, value, code, name, order="ÚLTIMO", start="2018-01-01", end=None: _with_id(
        _acc(key, value, statement="DFC_MI", code=code, order=order, start=start) | {"account_name": name} | ({"end_date": end} if end else {}))
    rows = [dfc(a1, -1_437.0, "6.02.04", "Aquisição de Intangível"), dfc(a2, -1.0, "6.02.04", "Aquisição de Intangível"),
            dfc(a1, -500.0, "6.02.01", "Aquisição de Imobilizado"), dfc(a2, -500.0, "6.02.01", "Aquisição de Imobilizado"),  # does not change: no list
            dfc(nine, -2_150.0, "6.02.04", "Aquisição de intangível"),
            # the comparative column of the next year's ITR: the same name in another code, and the old code with another account
            dfc(n1, -9.0, "6.02.06", "AQUISIÇÃO  DE INTANGIVEL", order="PENÚLTIMO", end="2018-09-30"),
            dfc(n2, -0.874, "6.02.06", "AQUISIÇÃO  DE INTANGIVEL", order="PENÚLTIMO", end="2018-09-30"),  # filed on the same day: the higher version counts
            dfc(n2, -700.0, "6.02.04", "Aquisição de imobilizado", order="PENÚLTIMO", end="2018-09-30"),
            dfc(n2, -3.0, "6.02.06", "Aquisição de intangível", start="2019-01-01"),
            dfc(n2, -4.0, "6.03.01", "Aquisição de intangível", order="PENÚLTIMO", end="2018-09-30"),  # another section
            dfc(far, -5.0, "6.02.04", "Aquisição de intangível", start="2021-01-01")]
    _accounts(rows).write_parquet(tmp_path / "a.parquet")
    flows = sup.flow_rows([tmp_path / "a.parquet"], docs, rule)
    reread = sup.in_force(docs, flows, sup.superseded(docs, flows, rule), rule)
    proofs = sup.proofs([tmp_path / "a.parquet"], docs, flows, reread, rule)
    of = lambda row: proofs["lists"][proofs["of"][row["canonical_id"]]]
    # only rows filed after 23/04/2019, the first later version of the company, can prove: the nine months of 2018 keep the ITR of 2019 alone
    assert of(rows[4]) == [["2019-10-21", "-0.874", rows[6]["canonical_id"]]]
    assert of(rows[0]) == of(rows[1]) == []  # filed on 01/03/2019 and 23/04/2019: the rows keep their place in ``of``, with an empty list
    assert of(rows[8]) == [["2019-10-21", "-3", rows[8]["canonical_id"]]]  # a partner document: less than a year from the annual of the guard
    # an account that does not change, a comparative column and a document far from the guard have no list of their own
    assert set(proofs["of"]) == {rows[i]["canonical_id"] for i in (0, 1, 4, 8)}
    # the name twice in the section of the document that counts, with two codes: nothing proves which one is the account
    _accounts(rows + [dfc(n2, -8.0, "6.02.09", "Aquisição de Intangível", order="PENÚLTIMO", end="2018-09-30")]).write_parquet(tmp_path / "b.parquet")
    flows = sup.flow_rows([tmp_path / "b.parquet"], docs, rule)
    proofs = sup.proofs([tmp_path / "b.parquet"], docs, flows, sup.in_force(docs, flows, sup.superseded(docs, flows, rule), rule), rule)
    assert proofs["lists"][proofs["of"][rows[4]["canonical_id"]]][-1] == ["2019-10-21", None, None]

