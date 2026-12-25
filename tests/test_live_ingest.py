"""Vintages of the CVM archives and what is new in them. The reproduction of the v17 documents is in versionado/audits/atualizacao_20261031/conferir_ingestao.py, on the real archives."""
import datetime
import json
import zipfile
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import download, ingest, update, vintage
from marketdata.services import job_runner

HEADER = "CNPJ_CIA;DT_REFER;VERSAO;DENOM_CIA;CD_CVM;CATEG_DOC;ID_DOC;DT_RECEB;LINK_DOC\n"
KNOWN = pl.DataFrame({"document_id": ["10", "11", "12"], "cd_cvm": ["000001", "000001", "000002"], "document_type": ["ITR", "ITR", "ITR"], "reference_date": ["2026-03-31", "2026-06-30", "2026-03-31"], "filing_version": [1, 1, 1]}, schema_overrides={"filing_version": pl.Int32})


def index(tmp_path, rows):
    path = tmp_path / "itr_cia_aberta_2026.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("itr_cia_aberta_2026.csv", (HEADER + "".join(rows)).encode("latin1"))
    return download.archive_index(path, "itr", 2026)


def line(cvm, reference, version, document):
    return f"00.000.000/0001-91;{reference};{version};EMPRESA AÇÃO;{cvm};ITR;{document};2026-08-01;http://x\n"


def test_the_index_reads_the_csv_of_the_archive(tmp_path):
    frame = index(tmp_path, [line("000001", "2026-03-31", 1, "10")])
    assert frame.row(0, named=True)["document_id"] == "10" and frame["filing_version"].dtype == pl.Int32 and frame["document_type"].item() == "ITR"


def test_an_old_version_in_the_index_is_not_new(tmp_path):
    frame = index(tmp_path, [line("000001", "2026-03-31", 1, "9"), line("000001", "2026-03-31", 2, "10")])
    found = download.detect(frame, KNOWN.with_columns(pl.lit(2, pl.Int32).alias("filing_version")), ["000001"])
    assert found["novos"].is_empty() and "9" not in found["sumidos"]["document_id"].to_list()


def test_new_revised_and_vanished_documents_are_told_apart(tmp_path):
    frame = index(tmp_path, [line("000001", "2026-03-31", 1, "10"), line("000001", "2026-06-30", 2, "20"), line("000001", "2026-09-30", 1, "21"), line("000002", "2026-03-31", 1, "12"), line("000099", "2026-09-30", 1, "99")])
    found = download.detect(frame, KNOWN, ["000001", "000002"])
    assert sorted(found["novos"]["document_id"].to_list()) == ["20", "21"]
    assert found["reversionados"]["document_id"].to_list() == ["20"] and found["reversionados"]["versao_conhecida"].item() == 1
    assert found["sumidos"]["document_id"].to_list() == ["11"]


class FakeResult:
    success, error_message = True, None


class FakeDownloader:
    def __init__(self):
        self.calls = []

    def download_file(self, url, destination, force, is_zip=False, content_validator=None):
        self.calls.append((url, force))
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"zip")
        return FakeResult()


class Sources:
    cvm_dfp_pattern, cvm_itr_pattern, cvm_cad_url, cvm_fca_pattern = "http://x/dfp_{year}", "http://x/itr_{year}", "http://x/cad", "http://x/fca_{year}"


class Config:
    sources = Sources


def test_a_vintage_gets_its_own_dated_folder_and_is_never_overwritten(tmp_path):
    day = datetime.date(2026, 11, 16)
    fake = FakeDownloader()
    manifest = download.snapshot(tmp_path, [2026], day, Config, fake)
    assert sorted(manifest["arquivos"]) == ["cad/cad_cia_aberta.csv", "dfp/dfp_cia_aberta_2026.zip", "fca/fca_cia_aberta_2026.zip", "itr/itr_cia_aberta_2026.zip"] and all(force for _, force in fake.calls)
    assert (tmp_path / "data/raw/safras/20261116/manifest.json").exists()
    assert [(kind, year) for kind, year, _ in vintage.archives(tmp_path / "data/raw/safras/20261116")] == [("dfp", 2026), ("itr", 2026)]  # registry and FCA are checked, not read as documents
    with pytest.raises(FileExistsError):
        download.snapshot(tmp_path, [2026], day, Config, fake)


