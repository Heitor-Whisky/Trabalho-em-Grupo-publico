"""Research pages of the UI (Entrega atual, Explorar base e painel, Resultados do estudo) on a small synthetic delivery."""
import json
from datetime import date
from pathlib import Path

import polars as pl
import pytest
from streamlit.testing.v1 import AppTest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def delivery(tmp_path, monkeypatch):
    base = tmp_path / "data/exports/mestrado_didatico_vt_20261016"
    base.mkdir(parents=True)
    rows = [dict(company_id=c, name=f"Companhia {c}", formation_date=date(2020, m, 28), return_future_pct_winsor=float(i),
                 roa_pct_winsor=1.5, complete_ampliado=i % 2 == 0) for i, (c, m) in enumerate([(c, m) for c in "AB" for m in (3, 6, 9)])]
    pl.DataFrame(rows).write_parquet(base / "base_principal.parquet")
    (base / "summary.json").write_text(json.dumps(dict(observations=6, companies=2, complete_by_feature_set=dict(ampliado=3))), encoding="utf8")
    (base / "LEIA_ME_BASE.md").write_text("# Base de teste", encoding="utf8")
    pl.DataFrame(dict(scenario=["main", "sem_x"], observations=[6, 4], companies=[2, 2])).write_csv(base / "sensibilidade.csv")
    pl.DataFrame(dict(step=["a", "b"], explanation=["x", "y"], removed=[3, 2], remaining=[8, 6], companies=[2, 2])).write_csv(base / "filtros_perdas.csv")
    est = tmp_path / "data/audits/estimacao_vt_20261016"
    (est / "vt").mkdir(parents=True)
    (est / "vt_mesma_amostra").mkdir()
    pl.DataFrame(dict(modelo=["fama_macbeth"], variavel=["roa_pct_winsor"], coef=[0.1], ep=[0.04], t=[2.5], p=[0.01], n=[6], companhias=[2], r2=[None],
                      amostra=["completa"], dependente=["retorno"], conjunto=["ampliado"])).write_csv(est / "vt/dentro_da_amostra.csv")
    pl.DataFrame(dict(modelo=["mqo_agrupado"], r2_fora=[-0.01], acerto_sinal=[0.5], n=[3], companhias=[2], amostra=["completa"], dependente=["retorno"],
                      conjunto=["basico"], minimo_treino=[0])).write_csv(est / "vt/fora_da_amostra.csv")
    pl.DataFrame(dict(minimo_treino=[0], aplicacao_minimo=["so_teste"], modelo=["mqo_agrupado"], n=[3], delta_r2=[-0.001], dm_p=[0.5], cw_p=[0.3],
                      amostra=["completa"], dependente=["retorno"])).write_csv(est / "vt_mesma_amostra/comparacao_mesma_amostra.csv")
    (est / "vt_mesma_amostra/resumo.json").write_text(json.dumps(dict(conferencias=[dict(treino_antes_de_t=True, mesmas_chaves=True)])), encoding="utf8")
    panel = tmp_path / "data/exports/painel"
    panel.mkdir(parents=True)
    pl.DataFrame(dict(company_id=["A"], reference_date=["2020-03-31"], assets=[10.0])).write_parquet(panel / "painel_fundamentos.parquet")
    (panel / "manifest.json").write_text(json.dumps(dict(rows=1, companies=1, columns=3)), encoding="utf8")
    catalog = tmp_path / "ENTREGA_FINAL/catalogo.json"
    catalog.parent.mkdir()
    catalog.write_text(json.dumps(dict(status="teste", didactic_base="data/exports/mestrado_didatico_vt_20261016",
                                       panel="data/exports/painel/painel_fundamentos.parquet", excel="nao_existe.xlsx",
                                       estimation_results="data/audits/estimacao_vt_20261016/vt",
                                       same_sample_comparison="data/audits/estimacao_vt_20261016/vt_mesma_amostra")), encoding="utf8")
    monkeypatch.setenv("MARKETDATA_PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("MARKETDATA_CATALOG", str(catalog))
    return tmp_path


def run(page):
    return AppTest.from_file(str(ROOT / "ui/app_pages" / page)).run(timeout=30)


def test_delivery_page_lists_the_catalog_with_counts(delivery):
    app = run("00_entrega.py")
    assert not app.exception, [e.message for e in app.exception]
    text = " ".join(m.value for m in app.markdown) + " ".join(m.value for m in app.caption)
    assert "Base didática" in text and "Painel contábil" in text
    assert "6 observações · 2 empresas · comum 3" in " ".join(m.value for m in app.markdown)
    assert any("não encontrado" in w.value for w in app.warning)  # the Excel listed in the catalog is missing
    assert len(app.metric) >= 4 and app.metric[0].value == "6"


def test_explore_filters_rows_and_exports_the_cut(delivery):
    app = run("11_explorar.py")
    assert not app.exception, [e.message for e in app.exception]
    assert "6 linhas" in " ".join(m.value for m in app.markdown)
    app.multiselect(key="explore_companies").select("A").run(timeout=30)
    assert "3 linhas" in " ".join(m.value for m in app.markdown)
    app.segmented_control(key="explore_sample").set_value("Só complete_ampliado").run(timeout=30)
    assert "2 linhas" in " ".join(m.value for m in app.markdown)
    app.button(key="explore_export").click().run(timeout=30)
    assert not app.exception and app.get("download_button")
    app.multiselect(key="explore_companies").select("B").run(timeout=30)
    assert not app.get("download_button")  # a download only matches the filters that produced it


def test_results_page_shows_estimation_comparison_scenarios_and_funnel(delivery):
    app = run("12_resultados.py")
    assert not app.exception, [e.message for e in app.exception]
    assert len(app.dataframe) == 5
    assert any("todas passam" in s.value for s in app.success)


def add_previous_criteria(root):
    """The joint scenario of the previous criteria, as the catalog of v14.1 lists it."""
    base = root / "data/exports/mestrado_didatico_vt_criterios_anteriores_20261016"
    base.mkdir(parents=True)
    pl.DataFrame(dict(company_id=["A"], formation_date=[date(2020, 3, 28)], complete_ampliado=[True])).write_parquet(base / "base_principal.parquet")
    pl.DataFrame(dict(scenario=["main"], observations=[4], companies=[1])).write_csv(base / "sensibilidade.csv")
    est = root / "data/audits/estimacao_vt/criterios_anteriores"
    est.mkdir(parents=True)
    pl.DataFrame(dict(modelo=["fama_macbeth"], variavel=["roa_pct_winsor"], coef=[0.2], ep=[0.1], t=[2.0], p=[0.05], n=[4], companhias=[1], r2=[None],
                      amostra=["completa"], dependente=["retorno"], conjunto=["ampliado"])).write_csv(est / "dentro_da_amostra.csv")
    pl.DataFrame(dict(dependente=["retorno"], conjunto=["ampliado"], modelo=["fama_macbeth"], variavel=["roa_pct_winsor"], coef_v14_1=[0.1], t_v14_1=[2.5],
                      n_v14_1=[6], coef_criterios_anteriores=[0.2], t_criterios_anteriores=[2.0], n_criterios_anteriores=[4], coef_v14=[0.1], t_v14=[2.5],
                      n_v14=[6])).write_csv(est.parent / "comparacao_criterios_anteriores.csv")
    catalog = root / "ENTREGA_FINAL/catalogo.json"
    data = json.loads(catalog.read_text(encoding="utf8"))
    data.update(joint_previous_criteria_base="data/exports/mestrado_didatico_vt_criterios_anteriores_20261016",
                joint_previous_criteria_estimation="data/audits/estimacao_vt/criterios_anteriores",
                joint_previous_criteria_comparison="data/audits/estimacao_vt/comparacao_criterios_anteriores.csv")
    catalog.write_text(json.dumps(data), encoding="utf8")


def test_results_page_switches_scenario_and_compares_criteria(delivery):
    add_previous_criteria(delivery)
    app = run("12_resultados.py")
    assert not app.exception, [e.message for e in app.exception]
    assert len(app.dataframe) == 6  # the five tabs of the main sample and the comparison with the previous criteria
    assert "Amostra principal" in app.caption[0].value
    app.segmented_control(key="res_scenario").set_value("criterios_anteriores").run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    assert "Critérios anteriores" in app.caption[0].value
    assert app.dataframe[0].value["coef"].to_list() == [0.2]
    explore = run("11_explorar.py")
    assert "Base didática (critérios anteriores)" in explore.selectbox(key="explore_dataset").options


def test_navigation_titles_match_pages(delivery):
    from ui.navigation import PAGES, RESEARCH
    for spec in PAGES:
        if spec.group not in ("", RESEARCH):
            continue  # the other pages need the local configuration (tests/test_ui.py::test_page_titles_match_navigation)
        app = run(spec.file.split("/")[-1])
        assert not app.exception, (spec.file, [e.message for e in app.exception])
        assert app.title[0].value == spec.title, spec.file


def test_research_pages_degrade_without_a_catalog(tmp_path, monkeypatch):
    monkeypatch.setenv("MARKETDATA_CATALOG", str(tmp_path / "ausente.json"))
    for page in ("00_entrega.py", "11_explorar.py", "12_resultados.py"):
        app = run(page)
        assert not app.exception, (page, [e.message for e in app.exception])


def test_tasks_page_starts_a_background_job_and_lists_it(delivery, monkeypatch, tmp_path):
    import sys
    from marketdata.services import job_runner
    monkeypatch.setenv("MARKETDATA_JOBS_DIR", str(tmp_path / "jobs"))
    (tmp_path / "jobs").mkdir()
    job = job_runner.start("exemplo", [sys.executable, "-c", "print('feito')"], cwd=tmp_path, root=tmp_path / "jobs")
    app = run("13_tarefas.py")
    assert not app.exception, [e.message for e in app.exception]
    assert app.selectbox(key="job_kind").options
    assert job_runner.status(job)["name"] == "exemplo"


def test_tasks_page_builds_the_quality_gate_command(delivery, monkeypatch, tmp_path):
    monkeypatch.setenv("MARKETDATA_JOBS_DIR", str(tmp_path / "jobs"))
    app = run("13_tarefas.py")
    app.selectbox(key="job_kind").set_value("Portão de qualidade (quality-gate)").run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    command = " ".join(c.value for c in app.code)
    assert "quality-gate" in command and "--base" in command and "mestrado_didatico_" in command and "--saida" in command


def test_job_status_component(tmp_path, monkeypatch):
    """A finished job shows exactly one success; a running one shows a live status with the end of the log."""
    import json as _json

    def job(status):
        folder = tmp_path / status
        folder.mkdir()
        (folder / "job.json").write_text(_json.dumps(dict(name="exemplo", argv=["python"], cwd=str(tmp_path), env={}, created_at="t", started_at="t",
                                                          finished_at=None, pid=None, supervisor_pid=None, status=status, returncode=None)), encoding="utf-8")
        (folder / "log.txt").write_text("linha 1\nlinha 2\n", encoding="utf-8")
        return folder

    from marketdata.services import job_runner
    monkeypatch.setattr(job_runner, "status", lambda path: _json.loads((path / "job.json").read_text(encoding="utf-8")))
    monkeypatch.setattr(job_runner, "tail", lambda path, lines=40: "linha 1\nlinha 2")
    script = "import streamlit as st\nfrom ui.components import status\nst.session_state['k'] = {path!r}\nstatus.job_status('k')"
    app = AppTest.from_string(script.format(path=str(job("finished")))).run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    assert len(app.success) == 1 and not app.get("status")
    app = AppTest.from_string(script.format(path=str(job("running")))).run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    assert app.status and len(app.code) == 1 and "linha 2" in app.code[0].value and not app.success


def test_explore_filters_the_panel_by_a_text_reference_date(delivery):
    """The accounting panel stores reference_date as text; Polars 2.0 no longer casts text to Date (regression of 23/10/2026)."""
    app = run("11_explorar.py")
    app.selectbox(key="explore_dataset").set_value("Painel contábil (point-in-time)").run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    assert app.selectbox(key="explore_date_column").value == "reference_date"
    assert "1 linhas" in " ".join(m.value for m in app.markdown)


def test_date_expr_reads_text_and_datetime_columns():
    from datetime import date, datetime
    import polars as pl
    from marketdata.utils.dates import date_expr
    frame = pl.DataFrame({"t": ["2020-03-31", "2020-06-30 00:00:00", "x"], "d": [datetime(2020, 3, 31), datetime(2020, 6, 30), None]})
    out = frame.select(date_expr("t", frame.schema["t"]), date_expr("d", frame.schema["d"]))
    assert out["t"].to_list() == [date(2020, 3, 31), date(2020, 6, 30), None]
    assert out["d"].to_list() == [date(2020, 3, 31), date(2020, 6, 30), None]
    assert frame.select(date_expr("t", "String"))["t"].to_list() == [date(2020, 3, 31), date(2020, 6, 30), None]
