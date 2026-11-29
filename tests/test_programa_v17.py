"""Program robustness of plan v17, phase 1 (P4 to P8 of the general review and small download defects), on synthetic sources only."""
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import uuid
import zipfile
from datetime import date, datetime, timedelta
from pathlib import Path

import httpx
import polars as pl
import pytest

from marketdata import cli
from marketdata.config import AppConfig
from marketdata.exporting import documented
from marketdata.pipeline.bronze import BronzePipeline
from marketdata.pipeline.runner import PipelineRunner
from marketdata.services import extraction_service, job_runner
from marketdata.services.extraction_service import ExtractionService
from marketdata.sources.base import BaseDownloader
from marketdata.sources.bcb.sgs import collect_series
from marketdata.sources.cvm import rad_versions as rv
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.sources.cvm.validation import LAYOUT_ENFORCED_FROM, package_validator, validate_cvm_package
from marketdata.sources.snapshot_http import SnapshotClient
from marketdata.utils import memory_watchdog as vigia
from marketdata.utils.files import acquire_pid_lock, compute_file_sha256, find_source_files, process_alive, process_started_at
from tests.test_regressions import mock_http
from test_research_run import run_fixture

COLUMNS = ["CNPJ_CIA", "DT_REFER", "VERSAO", "DENOM_CIA", "CD_CVM", "GRUPO_DFP", "MOEDA", "ESCALA_MOEDA", "ORDEM_EXERC", "DT_INI_EXERC",
           "DT_FIM_EXERC", "CD_CONTA", "DS_CONTA", "VL_CONTA"]


def package(folder: Path, year: int = 2023, drop=(), received: str | None = "2024-03-01", root_columns=("CNPJ_CIA", "DT_REFER", "VERSAO", "DT_RECEB", "ID_DOC", "LINK_DOC"),
            bad_member: bool = False) -> Path:
    """A DFP package with one statement; ``drop`` removes columns of the statement, ``received`` None leaves DT_RECEB blank."""
    values = dict(CNPJ_CIA="01.234.567/0001-00", DT_REFER=f"{year}-12-31", VERSAO="1", DENOM_CIA="Teste", CD_CVM="000123", GRUPO_DFP="DRE", MOEDA="REAL",
                  ESCALA_MOEDA="MIL", ORDEM_EXERC="ÚLTIMO", DT_INI_EXERC=f"{year}-01-01", DT_FIM_EXERC=f"{year}-12-31", CD_CONTA="3.11", DS_CONTA="Lucro", VL_CONTA="10.00")
    columns = [c for c in COLUMNS if c not in drop]
    statement = ";".join(columns) + "\n" + ";".join(values[c] for c in columns) + "\n"
    root_values = dict(CNPJ_CIA=values["CNPJ_CIA"], DT_REFER=values["DT_REFER"], VERSAO="1", DT_RECEB=received or "", ID_DOC="d1", LINK_DOC="https://x")
    root = ";".join(root_columns) + "\n" + ";".join(root_values[c] for c in root_columns) + "\n"
    path = Path(folder) / f"dfp_cia_aberta_{year}.zip"
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(f"dfp_cia_aberta_{year}.csv", root.encode("latin1"))
        z.writestr(f"dfp_cia_aberta_DRE_con_{year}.csv", statement.encode("latin1"))
        if bad_member:
            z.writestr(f"dfp_cia_aberta_BPA_con_{year}.csv", b"bad;schema\n")
    return path


def dead_pid() -> int:
    """A pid no process holds now. Windows hands a freed pid to the next process quickly, so a pid already taken again is skipped."""
    for _ in range(20):
        process = subprocess.Popen([sys.executable, "-c", "pass"])
        process.wait()
        if not process_alive(process.pid):
            return process.pid
    raise RuntimeError("todo pid liberado foi reutilizado na hora")


# P4: one search that ignores the evidence folders