def released(rows):
    base = {"canonical_id": "x", "document_id": "1", "company_id": "A", "cd_cvm": "1", "cnpj": "c", "document_type": "ITR", "period_type": "Q", "reference_date": "2026-06-30", "filing_version": 1, "statement_type": "BPP", "account_code": "2.03.09",
            "account_name": ingest.MINORITY_LABEL, "equity_column": None}
    return pl.DataFrame([base | r for r in rows], schema_overrides={"equity_column": pl.String})


def test_the_minority_line_refuses_another_statement():
    with pytest.raises(ValueError, match="inesperado"):
        ingest.minority_rows([released([{"statement_type": "DMPL"}])])


def test_appending_keeps_old_rows_and_refuses_a_repeated_row(tmp_path):
    old = pl.DataFrame({"canonical_id": ["a"], "v": [1]})
    path = tmp_path / "c.parquet"
    old.write_parquet(path)
    assert ingest.append(path, pl.DataFrame({"canonical_id": ["b"], "v": [2]}), "x").height == 2
    with pytest.raises(ValueError, match="repetido"):
        ingest.append(path, pl.DataFrame({"canonical_id": ["a"], "v": [9]}), "x")


def test_appending_takes_the_old_integer_width_and_names_any_other_type_change(tmp_path):
    # 14/12/2026: the proof of the first versions stopped here with no clue of the cause
    path = tmp_path / "c.parquet"
    pl.DataFrame({"canonical_id": ["a"], "v": pl.Series([1], dtype=pl.Int32), "s": ["x"]}).write_parquet(path)
    out = ingest.append(path, pl.DataFrame({"canonical_id": ["b"], "v": [2], "s": [None]}), "x")
    assert out.schema["v"] == pl.Int32 and out.schema["s"] == pl.String
    with pytest.raises(ValueError, match="v.*Int32 -> Float64"):
        ingest.append(path, pl.DataFrame({"canonical_id": ["b"], "v": [2.5], "s": ["y"]}), "x")
    with pytest.raises(ValueError, match="'repetidos': 1, 'repetidos_nas_anteriores': 1"):
        ingest.append(path, pl.DataFrame({"canonical_id": ["a"], "v": [9], "s": ["y"]}), "x")


def test_appending_gives_the_same_file_whatever_the_order_of_the_new_rows(tmp_path):
    # 025070, rodadas 2 e 2b (01/12/2026): the same rows in another order changed the calculation_json text and its hashes
    path = tmp_path / "c.parquet"
    pl.DataFrame({"canonical_id": ["m", "a"], "v": [1, 2]}).write_parquet(path)
    added = pl.DataFrame({"canonical_id": ["z", "b", "q", "c"], "v": [3, 4, 5, 6]})
    made = [ingest.append(path, added.sample(fraction=1.0, shuffle=True, seed=seed), "x") for seed in range(5)]
    assert all(frame.equals(made[0]) for frame in made)
    assert made[0]["canonical_id"].to_list() == ["m", "a", "b", "c", "q", "z"]  # the old rows keep their place


def test_paths_are_replaced_inside_nested_values_and_counted():
    used = {}
    value = {"a": "C:\\x\\saida\\pit", "b": ["C:\\x\\saida", 3], "c": {"d": "outro"}}
    out = update.replace_paths(value, {"C:\\x\\saida": "D:\\novo"}, used)
    assert out == {"a": "D:\\novo\\pit", "b": ["D:\\novo", 3], "c": {"d": "outro"}} and used == {"C:\\x\\saida": 2}


