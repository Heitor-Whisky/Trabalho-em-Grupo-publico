"""Zero do comparativo desmentido pelo próprio período (decisões de 14/12/2026, cartões "NA sem confirmação própria" e "Só o bloco todo zerado")."""
import hashlib
import json
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import zero_comparativo as zc
from marketdata.services.accounting_controls import AccountingControls, SELECTORS

ROOT = Path(__file__).resolve().parents[1]
RULE = zc.validate(json.loads((ROOT / zc.RULE).read_text("utf8")))
CID = "BR_CVM_020540"


def _row(document, version, filed, statement, code, value, end, order, consolidated=True, start=None, reference=None, status="available", equity=None):
    key = f"{document}|{version}|{statement}|{code}|{consolidated}|{start}|{end}|{order}|{equity}"
    return {"company_id": CID, "document_id": document, "filing_version": version, "statement_type": statement, "account_code": code, "consolidated": consolidated,
            "start_date": start, "end_date": end, "currency": "REAL", "scale": "MIL", "equity_column": equity, "exercise_order": order,
            "canonical_id": hashlib.sha256(key.encode()).hexdigest(), "reference_date": reference or end, "filing_date": filed,
            "analytic_value": value, "quality_status": status}


def _020540(own_assets=882_600_000.0, own_filed="2011-03-30", isolated=False):
    """DFP 2010 (5130) with the 2010 balance; DFP 2011 (14734) with the comparative of 2010 all zero, unless ``isolated`` (one line not zero)."""
    rows = [_row("5130", 1, own_filed, "BPA", "1", own_assets, "2010-12-31", "ÚLTIMO"),
            _row("5130", 1, own_filed, "BPA", "1.01", 100.0, "2010-12-31", "ÚLTIMO"),
            _row("5130", 1, own_filed, "BPP", "2.03", 500.0, "2010-12-31", "ÚLTIMO"),
            _row("14734", 1, "2012-03-29", "BPA", "1", 0.0, "2010-12-31", "PENÚLTIMO", reference="2011-12-31"),
            _row("14734", 1, "2012-03-29", "BPA", "1.01", 7.0 if isolated else 0.0, "2010-12-31", "PENÚLTIMO", reference="2011-12-31"),
            _row("14734", 1, "2012-03-29", "BPP", "2.03", 0.0, "2010-12-31", "PENÚLTIMO", reference="2011-12-31"),
            _row("14734", 1, "2012-03-29", "BPA", "1", 990.0, "2011-12-31", "ÚLTIMO", reference="2011-12-31")]
    return pl.DataFrame(rows, schema_overrides={"start_date": pl.String, "equity_column": pl.String})


def test_the_rule_file_is_valid_and_its_prefix_is_its_own():
    assert RULE["prefix"] == "MECHANICAL_ZERO_CONTRADICTED_" and "Só o bloco todo zerado" in RULE["decisao"]
    for bad in ({"prefix": "MECHANICAL_ZERO_WINDOW_"}, {"prefix": "OUTRO_"}, {"statements": ["DMPL"]}, {"extra": 1}):
        with pytest.raises(ValueError):
            zc.validate(RULE | bad)


def test_a_block_all_zero_that_the_own_period_contradicts_turns_na():
    found = zc.contradicted(_020540(), RULE)
    # BPA (1 and 1.01) and BPP (2.03): each statement is a block, both all zero, both contradicted by the DFP 2010
    assert sorted(found.select("statement_type", "account_code").rows()) == [("BPA", "1"), ("BPA", "1.01"), ("BPP", "2.03")]
    assert set(found["proprio_documento"]) == {"5130"} and set(found["entrega"]) == {"2012-03-29"}
    bpa = found.filter(pl.col("statement_type") == "BPA").row(0, named=True)
    assert bpa["bloco_linhas"] == 2 and bpa["proprio_contas_nao_zero"] == 2 and bpa["proprio_conta"] == "1"
    rules = zc.rules(found, RULE, "2026-12-14")
    assert len(rules) == 3 and {r["action"] for r in rules} == {"mark_not_reported_window"}
    assert all(r["rule_id"].startswith(RULE["prefix"] + "14734_") and r["evidence_available_date"] == "2012-03-29" for r in rules)
    assert rules[0]["source_url"].endswith("NumeroSequencialDocumento=5130") and len(rules[0]["source_sha256"]) == 64
    # the rules are valid curated rules: the controls take the zero rows out, and nothing else
    source = _020540().with_columns(pl.col("analytic_value").alias("raw_analytic_value"))
    assert set(SELECTORS) <= set(rules[0]["match"])
    controls = AccountingControls({"rules": rules})
    ids = {r["match"]["canonical_id"] for r in rules}
    for row in source.filter(pl.col("canonical_id").is_in(list(ids))).to_dicts():
        assert controls._rules(row, "2026-12-14")
    # a rule already there is not written again
    assert len(zc.rules(found, RULE, "2026-12-14", ruled={rules[0]["match"]["canonical_id"]})) == 2