def test_search_ignores_rejected_and_history(tmp_path):
    active = package(tmp_path / "raw")
    for folder in ("rejected", "history"):
        target = tmp_path / "raw" / folder / "abc" / active.name
        target.parent.mkdir(parents=True)
        shutil.copy2(active, target)
    assert find_source_files(tmp_path / "raw", "dfp_cia_aberta_*.zip") == [active]
    assert find_source_files(tmp_path / "ausente", "*.zip") == []


def test_search_keeps_a_root_below_a_folder_of_that_name(tmp_path):
    active = package(tmp_path / "history" / "raw")
    assert find_source_files(tmp_path / "history" / "raw", "*.zip") == [active]


def test_bronze_does_not_ingest_evidence(temp_env):
    raw = temp_env.storage.raw_dir / "cvm" / "dfp"
    active = package(raw)
    other = package(raw / "rejected" / "abc", drop=("MOEDA",), received="2024-04-01")
    history = raw / "history" / "def" / active.name
    history.parent.mkdir(parents=True)
    shutil.copy2(other, history)
    outputs = BronzePipeline(temp_env).process_statements()
    assert len(outputs) == 1 and outputs[0].name.startswith(active.stem + "_" + compute_file_sha256(active)[:16])


@pytest.mark.parametrize("folder", ["rejected", "history"])
def test_extraction_does_not_take_evidence_as_candidate(tmp_path, folder):
    copy = package(tmp_path / "raw" / folder / "abc")
    path, record = ExtractionService(tmp_path / "out", [tmp_path / "raw"], config=AppConfig())._archive(copy.name, "https://x", offline=True)
    assert path is None and record["status"] == "missing_locally_download_not_requested"


# P5: export_documented leaves nothing but the workbook and its manifest

def export_config(folder: Path, **extra) -> Path:
    pl.DataFrame({"id": ["1"], "value": [1.5]}).write_parquet(folder / "data.parquet")
    cfg = {"workbook": "result.xlsx", "sheets": [{"name": "Dados", "source": "data.parquet", "keys": ["id"],
                                                  "columns": [{"field": "id", "label": "Identificador"}, {"field": "value", "label": "Valor"}]}], **extra}
    path = folder / "export.json"
    path.write_text(json.dumps(cfg), encoding="utf-8")
    return path


def test_portable_export_writes_no_export_folder_and_keeps_the_builder_hash(tmp_path):
    manifest = documented.export_documented(export_config(tmp_path, engine="portable"))
    assert (tmp_path / "result.xlsx").exists() and (tmp_path / "result.manifest.json").exists()
    assert not (tmp_path / "result_export").exists()
    assert manifest["builder_hash"] == compute_file_sha256(Path(documented.__file__).with_name("documented.mjs"))


def test_portable_export_creates_a_new_destination_folder(tmp_path):
    target = tmp_path / "nova" / "pasta" / "saida.xlsx"
    documented.export_documented(export_config(tmp_path, engine="portable"), destination=target)
    assert target.exists() and not (target.parent / "saida_export").exists()


def test_artifact_engine_works_in_a_temporary_folder_removed_at_the_end(tmp_path, monkeypatch):
    seen = {}

    def run(argv, **kwargs):
        if argv[1] == "-e":
            return subprocess.CompletedProcess(argv, 0)
        builder, data, output = map(Path, argv[2:5])
        seen.update(builder=builder, data=data, payload=json.loads(data.read_text(encoding="utf8")), source=builder.read_bytes())
        output.write_bytes(b"xlsx")
        return subprocess.CompletedProcess(argv, 0)

    monkeypatch.setattr(documented.subprocess, "run", run)
    monkeypatch.setattr(documented, "restore_literal_text", lambda output, payload: 0)
    manifest = documented.export_documented(export_config(tmp_path))
    assert manifest["engine"] == "@oai/artifact-tool" and seen["payload"]["sheets"][0]["rows"] == [["1", 1.5]]
    assert not seen["data"].parent.exists() and tmp_path not in seen["data"].parents and not (tmp_path / "result_export").exists()
    assert manifest["builder_hash"] == compute_file_sha256(Path(documented.__file__).with_name("documented.mjs"))


