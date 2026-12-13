"""Memory watchdog of heavy runs, brought from versionado/audits/v10d_20261001/executar_limitado.py (kept there as the record of past runs).

Once a second it reads the free memory; below the floor it stops the run (children included) before the machine freezes, and the
checkpoints allow resuming. A gap longer than ``GAP_SECONDS`` between readings means the machine was suspended and is noted.
``keep_awake`` asks Windows not to sleep while the run goes on; it does not prevent the standby of closing the lid or of moving to battery.
The floor is ``MARKETDATA_MIN_FREE_GB`` when set, else ``FLOOR_GB``.
"""
from __future__ import annotations

import os
import sys
import threading
import time
from datetime import datetime
from typing import Callable, Optional, TextIO

import psutil

FLOOR_GB = 4.0
GAP_SECONDS = 5.0
ES_CONTINUOUS, ES_SYSTEM_REQUIRED = 0x80000000, 0x00000001


def memory_floor_gb() -> float:
    return float(os.environ.get("MARKETDATA_MIN_FREE_GB") or FLOOR_GB)


def available_gb() -> float:
    return psutil.virtual_memory().available / 1e9


def keep_awake(on: bool) -> bool:
    """Asks Windows not to sleep while the stage runs (no-op elsewhere)."""
    if sys.platform != "win32":
        return False
    import ctypes
    flags = ES_CONTINUOUS | (ES_SYSTEM_REQUIRED if on else 0)
    return bool(ctypes.windll.kernel32.SetThreadExecutionState(flags))


def kill_children(pid: Optional[int] = None) -> None:
    """Kill the descendants of ``pid`` (default: this process)."""
    try:
        children = psutil.Process(pid).children(recursive=True)
    except psutil.Error:
        return
    for child in children:
        try:
            child.kill()
        except psutil.Error:
            pass


def kill_tree(pid: int) -> None:
    """Kill a process and its descendants."""
    kill_children(pid)
    try:
        psutil.Process(pid).kill()
    except psutil.Error:
        pass


def interrupt_this_process() -> None:
    kill_children()
    os._exit(3)


def _print(text: str) -> None:
    print(text, flush=True)


def watch(stop: threading.Event, floor: Optional[float] = None, note: Callable[[str], None] = _print, trace: Optional[TextIO] = None,
          on_floor: Callable[[], None] = interrupt_this_process, available: Callable[[], float] = available_gb,
          interval: float = 1.0, gap_seconds: float = GAP_SECONDS) -> bool:
    """Read the free memory until ``stop`` is set; True when the floor was crossed (``on_floor`` already called).

    ``note`` gets the suspensions and the interruption; ``trace``, when given, gets one line per reading."""
    floor = memory_floor_gb() if floor is None else floor
    last = time.monotonic()
    while not stop.is_set():
        now = time.monotonic()
        if now - last > gap_seconds:
            note(f"[vigia {datetime.now():%H:%M:%S}] suspensão detectada: {now - last:.0f} s sem registro")
        last = now
        free = available()
        if free < floor:
            note(f"[vigia {datetime.now():%H:%M:%S}] memória livre {free:.1f} GB < {floor} GB: interrompendo")
            on_floor()
            return True
        if trace:
            trace.write(f"{datetime.now():%H:%M:%S} livre={free:.1f}GB\n")
            trace.flush()
        stop.wait(interval)
    return False


def start_watchdog(**options) -> tuple[threading.Thread, threading.Event]:
    """Run ``watch`` in a daemon thread; set the returned event to end it."""
    stop = threading.Event()
    thread = threading.Thread(target=watch, args=(stop,), kwargs=options, daemon=True)
    thread.start()
    return thread, stop