def test_a_run_is_not_prepared_twice_nor_without_disk(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    (tmp_path / "vivo_x").mkdir()
    with pytest.raises(FileExistsError):
        update.prepare("x", root=tmp_path)
    monkeypatch.setattr(update.shutil, "disk_usage", lambda path: type("U", (), {"free": 10e9})())
    with pytest.raises(RuntimeError, match="GB livres"):
        update.prepare("y", root=tmp_path)


def test_a_whole_run_does_not_leave_the_registered_contract_rules_out_in_silence(tmp_path, monkeypatch):
    # auditoria de 08/12/2026, achado 2: veículo, identidade do lucro e conflito de rotas só entram nos contratos com --quebras-receita
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    (tmp_path / update.VEHICLE).parent.mkdir(parents=True)
    (tmp_path / update.VEHICLE).write_text("{}", encoding="utf8")
    (tmp_path / "vivo_x").mkdir()
    with pytest.raises(ValueError, match="regras de contrato registradas .*veiculo.json.* só entram com --quebras-receita"):
        update.prepare("x", root=tmp_path)
    with pytest.raises(ValueError, match="se excluem"):
        update.prepare("x", root=tmp_path, revenue_breaks=True, v17_contracts=True)
    for said in ({"v17_contracts": True}, {"revenue_breaks": True}):  # dito de um jeito ou de outro, o preparo segue (e para na pasta que já existe)
        with pytest.raises(FileExistsError):
            update.prepare("x", root=tmp_path, **said)


def test_documents_after_the_cut_are_the_ones_held(tmp_path):
    (tmp_path / update.DOCUMENTS.parent).mkdir(parents=True)
    pl.DataFrame({"document_id": ["1", "2", "3"], "filing_date": ["2026-07-31", "2026-08-01", "2026-08-02 10:00:00"]}).write_parquet(tmp_path / update.DOCUMENTS)
    # the restated list keeps the versions the version selection took out of the point-in-time one (10/12/2026): one filed after the cut leaves too
    pl.DataFrame({"document_id": ["1", "2", "3", "4", "5"], "filing_date": ["2026-07-31", "2026-08-01", "2026-08-02 10:00:00", "2026-07-30", "2026-08-01"]}).write_parquet(
        tmp_path / update.DOCUMENTS_RESTATED)
    assert update.held_documents(update.Run("x", tmp_path), "2026-07-31") == ["2", "3", "5"]


def test_a_failed_step_stops_the_run_and_a_memory_stop_is_retried(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "curated_rules_guard", lambda run: {})  # its own tests are in test_live_vintage.py
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    monkeypatch.setattr(update, "PILOT_STEPS", [("etapa", "regenerar", "cfg", 2)])
    (tmp_path / "vivo_x").mkdir()
    codes = iter([("interrompendo", 1), ("ok", 0)])

    def fake(command, cwd, env, stdout, stderr):
        text, code = next(codes)
        stdout.write(text)
        assert env["MKL_CBWR"] == "COMPATIBLE" and "PYTHONPATH" not in env
        return type("R", (), {"returncode": code})()

    monkeypatch.setattr(update.subprocess, "run", fake)
    update.execute("x", pilot=True, root=tmp_path)
    codes = iter([("erro de verdade", 1)])
    with pytest.raises(RuntimeError, match="falhou"):
        update.execute("x", pilot=True, root=tmp_path)


def test_a_detached_run_needs_a_prepared_run_and_leaves_the_job_folder_written(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    monkeypatch.setenv("PYTHONPATH", ".")
    seen = {}
    monkeypatch.setattr(job_runner, "start", lambda name, argv, **kw: seen.update(argv=argv, **kw) or tmp_path / "job")
    with pytest.raises(FileNotFoundError, match="preparada"):
        update.launch("x", root=tmp_path)
    (tmp_path / "vivo_x").mkdir()
    assert update.launch("x", root=tmp_path, after="y") == tmp_path / "job"
    assert seen["argv"][1:] == ["-m", "marketdata", "atualizar", "rodar", "x", "--a-partir", "y"]
    assert seen["root"] == tmp_path / "vivo_x" / "tarefas" and seen["cwd"] == tmp_path
    assert seen["env"]["MKL_CBWR"] == "COMPATIBLE" and "PYTHONPATH" not in seen["env"]
    monkeypatch.setenv("ALGUMA_API_KEY", "valor-de-teste")
    (tmp_path / "vivo_z").mkdir()
    update.launch("z", root=tmp_path)
    assert seen["env"] == update.RUN_ENV  # job.json keeps only these: a key in the environment never goes to disk
    assert (tmp_path / "vivo_x" / "job.txt").read_text("utf8") == str(tmp_path / "job")


def cells(values, **origin):
    size = len(values)
    fixed = {name: [origin.get(name, "x")] * size for name in update.ORIGIN}
    return pl.DataFrame({"company_id": ["A"] * size, "reference_date": ["2026-03-31"] * size, "variable": [f"v{i}" for i in range(size)], "value": values, "status": ["principal"] * size} | fixed, schema_overrides={"value": pl.String})


def test_the_comparison_sees_a_changed_value_a_missing_cell_and_an_equal_null():
    assert update._compare_batch(cells(["1", None]), cells(["1", None]))["valores"] == 0
    changed = update._compare_batch(cells(["1"]), cells(["2"]))
    assert changed["valores"] == 1 and changed["exemplos"][0][-2:] == ("1", "2")
    assert update._compare_batch(cells(["1", "2"]), cells(["1"]))["sem_par"] == 1


def test_a_company_the_run_lost_is_a_difference(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path)
    monkeypatch.setattr(update, "BASE", "v17")
    both = pl.concat([cells(["1"]), cells(["2"]).with_columns(pl.lit("B").alias("company_id"))])
    for variant in update.VARIANTS:
        for folder, frame in ((tmp_path / "v17", both), (tmp_path / "vivo_x", cells(["1"]))):
            (folder / variant / "reintegrado").mkdir(parents=True, exist_ok=True)
            frame.write_parquet(folder / variant / "reintegrado/analytical_long.parquet")
    report = update.compare("x", root=tmp_path)
    assert not report["identicas"] and report["pit"]["so_v17"] == ["B"] and report["pit"]["sem_par"] == 1


@pytest.mark.parametrize("column", update.ORIGIN)
def test_the_same_value_from_another_date_or_document_is_a_difference(column):
    found = update._compare_batch(cells(["1"]), cells(["1"], **{column: "outro"}))
    assert found["origens"] == 1 and found["valores"] == 0
    assert update._compare_batch(cells(["1"]), cells(["1"]))["origens"] == 0


class FailingDownloader(FakeDownloader):
    def download_file(self, url, destination, force=False, is_zip=False, content_validator=None):
        if "fca" in url:
            return type("R", (), {"success": False, "error_message": "timeout"})()
        return super().download_file(url, destination, force=force, is_zip=is_zip, content_validator=content_validator)


def test_a_failed_download_leaves_no_vintage_and_can_be_repeated(tmp_path):
    day = datetime.date(2026, 11, 16)
    with pytest.raises(RuntimeError, match="timeout"):
        download.snapshot(tmp_path, [2026], day, Config, FailingDownloader())
    assert not (tmp_path / "data/raw/safras/20261116").exists()
    assert sorted(download.snapshot(tmp_path, [2026], day, Config, FakeDownloader())["arquivos"])[0] == "cad/cad_cia_aberta.csv"
    assert not (tmp_path / "data/raw/safras/20261116.parcial").exists()


def test_a_document_the_curation_removed_stays_out_of_every_vintage():
    """preparar_v11.py removed the Tenda DFP 125703 (the 1Q23 ITR filed again as a DFP); a vintage that reaches 2023 finds it again in the index, and the list keeps it out.
    TENDA_DROP as preparar_v11.py wrote it (the folder v11_20261004 left master on 13/12/2026; the script is in the git history)."""
    dropped = "BR_CVM_021148|DFP|2023-03-31|1|125703"
    assert dropped.rsplit("|", 1)[-1] in ingest.CURATED_OUT and ingest.CURATED_OUT[dropped.rsplit("|", 1)[-1]].startswith(dropped)


def test_a_changed_component_brings_its_released_rows_only_for_documents_the_candidates_hold(tmp_path):
    old = {"components": {"dfc": {"kind": "flow", "statements": ["DFC_MI"], "code": None, "prefix": "6.01.01.", "names": ["Depreciação e amortização"], "description_normalization": "nfd_lower_accent_whitespace_v2"},
                          "rou": {"statements": ["DFC_MI"], "names": ["Depreciação de direito de uso"]}, "same": {"statements": ["DRE"], "names": ["x"]}}}
    new = {"components": {**old["components"], "dfc": old["components"]["dfc"] | {"statements": ["DFC_MI", "DFC_MD"], "names": ["Depreciação e amortização", "Depreciação do imobilizado"]},
                          "rou": old["components"]["rou"] | {"names": []}}}
    changed = ingest.changed_components(old, new)
    assert sorted(changed) == ["dfc"]  # a rule emptied reads nothing, so it brings no rows
    common = {"company_id": "A", "cd_cvm": "1", "cnpj": "c", "document_type": "ITR", "period_type": "Q", "reference_date": "2026-06-30", "filing_version": 1, "equity_column": None,
              "analytic_value": 1.0, "quality_status": "ok"}
    rows = [{"canonical_id": "a", "document_id": "1", "statement_type": "DFC_MD", "account_code": "6.01.01.02", "account_name": "Depreciação  do Imobilizado"},
            {"canonical_id": "b", "document_id": "1", "statement_type": "DFC_MI", "account_code": "6.02.01", "account_name": "Depreciação do imobilizado"},
            {"canonical_id": "c", "document_id": "2", "statement_type": "DFC_MI", "account_code": "6.01.01.03", "account_name": "Depreciação do imobilizado"},
            {"canonical_id": "d", "document_id": "1", "statement_type": "DFC_MI", "account_code": "6.01.01.01", "account_name": "Depreciação e amortização"}]
    path = tmp_path / "released.parquet"
    pl.DataFrame([common | r for r in rows], schema_overrides={"equity_column": pl.String}).write_parquet(path)
    found = ingest.component_rows([path], changed)
    assert sorted(found["canonical_id"]) == ["a", "c", "d"]  # outside the prefix is out; accents, case and spaces are normalized
    columns = ["canonical_id", "document_id", "statement_type", "account_code", "account_name", *ingest.DOCUMENT_COLUMNS]
    accounts = pl.DataFrame([common | rows[3] | {"document_key": "k1", "reference_date": "2026-06-29"}]).select(columns)
    added = ingest.rows_for(accounts, found)
    assert added["canonical_id"].to_list() == ["a"] and added["reference_date"].to_list() == ["2026-06-29"]  # document 2 is not in the candidates; their metadata wins


def test_a_balance_reading_turned_on_brings_the_lines_of_its_proof(tmp_path):
    policy = {"cash_from_cash_flow": {"enabled": True}}
    lines = ingest.changed_projection({}, policy)
    assert ingest.changed_projection(policy, policy) == [] == ingest.changed_projection({}, {"cash_from_cash_flow": {"enabled": False}})
    rows = [("a", "DFC_MI", "6.05.02"), ("b", "BPA", "1.01.02.01"), ("c", "BPA", "1.01.03"), ("d", "DFC_MI", "6.05.01"), ("e", "BPP", "2.01")]
    path = tmp_path / "released.parquet"
    pl.DataFrame([{"canonical_id": i, "statement_type": s, "account_code": c, "account_name": "x", "document_id": "1", "company_id": "A", "document_type": "ITR", "reference_date": "2026-06-30",
                   "filing_version": 1, "equity_column": None, "analytic_value": 1.0, "quality_status": "ok"} for i, s, c in rows], schema_overrides={"equity_column": pl.String}).write_parquet(path)
    assert sorted(ingest.component_rows([path], {}, lines)["canonical_id"]) == ["a", "b"]


def test_a_balance_reading_brings_the_lines_only_of_the_documents_where_it_can_act(tmp_path):
    """The two sections of the liabilities whole are 9 million rows (24/12/2026): the debt parent at zero with a filled line below it, the debt named in the other
    obligations and the company with the note read say which documents the readings can change."""
    policy = {"cash_from_cash_flow": {"enabled": True, "notes": [{"company_id": "N"}]}, "debt_from_children": {"enabled": True},
              "debt_in_other_obligations": {"enabled": True, "words": ["emprest"], "exclude_words": ["relacionad"]}}
    rows = [("1", "A", "2.01.04", "Empréstimos", 0, True), ("1", "A", "2.01.04.01", "Bancos", 5, True), ("1", "A", "2.02", "Não circulante", 9, True),  # soma das filhas no curto prazo
            ("2", "A", "2.01.04", "Empréstimos", 0, True), ("2", "A", "2.01.04.01", "Bancos", 0, True),  # sem dívida
            ("3", "A", "2.01.04", "Empréstimos", 0, False), ("3", "A", "2.01.04.01", "Bancos", 5, True),  # escopos diferentes
            ("4", "A", "2.02.02.02.03", "Empréstimo de terceiros", 7, True), ("4", "A", "2.02.01", "Empréstimos", 3, True),
            ("5", "A", "2.02.02.02.03", "Empréstimo de partes relacionadas", 7, True), ("6", "A", "2.02.02.02.03", "Empréstimo de terceiros", 0, True),
            ("7", "A", "2.02.01.03", "Empréstimo", 7, True), ("8", "N", "1.01.02", "Aplicações", 4, True), ("9", "A", "1.01.02", "Aplicações", 4, True)]
    path = tmp_path / "released.parquet"
    pl.DataFrame([{"canonical_id": f"{d}|{c}", "statement_type": "BPA" if c[0] == "1" else "BPP", "account_code": c, "account_name": n, "document_id": d, "company_id": e, "document_type": "ITR",
                   "reference_date": "2026-06-30", "end_date": "2026-06-30", "consolidated": s, "filing_version": 1, "equity_column": None, "analytic_value": v, "quality_status": "ok"}
                  for d, e, c, n, v, s in rows], schema_overrides={"equity_column": pl.String}).write_parquet(path)
    documents = ingest.reading_documents([path], policy)
    assert documents == {"2.01": ["1"], "2.02": ["4"], "6.05.02": ["8"], "1.01.02": ["8"]}
    found = ingest.component_rows([path], {}, ingest.changed_projection({}, policy), documents)
    assert sorted(found["canonical_id"]) == ["1|2.01.04", "1|2.01.04.01", "4|2.02.01", "4|2.02.02.02.03", "8|1.01.02"]
    supplier = {"supplier_finance": {"enabled": True, "words": ["sacado"]}, "debt_by_note": {"enabled": True, "notes": [{"company_id": "N"}]}}
    pl.concat([pl.read_parquet(path), pl.read_parquet(path).head(1).with_columns(canonical_id=pl.lit("10"), document_id=pl.lit("10"), account_code=pl.lit("2.01.02.03"),
                                                                                account_name=pl.lit("Risco sacado"), analytic_value=pl.lit(0, pl.Int64))]).write_parquet(path)
    found = ingest.reading_documents([path], supplier)
    assert found == {"2.01": ["10", "8"], "2.02": ["8"], "6.05.02": [], "1.01.02": []}  # a conta em zero também: ela tem causa própria
    assert ingest.reading_documents([path], {}) == {"2.01": [], "2.02": [], "6.05.02": [], "1.01.02": []}


def test_the_new_dictionary_differs_from_v10d_only_in_the_dfc_rule():
    root = Path(__file__).resolve().parents[1]
    old = json.loads((root / update.CURRENT_DICTIONARY).read_text("utf8"))
    new = json.loads((root / "versionado/audits/ebitda_dfc_20261128/current_dictionary_20261128.json").read_text("utf8"))
    assert sorted(ingest.changed_components(old, new)) == ["dda_dfc_candidate"] and new["version"] != old["version"]
    assert sorted(k for k in old if old[k] != new[k]) == ["components", "dda_dfc_confirmation", "version"]
    assert sorted(k for k in old["components"] if old["components"][k] != new["components"][k]) == ["dda_dfc_candidate", "dda_rou_candidate"]
    rule = new["components"]["dda_dfc_candidate"]
    assert rule["sum_disjoint"] and rule["statements"] == ["DFC_MI", "DFC_MD"] and set(old["components"]["dda_dfc_candidate"]["names"]) <= set(rule["names"])
    assert new["components"]["dda_rou_candidate"]["names"] == [] and "other_retentions" in new["dda_dfc_confirmation"]["covers"]


def test_a_new_dictionary_needs_its_own_version(tmp_path, monkeypatch):
    monkeypatch.setattr(update, "ENGINE_ROOT", tmp_path / "motor")
    (tmp_path / update.BASE).mkdir(parents=True)
    (tmp_path / update.CURRENT_DICTIONARY).parent.mkdir(parents=True)
    (tmp_path / update.CURRENT_DICTIONARY).write_text(json.dumps({"version": "v10d"}), encoding="utf8")
    (tmp_path / update.BASE / update.CURRENT_CONFIG).write_text(json.dumps({"dictionary": "C:\\x\\v10d.json"}), encoding="utf8")
    (tmp_path / "novo.json").write_text(json.dumps({"version": "v10d"}), encoding="utf8")
    with pytest.raises(ValueError, match="versão própria"):
        update.prepare("x", root=tmp_path, dictionary=tmp_path / "novo.json")
    assert not (tmp_path / "motor").exists()


def test_the_29_11_dictionary_only_adds_the_single_line_as_a_second_reading():
    root = Path(__file__).resolve().parents[1]
    old = json.loads((root / "versionado/audits/ebitda_dfc_20261128/current_dictionary_20261128.json").read_text("utf8"))
    v10d = json.loads((root / update.CURRENT_DICTIONARY).read_text("utf8"))
    new = json.loads((root / "versionado/audits/ebitda_dfc_20261129/current_dictionary_20261129.json").read_text("utf8"))
    assert sorted(k for k in new if old.get(k) != new[k]) == ["components", "dda_dfc_alternatives", "dda_dfc_alternatives_source", "version"]
    assert sorted(set(new["components"]) - set(old["components"])) == ["dda_dfc_single_line", "dda_rou_single_line"]
    assert all(new["components"][k] == old["components"][k] for k in old["components"])
    for name, origin in (("dda_dfc_single_line", "dda_dfc_candidate"), ("dda_rou_single_line", "dda_rou_candidate")):
        assert {k: v for k, v in new["components"][name].items() if k != "source"} == {k: v for k, v in v10d["components"][origin].items() if k != "source"}
    assert new["dda_dfc_alternatives"] == ["dda_dfc_single_line", ["dda_dfc_single_line", "dda_rou_single_line"]]


def test_the_30_11_dictionary_only_adds_line_1_01_02_and_its_feature():
    root = Path(__file__).resolve().parents[1]
    old = json.loads((root / "versionado/audits/ebitda_dfc_20261129/current_dictionary_20261129.json").read_text("utf8"))
    new = json.loads((root / "versionado/audits/contas_20261130/current_dictionary_20261130.json").read_text("utf8"))
    assert sorted(k for k in new if old.get(k) != new[k]) == ["components", "features", "version"]
    assert new["features"] == old["features"] | {"cash_with_investments": True} and new["version"] != old["version"]
    assert list(ingest.changed_components(old, new)) == ["short_term_investments"]


def test_an_equation_that_failed_with_the_document_values_keeps_restricting_what_no_rule_reaches():
    """Decision of 11/12/2026 (004448, ITR 3T26): with 3.11 and 3.11.01 restricted by rules, 3.11.02 came out available at 0. With the live rule it stays
    restricted by the attribution, from the date the rules take hold; the bridge that passed stays, and the engine is not touched."""
    import json as _json
    import polars as _pl
    from test_accounting_controls import row, attribution, rule
    from marketdata.live import ingest as live_ingest

    bridge = [row("3.07", 100), row("3.08", -30), row("3.09", 70), row("3.10", 0)]
    rows = attribution(70, 65, 0) + bridge
    rules = []
    for i, r in enumerate(rows[:2]):
        x = rule(r, action="restrict")
        x.pop("corrected_value")
        x["rule_id"] = f"R{i}"
        x["evidence_available_date"] = "2021-09-01"
        rules.append(x)
    frame = _pl.DataFrame(rows)
    on = {"reconciliation_before_documentary_rules": live_ingest.RECONCILIATION_BEFORE_RULES}
    off = live_ingest.accounting_controls(frame, {"rules": rules}, {}, {}, live={})
    assert off.filter(_pl.col("account_code") == "3.11.02")["analytic_value"][0] == 0
    out = live_ingest.accounting_controls(frame, {"rules": rules}, {}, {}, live=on)
    minority = out.filter(_pl.col("account_code") == "3.11.02").row(0, named=True)
    assert minority["analytic_value"] is None and minority["quality_status"] == "accounting_reconciliation_divergence"
    assert minority["control_restrictions"] == ["income_attribution"] and minority["control_warnings"] == [live_ingest.JUDGED_BEFORE_RULES]
    steps = _json.loads(minority["treatment_timeline"])
    assert [(s["available_date"], s["quality_status"]) for s in steps] == [("2021-08-01", "accounting_reconciliation_divergence"), ("2021-09-01", "accounting_reconciliation_divergence")]
    assert steps[0]["control_warnings"] == []  # before the rules the engine already restricted it, with no warning
    assert out.filter(_pl.col("account_code") == "3.11")["quality_status"][0] == "documentary_restriction"
    assert out.drop("treatment_timeline", "quality_status", "control_restrictions", "control_warnings", "analytic_value", "value_treated",
                    "effective_normalization_factor").equals(off.drop("treatment_timeline", "quality_status", "control_restrictions", "control_warnings",
                                                                     "analytic_value", "value_treated", "effective_normalization_factor"))
    assert out.filter(_pl.col("account_code") != "3.11.02").equals(off.filter(_pl.col("account_code") != "3.11.02"))
    passed = _pl.DataFrame(attribution(70, 70, 0) + bridge)
    for x in rules:
        x["expected_normalized_value"] = "70"
    assert live_ingest.accounting_controls(passed, {"rules": rules}, {}, {}, live=on).equals(live_ingest.accounting_controls(passed, {"rules": rules}, {}, {}, live={}))
    assert live_ingest.LIVE_CONTROL_RULES == on  # on since 11/12/2026, with the proof of versionado/live/politica_controles_provas.json


def test_a_corrected_value_is_not_judged_against_the_wrong_one_that_a_rule_empties():
    """024783, DFP 2021: the document's own bridge holds (3.09 + 3.10 = 3.11, all wrong). The rules correct 3.11 and 3.11.01 and empty 3.08, 3.09 and 3.10, which
    the document does not explain. The corrected 3.11 against the wrong 3.09 is a mixture that no document has, and it does not restrict 3.11 nor 3.07."""
    import polars as _pl
    from test_accounting_controls import row, attribution, rule
    from marketdata.live import ingest as live_ingest

    rows = attribution(70, 70, 0) + [row("3.07", 100), row("3.08", -30), row("3.09", 70), row("3.10", 0)]
    rules = []
    for r in rows:
        if r["account_code"] in ("3.11", "3.11.01"):
            x = rule(r) | {"corrected_value": "65"}
        elif r["account_code"] in ("3.08", "3.09", "3.10"):
            x = rule(r, action="restrict")
            x.pop("corrected_value")
        else:
            continue
        rules.append(x | {"rule_id": "R" + r["account_code"]})
    on = {"reconciliation_before_documentary_rules": live_ingest.RECONCILIATION_BEFORE_RULES}

    def by_code(live, chosen=rules):
        out = live_ingest.accounting_controls(_pl.DataFrame(rows), {"rules": chosen}, {}, {}, live=live)
        return {r["account_code"]: r for r in out.iter_rows(named=True)}

    values = by_code(on)
    assert values["3.11"]["analytic_value"] == 65 and values["3.11.01"]["analytic_value"] == 65 and values["3.07"]["analytic_value"] == 100
    assert values == by_code({})
    assert all(values[c]["quality_status"] == "documentary_restriction" for c in ("3.08", "3.09", "3.10"))