# P7: research reports failed partitions and exits non-zero

def test_report_lists_failed_partitions(md, tmp_path):
    run = run_fixture(md, tmp_path)
    run.download(enabled=False)
    run.manifest["partitions"].update({"full:itr_2023": {"status": "failed", "error": "x", "outputs": {}},
                                       "full:b3_2023": {"status": "complete", "outputs": {}}, "pilot:dfp_2023": {"status": "failed", "outputs": {}}})
    summary = run.report()
    assert summary["failed_partitions"] == ["full:itr_2023"] and run.manifest["delivery_status"] == "partial_sources_or_processing"
    assert json.loads((run.output / "full" / "summary.json").read_text(encoding="utf8"))["failed_partitions"] == ["full:itr_2023"]
    run.manifest["partitions"]["full:itr_2023"]["status"] = "complete"
    assert run.report()["failed_partitions"] == []


@pytest.mark.parametrize("failed,code", [(["full:itr_2023"], 1), ([], None)])
def test_research_command_exit_code(tmp_path, monkeypatch, capsys, failed, code):
    closed = []

    class Run:
        def __init__(self, *args, **kwargs):
            pass

        def execute(self, pilot, download):
            return {"failed_partitions": failed}

        def close(self):
            closed.append(True)

    monkeypatch.setattr("marketdata.services.research_run.ResearchRun", Run)
    (tmp_path / "piloto.json").write_text("{}", encoding="utf8")
    monkeypatch.setattr(sys, "argv", ["marketdata", "research", str(tmp_path / "ref.xlsx"), "--start", "2023-01-01", "--end", "2023-12-31",
                                      "--output", str(tmp_path / "run"), "--pilot", str(tmp_path / "piloto.json")])
    if code is None:
        cli.main()
    else:
        with pytest.raises(SystemExit) as exit_info:
            cli.main()
        assert exit_info.value.code == code and "full:itr_2023" in capsys.readouterr().err
    assert closed == [True]


# P8: layout changes do not pass in silence

@pytest.mark.parametrize("column", ["ESCALA_MOEDA", "MOEDA", "ORDEM_EXERC"])
def test_missing_layout_column_is_partial_in_recent_years(tmp_path, column):
    path = package(tmp_path, LAYOUT_ENFORCED_FROM, drop=(column,))
    report = validate_cvm_package(path)
    assert report["status"] == "partial" and report["usable"] and any(column in issue for issue in report["issues"])
    frame = FinancialStatementsParser().parse(path)
    assert frame.height == 1 and frame["source_content_status"].to_list() == ["partial"]


def test_older_packages_keep_the_tolerance(tmp_path):
    report = validate_cvm_package(package(tmp_path, LAYOUT_ENFORCED_FROM - 1, drop=("ESCALA_MOEDA", "MOEDA", "ORDEM_EXERC")))
    assert report["status"] == "valid" and not report["issues"]


def test_recent_package_with_every_column_stays_valid(tmp_path):
    assert validate_cvm_package(package(tmp_path, LAYOUT_ENFORCED_FROM))["status"] == "valid"


@pytest.mark.parametrize("options", [dict(received=None), dict(root_columns=("CNPJ_CIA", "DT_REFER", "VERSAO", "ID_DOC", "LINK_DOC"))])
def test_absent_filing_date_stays_null(tmp_path, options):
    frame = FinancialStatementsParser().parse(package(tmp_path, **options))
    assert frame["filing_date"].to_list() == [None] and frame["document_id"].to_list() == ["d1"]


def test_filing_date_is_kept(tmp_path):
    assert FinancialStatementsParser().parse(package(tmp_path))["filing_date"].to_list() == ["2024-03-01"]


