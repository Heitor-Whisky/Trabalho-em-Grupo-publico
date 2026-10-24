"""Cenários de comparabilidade, reintegração do TTM e continuidade dos fundamentos, pelos mesmos comandos da CLI (em segundo plano)."""
import hashlib
import json
from pathlib import Path

import polars as pl
import streamlit as st

from marketdata.analytics.comparability_policy import ComparabilityPolicy
from marketdata.services.job_runner import research_command
from ui.components import status
from ui.components.pickers import absolute, path_picker
from ui.utils import tables

st.title("Cenários de comparabilidade")
st.caption("Recalcula derivados locais em uma saída isolada. Não baixa dados nem promove um painel.")

with st.container(border=True):
    st.subheader("Executar um cenário", icon=":material/science:")
    config = path_picker("Configuração da execução (JSON)", ["data/audits/*/configs/run_*.json"], key="derived_pick", text_key="derived_config")
    with st.expander("Políticas externas", icon=":material/policy:"):
        policy = st.text_input("Política externa (JSON, opcional se indicada na configuração)", key="derived_policy")
        scope_policy = st.text_input("Política de herança de escopo (JSON, opcional)", key="derived_scope_policy")
    config_path = absolute(config)
    if config_path is not None and config_path.is_file():
        try:
            settings = json.loads(config_path.read_text(encoding="utf8"))
            path = policy or settings.get("comparability_policy")
            resolved = ComparabilityPolicy.load(path)
            from marketdata.analytics.scope_policy import ScopePolicy
            scope_path = scope_policy or settings.get("scope_policy")
            if scope_path:
                scope_settings = ScopePolicy.load(scope_path).settings
                st.info("Herança de escopo: " + scope_settings["mode"] + " / " + scope_settings["version"] + ". O individual permanece identificado. "
                        "Ausência de consolidado é uma hipótese de ausência de controladas, não comprovação documental.", icon=":material/account_tree:")
            tables.kv({"Política": resolved.settings["id"], "Versão": resolved.settings["version"], "Saída": settings["output"]})
            default_thresh = int(float(resolved.settings.get("material_revision_threshold", 0.22)) * 100)
            threshold_pct = default_thresh
            if resolved.settings.get("non_operand_revision_action") == "warn":
                st.info("Revisões que não atingem os operandos geram alerta. Revisões dos componentes, conflitos e restrições documentais continuam sendo verificados.")
            else:
                threshold_pct = st.slider(
                    "Limite preventivo para revisões de outros períodos (%)",
                    min_value=0,
                    max_value=50,
                    value=default_thresh,
                    step=1,
                    help="Gatilho preventivo para revisões fora dos operandos. Não é tolerância para erros nos valores usados nem prova de comparabilidade.",
                    key="derived_threshold_slider",
                )
            contract_path = settings.get("integration", {}).get("dependency_contract")
            if contract_path:
                contract = json.loads(Path(contract_path).read_text(encoding="utf8"))
                if contract.get("accepted_quarters"):
                    if contract["accepted_quarters"].get("mode") == "accepted_series_complete":
                        st.warning("TTM da série aceita: quatro trimestres preenchidos compõem a base principal. Mudanças de escopo e restrições da rota documental "
                                   "anterior ficam sinalizadas. Consulte a disponibilidade efetiva: alguns valores podem não ser conhecidos no corte original. "
                                   "Não soma taxas ou posições.")
                    else:
                        st.caption("TTM adicional habilitado: quatro trimestres aceitos em seus cortes originais, conhecidos no corte final. A rota e a hipótese "
                                   "permanecem identificadas; não soma taxas ou posições.")
            if resolved.settings["mode"] == "continuity_hypothesis":
                st.warning("Cenário experimental: falta de ligação pode ser suprida por hipótese explícita. Notas não consultadas permanecem identificadas; "
                           "conflitos e restrições continuam bloqueados.")
            else:
                st.info("Política estrita: derivações entre documentos exigem evidência positiva.", icon=":material/gpp_good:")
            if st.button("Executar ou retomar cenário local", key="derived_run", type="primary", icon=":material/play_arrow:"):
                chosen_policy = policy or None
                if threshold_pct != default_thresh:
                    new_settings = dict(resolved.settings)
                    new_settings["material_revision_threshold"] = threshold_pct / 100.0
                    out_dir = Path(settings["output"])
                    out_dir.mkdir(parents=True, exist_ok=True)
                    override_policy = out_dir / f"custom_comparability_policy_{threshold_pct}pct.json"  # kept with the run as provenance
                    override_policy.write_text(json.dumps(new_settings, indent=2), encoding="utf8")
                    st.caption(f"Política com a tolerância de {threshold_pct}% gravada com a execução: {override_policy}")
                    chosen_policy = str(override_policy)
                argv = ["regenerate-derived", str(config_path.resolve())]
                argv += ["--policy", str(Path(chosen_policy).resolve())] if chosen_policy else []
                argv += ["--scope-policy", str(Path(scope_policy).resolve())] if scope_policy else []
                status.launch("Cenário de comparabilidade", research_command(*argv), key="derived_job")
            status.job_status("derived_job")
            st.caption("A execução roda em segundo plano com MKL_THREADING_LAYER=sequential e PYTHONHASHSEED=0; retoma pelas assinaturas. "
                       "Rodadas completas continuam pelo procedimento com vigia de memória (executar_limitado.py).")
        except (ValueError, OSError, KeyError) as exc:
            st.error(str(exc))

