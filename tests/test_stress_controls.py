"""Controls of the stress batteries (E4 of the plan of 12/12/2026): each control finds its synthetic case, leaves the clean rows alone,
and a case leaves the alert only with a written cause and document in the registry."""
import json
from datetime import date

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


def _dividend_inputs(events, steps, bars=None):
    """One share, ABCD3 (company A), with a window from 02/01 to 31/03 and another from 01/04 to 30/06/2020. ``events``: last com date -> records in
    reais on a close of 10; ``steps``: Yahoo ex date -> share of the previous close taken by the adjustment."""
    base = pl.DataFrame({"company_id": ["A", "A"], "ticker": ["ABCD3"] * 2, "provider_symbol": ["ABCD3.SA"] * 2, "price_source": [sc.YAHOO_SOURCE] * 2,
                         "formation_date": ["2019-12-31", "2020-03-31"], "entry_date": ["2020-01-02", "2020-04-01"], "exit_date": ["2020-03-31", "2020-06-30"]})
    rows = [{"code": "ABCD", "typeStock": "ON", "corporateAction": "DIVIDENDO", "lastDatePriorEx": f"{d[8:]}/{d[5:7]}/{d[:4]}", "valueCash": str(v).replace(".", ","),
             "quotedPerShares": "1", "dateApproval": "01/01/2020", "closingPricePriorExDate": "10,00"} for d, values in events.items() for v in values]
    schema = ["code", "typeStock", "corporateAction", "lastDatePriorEx", "valueCash", "quotedPerShares", "dateApproval", "closingPricePriorExDate"]
    dates = pl.date_range(date(2019, 12, 2), date(2020, 7, 31), "1d", eager=True).to_list() if bars is None else bars
    factor, adjusted = 1.0, []
    for d in reversed(dates):
        adjusted.append(10 * factor)
        factor *= 1 - steps.get(str(d), 0.0)
    yahoo = pl.DataFrame({"provider_symbol": ["ABCD3.SA"] * len(dates), "date": dates, "close": [10.0] * len(dates), "adjusted_close": adjusted[::-1]})
    return base, pl.DataFrame(rows, schema={c: pl.String for c in schema}), pl.DataFrame({"code": ["ABCD"], "company_id": ["A"]}), yahoo


def _dividend_cases(events, steps, bars=None):
    found = sc.base_cases(sc.dividend_windows(*_dividend_inputs(events, steps, bars)), "provento_fora_da_janela")
    return dict(found.sort("reference_date").select("reference_date", "motivo").iter_rows())


def test_the_same_cash_events_in_the_same_window_are_not_a_case():
    assert _dividend_cases({"2020-02-10": [0.3]}, {"2020-02-11": 0.03}) == {}
    assert _dividend_cases({"2020-02-10": [0.3]}, {"2020-02-13": 0.03}) == {}  # the adjustment moved by a holiday bar, same window
    assert _dividend_cases({"2020-02-10": [0.3]}, {"2020-02-11": 0.022}) == {}  # another value: the comparison of returns, not this control
    assert _dividend_cases({"2020-02-10": [0.04]}, {}) == {}  # 0.4% of the price
    assert _dividend_cases({"2020-02-10": [0.3, 0.3]}, {"2020-02-11": 0.03}) == {}  # an exact repeat counts once
    assert _dividend_cases({"2020-03-31": [0.3]}, {"2020-04-01": 0.03}) == {}  # ex date on the entry of the next window: in neither


