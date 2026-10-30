"""v17, phase 7: Tarefas with estimate, Resultados on the main specification, the warning of Exportação, refused jobs, and a missing file
kept apart from an invalid one. Pages run with AppTest on the synthetic delivery of test_ui_delivery.py."""
import json
from pathlib import Path

import polars as pl
import pytest
from streamlit.testing.v1 import AppTest

from test_ui import ui_environment  # noqa: F401
from test_ui_delivery import delivery, run  # noqa: F401

ROOT = Path(__file__).resolve().parents[1]
ESTIMATION = "data/audits/estimacao_vt_20261016/vt"
KIND = "Estimação (estimate)"


def errors(app):
    return " ".join(e.value for e in app.error)


def captions(app):
    return " ".join(c.value for c in app.caption)


def update_catalog(root, **keys):
    path = root / "ENTREGA_FINAL/catalogo.json"
    path.write_text(json.dumps({**json.loads(path.read_text(encoding="utf8")), **keys}), encoding="utf8")


def grid_row(**values):
    return dict(modelo="mqo_efeito_data", variavel="roa_pct_winsor", coef=0.1, ep=0.04, t=2.5, p=0.01, n=6, companhias=2, r2=0.2, ep_duplo=0.05, t_duplo=2.0,
                p_duplo_t=0.05, p_t=0.02, amostra="desde_2012", winsorizacao="1_99", variante="base", dependente="retorno", conjunto="ampliado") | values


@pytest.fixture
def study(delivery):  # noqa: F811
    """The delivery with the columns of the two-way clustering, a main table and the catalog keys of v15.5."""
    folder = delivery / ESTIMATION
    pl.DataFrame([grid_row(amostra="completa", t_duplo=9.0), grid_row(t_duplo=1.5), grid_row(dependente="capm", t_duplo=8.0),
                  grid_row(modelo="fama_macbeth", ep=0.07, t=1.4, p=0.16, p_t=0.17, ep_duplo=None, t_duplo=None, p_duplo_t=None)]).write_csv(folder / "dentro_da_amostra.csv")
    (folder / "analises").mkdir()
    pl.DataFrame(dict(conjunto=["ampliado", "basico"], modelo=["fama_macbeth", "mqo_efeito_data"], variavel=["roa_pct_winsor"] * 2, coef=[0.1, 0.2],
                      t_principal=[1.5, 2.0], p_principal_student=[0.14, 0.05], n=[6, 6], companhias=[2, 2])).write_csv(folder / "analises/tabela_principal.csv")
    update_catalog(delivery, main_specification_table=f"{ESTIMATION}/analises/tabela_principal.csv",
                   main_specification=dict(sample="desde_2012", dependent="retorno", winsorization="1_99", variant="base"))
    return delivery


@pytest.fixture
def estimate_configs(delivery, monkeypatch, tmp_path):  # noqa: F811
    monkeypatch.setenv("MARKETDATA_JOBS_DIR", str(tmp_path / "jobs"))
    examples = delivery / "examples"
    examples.mkdir()
    for version in ("v17", "v9", "v16_2"):
        (examples / f"estimate_{version}.json").write_text(json.dumps(dict(output=f"../data/audits/estimacao_{version}_20261101/{version}", stages=["grade", "analises"])),
                                                           encoding="utf8")
    return delivery


# --- item 1: Tarefas --------------------------------------------------------------------------------------------------------------


def test_tasks_offer_estimate_opening_on_the_newest_configuration(estimate_configs):
    app = run("13_tarefas.py")
    kinds = app.selectbox(key="job_kind").options
    assert KIND in kinds and not any("ampliado" in k or "fora da amostra" in k for k in kinds)
    app.selectbox(key="job_kind").set_value(KIND).run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    config = app.selectbox(key="job_estimate_config")
    assert config.options == ["examples/estimate_v9.json", "examples/estimate_v16_2.json", "examples/estimate_v17.json"]
    assert config.value == "examples/estimate_v17.json"
    command = " ".join(c.value for c in app.code)
    assert "-m marketdata estimate" in command and "estimate_v17.json" in command
    assert "data/audits/estimacao_v17_20261101/v17" in captions(app) and "grade, analises" in captions(app)
    assert not app.button(key="job_start").disabled


def test_tasks_do_not_start_estimate_on_an_existing_output(estimate_configs):
    (estimate_configs / "data/audits/estimacao_v17_20261101/v17").mkdir(parents=True)
    app = run("13_tarefas.py")
    app.selectbox(key="job_kind").set_value(KIND).run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    assert any("recusa" in w.value for w in app.warning)
    assert app.button(key="job_start").disabled and not app.code


def test_tasks_report_an_estimate_configuration_without_output(estimate_configs):
    (estimate_configs / "examples/estimate_v17.json").write_text("{", encoding="utf8")
    app = run("13_tarefas.py")
    app.selectbox(key="job_kind").set_value(KIND).run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    assert "estimate_v17.json" in errors(app) and app.button(key="job_start").disabled


# --- item 2: Resultados -----------------------------------------------------------------------------------------------------------


def test_results_open_on_the_main_specification_with_two_way_inference(study):
    app = run("12_resultados.py")
    assert not app.exception, [e.message for e in app.exception]
    assert len(app.tabs) == 6 and app.tabs[0].label == "Tabela principal"
    assert app.session_state["res_in_sample"] == "desde_2012" and app.session_state["res_in_dep"] == "retorno"
    inside = app.dataframe[1].value
    assert {"ep_duplo", "t_duplo", "p_duplo_t"} <= set(inside.columns) and not {"ep", "t", "p"} & set(inside.columns)
    assert sorted(inside["t_duplo"].tolist()) == [1.4, 1.5]  # 9.0 is the full sample and 8.0 the CAPM: neither opens first
    fama_macbeth = inside[inside["modelo"] == "Fama-MacBeth"].iloc[0]
    assert (fama_macbeth["ep_duplo"], fama_macbeth["t_duplo"], fama_macbeth["p_duplo_t"]) == (0.07, 1.4, 0.17)  # Newey-West: it has no two-way column
    assert "Cameron-Gelbach-Miller" in captions(app) and "agrupados por empresa" not in captions(app)