GOOD_ROW = "$&".join(["002453", "CEMIG", "DFP", "x", "<spanOrder>20151231</spanOrder>31/12/2015", "<spanOrder>20160328</spanOrder>28/03/2016 18:01",
                      "x", "Ativo", "x", "RE", "<i onclick=\"OpenDownloadDocumentos('60912','2','1234','DFP')\"></i>"])


def test_listing_fails_when_every_row_is_discarded():
    with pytest.raises(ValueError, match="padrão"):
        rv.parse_listing("<tr>layout novo</tr>&*<tr>outra</tr>&*", "DFP")


def test_listing_keeps_the_rows_it_recognizes():
    assert [r["version"] for r in rv.parse_listing(GOOD_ROW + "&*<tr>layout novo</tr>", "DFP")] == [2]


def test_empty_listing_means_no_versions():
    assert rv.parse_listing("", "DFP") == [] and rv.parse_listing("  ", "DFP") == []


# P6: one run at a time, memory floor and watchdog

def job(root: Path, **fields) -> Path:
    folder = root / f"20260101T000000_{uuid.uuid4().hex[:6]}"
    folder.mkdir(parents=True)
    data = dict(name="ativa", argv=["x"], cwd=str(root), env={}, created_at=datetime.now().isoformat(timespec="seconds"), started_at=None,
                finished_at=None, pid=None, supervisor_pid=None, status="running", returncode=None)
    (folder / "job.json").write_text(json.dumps({**data, **fields}), encoding="utf-8")
    return folder


def recorded(folder: Path) -> dict:
    return json.loads((folder / "job.json").read_text(encoding="utf-8"))


def no_launch(monkeypatch):
    monkeypatch.setattr(job_runner.subprocess, "Popen", lambda *a, **k: pytest.fail("não devia iniciar"))


def running_here(root: Path) -> Path:
    return job(root, supervisor_pid=os.getpid(), supervisor_started=process_started_at(os.getpid()))


def test_start_refuses_while_a_job_is_active(tmp_path, monkeypatch):
    no_launch(monkeypatch)
    running_here(tmp_path)
    with pytest.raises(job_runner.JobRefused, match="ativa"):
        job_runner.start("nova", ["x"], cwd=tmp_path, root=tmp_path)
    assert len(job_runner.list_jobs(tmp_path)) == 1 and not (tmp_path / "start.lock").exists()


def test_start_refuses_below_the_memory_floor(tmp_path, monkeypatch):
    no_launch(monkeypatch)
    monkeypatch.setattr(job_runner, "available_gb", lambda: 1.0)
    with pytest.raises(job_runner.JobRefused, match="piso"):
        job_runner.start("nova", ["x"], cwd=tmp_path, root=tmp_path)
    assert job_runner.list_jobs(tmp_path) == [] and not (tmp_path / "start.lock").exists()


def test_the_floor_can_be_set_by_the_environment(monkeypatch):
    monkeypatch.setenv("MARKETDATA_MIN_FREE_GB", "7.5")
    assert vigia.memory_floor_gb() == 7.5
    monkeypatch.delenv("MARKETDATA_MIN_FREE_GB")
    assert vigia.memory_floor_gb() == vigia.FLOOR_GB


def test_lost_job_does_not_block_and_start_leaves_the_pid_to_the_supervisor(tmp_path, monkeypatch):
    job(tmp_path, pid=dead_pid())
    assert job_runner.list_jobs(tmp_path)[0]["status"] == "lost"
    launched = []
    monkeypatch.setattr(job_runner.subprocess, "Popen", lambda *a, **k: launched.append(a))
    new = job_runner.start("nova", ["x"], cwd=tmp_path, root=tmp_path, min_free_gb=0)
    state = recorded(new)
    assert launched and state["supervisor_pid"] is None and state["status"] == "queued" and state["min_free_gb"] == 0
    assert job_runner.status(new)["status"] == "queued"  # the supervisor has not come up yet: not lost, and it blocks the next start
    with pytest.raises(job_runner.JobRefused):
        job_runner.start("outra", ["x"], cwd=tmp_path, root=tmp_path, min_free_gb=0)


