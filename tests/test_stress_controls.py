"""Controls of the stress batteries (E4 of the plan of 12/12/2026): each control finds its synthetic case, leaves the clean rows alone,
and a case leaves the alert only with a written cause and document in the registry."""
import json

import polars as pl
import pytest

from marketdata.validation import stress_controls as sc
from marketdata.validation.research_gate import run

DATES = ["2020-03-31", "2020-06-30", "2020-09-30", "2020-12-31"]


def _panel(**over):
    n = len(DATES)
    data = {"company_id": ["A"] * n, "reference_date": DATES, "assets": [1e9] * n, "equity_total": [4e8] * n, "cash": [5e7] * n,
            "gross_debt_reported": [3e8] * n, "loans_short": [1e8] * n, "loans_long": [1e8] * n, "debentures_short": [0.0] * n,
            "debentures_long": [5e7] * n, "lease_inside": [5e7] * n}
    for k, v in over.items():
        data[k] = v
    return pl.DataFrame(data)


def _cases(panel, control):
    return sc.panel_cases(panel, control)


def test_a_clean_panel_has_no_case():
    p = _panel()
    for control in sc.PANEL_CONTROLS:
        assert _cases(p, control).height == 0, control


def test_each_panel_control_finds_its_case():
    assert _cases(_panel(loans_long=[1e8, 2e8, 1e8, 1e8]), "componentes_acima_da_divida")["reference_date"].to_list() == ["2020-06-30"]
    assert _cases(_panel(equity_total=[4e8, 4e8, 1.2e9, 4e8]), "pl_maior_que_ativo")["reference_date"].to_list() == ["2020-09-30"]
    assert _cases(_panel(assets=[1e9, 0.0, 1e9, 1e9]), "ativo_nao_positivo").height == 1
    assert _cases(_panel(cash=[5e7, 5e10, 5e7, 5e7]), "caixa_escala_que_volta")["reference_date"].to_list() == ["2020-06-30"]
    assert _cases(_panel(cash=[5e7, 5e4, 5e7, 5e7]), "caixa_escala_que_volta").height == 1  # a thousand times smaller, too
    assert _cases(_panel(gross_debt_reported=[3e8, 3e11, 3e8, 3e8], loans_long=[1e8] * 4), "divida_escala_que_volta").height == 1
    assert _cases(_panel(gross_debt_reported=[3e8, 0.0, 3e8, 3e8]), "divida_zero_entre_positivos")["reference_date"].to_list() == ["2020-06-30"]
    assert _cases(_panel(cash=[5e7, 0.0, 5e7, 5e7]), "caixa_zero_entre_positivos").height == 1


def test_a_step_that_stays_is_not_a_scale_case():
    assert _cases(_panel(cash=[5e7, 5e10, 5e10, 5e10]), "caixa_escala_que_volta").height == 0
    assert _cases(_panel(gross_debt_reported=[3e8, 0.0, 0.0, 3e8]), "divida_zero_entre_positivos").height == 0
    assert _cases(_panel(cash=[1e7, 0.0, 1e7, 1e7]), "caixa_zero_entre_positivos").height == 0  # neighbours at 1% of the assets


def test_the_fall_of_the_base():
    base = pl.DataFrame({"company_id": ["A", "A", "B"], "formation_date": ["2020-03-31", "2020-06-30", "2020-03-31"],
                         "return_future_pct": [-60.0, 10.0, -49.9]})
    assert sc.base_cases(base, "queda_extrema")["reference_date"].to_list() == ["2020-03-31"]


def test_the_registry_situation_on_the_date():
    """E4/E9 (13/12/2026): a cancelled or suspended registry, or a bankrupt issuer, at the formation date is a case; judicial recovery is not."""
    base = pl.DataFrame({"company_id": ["A", "B", "C", "D", "E"], "formation_date": ["2020-03-31"] * 5,
                         "situacao_registro_fca_na_data": ["Ativo", "Cancelado", "Ativo", "Suspenso", None],
                         "situacao_emissor_fca_na_data": ["Recuperação Judicial ou Equivalente", "Fase Operacional", "Em Falência", None, None]})
    cases = sc.base_cases(base, "cadastro_na_data")
    assert cases["company_id"].to_list() == ["B", "C", "D"] and cases["valor"].to_list() == ["Cancelado | Fase Operacional", "Ativo | Em Falência", "Suspenso | -"]
    checks, _ = sc.base_checks(base.drop("situacao_emissor_fca_na_data"), [])
    assert next(c for c in checks if c["checagem"] == "cadastro_na_data")["executada"] is False


def test_a_cause_takes_the_case_out_of_the_alert_and_a_stale_one_keeps_it():
    p = _panel(assets=[1e9, 0.0, 1e9, 1e9])
    checks, tables = sc.panel_checks(p, [])
    check = next(c for c in checks if c["checagem"] == "ativo_nao_positivo")
    assert (check["situacao"], check["sem_causa"]) == ("alerta", 1)
    cause = {"controle": "ativo_nao_positivo", "company_id": "A", "data": "2020-06-30", "causa": "companhia sem ativo no trimestre",
             "documento": "ITR 2T20 v1, balanço"}
    checks, tables = sc.panel_checks(p, [cause])
    check = next(c for c in checks if c["checagem"] == "ativo_nao_positivo")
    assert (check["situacao"], check["com_causa"], check["sem_causa"]) == ("ok", 1, 0)
    assert tables["ativo_nao_positivo"]["causa"].to_list() == ["companhia sem ativo no trimestre"]
    checks, _ = sc.panel_checks(_panel(), [cause])
    check = next(c for c in checks if c["checagem"] == "ativo_nao_positivo")
    assert check["situacao"] == "alerta" and check["causas_sem_caso"] == ["A 2020-06-30"]


