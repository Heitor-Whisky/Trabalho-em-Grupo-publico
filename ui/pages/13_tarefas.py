"""Tarefas em segundo plano: etapas da pesquisa (auditoria de lacunas, formação, base didática, portão de qualidade, travas, estimação) e seus logs.

Cada tarefa roda fora do Streamlit (marketdata.services.job_runner), com MKL_THREADING_LAYER=sequential e PYTHONHASHSEED=0;
fechar ou recarregar a aba não a interrompe. O status, o código de saída e o log ficam em data/jobs/<tarefa>.
"""
import re
from pathlib import Path

import streamlit as st

from marketdata.services import job_runner
from ui.components.job_launch import ROOT, launch

LABELS = {"queued": "⏳ na fila", "running": "▶️ em execução", "finished": "✅ concluída", "failed": "❌ com erro", "cancelled": "⏹️ cancelada",
          "lost": "⚠️ interrompida (o processo terminou sem registrar o fim)"}

st.title("Tarefas em segundo plano")
st.caption("As etapas longas rodam fora da interface: a tela fica livre, e recarregar a aba não interrompe a tarefa.")


def existing(text, kind="file"):
    if not text:
        return None
    path = Path(text) if Path(text).is_absolute() else ROOT / text
    ok = path.is_file() if kind == "file" else path.is_dir()
    return path if ok else None


def version_key(text):
    """Order by the version number in the name (v9 < v11_4 < v12 < v12_3), then by the name; a plain sort put v9 after v12."""
    m = re.search(r"_v(\d+)[a-z]*((?:_\d{1,2})*)(?:_|\.|$)", Path(text).name)  # the 8-digit date suffix is not a version part
    return ((int(m.group(1)), *(int(x) for x in m.group(2).split("_") if x)) if m else (), text)


def options(pattern):
    return sorted((str(p.relative_to(ROOT)) for p in ROOT.glob(pattern)), key=version_key)


kind = st.selectbox("Etapa", ["Base didática (prepare-estimation)", "Formação (formation)", "Auditoria de lacunas (audit-gaps)",
                              "Portão de qualidade (quality-gate)", "Travas de regressão", "Estimação e avaliação fora da amostra",
                              "Básico × ampliado na mesma amostra"], key="job_kind")
argv, name = None, None
if kind.startswith("Base didática"):
    choices = options("examples/prepare_didactic_panel_*.json")
    config = st.selectbox("Configuração", choices, index=len(choices) - 1 if choices else None, key="job_estimation_config")
    st.caption("A pasta de saída da configuração não pode existir com outro conteúdo: a preparação confere a saída existente ou recusa.")
    if config:
        argv, name = job_runner.research_command("prepare-estimation", ROOT / config), f"Base didática {Path(config).stem}"
elif kind.startswith("Formação"):
    config = existing(st.text_input("Configuração da formação (JSON)", key="job_formation_config"))
    if config:
        argv, name = job_runner.research_command("formation", config), f"Formação {config.stem}"
elif kind.startswith("Auditoria"):
    config = existing(st.text_input("Configuração (JSON)", key="job_gaps_config"))
    output = st.text_input("Pasta de saída", key="job_gaps_output")
    if config and output:
        argv, name = job_runner.research_command("audit-gaps", config, output), f"Lacunas {Path(output).name}"
elif kind.startswith("Portão"):
    bases = options("data/exports/mestrado_didatico_*")
    base = st.selectbox("Base didática", bases, index=len(bases) - 1 if bases else None, key="job_gate_base")
    panels = [p for p in options("data/exports/v1*") if (ROOT / p / "painel_fundamentos.parquet").is_file()]
    panel = st.selectbox("Painel de fundamentos", panels, index=len(panels) - 1 if panels else None, key="job_gate_panel")
    output = st.text_input("Pasta de saída", value=f"data/audits/qualidade/{Path(base).name}" if base else "", key="job_gate_output")
    st.caption("Só confere: chaves, datas, janelas, indicadores recalculados, limiares, dicionário, escala e fontes do retorno. "
               "Grava qualidade.json e as tabelas dos casos na pasta de saída; nenhum dado da entrega muda.")
    if base and output:
        argv = job_runner.research_command("quality-gate", "--base", ROOT / base, "--saida", ROOT / output, *(["--painel", ROOT / panel] if panel else []))
        name = f"Portão de qualidade {Path(base).name}"