def test_queued_job_without_supervisor_is_lost_after_the_grace(tmp_path):
    old = (datetime.now() - timedelta(seconds=job_runner.START_GRACE_SECONDS + 1)).isoformat(timespec="seconds")
    assert job_runner.status(job(tmp_path, status="queued", created_at=old))["status"] == "lost"


def test_reused_pid_does_not_keep_a_job_active(tmp_path):
    assert job_runner.status(job(tmp_path, supervisor_pid=os.getpid(), supervisor_started=1.0))["status"] == "lost"
    assert process_alive(os.getpid()) and not process_alive(os.getpid(), 1.0) and not process_alive(dead_pid()) and not process_alive(None)


def test_the_supervisor_records_its_own_pid(tmp_path):
    folder = job_runner.start("teste", [sys.executable, "-c", "print('ok')"], cwd=tmp_path, root=tmp_path / "jobs", min_free_gb=0)
    deadline = time.time() + 60
    while job_runner.status(folder)["status"] not in job_runner.FINAL and time.time() < deadline:
        time.sleep(0.25)
    state = job_runner.status(folder)
    assert state["status"] == "finished" and state["supervisor_pid"] and state["supervisor_pid"] != os.getpid() and state["supervisor_started"]


def supervised(root: Path, code: str, **fields) -> Path:
    return job(root, **{"status": "queued", "argv": [sys.executable, "-c", code], **fields})


def test_supervisor_ends_the_command_below_the_floor(tmp_path):
    folder = supervised(tmp_path, "import time;time.sleep(120)", min_free_gb=1e9)
    started = time.monotonic()
    assert job_runner.supervise(folder) != 0
    state = recorded(folder)
    assert time.monotonic() - started < 60 and state["status"] == "failed" and state["finished_at"] and state["supervisor_pid"] == os.getpid()
    assert "memória livre" in job_runner.tail(folder)


def test_supervisor_leaves_the_command_alone_above_the_floor(tmp_path):
    folder = supervised(tmp_path, "print('fim')", min_free_gb=0)
    assert job_runner.supervise(folder) == 0
    assert "fim" in job_runner.tail(folder) and "vigia" not in job_runner.tail(folder)


def test_supervisor_does_not_start_a_cancelled_job(tmp_path):
    folder = supervised(tmp_path, "open('rodou.txt','w')", status="cancelled", min_free_gb=0)
    job_runner.supervise(folder)
    state = recorded(folder)
    assert state["status"] == "cancelled" and state["finished_at"] and not (tmp_path / "rodou.txt").exists()


def test_watch_interrupts_below_the_floor_and_traces_the_readings(tmp_path):
    readings, hits, notes, trace = iter([10.0, 9.0, 3.9]), [], [], io.StringIO()
    crossed = vigia.watch(threading.Event(), floor=4.0, note=notes.append, trace=trace, on_floor=lambda: hits.append(1),
                          available=lambda: next(readings), interval=0)
    assert crossed and hits == [1] and len(trace.getvalue().splitlines()) == 2 and "3.9 GB < 4.0 GB" in notes[-1]


def test_watch_stops_and_notes_suspensions():
    stop, notes = threading.Event(), []
    stop.set()
    assert vigia.watch(stop, floor=4.0, note=notes.append, available=lambda: pytest.fail("parado")) is False
    stop = threading.Event()

    def reading():
        stop.set()
        return 10.0

    assert vigia.watch(stop, floor=4.0, note=notes.append, available=reading, gap_seconds=-1) is False
    assert any("suspensão" in n for n in notes)


def test_start_watchdog_runs_in_the_background():
    hits = []
    thread, stop = vigia.start_watchdog(floor=4.0, note=lambda text: None, on_floor=lambda: hits.append(1), available=lambda: 1.0)
    thread.join(10)
    stop.set()
    assert hits == [1] and not thread.is_alive()