def test_results_show_the_main_table_of_the_catalog(study):
    app = run("12_resultados.py")
    table = app.dataframe[0].value
    assert table["t_principal"].tolist() == [1.5] and table["modelo"].tolist() == ["Fama-MacBeth"]  # one set at a time
    app.selectbox(key="res_main_set").set_value("basico").run(timeout=30)
    assert app.dataframe[0].value["t_principal"].tolist() == [2.0]
    assert "desde 2012" in captions(app)


def test_results_keep_working_on_a_delivery_without_the_new_columns(delivery):  # noqa: F811
    app = run("12_resultados.py")
    assert not app.exception, [e.message for e in app.exception]
    assert len(app.tabs) == 5  # no main_specification_table in the catalog
    assert {"ep", "t", "p"} <= set(app.dataframe[0].value.columns)
    assert "agrupados por empresa" in captions(app)


def test_results_say_when_the_main_table_of_the_catalog_is_missing(study):
    (study / ESTIMATION / "analises/tabela_principal.csv").unlink()
    app = run("12_resultados.py")
    assert not app.exception, [e.message for e in app.exception]
    assert len(app.tabs) == 6 and any("Tabela principal não encontrada" in i.value for i in app.info)


# --- item 3: Exportação -----------------------------------------------------------------------------------------------------------


def test_export_warns_that_the_content_comes_from_the_local_generation(ui_environment):  # noqa: F811
    app = AppTest.from_file(str(ROOT / "ui/app_pages/5_exportacao.py")).run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    assert any("geração local" in w.value for w in app.warning)
    app.selectbox(key="export_kind").select("Pesquisa: indicadores e componentes").run(timeout=30)
    assert not any("geração local" in w.value for w in app.warning)


# --- item 4: JobRefused -----------------------------------------------------------------------------------------------------------


def test_a_refused_job_shows_the_reason_and_records_nothing(estimate_configs, monkeypatch):
    from marketdata.services import job_runner

    def refuse(*args, **kwargs):
        raise job_runner.JobRefused("Uma rodada por vez: a tarefa exemplo está ativa (running); aguarde o fim ou cancele")

    monkeypatch.setattr(job_runner, "start", refuse)
    app = run("13_tarefas.py")
    app.selectbox(key="job_kind").set_value(KIND).run(timeout=30)
    app.button(key="job_start").click().run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    assert "Uma rodada por vez" in errors(app)
    assert "tasks_last_job" not in app.session_state


def test_launch_returns_the_job_when_it_is_not_refused(estimate_configs, monkeypatch, tmp_path):
    from marketdata.services import job_runner
    job = tmp_path / "jobs/j1"
    monkeypatch.setattr(job_runner, "start", lambda *a, **k: job)
    app = run("13_tarefas.py")
    app.selectbox(key="job_kind").set_value(KIND).run(timeout=30)
    app.button(key="job_start").click().run(timeout=30)
    assert not app.exception and not app.error
    assert app.session_state["tasks_last_job"] == str(job)


# --- item 5: absent x invalid -----------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("content", ['{"status": ', "[1, 2]"], ids=["json_invalido", "nao_e_objeto"])
def test_an_invalid_catalog_is_an_error_not_a_missing_file(delivery, content):  # noqa: F811
    (delivery / "ENTREGA_FINAL/catalogo.json").write_text(content, encoding="utf8")
    for page in ("00_entrega.py", "11_explorar.py", "12_resultados.py"):
        app = run(page)
        assert not app.exception, (page, [e.message for e in app.exception])
        assert "existe, mas não pôde ser lido" in errors(app), page
        assert not any("encontrad" in i.value for i in app.info), page


def test_an_invalid_catalog_keeps_the_research_menu(delivery):  # noqa: F811
    (delivery / "ENTREGA_FINAL/catalogo.json").write_text("{", encoding="utf8")
    app = AppTest.from_file(str(ROOT / "ui/app.py")).run(timeout=30)
    assert not app.exception, [e.message for e in app.exception]
    assert app.title[0].value == "Entrega atual" and "não pôde ser lido" in errors(app)


def test_an_unreadable_csv_is_an_error_not_a_missing_file(delivery):  # noqa: F811
    (delivery / ESTIMATION / "dentro_da_amostra.csv").write_text("", encoding="utf8")
    app = run("12_resultados.py")
    assert not app.exception, [e.message for e in app.exception]
    assert "dentro_da_amostra.csv existe, mas não pôde ser lido" in errors(app)
    assert not any("Resultados da estimação não encontrados" in i.value for i in app.info)


def test_a_failing_page_gets_the_hint_of_its_group():
    from ui import navigation
    assert "catalogo.json" in navigation.failure_hint("app_pages/12_resultados.py", True)
    assert "rebuild-local" in navigation.failure_hint("app_pages/1_dashboard.py", True)
    assert "geração local" in navigation.failure_hint("app_pages/5_exportacao.py", True)
    assert "extrator" in navigation.failure_hint("app_pages/0_extrair.py", True)
    assert "extrator" in navigation.failure_hint("app_pages/00_entrega.py", False)  # without the catalog, the home page is the extractor's
