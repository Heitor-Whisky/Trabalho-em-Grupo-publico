"""A2: the first and intermediate versions of the RAD as new documents of a run (marketdata/live/versao1.py), on synthetic packages. The proof with the
396 packages is on the PC (versionado/audits/versao1_20261213/LEIA_ME.md)."""
import csv
import hashlib
import io
import json
import os
import zipfile
from decimal import Decimal
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import versao1, vintage


def zip_bytes(files):
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, content in files.items():
            z.writestr(name, content)
    return out.getvalue()


def delivery(revenue="100", assets="500", consolidated=True, scale="2"):
    """ENET layout of a DFP 2015: periods 1 and 2 (last and prior year); the six accounts of the PC's measurement in one scope."""
    periods = "".join(f"<PeriodoDemonstracaoFinanceira><NumeroIdentificacaoPeriodo>{k}</NumeroIdentificacaoPeriodo>"
                      f"<DataInicioPeriodo>{y}-01-01T00:00:00</DataInicioPeriodo><DataFimPeriodo>{y}-12-31T00:00:00</DataFimPeriodo>"
                      "</PeriodoDemonstracaoFinanceira>" for k, y in ((1, 2015), (2, 2014)))
    scope = "2" if consolidated else "1"

    def item(statement, code, values):
        cells = "".join(f"<ValorConta{k}>{v}</ValorConta{k}>" for k, v in enumerate(values, 1))
        return (f"<InfoFinaDFin><PlanoConta><NumeroConta>{code}</NumeroConta><VersaoPlanoConta>"
                f"<CodigoTipoDemonstracaoFinanceira>{statement}</CodigoTipoDemonstracaoFinanceira>"
                f"<CodigoTipoInformacaoFinanceira>{scope}</CodigoTipoInformacaoFinanceira></VersaoPlanoConta></PlanoConta>"
                f"<DescricaoConta1>c{code}</DescricaoConta1>{cells}</InfoFinaDFin>")

    accounts = (item("2", "1", [assets, "450"]) + item("2", "1.01.01", ["50", "40"]) + item("3", "2.03", ["200", "190"])
                + item("4", "3.01", [revenue, "90"]) + item("4", "3.05", ["30", "20"]) + item("4", "3.11", ["10", "8"]))
    inner = zip_bytes({"InfoFinaDFin.xml": f"<ArrayOfInfoFinaDFin>{accounts}</ArrayOfInfoFinaDFin>",
                       "PeriodoDemonstracaoFinanceira.xml": f"<ArrayOfPeriodoDemonstracaoFinanceira>{periods}</ArrayOfPeriodoDemonstracaoFinanceira>",
                       "FormularioDemonstracaoFinanceiraDFP.xml": f"<FormularioDemonstracaoFinanceira><CodigoEscalaMoeda>{scale}</CodigoEscalaMoeda></FormularioDemonstracaoFinanceira>",
                       "Documento.xml": "<Documento/>"})
    return zip_bytes({"001570201512310101.dfp": inner, "relatorio.pdf": b"%PDF"})


RECORD = {"document_id": "700", "company_id": "BR_CVM_001570", "cnpj": "95426862000197", "document_type": "DFP", "reference_date": "2015-12-31",
          "filing_version": 1, "stored_version": 2, "filing_date": "2016-03-30"}


def written(tmp_path, content, **over):
    path = tmp_path / "pacotes" / "700.zip"
    path.parent.mkdir(exist_ok=True)
    path.write_bytes(content)
    return RECORD | {"file": path, "sha256": hashlib.sha256(content).hexdigest()} | over


def stored_from(frame, document_id="900", version=2, filing_date="2016-09-01", factor=1):
    """The stored version: the same rows under another document and version (``factor`` multiplies the raw value)."""
    return frame.with_columns(pl.lit(document_id).alias("document_id"), pl.lit(version).cast(pl.Int64).alias("filing_version"),
                              pl.lit(filing_date).alias("filing_date"), pl.col("canonical_id") + f"-{document_id}",
                              (pl.col("value_original_canonical") * factor).alias("value_original_canonical"),
                              (pl.col("analytic_value") * factor).alias("analytic_value")).select(versao1.STORED_COLUMNS)