def test_kill_tree_ends_the_process_and_its_children(tmp_path):
    code = ("import subprocess,sys,time;"
            "c=subprocess.Popen([sys.executable,'-c','import time;time.sleep(120)']);"
            f"open(r'{tmp_path / 'filho.txt'}','w').write(str(c.pid));time.sleep(120)")
    parent = subprocess.Popen([sys.executable, "-c", code])
    deadline = time.time() + 60
    while not (tmp_path / "filho.txt").exists() or not (tmp_path / "filho.txt").read_text():
        assert time.time() < deadline
        time.sleep(0.1)
    child = int((tmp_path / "filho.txt").read_text())
    vigia.kill_tree(parent.pid)
    parent.wait(30)
    deadline = time.time() + 30
    while process_alive(child) and time.time() < deadline:
        time.sleep(0.1)
    assert not process_alive(child)


def test_keep_awake_is_safe_to_call():
    assert vigia.keep_awake(True) in (True, False) and vigia.keep_awake(False) in (True, False)


# job_runner._write: retried replace, no fixed temporary name

def test_write_retries_transient_locks_and_leaves_no_temporary(tmp_path, monkeypatch):
    original, calls = Path.replace, []

    def flaky(self, target):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError("OneDrive")
        return original(self, target)

    monkeypatch.setattr(Path, "replace", flaky)
    monkeypatch.setattr("marketdata.utils.files.time.sleep", lambda s: None)
    job_runner._write(tmp_path, {"status": "queued"})
    assert len(calls) == 3 and json.loads((tmp_path / "job.json").read_text(encoding="utf-8")) == {"status": "queued"}
    assert [p.name for p in tmp_path.iterdir()] == ["job.json"]


def test_concurrent_writers_do_not_share_a_temporary_file(tmp_path):
    errors = []

    def writer(mark):
        try:
            for i in range(25):
                job_runner._write(tmp_path, {"writer": mark, "i": i})
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=writer, args=(n,)) for n in range(2)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert not errors and json.loads((tmp_path / "job.json").read_text(encoding="utf-8"))["i"] == 24


# Download: configuration, partial rule, lock with owner, RAD 4xx

def test_lock_records_its_owner_and_refuses_a_live_one(tmp_path):
    lock = tmp_path / "update.lock"
    acquire_pid_lock(lock)
    assert json.loads(lock.read_text(encoding="utf-8"))["pid"] == os.getpid()
    with pytest.raises(FileExistsError):
        acquire_pid_lock(lock)


def test_lock_of_a_dead_or_reused_owner_is_taken_over(tmp_path):
    lock = tmp_path / "update.lock"
    for owner in ({"pid": dead_pid()}, {"pid": os.getpid(), "started_at": 1.0}):
        lock.write_text(json.dumps(owner), encoding="utf-8")
        acquire_pid_lock(lock)
        assert json.loads(lock.read_text(encoding="utf-8"))["pid"] == os.getpid()
        lock.unlink()


def test_lock_without_owner_blocks_only_while_recent(tmp_path):
    lock = tmp_path / "update.lock"
    lock.write_bytes(b"")
    with pytest.raises(FileExistsError):
        acquire_pid_lock(lock)
    os.utime(lock, (time.time() - 3600, time.time() - 3600))
    acquire_pid_lock(lock)
    assert json.loads(lock.read_text(encoding="utf-8"))["pid"] == os.getpid()


def test_update_lock_of_a_dead_process_does_not_block(temp_env, monkeypatch):
    def fail(*args, **kwargs):
        raise ValueError("segue depois do lock")

    monkeypatch.setattr(BronzePipeline, "run_all", fail)
    lock = temp_env.storage.base_dir / "update.lock"
    lock.write_text(json.dumps({"pid": dead_pid(), "started_at": 1.0}), encoding="utf-8")  # as acquire_pid_lock writes it: a reused pid has another start
    with pytest.raises(ValueError, match="segue depois do lock"):
        PipelineRunner(temp_env).rebuild_local()
    assert not lock.exists()


