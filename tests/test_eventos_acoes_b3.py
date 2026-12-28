"""Eventos em ações que a B3 não devolve mais: a razão vem de documento e o dia ex, da marca da COTAHIST."""
import importlib.util
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from marketdata.live import market
from marketdata.services.b3_total_return import cash_events, stock_events, total_return

ROOT = Path(__file__).resolve().parents[1]
FOLDER = ROOT / "versionado/audits/eventos_acoes_b3_20261223"
spec = importlib.util.spec_from_file_location("montar_eventos_acoes", FOLDER / "montar.py")
montar = importlib.util.module_from_spec(spec)
spec.loader.exec_module(montar)

READ_COLUMNS = ["ticker", "data_marca_cotahist", "tipo_evento", "razao_novas_por_antiga", "data_aprovacao", "ativo_distribuido", "documento_tipo", "documento_titulo", "documento_data_entrega", "url", "sha256"]
FRE_SCHEMA = {"company_id": pl.String, "share": pl.String, "approved_on": pl.Date, "kind": pl.String, "document": pl.String, "received": pl.String, "shares_before": pl.Float64, "shares_after": pl.Float64}
NO_DECISION = pl.DataFrame(schema={"company_id": pl.String, "data_barra": pl.String, "decisao": pl.String})


def _series(before=10.0, after=5.0, share_type="ON"):
    return pl.DataFrame({"company_id": ["C"] * 2, "provider_symbol": ["AAAA3.B3"] * 2, "source_ticker": ["AAAA3"] * 2, "share_type": [share_type] * 2, "isin": ["I"] * 2,
                         "date": [date(2020, 5, 4), date(2020, 5, 5)], "close": [float(before), float(after)], "ex_marks": ["", "B"], "cash_per_share": [0.0, 0.0],
                         "break_reason": [None, "unrecorded_stock_event"]})


def _fre(*rows):
    return pl.DataFrame([("C", "ON", *r) for r in rows], schema=FRE_SCHEMA, orient="row").with_columns((pl.col("shares_after") / pl.col("shares_before")).alias("ratio"))


def _read(**values):
    base = dict.fromkeys(READ_COLUMNS) | {"ticker": "AAAA3", "data_marca_cotahist": "2020-05-05", "documento_tipo": "IPE", "documento_data_entrega": "2020-04-30",
                                         "url": "https://x?numProtocolo=123&y=1", "sha256": "ab"}
    return pl.DataFrame([base | values], schema=dict.fromkeys(READ_COLUMNS, pl.String)).head(1 if values else 0)


def test_the_ratio_of_the_fre_enters_when_the_price_agrees():
    found, missing = montar.events(_series(), _fre((date(2020, 4, 30), "Desdobramento", "1", "2020-06-01", 100e6, 200e6)), _read(), NO_DECISION)
    assert missing.is_empty() and found.select("action", "value", "com_date", "ex", "source_id").rows() == [("DESDOBRAMENTO", "100", "2020-05-04", "2020-05-05", "fre1")]


@pytest.mark.parametrize("rows, cause", [
    ([], "nenhum evento"),
    ([(date(2019, 4, 30), "Desdobramento", "1", "2020-06-01", 100e6, 200e6)], "nenhum evento"),  # aprovado mais de 120 dias antes
    ([(date(2020, 4, 30), "Desdobramento", "1", "2020-06-01", 100e6, 1000e6)], "não explica o preço"),
    ([(date(2020, 4, 30), "Desdobramento", "1", "2020-06-01", 100e6, 197.3e6)], "não é exata"),  # a quantidade mudou também por outro motivo
    ([(date(2020, 4, 30), "Bonificação", "1", "2020-06-01", 100e6, 199.99e6)], "não é exata"),  # quase redonda: bonificação com cancelamento
    ([(date(2020, 4, 30), "Bonificação", "1", "2020-06-01", 100e6, 197.3e6), (date(2020, 4, 30), "Bonificação", "2", "2020-07-01", 100e6, 199.1e6)], "muda entre documentos"),
])
def test_without_a_clear_document_the_series_stays_broken(rows, cause):
    found, missing = montar.events(_series(), _fre(*rows), _read(), NO_DECISION)
    assert found.is_empty() and cause in missing["cause"][0]