def measured_row(consolidated=True, **values):
    row = {"base": "con" if consolidated else "ind", "ativo_total_v1": "500", "caixa_v1": "50", "pl_v1": "200", "receita_v1": "100", "ebit_v1": "30", "lucro_v1": "10"}
    return row | {f"{k}_v1": v for k, v in values.items()}


def restated_list(document_id="900", version=2):
    return pl.DataFrame({"document_key": [f"BR_CVM_001570|DFP|2015-12-31|{version}|{document_id}"], "company_id": ["BR_CVM_001570"], "document_type": ["DFP"],
                         "reference_date": ["2015-12-31"], "filing_version": [version], "filing_date": ["2016-09-01"], "document_id": [document_id]})


def test_the_list_needs_every_field_a_downloaded_package_and_an_earlier_version(tmp_path):
    fields = ["id_rad", "company_id", "cnpj14", "tipo_doc", "data_referencia", "versao", "versao_guardada", "data_entrega"]
    row = dict(zip(fields, ["700", "BR_CVM_001570", "95426862000197", "DFP", "2015-12-31", "1", "2", "2016-03-30"]))

    def files(rows, status="ok"):
        for name, header, body in (("lista.csv", fields, rows), ("indice.csv", ["id_rad", "arquivo", "sha256", "status"],
                                                                   [{"id_rad": "700", "arquivo": "700.zip", "sha256": "abc", "status": status}])):
            with open(tmp_path / name, "w", encoding="utf-8", newline="") as f:
                w = csv.DictWriter(f, fieldnames=header)
                w.writeheader()
                w.writerows(body)
        return versao1.records(tmp_path / "lista.csv", tmp_path / "indice.csv", tmp_path / "pacotes")

    got = files([row])
    assert got[0]["document_id"] == "700" and got[0]["filing_version"] == 1 and got[0]["sha256"] == "abc" and got[0]["file"].name == "700.zip"
    with pytest.raises(versao1.FirstVersionError, match="repetida"):
        files([row, row])
    with pytest.raises(versao1.FirstVersionError, match="não é anterior"):
        files([row | {"versao": "2"}])
    with pytest.raises(versao1.FirstVersionError, match="faltam"):
        files([row | {"data_entrega": ""}])
    with pytest.raises(versao1.FirstVersionError, match="download ok"):
        files([row], status="erro")


def test_a_package_other_than_the_one_downloaded_is_refused(tmp_path):
    record = written(tmp_path, delivery())
    assert versao1.package(record) == delivery()
    with pytest.raises(versao1.FirstVersionError, match="diferente"):
        versao1.package(record | {"sha256": "0" * 64})


def test_a_version_becomes_released_rows_dated_by_its_rad_delivery_and_named_by_the_package_not_by_a_local_path(tmp_path):
    record = written(tmp_path, delivery())
    frame = versao1.canonical(versao1.package(record), record, "001570")
    assert set(frame["document_id"]) == {"700"} and set(frame["filing_date"]) == {"2016-03-30"} and set(frame["filing_version"]) == {1}
    assert set(frame["source_file"]) == {"rad/700.zip"} and set(frame["source_sha256"]) == {record["sha256"]}
    assert set(frame["exercise_order"]) == {"ÚLTIMO", "PENÚLTIMO"} and set(frame["quality_status"]) == {"available"}
    revenue = frame.filter((pl.col("account_code") == "3.01") & (pl.col("exercise_order") == "ÚLTIMO"))
    assert revenue["analytic_value"].to_list() == [Decimal("100000")] and revenue["start_date"].to_list() == ["2015-01-01"]
    assert versao1.six_accounts(frame, True, "2015-12-31") == {"ativo_total": 500, "caixa": 50, "pl": 200, "receita": 100, "ebit": 30, "lucro": 10}