def test_a_cash_event_missing_on_one_side_or_in_the_next_window_is_a_case():
    assert _dividend_cases({"2020-02-10": [0.3]}, {}) == {"2019-12-31": "falta_no_yahoo"}
    assert _dividend_cases({"2020-02-10": [0.1, 0.2]}, {"2020-02-11": 0.01}) == {"2019-12-31": "falta_no_yahoo"}  # one of the two records of the day
    assert _dividend_cases({}, {"2020-05-11": 0.03}) == {"2020-03-31": "falta_na_b3"}
    assert _dividend_cases({"2020-03-30": [0.3]}, {"2020-04-02": 0.03}) == {"2019-12-31": "janela_vizinha", "2020-03-31": "janela_vizinha"}
    # a missing event is not paired with the step of another one a month later
    assert _dividend_cases({"2020-03-20": [0.3], "2020-04-20": [0.2]}, {"2020-04-21": 0.02}) == {"2019-12-31": "falta_no_yahoo"}


def test_a_window_on_b3_is_a_case_only_by_the_payment_b3_does_not_record():
    """24/12/2026: with the B3 series the source of every complete window, the payment Yahoo has and B3 lacks is missing from the return."""
    def cases(events, steps, symbol="ABCD3.B3", bars=None):
        base, *inputs = _dividend_inputs(events, steps, bars)
        base = base.with_columns(pl.lit(symbol).alias("provider_symbol"), pl.lit(sc.B3_SOURCE).alias("price_source"))
        return dict(sc.base_cases(sc.dividend_windows(base, *inputs), "provento_fora_da_janela").select("reference_date", "motivo").iter_rows())
    assert cases({}, {"2020-05-11": 0.03}) == cases({}, {"2020-05-11": 0.03}, "ABCD3.SA") == {"2020-03-31": "falta_na_b3"}
    assert cases({"2020-02-10": [0.3]}, {}) == {}  # the event is in the return
    assert cases({"2020-03-30": [0.3]}, {"2020-04-02": 0.03}) == {}
    assert cases({}, {"2020-05-11": 0.03}, "ZZZZ3.B3") == cases({}, {}, bars=[date(2020, 3, 2)]) == {}  # no Yahoo series: nothing to compare


def test_the_ex_date_control_without_its_inputs_did_not_run():
    base, cash, issuers, yahoo = _dividend_inputs({"2020-02-10": [0.3]}, {})
    check = lambda frame: next(c for c in sc.base_checks(base, [], None, frame)[0] if c["checagem"] == "provento_fora_da_janela")
    assert check(None)["executada"] is False
    assert check(sc.dividend_windows(base.drop("entry_date"), cash, issuers, yahoo))["colunas_ausentes"] == ["entry_date", "motivo"]
    assert (check(sc.dividend_windows(base, cash, issuers, yahoo))["situacao"], check(sc.dividend_windows(base, cash, issuers, yahoo))["casos"]) == ("alerta", 1)
    # a window without a Yahoo bar at an end was not compared, and says so
    assert _dividend_cases({}, {}, [date(2020, 3, 2), date(2020, 3, 31), date(2020, 4, 1), date(2020, 6, 30)]) == {"2019-12-31": "sem_serie_yahoo"}


def test_the_ex_date_cases_of_the_published_base():
    """The windows of the battery of 08/12/2026: OIBR3 is a case; NATU3 2015-06-30 and LIGT3 2012-03-31 have the event with another value."""
    from marketdata.utils.paths import localizar
    events = localizar("versionado/research/eventos_b3_20261126")
    base = pl.read_parquet(localizar("versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet"))
    cases = sc.base_cases(sc.dividend_windows(base, pl.read_parquet(events / "eventos_dinheiro.parquet"), pl.read_parquet(events / "emissores.parquet"),
                                              pl.read_parquet(localizar("versionado/research/precos_yahoo_v12_20261017/precos.parquet"))), "provento_fora_da_janela")
    assert dict(cases["motivo"].value_counts().iter_rows()) == {"falta_no_yahoo": 7, "falta_na_b3": 30, "falta_na_b3+falta_no_yahoo": 1}  # 27 on Yahoo and 3 already on B3
    found = set(cases.select("ticker", "reference_date").iter_rows())
    assert ("OIBR3", "2012-06-30") in found and not found & {("NATU3", "2015-06-30"), ("LIGT3", "2012-03-31")}
