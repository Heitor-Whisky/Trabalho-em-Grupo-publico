"""Background jobs for long research commands, outside the process that starts them (e.g. the Streamlit interface).

Each job is a folder under the jobs root (default data/jobs; MARKETDATA_JOBS_DIR overrides it) with:
- job.json: name, argv, cwd, environment overrides, created_at, started_at, finished_at, pid, status and returncode;
- log.txt: stdout and stderr of the command, line by line.

start() launches ``python -m marketdata.services.job_runner run <job_dir>`` detached from the caller. That supervisor starts the
command, waits for it and records the exit code, so the status survives the page that started it. The environment of every job
fixes MKL_THREADING_LAYER=sequential, PYTHONHASHSEED=0 and PYTHONUTF8=1, the documented settings of the research runs.
status: queued -> running -> finished | failed | cancelled. cancel() ends the command and its children (psutil when available).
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

RESEARCH_ENV = {"MKL_THREADING_LAYER": "sequential", "PYTHONHASHSEED": "0", "PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
FINAL = {"finished", "failed", "cancelled"}


def jobs_root() -> Path:
    return Path(os.environ.get("MARKETDATA_JOBS_DIR", Path.cwd() / "data" / "jobs"))


def python_executable() -> str:
    return os.environ.get("MARKETDATA_PYTHON") or sys.executable


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def _read(job_dir: Path) -> dict:
    return json.loads((job_dir / "job.json").read_text(encoding="utf-8"))


def _write(job_dir: Path, data: dict) -> None:
    tmp = job_dir / "job.json.tmp"
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, job_dir / "job.json")


def _alive(pid: Optional[int]) -> bool:
    if not pid:
        return False
    try:
        import psutil
        return psutil.pid_exists(pid) and psutil.Process(pid).status() != psutil.STATUS_ZOMBIE
    except ImportError:  # pragma: no cover - psutil is a declared dependency
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}"], capture_output=True, text=True).stdout
            return str(pid) in out
        try:
            os.kill(pid, 0)
            return True
        except OSError:
            return False
    except Exception:
        return False


def start(name: str, argv: Sequence[str], cwd: Optional[Path] = None, env: Optional[dict] = None, root: Optional[Path] = None) -> Path:
    """Create the job folder and launch the supervisor detached; returns the job folder."""
    if not argv:
        raise ValueError("comando vazio")
    root = Path(root or jobs_root())
    job_dir = root / f"{datetime.now():%Y%m%dT%H%M%S}_{uuid.uuid4().hex[:6]}"
    job_dir.mkdir(parents=True)
    _write(job_dir, dict(name=name, argv=[str(a) for a in argv], cwd=str(Path(cwd or Path.cwd()).resolve()), env=dict(env or {}),
                         created_at=_now(), started_at=None, finished_at=None, pid=None, supervisor_pid=None, status="queued", returncode=None))
    flags = 0
    if os.name == "nt":
        flags = subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.CREATE_NO_WINDOW
    supervisor = subprocess.Popen([python_executable(), "-m", "marketdata.services.job_runner", "run", str(job_dir)],
                                  cwd=str(Path(cwd or Path.cwd())), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                                  creationflags=flags, start_new_session=os.name != "nt", env={**os.environ, **RESEARCH_ENV})
    data = _read(job_dir)
    data["supervisor_pid"] = supervisor.pid
    _write(job_dir, data)
    return job_dir


def supervise(job_dir: Path) -> int:
    """Run the job command (called in the detached supervisor process) and record its outcome."""
    job_dir = Path(job_dir)
    data = _read(job_dir)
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
        data.update(status="running", pid=proc.pid, started_at=_now())
        _write(job_dir, data)
        code = proc.wait()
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
    if data["status"] in ("queued", "running") and not _alive(data.get("supervisor_pid")) and not _alive(data.get("pid")):
        time.sleep(0.2)  # the supervisor may be writing the final state
        data = {**_read(Path(job_dir)), "path": str(job_dir)}
        if data["status"] in ("queued", "running"):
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
    for pid in (data.get("pid"), data.get("supervisor_pid")):
        if not pid or not _alive(pid):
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


def script_command(script: Path, *args: str) -> list[str]:
    return [python_executable(), str(script), *map(str, args)]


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