def test_the_six_accounts_of_the_two_readers_must_agree():
    built = {"ativo_total": Decimal("500"), "receita": Decimal("100")}
    assert versao1.six_accounts_agree(built, {"ativo_total": Decimal("500.0"), "receita": Decimal("100")}) == []
    assert versao1.six_accounts_agree(built, {"ativo_total": Decimal("501"), "receita": Decimal("100")})[0]["conta"] == "ativo_total"
    assert versao1.six_accounts_agree(built, {"ativo_total": Decimal("500")})[0] == {"conta": "receita", "aqui": "100", "pc": None}
    assert versao1.measured(measured_row(caixa="")) == {k: Decimal(v) for k, v in (("ativo_total", "500"), ("pl", "200"), ("receita", "100"), ("ebit", "30"), ("lucro", "10"))}


def assembled(tmp_path, content, stored_factor=1, consolidated_stored=True, known=(), measured=None, left_out=()):
    record = written(tmp_path, content)
    base = versao1.canonical(delivery(consolidated=consolidated_stored), record, "001570")
    stored = stored_from(base, factor=stored_factor)
    rows = {"700": measured if measured is not None else measured_row()}
    return versao1.assemble([record], pl.DataFrame({"document_id": list(known) or ["1"]}), restated_list(), stored, rows, set(left_out))


def test_a_version_that_passes_the_checks_enters_and_its_stored_version_is_named(tmp_path):
    built, outcome = assembled(tmp_path, delivery())
    assert list(built) == ["700"] and outcome["700"]["guardada"] == "900" and "causa" not in outcome["700"]


@pytest.mark.parametrize("kwargs, cause", [({"known": ["700"]}, "ja_na_rodada"), ({"left_out": ["700"]}, "retirada_antes"),
                                           ({"measured": measured_row(receita="101")}, "conferencia_seis_contas"),
                                           ({"stored_factor": 1000}, "escala_trocada")])
def test_a_version_that_fails_a_check_stays_out_with_its_cause(tmp_path, kwargs, cause):
    built, outcome = assembled(tmp_path, delivery(), **kwargs)
    assert built == {} and outcome["700"]["causa"] == cause


def test_a_package_that_labels_the_figures_of_the_stored_version_with_another_scale_takes_the_stored_scale(tmp_path):
    # 14/12/2026: 55 first versions, almost all of the old layout, whose form says unit while the written figures are those of the stored version, in thousands
    built, outcome = assembled(tmp_path, delivery(scale="1"))
    assert list(built) == ["700"] and set(built["700"]["scale"].unique().to_list()) == {"MIL"}
    assert outcome["700"]["escala_corrigida"] == {"escala_declarada": "UNIDADE", "escala_da_guardada": "MIL", "linhas_comuns": 12, "iguais": 12}
    assert "escala_corrigida" not in assembled(tmp_path, delivery())[1]["700"]
    # the figures differ in most lines: the label is not shown wrong, and the rule of the swapped scale decides
    other = delivery(scale="1", revenue="7", assets="8")
    record = written(tmp_path, other)
    new = versao1.canonical(other, record, "001570")
    assert versao1.stored_scale(new, stored_from(versao1.canonical(delivery(), record, "001570"), factor=3)) is None


def test_a_declared_scale_other_than_the_stored_one_without_either_proof_stays_out(tmp_path):
    # condition 3 of the independent review of PR 89: neither the same written figures nor figures 1000 times off in half of the common lines
    record = written(tmp_path, delivery(scale="1"))
    base = versao1.canonical(delivery(), record, "001570")
    stored = stored_from(base, factor=3)
    built, outcome = versao1.assemble([record], pl.DataFrame({"document_id": ["1"]}), restated_list(), stored, {"700": measured_row()}, set())
    assert built == {} and outcome["700"] == {"causa": "escala_sem_prova", "escala": ["UNIDADE"], "escala_da_guardada": ["MIL"]}


def test_a_version_without_the_consolidated_statements_the_stored_version_has_stays_out(tmp_path):
    built, outcome = assembled(tmp_path, delivery(consolidated=False), measured=measured_row(consolidated=False))
    assert built == {} and outcome["700"] == {"causa": "versao_sem_demonstracao_consolidada", "guardada": "900"}
    built, _ = assembled(tmp_path, delivery(consolidated=False), consolidated_stored=False, measured=measured_row(consolidated=False))
    assert list(built) == ["700"]  # a company with individual statements only: nothing is missing