def test_the_most_recent_approval_is_the_one_of_the_day():
    rows = [(date(2020, 2, 10), "Grupamento", "1", "2020-06-01", 100e6, 40e6), (date(2020, 5, 4), "Grupamento", "1", "2020-06-01", 30e6, 10e6)]
    found, _ = montar.events(_series(1.0, 2.9), _fre(*rows), _read(), NO_DECISION)
    assert found["action"][0] == "GRUPAMENTO" and float(found["value"][0]) == pytest.approx(1 / 3)


def test_the_read_document_wins_over_the_fre_and_a_leftover_mark_changes_nothing():
    fre = _fre((date(2020, 4, 30), "Desdobramento", "1", "2020-06-01", 100e6, 200e6))
    found, _ = montar.events(_series(), fre, _read(tipo_evento="bonificacao", razao_novas_por_antiga="1.9"), NO_DECISION)
    assert found.select("action", "source_id").row(0) == ("BONIFICACAO", "p123") and float(found["value"][0]) == pytest.approx(90)
    found, _ = montar.events(_series(10, 9.9), fre, _read(tipo_evento="outro", razao_novas_por_antiga="1"), NO_DECISION)
    assert found.select("action", "value").rows() == [("DESDOBRAMENTO", "0")]


def test_another_security_is_not_a_ratio_and_a_redeemed_share_is_cash():
    fre = _fre((date(2020, 4, 30), "Desdobramento", "1", "2020-06-01", 100e6, 200e6))
    found, missing = montar.events(_series(), fre, _read(tipo_evento="bonificacao", razao_novas_por_antiga="1", ativo_distribuido="ações preferenciais (PN)"), NO_DECISION)
    assert found.is_empty() and "outro papel" in missing["cause"][0]
    found, _ = montar.events(_series(10, 9), fre, _read(tipo_evento="bonificacao", razao_novas_por_antiga="1", data_aprovacao="2020-04-30",
                                                        ativo_distribuido="ação preferencial resgatável, resgatada de imediato por R$ 0,75 cada"), NO_DECISION)
    assert found.select("kind", "action", "value").rows() == [("stock", "DESDOBRAMENTO", "0"), ("cash", "REST CAP DIN", "0.75")]
    suspended = pl.DataFrame([("C", "2020-05-05", "suspender")], schema=NO_DECISION.schema, orient="row")
    assert "suspendeu" in montar.events(_series(), fre, _read(), suspended)[1]["cause"][0]


def test_the_engine_reads_the_new_rows():
    """Teka, grupamento de 100 para 1 de 28/01/2016, e Oi, ação resgatável de 20/08/2012: a série deixa de quebrar e o retorno do dia usa a razão e o dinheiro."""
    table = ROOT / "versionado/live/eventos_documentados/eventos_documentados.csv"
    empty_cash = [{"company_id": "X", "typeStock": "ON", "corporateAction": "DIVIDENDO", "lastDatePriorEx": "01/01/2020", "valueCash": "1", "quotedPerShares": "1", "dateApproval": "01/01/2020"}]

    def day(symbol, company, share_type, days, prices, marks, cash_b3=()):
        ticker = symbol.removesuffix(".B3")
        bars = pl.DataFrame({"provider_symbol": [symbol] * 2, "company_id": [company] * 2, "share_type": [share_type] * 2, "isin": ["I"] * 2, "date": days, "close": prices,
                             "source_ticker": [ticker] * 2, "dist_number": [1, 2], "share_spec": [share_type, f"{share_type} E{marks}"]})
        cash, stock = market.documented_records(table, bars)
        s, _ = total_return(bars, cash_events(empty_cash + cash + list(cash_b3)), stock_events(stock), marker_breaks=True, cash_formula="canonical")
        assert s["break_reason"][1] is None
        return s["adjusted_close"][1] / s["adjusted_close"][0]

    assert day("TEKA4.B3", "BR_CVM_011223", "PN", [date(2016, 1, 27), date(2016, 1, 28)], [.06, 5.0], "G") == pytest.approx(.05 / .06)
    dividend = {"company_id": "BR_CVM_011312", "typeStock": "ON", "corporateAction": "DIVIDENDO", "lastDatePriorEx": "17/08/2012", "valueCash": "0,30957747396",
                "quotedPerShares": "1", "dateApproval": "10/08/2012"}
    assert day("OIBR3.B3", "BR_CVM_011312", "ON", [date(2012, 8, 17), date(2012, 8, 20)], [9.97, 9.04], "DB", [dividend]) == pytest.approx((9.04 + .30957747396 + .300168346034) / 9.97)


