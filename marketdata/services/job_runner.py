"""Background jobs for long research commands, outside the process that starts them (e.g. the Streamlit interface).

Each job is a folder under the jobs root (default data/jobs; MARKETDATA_JOBS_DIR overrides it) with:
- job.json: name, argv, cwd, environment overrides, created_at, started_at, finished_at, pid, status and returncode;
- log.txt: stdout and stderr of the command, line by line.

start() launches ``python -m marketdata.services.job_runner run <job_dir>`` detached from the caller. That supervisor starts the
command, waits for it and records the exit code, so the status survives the page that started it. The environment of every job
fixes MKL_THREADING_LAYER=sequential, PYTHONHASHSEED=0 and PYTHONUTF8=1, the documented settings of the research runs.
status: queued -> running -> finished | failed | cancelled. cancel() ends the command and its children.

One run at a time: start() refuses (JobRefused) while another job of the root is queued or running, or when the free memory is below the
floor (marketdata.utils.memory_watchdog). The supervisor records its own pid and keeps the watchdog on: below the floor it ends the
command and the job fails, with the reason in log.txt.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional, Sequence

from marketdata.utils.files import acquire_pid_lock, atomic_write_bytes, process_alive, process_started_at
from marketdata.utils.memory_watchdog import available_gb, keep_awake, kill_tree, memory_floor_gb, start_watchdog

RESEARCH_ENV = {"MKL_THREADING_LAYER": "sequential", "MKL_CBWR": "COMPATIBLE", "PYTHONHASHSEED": "0", "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
FINAL = {"finished", "failed", "cancelled"}
ACTIVE = {"queued", "running"}
START_GRACE_SECONDS = 120  # until the detached supervisor comes up and records its pid
READ_ATTEMPTS = 8


class JobRefused(RuntimeError):
    """start() did not launch the job: another one is active or the free memory is below the floor."""


def jobs_root() -> Path:
    return Path(os.environ.get("MARKETDATA_JOBS_DIR", Path.cwd() / "data" / "jobs"))


def python_executable() -> str:
    return os.environ.get("MARKETDATA_PYTHON") or sys.executable


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _read(job_dir: Path) -> dict:
    """Windows refuses to open a file for the instant another process replaces it, so a reader waits as a writer does (files.replace_file): about 1 s in all."""
    for attempt in range(READ_ATTEMPTS):
        try:
            return json.loads((job_dir / "job.json").read_text(encoding="utf-8"))
        except PermissionError:
            if attempt == READ_ATTEMPTS - 1:
                raise
            time.sleep(0.01 * 2**attempt)


def _write(job_dir: Path, data: dict) -> None:
    atomic_write_bytes(job_dir / "job.json", json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))


def _alive(pid: Optional[int], started_at: Optional[float] = None) -> bool:
    return process_alive(pid, started_at)


def _starting(data: dict) -> bool:
    """A fresh queued job whose supervisor has not recorded its pid yet is not lost."""
    if data["status"] != "queued" or data.get("supervisor_pid"):
        return False
    return (datetime.now() - datetime.fromisoformat(data["created_at"])).total_seconds() < START_GRACE_SECONDS


def start(name: str, argv: Sequence[str], cwd: Optional[Path] = None, env: Optional[dict] = None, root: Optional[Path] = None,
          min_free_gb: Optional[float] = None) -> Path:
    """Create the job folder and launch the supervisor detached; returns the job folder. JobRefused when it cannot run now."""
    if not argv:
        raise ValueError("comando vazio")
    root = Path(root or jobs_root())
    floor = memory_floor_gb() if min_free_gb is None else min_free_gb
    root.mkdir(parents=True, exist_ok=True)
    lock = root / "start.lock"
    try:
        acquire_pid_lock(lock)
    except FileExistsError:
        raise JobRefused("Outra tarefa está sendo iniciada agora; tente de novo em instantes") from None
    try:
        active = [job for job in list_jobs(root) if job["status"] in ACTIVE]
        if active:
            raise JobRefused(f"Uma rodada por vez: a tarefa {active[0]['name']} está ativa ({active[0]['status']}); aguarde o fim ou cancele")
        free = available_gb()
        if free < floor:
            raise JobRefused(f"Memória livre {free:.1f} GB abaixo do piso de {floor} GB; feche programas antes de iniciar")
        job_dir = root / f"{datetime.now():%Y%m%dT%H%M%S}_{uuid.uuid4().hex[:6]}"
        job_dir.mkdir()
        _write(job_dir, dict(name=name, argv=[str(a) for a in argv], cwd=str(Path(cwd or Path.cwd()).resolve()), env=dict(env or {}),
                             min_free_gb=floor, created_at=_now(), started_at=None, finished_at=None, pid=None, supervisor_pid=None,
                             status="queued", returncode=None))
        flags = 0
        if os.name == "nt":
            flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
        subprocess.Popen([python_executable(), "-m", "marketdata.services.job_runner", "run", str(job_dir)],
                         cwd=str(Path(cwd or Path.cwd())), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         creationflags=flags, start_new_session=os.name != "nt", env={**os.environ, **RESEARCH_ENV})
        return job_dir
    finally:
        lock.unlink(missing_ok=True)


def supervise(job_dir: Path) -> int:
    """Run the job command (called in the detached supervisor process) and record its outcome."""
    job_dir = Path(job_dir)
    data = _read(job_dir)
    if data.get("status") == "cancelled":  # cancelled before the supervisor came up
        data.update(finished_at=_now())
        _write(job_dir, data)
        return 1
    data.update(supervisor_pid=os.getpid(), supervisor_started=process_started_at(os.getpid()))
    _write(job_dir, data)
    env = {**os.environ, **RESEARCH_ENV, **data.get("env", {})}
    with open(job_dir / "log.txt", "ab", buffering=0) as log:
        log.write(f"[{_now()}] {' '.join(data['argv'])}\n".encode("utf-8"))
        try:
            proc = subprocess.Popen(data["argv"], cwd=data["cwd"], env=env, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
        except OSError as exc:
            log.write(f"[{_now()}] falha ao iniciar: {exc}\n".encode("utf-8"))
            data.update(status="failed", returncode=None, finished_at=_now())
            _write(job_dir, data)
            return 1
        data.update(status="running", pid=proc.pid, pid_started=process_started_at(proc.pid), started_at=_now())
        _write(job_dir, data)
        keep_awake(True)
        thread, stop = start_watchdog(floor=data.get("min_free_gb"), note=lambda text: log.write(f"{text}\n".encode("utf-8")),
                                      on_floor=lambda: kill_tree(proc.pid))
        try:
            code = proc.wait()
        finally:
            stop.set()
            thread.join(5)
            keep_awake(False)
        log.write(f"[{_now()}] código de saída {code}\n".encode("utf-8"))
    data = _read(job_dir)
    if data.get("status") != "cancelled":
        data["status"] = "finished" if code == 0 else "failed"
    data.update(returncode=code, finished_at=_now())
    _write(job_dir, data)
    return code


def status(job_dir: Path) -> dict:
    """Recorded state, corrected when the supervisor died without recording the end (e.g. the computer was shut down)."""
    data = _read(Path(job_dir))
    data["path"] = str(job_dir)
    if data["status"] in ACTIVE and not _starting(data) and not _alive(data.get("supervisor_pid"), data.get("supervisor_started")) \
            and not _alive(data.get("pid"), data.get("pid_started")):
        time.sleep(0.2)  # the supervisor may be writing the final state
        data = {**_read(Path(job_dir)), "path": str(job_dir)}
        if data["status"] in ACTIVE:
            data["status"] = "lost"
    return data


def list_jobs(root: Optional[Path] = None) -> list[dict]:
    root = Path(root or jobs_root())
    if not root.is_dir():
        return []
    return [status(d) for d in sorted((p for p in root.iterdir() if (p / "job.json").is_file()), reverse=True)]


def tail(job_dir: Path, lines: int = 200) -> str:
    path = Path(job_dir) / "log.txt"
    if not path.is_file():
        return ""
    with open(path, "rb") as handle:
        handle.seek(0, os.SEEK_END)
        size = handle.tell()
        handle.seek(max(0, size - 256_000))
        text = handle.read().decode("utf-8", errors="replace")
    return "\n".join(text.splitlines()[-lines:])


def cancel(job_dir: Path) -> dict:
    """End the command and its children; the supervisor records the exit code and keeps the 'cancelled' status."""
    job_dir = Path(job_dir)
    data = _read(job_dir)
    if data["status"] in FINAL:
        return status(job_dir)
    data["status"] = "cancelled"
    _write(job_dir, data)
    for pid, started_at in ((data.get("pid"), data.get("pid_started")), (data.get("supervisor_pid"), data.get("supervisor_started"))):
        if not pid or not _alive(pid, started_at):
            continue
        try:
            import psutil
            proc = psutil.Process(pid)
            for child in proc.children(recursive=True):
                child.kill()
            if pid == data.get("pid"):
                proc.kill()
        except Exception:
            if os.name == "nt":
                subprocess.run(["taskkill", "/PID", str(pid), "/T", "/F"], capture_output=True)
    return status(job_dir)


def research_command(*args: str) -> list[str]:
    """argv of a ``python -m marketdata`` command with the job interpreter."""
    return [python_executable(), "-m", "marketdata", *map(str, args)]


def module_command(module: str, *args: str) -> list[str]:
    return [python_executable(), "-m", module, *map(str, args)]


def main(argv=None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="supervise a job folder (internal)")
    run.add_argument("job_dir", type=Path)
    sub.add_parser("list", help="list the jobs")
    args = parser.parse_args(argv)
    if args.command == "run":
        return supervise(args.job_dir)
    for job in list_jobs():
        print(json.dumps({k: job.get(k) for k in ("path", "name", "status", "returncode", "created_at", "finished_at")}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