def test_a_version_whose_stored_version_is_not_in_the_run_has_nothing_to_be_checked_against(tmp_path):
    record = written(tmp_path, delivery())
    _, outcome = versao1.assemble([record], pl.DataFrame({"document_id": ["1"]}), restated_list(version=3), pl.DataFrame(), {}, set())
    assert outcome["700"]["causa"] == "sem_versao_guardada"


def test_scale_off_needs_half_of_the_common_lines_exactly_a_thousand_times_apart(tmp_path):
    record = written(tmp_path, delivery())
    new = versao1.canonical(delivery(), record, "001570")
    assert versao1.scale_off_versions(new, stored_from(new, factor=1000))["700"][3] == versao1.scale_off_versions(new, stored_from(new, factor=1000))["700"][2]
    assert versao1.scale_off_versions(new, stored_from(new)) == {}
    restated = new.with_columns(pl.when(pl.col("account_code").is_in(["1", "3.01"])).then(pl.col("analytic_value") * 2).otherwise(pl.col("analytic_value")).alias("analytic_value"))
    assert versao1.scale_off_versions(new, stored_from(restated)) == {}


def test_a_curated_rule_of_the_stored_version_is_copied_only_to_the_same_line_with_the_same_raw_value(tmp_path):
    record = written(tmp_path, delivery(revenue="100", assets="999"))
    new = versao1.canonical(versao1.package(record), record, "001570")
    stored = stored_from(versao1.canonical(delivery(), record, "001570"))
    line = lambda code: stored.filter((pl.col("account_code") == code) & (pl.col("exercise_order") == "ÚLTIMO")).row(0, named=True)
    rules = []
    for code in ("3.01", "1"):
        row = line(code)
        rules.append({"rule_id": f"R{code}", "reason": "escala", "match": {k: row[k] for k in versao1.MATCH} | {"document_id": "900", "filing_version": 2,
                                                                                                                  "canonical_id": row["canonical_id"]}})
    copies = versao1.cloned_rules(rules, new, stored)
    assert [c["cloned_from"] for c in copies] == ["R3.01"]  # the assets differ in the first version: the rule does not reach it
    target = new.filter((pl.col("account_code") == "3.01") & (pl.col("exercise_order") == "ÚLTIMO")).row(0, named=True)
    assert copies[0]["match"]["document_id"] == "700" and copies[0]["match"]["filing_version"] == 1 and copies[0]["match"]["canonical_id"] == target["canonical_id"]
    assert copies[0]["rule_id"] == "R3.01-V1RAD700" and "versão 1" in copies[0]["reason"]
    meta = [{"rule_id": "M", "reason": "data", "match": {"canonical_id": line("3.01")["canonical_id"], "document_key": "BR_CVM_001570|DFP|2015-12-31|2|900"}}]
    copied = versao1.cloned_metadata(meta, new, stored)
    assert copied[0]["match"]["document_key"] == "BR_CVM_001570|DFP|2015-12-31|1|700" and copied[0]["match"]["canonical_id"] == target["canonical_id"]
    # the proof is the document's own revenue against an earlier ITR: the first version proved it on its own filing, not on the restatement's
    def dated(revenue="100000", available="2016-06-01", filed=None):
        rule = meta[0] | {"evidence_available_date": available, "source": {"locator": json.dumps({"evidence": "E2", "revenue_window": revenue, "revenue_9m": "70000",
                                                                                                  "nine_months_document": "BR_CVM_001570|ITR|2015-09-30|1|600", "available": available})}}
        return versao1.cloned_metadata([rule], new, stored, filed or {"900": "2016-06-01", "700": "2016-03-30", "600": "2015-11-10"})[0]["evidence_available_date"]
    assert dated() == "2016-03-30"
    assert dated(filed={"900": "2016-06-01", "700": "2016-03-30", "600": "2016-04-15"}) == "2016-04-15"  # the ITR came later
    assert dated(revenue="90000") == "2016-06-01"  # another revenue in the first version: the date of the stored version stays
    assert dated(available="2016-07-15") == "2016-07-15"  # dated by another document, not by the stored version's filing