with st.container(border=True):
    st.subheader("Atualizar TTM e dependências da base existente", icon=":material/update:")
    st.caption("Reutiliza partições analíticas congeladas; não executa downloads nem extrai contas novamente.")
    reint_config = path_picker("Configuração de reintegração (JSON)", ["data/audits/*/configs/reintegrar_*.json"], key="reintegrate_pick",
                               text_key="reintegrate_config")
    reint_path = absolute(reint_config)
    if reint_path is not None and reint_path.is_file():
        try:
            cfg_path = reint_path.resolve()
            rcfg = json.loads(cfg_path.read_text(encoding="utf8"))
            rcontract = json.loads((cfg_path.parent / rcfg["contract"]).read_text(encoding="utf8"))
            tables.kv({"Convenção do TTM": rcontract.get("accepted_quarters", {}).get("mode"), "Versão": rcontract["version"],
                       "Saída": str((cfg_path.parent / rcfg["output"]).resolve())})
            st.info("A data efetiva de disponibilidade e os alertas acompanham os resultados. As datas originais das observações e os retornos não são deslocados.",
                    icon=":material/event_available:")
            if st.button("Reintegrar ou retomar TTM", key="reintegrate_run", type="primary", icon=":material/play_arrow:"):
                status.launch("Reintegração TTM", research_command("reintegrate", str(cfg_path)), key="reintegrate_job")
            status.job_status("reintegrate_job")
        except (ValueError, OSError, KeyError) as exc:
            st.error(str(exc))

with st.container(border=True):
    st.subheader("Continuidade dos fundamentos", icon=":material/timeline:")
    st.caption("Confere uma grade externa de períodos esperados e os valores selecionados. Não cria obrigações de divulgação, não preenche lacunas e não altera o painel.")
    left, right = st.columns(2)
    continuity_config = left.text_input("Configuração da continuidade (JSON)", key="continuity_config")
    continuity_output = right.text_input("Pasta de saída da conferência", key="continuity_output")
    try:
        contents = Path(continuity_config).read_bytes() if continuity_config and Path(continuity_config).is_file() else b""
        continuity_request = hashlib.sha256(contents + str(continuity_output).encode("utf8")).hexdigest()
        if st.session_state.get("continuity_request") != continuity_request:
            st.session_state.pop("continuity_manifest", None)
        if st.button("Conferir e exportar continuidade", key="continuity_run", disabled=not (contents and continuity_output), icon=":material/play_arrow:"):
            status.launch("Continuidade dos fundamentos", research_command("audit-continuity", str(Path(continuity_config).resolve()),
                                                                           str(Path(continuity_output).resolve())), key="continuity_job")
            st.session_state["continuity_request"] = continuity_request
        status.job_status("continuity_job")
        done = Path(continuity_output) / "manifest.json" if continuity_output else None
        continuity_manifest = json.loads(done.read_text(encoding="utf8")) if done is not None and done.is_file() else None
        if continuity_manifest:
            st.success("Tabelas completas preservadas na pasta de saída. Uma lacuna diagnosticada não equivale a ausência comprovada na fonte.")
            target = Path(continuity_manifest["output"])
            summary = pl.read_parquet(target / "summary.parquet")
            st.caption(f"Resumo: {summary.height:,} séries por empresa, conceito, janela e escopo. Prévia de até 500 linhas; a exportação é integral.".replace(",", "."))
            tables.show(summary.head(500), alt="Resumo da continuidade dos fundamentos")
            st.code(str(target), language="text")
            with st.container(horizontal=True, vertical_alignment="bottom"):
                export_name = st.selectbox("Tabela para baixar", sorted(continuity_manifest["files"]), key="continuity_export_table")
                export_path = target / export_name
                st.download_button("Baixar tabela completa", data=export_path.read_bytes, file_name=export_name, key="continuity_download",
                                   on_click="ignore", type="primary", icon=":material/download:")
                st.download_button("Baixar manifesto", data=(target / "manifest.json").read_bytes, file_name="manifest.json", mime="application/json",
                                   key="continuity_download_manifest", on_click="ignore", icon=":material/data_object:")
    except (ValueError, OSError, KeyError, pl.exceptions.PolarsError) as exc:
        st.error(str(exc))