def test_the_saved_tables_agree():
    new = pl.read_csv(FOLDER / "eventos.csv", infer_schema=False)
    assert new.select("kind", "provider_symbol", "com_date").is_unique().all()
    assert new.filter(pl.col("value").cast(pl.Float64) < 0).is_empty() and new.filter((pl.col("action") == "GRUPAMENTO") & (pl.col("value").cast(pl.Float64) >= 1)).is_empty()
    windows = pl.read_csv(FOLDER / "janelas.csv")
    assert windows.filter(pl.col("difference").abs() > 1).select("ticker", "formation_date").sort("ticker", "formation_date").rows() == [
        ("CMIG3", "2012-03-31"), ("OIBR3", "2012-06-30"), ("OIBR3", "2012-12-31"), ("TEKA4", "2015-12-31")]


def test_the_amount_paid_tells_whether_the_dividend_is_per_old_share():
    monkey = importlib.util.spec_from_file_location("proventos_no_dia", FOLDER / "proventos.py")
    proventos = importlib.util.module_from_spec(monkey)
    monkey.loader.exec_module(proventos)
    assert proventos.basis(98.0, 1.0, 100.0, 2.0) == "antiga" and proventos.basis(196.0, 1.0, 100.0, 2.0) == "nova"
    assert proventos.basis(150.0, 1.0, 100.0, 2.0) is None and proventos.basis(99.0, 1.0, 100.0, 1.03) is None  # as duas servem
    halves = [{"amount": 50.0, "paid_on": date(2020, 6, 30), "document": 1}, {"amount": 50.0, "paid_on": date(2020, 12, 30), "document": 1}, {"amount": 7.0, "paid_on": date(2020, 8, 1), "document": 1}]
    assert [a for a, _, _ in proventos.payments(halves)] == [50.0, 50.0, 7.0, 100.0]
    table = pl.read_csv(FOLDER / "proventos_no_dia.csv")
    assert dict(table["base"].value_counts().iter_rows()) == {"antiga": 23, "sem prova": 26}


def test_the_dividends_read_in_the_balance_sheets_of_fras_le():
    """O quadro dos balanços bate com as atas que já davam a PN (a ON recebe 1/1,1 dela), e a errata da janela de 12/2021 vem da série sem dia ex no trimestre."""
    folder = ROOT / "versionado/audits/proventos_fras_le_20261224"
    read = pl.read_csv(folder / "proventos.csv", infer_schema=False)
    table = pl.read_csv(ROOT / "versionado/live/eventos_documentados/eventos_documentados.csv", infer_schema=False)
    cash = table.filter((pl.col("code") == "FRAS") & (pl.col("kind") == "cash"))
    minutes = cash.filter(pl.col("source_id").str.starts_with("p"))  # as sete atas da v11
    assert cash.filter(~pl.col("source_id").str.starts_with("p")).equals(read) and minutes.height == 7 and cash.select("provider_symbol", "com_date").is_unique().all()
    # a DFP de 2022 dá os dois JCP do ano somados e as condições da oferta
    assert set(read["source_id"]) | {"123730"} == set(pl.read_csv(folder / "documentos.csv", infer_schema=False)["id_rad"])
    on = {d: float(v) for d, v in read.filter(pl.col("share_type") == "ON").select("com_date", "value").iter_rows()}
    own = {d: float(v) for d, v in cash.filter(pl.col("share_type") == "PN").select("com_date", "value").iter_rows()}
    assert all(on[d] == pytest.approx(v / 1.1, abs=2e-5) for d, v in own.items() if d in on)
    windows = pl.read_csv(folder / "janelas.csv")
    assert windows.height == 41 and windows["b3_pct"].null_count() == 0
    assert windows.filter(pl.col("diferenca").abs() > .1).select("formation_date", "v17_pct", "b3_pct").rows() == [("2016-06-30", 41.2344, 41.1209), ("2021-12-31", 7.6987, 5.0735)]