def test_update_lock_of_a_live_process_blocks(temp_env):
    lock = temp_env.storage.base_dir / "update.lock"
    acquire_pid_lock(lock)
    with pytest.raises(RuntimeError, match="Another update"):
        PipelineRunner(temp_env).rebuild_local()
    assert lock.exists()


def test_extraction_reads_the_configuration_and_passes_the_user_agent(tmp_path, monkeypatch):
    config = AppConfig()
    config.network.user_agent = "agente-da-configuracao"
    monkeypatch.setattr(extraction_service, "load_config", lambda: config)
    service = ExtractionService(tmp_path / "out")
    assert service.config is config
    body = package(tmp_path / "origem").read_bytes()
    agents = []

    def handler(request):
        agents.append(request.headers["user-agent"])
        return httpx.Response(200, content=body)

    mock_http(monkeypatch, handler)
    path, record = service._archive("dfp_cia_aberta_2023.zip", "https://example.test/dfp", offline=False)
    assert path is not None and record["status"] == "downloaded" and agents == ["agente-da-configuracao"]


def test_partial_download_is_accepted_without_a_cache(tmp_path, monkeypatch):
    body = package(tmp_path / "origem", bad_member=True).read_bytes()
    mock_http(monkeypatch, lambda request: httpx.Response(200, content=body))
    dest = tmp_path / "raw" / "dfp_cia_aberta_2023.zip"
    result = BaseDownloader(retries=1).download_file("https://example.test/dfp", dest, is_zip=True, content_validator=package_validator(dest.name))
    assert result.success and result.content_validation["status"] == "partial" and dest.read_bytes() == body


def test_partial_cache_is_accepted(tmp_path, monkeypatch):
    dest = package(tmp_path, bad_member=True)
    before = dest.read_bytes()
    manifest = dest.with_suffix(dest.suffix + ".download.json")
    manifest.write_text(json.dumps({"etag": "e1"}), encoding="utf-8")
    mock_http(monkeypatch, lambda request: httpx.Response(304 if request.headers.get("if-none-match") == "e1" else 200, content=before))
    result = BaseDownloader(retries=1).download_file("https://example.test/dfp", dest, is_zip=True, content_validator=package_validator(dest.name))
    assert result.success and result.already_cached and result.content_validation["status"] == "partial"


def test_partial_download_does_not_replace_a_valid_cache(tmp_path, monkeypatch):
    dest = package(tmp_path)
    before = dest.read_bytes()
    body = package(tmp_path / "origem", bad_member=True).read_bytes()
    mock_http(monkeypatch, lambda request: httpx.Response(200, content=body))
    result = BaseDownloader(retries=1).download_file("https://example.test/dfp", dest, force=True, is_zip=True, content_validator=package_validator(dest.name))
    assert not result.success and dest.read_bytes() == before and Path(result.rejected_path).read_bytes() == body


def test_valid_download_replaces_a_partial_cache(tmp_path, monkeypatch):
    dest = package(tmp_path, bad_member=True)
    body = package(tmp_path / "origem").read_bytes()
    mock_http(monkeypatch, lambda request: httpx.Response(200, content=body))
    result = BaseDownloader(retries=1).download_file("https://example.test/dfp", dest, force=True, is_zip=True, content_validator=package_validator(dest.name))
    assert result.success and dest.read_bytes() == body


@pytest.mark.parametrize("status,requests", [(403, 1), (404, 1), (429, 3), (503, 3)])
def test_rad_retries_only_what_can_change(status, requests):
    calls, waits = [], []

    def handler(request):
        calls.append(request.url)
        return httpx.Response(status)

    client = rv.RadClient(min_interval=0, transport=httpx.MockTransport(handler), sleep=waits.append)
    with pytest.raises(RuntimeError, match=f"HTTP {status}" if requests == 1 else "indisponível"):
        client.download("1")
    assert len(calls) == requests and len(waits) == (0 if requests == 1 else 3)


