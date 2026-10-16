"""Launch a research command as a background job (marketdata.services.job_runner) from a page."""
from pathlib import Path
from typing import Sequence

import streamlit as st

from marketdata.services import job_runner

ROOT = Path(__file__).resolve().parents[2]


def launch(name: str, argv: Sequence[str], key: str) -> None:
    """Start the job and remember it on the page; the Tarefas page shows the log, the status and the cancel button."""
    job = job_runner.start(name, argv, cwd=ROOT, root=job_runner.jobs_root())
    st.session_state[key] = str(job)


def show_last(key: str) -> None:
    """Status of the last job started by this page (if any)."""
    path = st.session_state.get(key)
    if not path:
        return
    state = job_runner.status(Path(path))
    label = {"queued": "na fila", "running": "em execução", "finished": "concluída", "failed": "com erro", "cancelled": "cancelada", "lost": "interrompida"}
    text = f"Tarefa {state['name']}: {label.get(state['status'], state['status'])}. Acompanhe o log e cancele em Pesquisa › Tarefas."
    {"finished": st.success, "failed": st.error, "lost": st.warning}.get(state["status"], st.info)(text)