def test_the_ratios_and_the_rights_read_in_the_notices():
    folder = ROOT / "versionado/audits/avisos_ipe_20261224"
    new = pl.read_csv(folder / "eventos.csv", infer_schema=False)
    table = pl.read_csv(ROOT / "versionado/live/eventos_documentados/eventos_documentados.csv", infer_schema=False)
    after = pl.read_csv(ROOT / "versionado/audits/distribuicao_sem_marca_20261224/eventos.csv", infer_schema=False).height
    assert new.height == 12 and table.slice(table.height - after - 12, 12).equals(new) and table.filter(pl.col("kind") == "stock").select("provider_symbol", "com_date", "action").is_unique().all()
    windows = pl.read_csv(folder / "janelas.csv")
    assert windows.height == 6 and windows["return_b3_pct"].null_count() == 0 and windows["difference"].abs().max() < .25  # a razão errada daria outro retorno

    spec = importlib.util.spec_from_file_location("avisos_ipe", folder / "medir.py")
    notices = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(notices)
    rights = pl.read_csv(folder / "direitos_janelas.csv")
    for r in rights.iter_rows(named=True):
        theoretical = abs(r["sem_o_direito_pct"] - r["v17_pct"]) > .05
        prices, ratios = ([float(x) for x in (r[c] or "").split(";") if x] for c in ("preco_do_direito", "novas_por_acao"))
        measured = len(prices) == len(ratios) > 0 and all(notices.usable(k, p, r["banda_um_tique"]) for k, p in zip(ratios, prices))
        floor = any(notices.at_floor(k, p, r["banda_um_tique"]) for k, p in zip(ratios, prices))
        assert r["decisao"] == notices.decide(measured, r["diferenca"] or 0, theoretical, r["outra_quebra"], floor)
    # preço mínimo com um tique que vale pouco mede; com um tique de mais de 1 ponto, não; acima do mínimo, a banda não impede (VIVR3 03/2020 no E10)
    assert notices.usable(.2, .01, .02) and not notices.usable(.9, .01, 1.56) and notices.usable(.9, .02, 1.56) and not notices.usable(.9, None, .1)
    two = rights.filter(pl.col("dia_ex").str.contains(";")).row(0, named=True)
    assert (two["ticker"], two["preco_do_direito"], two["com_o_direito_pct"], two["decisao"]) == ("IFCM3", "0.01;0.25", -23.6956, "manter")
    assert rights.filter(pl.col("decisao") == "corrigir").select("ticker", "formation_date").rows() == [
        ("RSID3", "2012-09-30"), ("PFRM3", "2015-12-31"), ("PFRM3", "2016-12-31"), ("PDGR3", "2017-12-31"), ("PFRM3", "2017-12-31"), ("PDGR3", "2020-12-31"), ("JALL3", "2023-06-30")]
    assert rights.filter(pl.col("decisao") == "suspender")["ticker"].to_list() == ["PDGR3", "REDE3", "PDGR3", "PDGR3"]