# SnapshotClient: validated, atomic, nothing reused from an open year

def snapshot(tmp_path, handler, **options):
    waits = []
    return SnapshotClient(tmp_path, min_interval=0, attempts=3, transport=httpx.MockTransport(handler), sleep=waits.append, **options), waits


def test_invalid_response_is_not_saved_and_is_asked_again(tmp_path):
    bodies = iter([b"<html>erro</html>", b'{"ok":true}'])
    client, waits = snapshot(tmp_path, lambda request: httpx.Response(200, content=next(bodies)))
    assert client.get_json("https://x/y", "a") == {"ok": True}
    assert waits == [3.0] and client.retries[0]["status"] == "conteudo_invalido"
    assert (tmp_path / "respostas" / "a.json").read_bytes() == b'{"ok":true}'


def test_only_invalid_responses_leave_no_file(tmp_path):
    client, _ = snapshot(tmp_path, lambda request: httpx.Response(200, content=b"<html>"))
    with pytest.raises(RuntimeError, match="não é JSON"):
        client.get_json("https://x/y", "a")
    assert list((tmp_path / "respostas").iterdir()) == []


def test_empty_answer_stays_valid(tmp_path):
    client, _ = snapshot(tmp_path, lambda request: httpx.Response(200, content=b""))
    assert client.get_json("https://x/y", "a") is None and (tmp_path / "respostas" / "a.json").exists()


def test_truncated_saved_response_is_asked_again(tmp_path):
    (tmp_path / "respostas").mkdir()
    (tmp_path / "respostas" / "a.json").write_bytes(b'{"ok":')
    client, _ = snapshot(tmp_path, lambda request: httpx.Response(200, json={"ok": True}))
    assert client.get_bytes("https://x/y", "a") == (b'{"ok":true}', False)


def test_response_and_manifest_use_the_atomic_write(tmp_path, monkeypatch):
    written = []
    monkeypatch.setattr("marketdata.sources.snapshot_http.atomic_write_bytes", lambda path, data: written.append(path.name))
    client, _ = snapshot(tmp_path, lambda request: httpx.Response(200, json=[]))
    client.get_json("https://x/y", "a")
    client.write_manifest()
    assert written == ["a.json", "manifest.json"]


def test_reuse_false_asks_again_and_a_failure_keeps_the_saved_response(tmp_path):
    answers = iter([httpx.Response(200, json=[1]), httpx.Response(200, json=[2]), httpx.Response(403)])
    client, _ = snapshot(tmp_path, lambda request: next(answers))
    assert client.get_json("https://x/y", "a") == [1]
    assert client.get_json("https://x/y", "a") == [1]  # reused by default
    assert client.get_json("https://x/y", "a", reuse=False) == [2]
    with pytest.raises(httpx.HTTPStatusError):
        client.get_json("https://x/y", "a", reuse=False)
    assert (tmp_path / "respostas" / "a.json").read_text() == "[2]"


def test_sgs_never_reuses_the_open_year_and_keeps_the_closed_ones(tmp_path):
    today, calls = date.today(), []

    def handler(request):
        year = request.url.params["dataInicial"][-4:]
        calls.append(year)
        return httpx.Response(200, json=[{"data": f"02/01/{year}", "valor": "0.04"}])

    (tmp_path / "respostas").mkdir()
    (tmp_path / "respostas" / f"12_{today.year}.json").write_text("[]")  # frozen by the old name
    for _ in range(2):
        frame, manifest = collect_series(tmp_path, 12, today.year - 1, today, transport=httpx.MockTransport(handler))
    assert calls.count(str(today.year - 1)) == 1 and calls.count(str(today.year)) == 2
    assert frame.height == 2 and f"12_{today.year}_ate_{today:%Y%m%d}.json" in manifest["files"] and f"12_{today.year - 1}.json" in manifest["files"]
