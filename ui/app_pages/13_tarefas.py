"""Tarefas em segundo plano: etapas da pesquisa (auditoria de lacunas, formação, base didática, portão de qualidade, estimação) e seus logs.

Cada tarefa roda fora do Streamlit (marketdata.services.job_runner), com MKL_THREADING_LAYER=sequential e PYTHONHASHSEED=0;
fechar ou recarregar a aba não a interrompe. O status, o código de saída e o log ficam em data/jobs/<tarefa>.
"""
import os
from pathlib import Path

import streamlit as st

from marketdata.services import job_runner
from ui.components import status
from ui.components.pickers import existing, options, path_picker
from ui.utils.delivery import display_path, project_root, read_json

ROOT = project_root()

st.title("Tarefas em segundo plano")
st.caption("As etapas longas rodam fora da interface: a tela fica livre, e recarregar a aba não interrompe a tarefa.")

with st.container(border=True):
    st.subheader("Nova tarefa", icon=":material/add_task:")
    kind = st.selectbox("Etapa", ["Base didática (prepare-estimation)", "Formação (formation)", "Auditoria de lacunas (audit-gaps)",
                                  "Portão de qualidade (quality-gate)", "Estimação (estimate)"], key="job_kind")
    argv, name = None, None
    if kind.startswith("Base didática"):
        choices = options("examples/prepare_didactic_panel_*.json")
        config = st.selectbox("Configuração", choices, index=len(choices) - 1 if choices else None, key="job_estimation_config")
        st.caption("A pasta de saída da configuração não pode existir com outro conteúdo: a preparação confere a saída existente ou recusa.")
        if config:
            argv, name = job_runner.research_command("prepare-estimation", ROOT / config), f"Base didática {Path(config).stem}"
    elif kind.startswith("Formação"):
        config = existing(path_picker("Configuração da formação (JSON)", ["data/audits/formacao_*/formacao_*.json"], key="job_formation_pick",
                                      text_key="job_formation_config"))
        if config:
            argv, name = job_runner.research_command("formation", config), f"Formação {config.stem}"
    elif kind.startswith("Auditoria"):
        config = existing(path_picker("Configuração (JSON)", ["data/audits/*/configs/lacunas_*.json", "data/audits/*/lacunas_*.json"],
                                      key="job_gaps_pick", text_key="job_gaps_config"))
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
    else:
        # estimate: a grade, a mesma amostra (básico × ampliado) e as análises saem da mesma execução (marketdata/estimation/run.py)
        choices = options("examples/estimate_*.json")
        config = st.selectbox("Configuração", choices, index=len(choices) - 1 if choices else None, key="job_estimate_config")
        cfg = read_json(ROOT / config) if config else None
        if not choices:
            st.info("Nenhuma configuração examples/estimate_*.json encontrada.", icon=":material/info:")
        elif not isinstance(cfg, dict) or not cfg.get("output"):
            st.error(f"{config} não pôde ser lida ou não tem a chave output.", icon=":material/error:")
        else:
            # os caminhos da configuração são relativos à pasta dela, como em marketdata.estimation.run.load
            output = Path(os.path.normpath((ROOT / config).parent / cfg["output"]))
            st.caption(f"Saída, vinda da configuração: {display_path(output)}. Etapas: {', '.join(cfg.get('stages') or ['grade', 'mesma_amostra', 'analises'])}.")
            if output.exists():
                st.warning("Esta pasta de saída já existe, e o estimate recusa regravá-la. Para refazer a estimação, afaste a pasta ou use outra configuração.",
                           icon=":material/warning:")
            else:
                argv, name = job_runner.research_command("estimate", ROOT / config), f"Estimação {Path(config).stem}"

    if argv:
        st.code(" ".join(map(str, argv)), language="text", wrap_lines=True)
    if st.button("Iniciar em segundo plano", type="primary", disabled=not argv, key="job_start", icon=":material/play_arrow:"):
        status.launch(name, argv, key="tasks_last_job")

with st.container(horizontal=True, vertical_alignment="center"):
    st.subheader("Tarefas registradas", icon=":material/list_alt:")
    show_all = st.toggle("Mostrar até 100", key="tasks_show_all", help="Por padrão, as 10 mais recentes.")
status.job_list(limit=100 if show_all else 10)