def test_the_other_class_gets_the_event_it_missed_without_a_trade_on_the_ex_date():
    """A classe sem negócio no dia ex volta sem a marca da B3: a linha cai no pregão em que ela volta, e o retorno do dia perde o salto da mudança de quantidade."""
    folder = ROOT / "versionado/audits/distribuicao_sem_marca_20261224"
    new = pl.read_csv(folder / "eventos.csv", infer_schema=False)
    checked = pl.read_csv(folder / "conferencia.csv", try_parse_dates=True)
    path = ROOT / "versionado/live/eventos_documentados/eventos_documentados.csv"
    table = pl.read_csv(path, infer_schema=False)
    assert new.height == 16 and table.tail(16).equals(new) and new.select("provider_symbol", "com_date").rows() == checked.select("provider_symbol", pl.col("com_date").cast(pl.String)).rows()
    # a outra classe da companhia já tinha o mesmo ato, ou as duas entram aqui
    acts = table.filter(pl.col("kind") == "stock").group_by("company_id", "approved_on", "action").agg(pl.col("share_type").n_unique().alias("n"))
    alone = new.join(acts, on=["company_id", "approved_on", "action"]).filter(pl.col("n") < 2)["provider_symbol"].to_list()
    assert alone == ["MTIG4.B3"]  # a ON não tem pregão depois do grupamento de 2016
    for e, c in zip(new.iter_rows(named=True), checked.iter_rows(named=True)):
        bars = pl.DataFrame({"provider_symbol": [e["provider_symbol"]] * 2, "company_id": [e["company_id"]] * 2, "share_type": [e["share_type"]] * 2, "isin": ["I"] * 2,
                             "date": [c["pregao_anterior"], c["pregao"]], "close": [c["fechamento_anterior"], c["fechamento"]]})
        _, stock = market.documented_records(path, bars)
        cash = cash_events([{"company_id": "X", "typeStock": "ON", "corporateAction": "DIVIDENDO", "lastDatePriorEx": "01/01/2020", "valueCash": "1", "quotedPerShares": "1", "dateApproval": "01/01/2020"}])
        s, _ = total_return(bars, cash, stock_events(stock), cash_formula="canonical")
        assert 100 * (s["adjusted_close"][1] / s["adjusted_close"][0] - 1) == pytest.approx(c["retorno_com_evento_pct"], abs=1e-3), e["provider_symbol"]
        assert abs(c["retorno_com_evento_pct"]) < 30 and (e["action"] == "BONIFICACAO" or c["retorno_sem_evento_pct"] > 300)


def test_the_dexco_bonus_the_b3_does_not_return_is_the_one_of_the_quantity():
    """A bonificação de 15/12/2021 veio com dividendo e JCP na mesma data: sem a linha, a marca X parece explicada pelo dinheiro, e o dia cai 9,7% em vez de 1,3%."""
    path = ROOT / "versionado/live/eventos_documentados/eventos_documentados.csv"
    row = pl.read_csv(path, infer_schema=False).filter((pl.col("company_id") == "BR_CVM_021091") & (pl.col("com_date") == "2021-12-14")).row(0, named=True)
    quantity = pl.read_csv(ROOT / "versionado/insumos/ff3/eventos_data_ex_2_25.csv", infer_schema=False).filter(pl.col("company_id") == "BR_CVM_021091").row(0, named=True)
    assert quantity["data_ex"] == "2021-12-15" and quantity["sha256"] in row["note"] and 1 + float(row["value"]) / 100 == pytest.approx(float(quantity["razao"]))
    bars = pl.DataFrame({"provider_symbol": ["DXCO3.B3"] * 2, "company_id": ["BR_CVM_021091"] * 2, "share_type": ["ON"] * 2, "isin": ["BRDXCOACNOR8"] * 2,
                         "date": [date(2021, 12, 14), date(2021, 12, 15)], "close": [19.47, 16.3]})
    paid = {"company_id": "BR_CVM_021091", "typeStock": "ON", "lastDatePriorEx": "14/12/2021", "quotedPerShares": "1", "dateApproval": "09/12/2021"}
    cash = cash_events([{**paid, "corporateAction": "DIVIDENDO", "valueCash": "0,246543"}, {**paid, "corporateAction": "JRS CAP PROPRIO", "valueCash": "1,034144"}])
    _, stock = market.documented_records(path, bars)
    s, _ = total_return(bars, cash, stock_events(stock), cash_formula="canonical")
    assert s["adjusted_close"][1] / s["adjusted_close"][0] == pytest.approx((16.3 * 1.1 + 1.280687) / 19.47, abs=1e-6)