elif kind.startswith("Travas"):
    scripts = (options("data/audits/desempenho_*/rodar_travas_paralelo.py") + options("data/audits/**/travas/rodar_travas*.py") + options("data/audits/**/trava_v*.py")
               + options("data/audits/melhorias_*/rodar_travas*.py"))
    script = st.selectbox("Script da trava", scripts, key="job_trava_script")
    st.caption("As travas de regressão completas refazem as formações e as bases antigas: a versão paralela (rodar_travas_paralelo.py) leva cerca de 5 minutos; "
               "as seriais, dezenas de minutos.")
    if script:
        argv, name = job_runner.script_command(ROOT / script), f"Trava {Path(script).stem}"
else:
    # the estimation script of each version (estimar_v12_3.py imports the rules of estimar.py of v11; comparar_mesma_amostra_v12.py those of v11)
    pattern = "data/audits/estimacao_v*/estimar*.py" if kind.startswith("Estimação") else "data/audits/estimacao_v*/comparar_mesma_amostra*.py"
    scripts = sorted(options(pattern), key=lambda t: version_key(Path(t).parent.name + "/"))
    chosen = st.selectbox("Script", scripts, index=len(scripts) - 1 if scripts else None, key="job_est_script")
    script = ROOT / chosen if chosen else ROOT / "data/audits/estimacao_v11_20261004/estimar.py"
    estimation = script.parent
    bases = options("data/exports/mestrado_didatico_*")
    base = st.selectbox("Base didática", bases, index=len(bases) - 1 if bases else None, key="job_base")
    suffix = "" if kind.startswith("Estimação") else "_mesma_amostra"
    version = Path(base).name.replace("mestrado_didatico_", "").rsplit("_", 1)[0] if base else ""
    output = st.text_input("Pasta de saída", value=str((estimation / f"{version}{suffix}").relative_to(ROOT)) if base else "", key="job_est_output")
    if base and output and script.is_file():
        argv, name = job_runner.script_command(script, ROOT / base, ROOT / output), f"{script.stem} {version}"
        if existing(output, "dir"):
            st.warning("A pasta de saída já existe: os arquivos serão regravados.")

if argv:
    st.code(" ".join(map(str, argv)), language="text")
if st.button("Iniciar em segundo plano", type="primary", disabled=not argv, key="job_start"):
    launch(name, argv, key="tasks_last_job")
    st.success("Tarefa iniciada.")

st.divider()


@st.fragment(run_every=3)
def job_list():
    jobs = job_runner.list_jobs()
    if not jobs:
        st.info("Nenhuma tarefa registrada ainda.")
        return
    for job in jobs[:30]:
        with st.expander(f"{LABELS.get(job['status'], job['status'])} · {job['name']} · {job['created_at']}", expanded=job["status"] in ("running", "queued")):
            st.caption(f"Início: {job.get('started_at') or '—'} · fim: {job.get('finished_at') or '—'} · código de saída: {job.get('returncode')}")
            st.code(" ".join(job["argv"]), language="text")
            st.text_area("Log (últimas linhas)", job_runner.tail(Path(job["path"]), 80), height=220, key=f"log_{job['path']}", disabled=True)
            if job["status"] in ("running", "queued") and st.button("Cancelar", key=f"cancel_{job['path']}"):
                job_runner.cancel(Path(job["path"]))
                st.rerun()


job_list()