def test_an_isolated_zero_and_a_block_without_its_own_period_stay():
    found = zc.contradicted(_020540(isolated=True), RULE)
    assert found.select("statement_type", "account_code").rows() == [("BPP", "2.03")]  # the BPA block has 1.01 = 7: a reclassified line, kept
    without_own = _020540().filter(pl.col("document_id") != "5130")
    assert zc.contradicted(without_own, RULE).height == 0  # first DFP of the company: nothing says the zero is wrong
    confirmed = _020540(own_assets=0.0).filter(~((pl.col("document_id") == "5130") & (pl.col("account_code") != "1")))
    assert zc.contradicted(confirmed, RULE).height == 0  # the own period says zero too


def test_the_own_period_filed_after_the_comparative_counts_from_its_own_filing():
    """Cartão de 14/12/2026 09:33 UTC, "Sim, desde a entrega" (003190): a regra vale desde a entrega do mais recente dos dois documentos."""
    late = zc.contradicted(_020540(own_filed="2012-04-02"), RULE)
    assert late.height == 3 and set(late["data_regra"]) == {"2012-04-02"}
    assert {r["evidence_available_date"] for r in zc.rules(late, RULE, "2026-12-14")} == {"2012-04-02"}
    same = zc.contradicted(_020540(own_filed="2012-03-29"), RULE)
    assert same.height == 3 and set(same["data_regra"]) == {"2012-03-29"}


def test_a_later_own_version_with_values_counts_from_its_filing():
    """A versão do próprio período conhecida no comparativo confirma o zero; a versão 2, entregue depois com valor, desmente desde a entrega dela."""
    rows = _020540(own_assets=0.0).with_columns(pl.when(pl.col("document_id") == "5130").then(0.0).otherwise(pl.col("analytic_value")).alias("analytic_value"))
    assert zc.contradicted(rows, RULE).height == 0
    v2 = [_row("5130", 2, "2013-01-10", "BPA", "1", 882_600_000.0, "2010-12-31", "ÚLTIMO")]
    found = zc.contradicted(pl.concat([rows, pl.DataFrame(v2, schema_overrides={"start_date": pl.String, "equity_column": pl.String})]), RULE)
    assert found.select("statement_type", "account_code").rows() == [("BPA", "1"), ("BPA", "1.01")]
    assert set(found["proprio_versao"]) == {2} and set(found["data_regra"]) == {"2013-01-10"}


def test_per_share_lines_and_equity_columns_are_not_amounts_of_the_block():
    rows = _020540().to_dicts()
    rows += [_row("14734", 1, "2012-03-29", "DRE", "3.01", 0.0, "2010-12-31", "PENÚLTIMO", start="2010-01-01", reference="2011-12-31"),
             _row("14734", 1, "2012-03-29", "DRE", "3.99.01.01", 0.5, "2010-12-31", "PENÚLTIMO", start="2010-01-01", reference="2011-12-31"),
             _row("5130", 1, "2011-03-30", "DRE", "3.01", 50.0, "2010-12-31", "ÚLTIMO", start="2010-01-01"),
             _row("14734", 1, "2012-03-29", "DMPL", "5.01", 0.0, "2010-12-31", "PENÚLTIMO", reference="2011-12-31", equity="Capital Social")]
    found = zc.contradicted(pl.DataFrame(rows, schema_overrides={"start_date": pl.String, "equity_column": pl.String}), RULE)
    assert ("DRE", "3.01") in found.select("statement_type", "account_code").rows()  # the non-zero per-share line does not hide the zero block
    assert "DMPL" not in found["statement_type"].to_list() and "3.99.01.01" not in found["account_code"].to_list()


def test_only_the_latest_own_version_filed_up_to_the_comparative_counts():
    """Revisão do PR 104, A1: a versão 2 do documento do período, entregue antes do comparativo, zerou as mesmas contas: o zero está confirmado."""
    v2 = [_row("5130", 2, "2011-06-01", "BPA", code, 0.0, "2010-12-31", "ÚLTIMO") for code in ("1", "1.01")]
    v2 += [_row("5130", 2, "2011-06-01", "BPP", "2.03", 0.0, "2010-12-31", "ÚLTIMO")]
    rows = pl.concat([_020540(), pl.DataFrame(v2, schema_overrides={"start_date": pl.String, "equity_column": pl.String})])
    assert zc.contradicted(rows, RULE).height == 0
    # a version 2 filed after the comparative that confirms the zero does not undo the version 1, the latest at the comparative: the rule holds from then
    late = rows.with_columns(pl.when(pl.col("filing_version") == 2).then(pl.lit("2012-05-01")).otherwise(pl.col("filing_date")).alias("filing_date"))
    found = zc.contradicted(late, RULE)
    assert found.height == 3 and set(found["proprio_versao"]) == {1} and set(found["data_regra"]) == {"2012-03-29"}


def test_a_block_contradicted_only_by_rounding_is_marked():
    """Revisão do PR 104, M1 (o desenho da 023140): R$ 100 no próprio período contra zero em milhares."""
    rows = _020540().filter(pl.col("statement_type") == "BPP").with_columns(
        pl.when(pl.col("document_id") == "5130").then(100.0).otherwise(pl.col("analytic_value")).alias("analytic_value"))
    found = zc.contradicted(rows, RULE)
    assert found.height == 1 and found["so_arredondamento"].to_list() == [True]
    assert zc.contradicted(_020540(), RULE)["so_arredondamento"].unique().to_list() == [False]
