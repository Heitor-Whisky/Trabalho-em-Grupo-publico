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
    est = tmp_path / "data/audits/estimacao_v11_20261004"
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
                                       panel="data/exports/painel/painel_fundamentos.parquet", excel="nao_existe.xlsx")), encoding="utf8")
    monkeypatch.setenv("MARKETDATA_PROJECT_ROOT", str(tmp_path))
    monkeypatch.setenv("MARKETDATA_CATALOG", str(catalog))
    return tmp_path


def run(page):
    return AppTest.from_file(str(ROOT / "ui/pages" / page)).run(timeout=30)


def test_delivery_page_lists_the_catalog_with_counts(delivery):
    app = run("00_entrega.py")
    assert not app.exception, [e.message for e in app.exception]
    text = " ".join(m.value for m in app.markdown) + " ".join(m.value for m in app.caption)
    assert "Base didática" in text and "Painel contábil" in text
    assert "6 observações · 2 empresas · comum 3" in " ".join(m.value for m in app.markdown)
    assert any("não encontrado" in w.value for w in app.warning)  # the Excel listed in the catalog is missing


def test_explore_filters_rows_and_exports_the_cut(delivery):
    app = run("11_explorar.py")
    assert not app.exception, [e.message for e in app.exception]
    assert "6 linhas" in " ".join(m.value for m in app.markdown)
    app.multiselect(key="explore_companies").select("A").run(timeout=30)
    assert "3 linhas" in " ".join(m.value for m in app.markdown)
    app.radio(key="explore_sample").set_value("Só complete_ampliado").run(timeout=30)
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
