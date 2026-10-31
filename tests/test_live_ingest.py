"""Vintages of the CVM archives and what is new in them. The reproduction of the v17 documents is in data/audits/atualizacao_20261031/conferir_ingestao.py, on the real archives."""
import datetime
import zipfile

import polars as pl
import pytest

from marketdata.live import download, ingest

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

    def download_file(self, url, destination, force, is_zip, content_validator):
        self.calls.append((url, force))
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(b"zip")
        return FakeResult()


class Sources:
    cvm_dfp_pattern, cvm_itr_pattern = "http://x/dfp_{year}", "http://x/itr_{year}"


class Config:
    sources = Sources


def test_a_vintage_gets_its_own_dated_folder_and_is_never_overwritten(tmp_path):
    day = datetime.date(2026, 11, 16)
    fake = FakeDownloader()
    manifest = download.snapshot(tmp_path, [2026], day, Config, fake)
    assert sorted(manifest["arquivos"]) == ["dfp/dfp_cia_aberta_2026.zip", "itr/itr_cia_aberta_2026.zip"] and all(force for _, force in fake.calls)
    assert (tmp_path / "data/raw/safras/20261116/manifest.json").exists()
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
