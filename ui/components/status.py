"""Tarefas em segundo plano (marketdata.services.job_runner) vistas de qualquer página: iniciar, acompanhar ao vivo e cancelar."""
from __future__ import annotations

from pathlib import Path
from typing import Optional, Sequence

import streamlit as st

from marketdata.services import job_runner

ROOT = Path(__file__).resolve().parents[2]

LABELS = {"queued": "na fila", "running": "em execução", "finished": "concluída", "failed": "com erro", "cancelled": "cancelada",
          "lost": "interrompida (o processo terminou sem registrar o fim)"}
ICONS = {"queued": ":material/hourglass_top:", "running": ":material/progress_activity:", "finished": ":material/check_circle:",
         "failed": ":material/error:", "cancelled": ":material/cancel:", "lost": ":material/warning:"}
COLORS = {"queued": "blue", "running": "blue", "finished": "green", "failed": "red", "cancelled": "gray", "lost": "orange"}
ACTIVE = ("queued", "running")


def when(stamp) -> str:
    """'2026-10-16T21:19:40...' → '16/10/2026 21:19'; other values unchanged."""
    text = str(stamp or "—")
    if len(text) >= 16 and text[4] == "-" and text[10] == "T":
        return f"{text[8:10]}/{text[5:7]}/{text[:4]} {text[11:16]}"
    return text


def launch(name: str, argv: Sequence[str], key: str) -> Optional[Path]:
    """Start the job and remember it on the page under `key`; job_status(key) shows its progress. When job_runner refuses it (another job
    is active or the free memory is below the floor), shows the reason and returns None, keeping the page's previous job."""
    try:
        job = job_runner.start(name, argv, cwd=ROOT, root=job_runner.jobs_root())
    except job_runner.JobRefused as exc:
        st.error(f"Tarefa não iniciada. {exc}.", icon=":material/block:")
        return None
    st.session_state[key] = str(job)
    st.toast(f"Tarefa iniciada: {name}", icon=":material/play_arrow:")
    return job


def _show(state: dict, path: Path, *, lines: int = 40, cancel_key: str) -> None:
    """Uma tarefa: status ao vivo com o fim do log enquanto ativa; um único alerta quando termina."""
    label = f"Tarefa {state['name']}: {LABELS.get(state['status'], state['status'])}"
    if state["status"] in ACTIVE:
        with st.status(label, state="running", expanded=True):
            st.code(job_runner.tail(path, lines) or "(sem saída ainda)", language="text")
            if st.button("Cancelar", key=cancel_key, icon=":material/stop_circle:"):
                job_runner.cancel(path)
                st.rerun()
        return
    text = f"{label}. O log completo está em Pesquisa › Tarefas em segundo plano."
    {"finished": st.success, "failed": st.error}.get(state["status"], st.warning)(text, icon=ICONS.get(state["status"]))


def job_status(key: str) -> None:
    """Status da última tarefa iniciada pela página (se houver); atualiza a cada 3 s só enquanto ela está ativa."""
    path = st.session_state.get(key)
    if not path:
        return
    path = Path(path)
    if job_runner.status(path)["status"] in ACTIVE:
        _live_status(key)
    else:
        _show(job_runner.status(path), path, cancel_key=f"{key}_cancel")


@st.fragment(run_every=3)
def _live_status(key: str) -> None:
    path = Path(st.session_state[key])
    state = job_runner.status(path)
    _show(state, path, cancel_key=f"{key}_cancel")
    if state["status"] not in ACTIVE:
        st.rerun()  # leaves the 3-second refresh once the job ends


def job_list(limit: int = 30) -> None:
    """Todas as tarefas registradas, mais recentes primeiro; atualiza ao vivo enquanto alguma está ativa."""
    jobs = job_runner.list_jobs()
    if not jobs:
        st.info("Nenhuma tarefa registrada ainda.", icon=":material/inbox:")
        return
    if any(j["status"] in ACTIVE for j in jobs[:limit]):
        _live_list(limit)
    else:
        _render_list(jobs, limit)


@st.fragment(run_every=3)
def _live_list(limit: int) -> None:
    jobs = job_runner.list_jobs()
    _render_list(jobs, limit)
    if not any(j["status"] in ACTIVE for j in jobs[:limit]):
        st.rerun()


def _render_list(jobs: list[dict], limit: int) -> None:
    for job in jobs[:limit]:
        path = Path(job["path"])
        active = job["status"] in ACTIVE
        label = LABELS.get(job["status"], job["status"]).split(" (")[0]
        with st.expander(f"{job['name']} · :{COLORS.get(job['status'], 'gray')}[{label}] · {when(job['created_at'])}", expanded=active,
                         icon=ICONS.get(job["status"])):
            st.caption(f"Início: {when(job.get('started_at'))} · fim: {when(job.get('finished_at'))} · código de saída: {job.get('returncode')}")
            st.code(" ".join(job["argv"]), language="text", wrap_lines=True)
            st.code(job_runner.tail(path, 80) or "(sem saída)", language="text", height=260)
            if active and st.button("Cancelar", key=f"cancel_{job['path']}", icon=":material/stop_circle:"):
                job_runner.cancel(path)
                st.rerun()
