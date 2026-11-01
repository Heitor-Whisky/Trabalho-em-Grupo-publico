"""Background jobs: detached supervisor, recorded status and exit code, log, cancel, research environment."""
import sys
import time
from pathlib import Path

from marketdata.services import job_runner


def wait(job, final=job_runner.FINAL, seconds=60):
    deadline = time.time() + seconds
    while time.time() < deadline:
        state = job_runner.status(job)
        if state["status"] in final:
            return state
        time.sleep(0.25)
    raise AssertionError(job_runner.status(job))


def test_job_records_success_log_and_research_environment(tmp_path):
    code = "import os;print('ola', os.environ['PYTHONHASHSEED'], os.environ['MKL_THREADING_LAYER'], os.environ['EXTRA'])"
    job = job_runner.start("teste", [sys.executable, "-c", code], cwd=tmp_path, env={"EXTRA": "x"}, root=tmp_path / "jobs")
    state = wait(job)
    assert state["status"] == "finished" and state["returncode"] == 0 and state["started_at"] and state["finished_at"]
    assert "ola 0 sequential x" in job_runner.tail(job)
    assert [j["name"] for j in job_runner.list_jobs(tmp_path / "jobs")] == ["teste"]


def test_job_failure_keeps_the_exit_code(tmp_path):
    job = job_runner.start("falha", [sys.executable, "-c", "import sys;print('erro');sys.exit(3)"], cwd=tmp_path, root=tmp_path / "jobs")
    state = wait(job)
    assert state["status"] == "failed" and state["returncode"] == 3 and "código de saída 3" in job_runner.tail(job)


def test_cancel_ends_the_command_and_keeps_cancelled(tmp_path):
    job = job_runner.start("longo", [sys.executable, "-c", "import time;print('inicio',flush=True);time.sleep(120)"], cwd=tmp_path, root=tmp_path / "jobs")
    wait(job, final={"running"})
    job_runner.cancel(job)
    deadline = time.time() + 60
    while not job_runner.status(job).get("finished_at") and time.time() < deadline:  # the supervisor records the end after the kill
        time.sleep(0.25)
    state = job_runner.status(job)
    assert state["status"] == "cancelled" and state["finished_at"]


def test_reading_the_state_waits_out_a_replacement_in_progress(tmp_path, monkeypatch):
    (tmp_path / "job.json").write_text('{"status": "running"}', encoding="utf-8")
    real, refused = Path.read_text, iter([True, True, False])

    def locked(self, *args, **kwargs):
        if next(refused):
            raise PermissionError(13, "Permission denied")
        return real(self, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", locked)
    assert job_runner._read(tmp_path) == {"status": "running"}


def test_command_builders_use_the_job_interpreter(monkeypatch):
    monkeypatch.setenv("MARKETDATA_PYTHON", "C:/py/python.exe")
    assert job_runner.research_command("audit-gaps", "a.json", "out") == ["C:/py/python.exe", "-m", "marketdata", "audit-gaps", "a.json", "out"]
    assert job_runner.module_command("m.x", "c")[:3] == ["C:/py/python.exe", "-m", "m.x"]