def test_the_point_in_time_list_leaves_out_a_version_superseded_before_its_first_formation():
    documents = pl.DataFrame({"document_key": ["A|ITR|2021-09-30|1|1", "A|ITR|2021-09-30|2|2", "A|ITR|2021-06-30|1|3", "A|ITR|2021-06-30|2|4"],
                              "company_id": ["A"] * 4, "document_type": ["ITR"] * 4, "reference_date": ["2021-09-30", "2021-09-30", "2021-06-30", "2021-06-30"],
                              "filing_version": [1, 2, 1, 2], "filing_date": ["2021-11-01", "2021-11-04", "2021-08-10", "2022-01-20"]})
    out = versao1.point_in_time(documents, ["A|ITR|2021-09-30|1|1", "A|ITR|2021-06-30|1|3"], pl.DataFrame(), "2011-06-30")
    assert out == {"A|ITR|2021-09-30|1|1": "substituida_antes_da_formacao"}  # the 2T21 v1 was the latest one at the formations of 2021-09 and 2021-12


def test_a_vintage_keeps_the_rules_copied_to_first_versions(tmp_path):
    controls = tmp_path / "controles.parquet"
    assert vintage.first_version_rules(controls) == []
    (tmp_path / vintage.FIRST_VERSION_RULES).write_text(json.dumps({"rules": [{"rule_id": "X-V1RAD1"}]}), encoding="utf8")
    assert vintage.first_version_rules(controls) == [{"rule_id": "X-V1RAD1"}]
    assert versao1.COPIED == vintage.FIRST_VERSION_RULES
    path = versao1.write_copied(tmp_path, [{"rule_id": "B"}], [{"rule_id": "A"}])
    assert [r["rule_id"] for r in json.loads(path.read_text("utf8"))["rules"]] == ["A", "B"]
    with pytest.raises(versao1.FirstVersionError, match="repetida"):
        versao1.write_copied(tmp_path, [{"rule_id": "A"}], [{"rule_id": "A"}])


def test_the_rule_file_carries_the_decision():
    root = versao1.Path(__file__).resolve().parents[1]
    rule = versao1.settings(root)
    assert rule["data"] == "2026-12-08" and rule["inicio_formacoes"] == "2011-06-30"


def test_the_released_rows_are_read_under_both_roots_and_never_twice(tmp_path):
    from marketdata.live import update

    for base, name in (("data", "round5/accounting_released/dfp_2015.parquet"), ("versionado", "round16/contabil_2011_2025/accounting_released/dfp_2012.parquet")):
        path = tmp_path / base / "research" / name
        path.parent.mkdir(parents=True)
        path.write_bytes(b"x")
    assert [p.relative_to(tmp_path).as_posix() for p in update.released_paths(tmp_path)] == [
        "versionado/research/round16/contabil_2011_2025/accounting_released/dfp_2012.parquet", "data/research/round5/accounting_released/dfp_2015.parquet"]
    copy = tmp_path / "data/research/round16/contabil_2011_2025/accounting_released/dfp_2012.parquet"
    copy.parent.mkdir(parents=True)
    copy.write_bytes(b"x")
    with pytest.raises(ValueError, match="data/ e em versionado/"):
        update.released_paths(tmp_path)


def test_the_round16_released_rows_that_left_with_the_reorganization_are_back_in_versionado():
    root = versao1.Path(__file__).resolve().parents[1]
    folder = root / "versionado/research/round16/contabil_2011_2025/accounting_released"
    assert sorted(p.name for p in folder.glob("*.parquet")) == [f"dfp_{y}.parquet" for y in range(2012, 2017)] + [f"itr_{y}.parquet" for y in range(2013, 2018)]


def test_the_preparation_reads_relative_paths_against_the_project_root(tmp_path, monkeypatch):
    # 14/12/2026: the proof on the PC ran the code of a worktree, and the configurations' relative paths were read against it
    from marketdata.live import update

    seen = {}
    monkeypatch.setattr(update, "_prepare_first_versions", lambda *a: seen.setdefault("cwd", os.getcwd()))
    before = os.getcwd()
    update.prepare_first_versions("x", "y", root=tmp_path)
    assert Path(seen["cwd"]).resolve() == tmp_path.resolve() and os.getcwd() == before