def test_the_registry_refuses_an_entry_without_cause_or_document(tmp_path):
    path = tmp_path / "causas.json"
    path.write_text(json.dumps({"version": "x", "causas": [{"controle": "ativo_nao_positivo", "company_id": "A", "data": "2020-06-30",
                                                          "causa": "zero", "documento": ""}]}), encoding="utf8")
    with pytest.raises(ValueError, match="incompleta"):
        sc.load_causes(path)
    path.write_text(json.dumps({"version": "x", "causas": [{"controle": "outro", "company_id": "A", "data": "2020-06-30",
                                                          "causa": "zero", "documento": "doc"}]}), encoding="utf8")
    with pytest.raises(ValueError, match="desconhecido"):
        sc.load_causes(path)


def test_the_project_registry_loads():
    from marketdata.utils.paths import localizar
    assert isinstance(sc.load_causes(localizar(sc.REGISTRY)), list)


def test_a_missing_column_says_the_control_did_not_run():
    checks, _ = sc.panel_checks(_panel().drop("cash"), [])
    check = next(c for c in checks if c["checagem"] == "caixa_escala_que_volta")
    assert check["executada"] is False and check["colunas_ausentes"] == ["cash"]


def test_the_gate_runs_the_stress_controls_and_records_the_registry(tmp_path):
    folder = tmp_path / "painel"
    folder.mkdir()
    _panel(assets=[1e9, 0.0, 1e9, 1e9]).write_parquet(folder / "painel_fundamentos.parquet")
    registry = tmp_path / "causas.json"
    registry.write_text(json.dumps({"version": "t", "causas": []}), encoding="utf8")
    result = run(panel=folder, output=tmp_path / "q", causes=registry)
    codes = {c["checagem"]: c for c in result["checagens"]["painel"]}
    assert codes["ativo_nao_positivo"]["sem_causa"] == 1 and "ativo_nao_positivo" in result["alertas"]
    assert result["registro_causas_estresse"]["causas"] == 0
    assert (tmp_path / "q" / "painel_estresse_ativo_nao_positivo.parquet").exists()


def test_a_late_restated_version_and_knowledge_before_the_period():
    """19/12/2026 (fase F): a version after the first known more than 15 days after the legal deadline (ITR 45 days, DFP 3 months) is a
    case; a late first version is the company's real delay. Knowledge on or before the document's own reference date is always a case."""
    base = pl.DataFrame({"company_id": ["A", "B", "C", "D", "E"], "formation_date": ["2020-09-30"] * 5,
                         "reference_date": ["2020-03-31", "2020-03-31", "2019-12-31", "2019-12-31", "2020-06-30"],
                         "document_type": ["ITR", "ITR", "DFP", "DFP", "ITR"], "filing_version": [2, 1, 3, 2, 1],
                         "model_available_from": ["2020-07-01", "2020-07-01", "2020-04-15", "2020-04-16", "2020-06-30"]})
    late = sc.base_cases(base, "versao_tardia")
    # A: ITR due 15/05, known 01/07 (> 30/05); B: first version; C: DFP due 31/03, known 15/04 (not > 15/04); D: 16/04
    assert late["company_id"].to_list() == ["A", "D"] and late["prazo_legal"].to_list() == ["2020-05-15", "2020-03-31"]
    early = sc.base_cases(base, "conhecido_antes_do_periodo")
    assert early["company_id"].to_list() == ["E"]
    checks, _ = sc.base_checks(base.drop("filing_version"), [])
    assert next(c for c in checks if c["checagem"] == "versao_tardia")["executada"] is False


def test_an_exit_without_a_documented_return_is_a_case_once():
    """23/12/2026 (B1 of the stress): each scenario adds the same window; the case is the window. Without the file the control did not run."""
    base = pl.DataFrame({"company_id": ["A"], "formation_date": ["2020-09-30"]})
    rows = pl.DataFrame({"scenario": ["deslistagem_menos_30", "deslistagem_menos_100", "deslistagem_ultimo_negocio_menos_100", "e10_limite_inferior"],
                         "company_id": ["A", "A", "B", "C"], "formation_date": ["2020-12-31T00:00:00.000"] * 4})
    checks, tables = sc.base_checks(base, [], rows)
    assert tables["saida_sem_retorno"].select("company_id", "reference_date").rows() == [("A", "2020-12-31")]
    cause = {"controle": "saida_sem_retorno", "company_id": "A", "data": "2020-12-31", "causa": "falência sem pagamento ao acionista", "documento": "fato relevante"}
    checks, _ = sc.base_checks(base, [cause], rows)
    assert next(c for c in checks if c["checagem"] == "saida_sem_retorno")["situacao"] == "ok"
    checks, _ = sc.base_checks(base, [])
    assert next(c for c in checks if c["checagem"] == "saida_sem_retorno")["executada"] is False


def test_the_exits_of_the_published_base_are_listed():
    from marketdata.utils.paths import localizar
    rows = sc.read_extra_rows(localizar("versionado/exports/mestrado_didatico_v17_20261030"))
    assert sc.base_cases(rows, "saida_sem_retorno").height == 55


def test_a_window_kept_on_yahoo_without_a_b3_series_is_a_case():
    for values in ([True, False, None], ["true", "false", None]):
        base = pl.DataFrame({"company_id": ["A", "B", "C"], "formation_date": ["2020-09-30"] * 3, "return_future_pct": [4.0, 5.0, 6.0], "retorno_yahoo_sem_serie_b3": values})
        assert sc.base_cases(base, "janela_yahoo_sem_b3").select("company_id", "valor").rows() == [("A", 4.0)]
