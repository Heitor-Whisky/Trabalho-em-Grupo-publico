"""A extensão do mercado de uma formação por uma safra nova (marketdata/live/mercado_estendido.py; fase F, B7)."""
import json
import sys
from pathlib import Path

import polars as pl
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_live_market import DAYS, build as series_of, chart, events, quotes  # noqa: E402

from marketdata.live import market, mercado_estendido as me  # noqa: E402

CUT = DAYS[5]
CLOSES = [10.0, 10.2, 10.1, 10.4, 10.3, 10.6, 10.0, 10.1, 10.2, 10.3]


@pytest.fixture
def world(tmp_path, monkeypatch):
    """Uma formação com um papel vivo até o corte e uma safra com mais quatro pregões."""
    q = quotes(CLOSES)
    data = tmp_path / "mercado"
    for d in ("a", "b", "cotahist", "eventos", "yahoo/x"):
        (data / d).mkdir(parents=True)
    old = q.filter(pl.col("date") <= CUT)
    series = series_of(old, *events())
    series.write_parquet(data / "a/series_b3.parquet")
    series.write_parquet(data / "b/series_b3.parquet")
    series.write_parquet(data / "suplementares.parquet")
    old.select(pl.lit("ABCD3.B3").alias("provider_symbol"), "date", "financial_volume", pl.col("volume").alias("quantity"), "trades",
               pl.col("ticker").alias("source_ticker"), "bdi_code").write_parquet(data / "volumes.parquet")
    n = len(CLOSES)
    market.yahoo_capture(chart(tmp_path / "antiga.json", "ABCD3.SA", DAYS[:6], CLOSES[:6], CLOSES[:6]), "ABCD3.SA", DAYS[0], CUT, "BR1").write_parquet(data / "precos.parquet")
    chart(data / "yahoo/x/chart.json", "ABCD3.SA", DAYS[:n], [c * .9 for c in CLOSES], CLOSES)
    pl.DataFrame({"provider_symbol": ["ABCD3.SA", "NOVO3.SA"], "snapshot": ["mercado\\yahoo\\x"] * 2, "status": ["observed"] * 2}).write_csv(data / "yahoo/fontes.csv")
    (data / "cotahist/manifest.json").write_text(json.dumps({"vista": {"ultimo_pregao": DAYS[n - 1].isoformat()}}), encoding="utf8")
    pl.DataFrame({"code": ["ABCD"], "typeStock": ["ON"], "corporateAction": ["DIVIDENDO"], "lastDatePriorEx": ["01/01/2000"], "valueCash": ["0,1"], "quotedPerShares": ["1"],
                  "dateApproval": ["01/01/2000"]}).write_parquet(data / "eventos/eventos_dinheiro.parquet")
    pl.DataFrame({"code": ["ABCD"], "isinCode": ["X"], "label": ["GRUPAMENTO"], "factor": ["2"], "lastDatePrior": ["01/01/2000"], "approvedOn": ["01/01/2000"],
                  "assetIssued": ["X"]}).write_parquet(data / "eventos/eventos_acoes.parquet")
    (data / "documentados.csv").write_text("kind\n", encoding="utf8")
    (data / "formacao.json").write_text(json.dumps({"inputs": {"prices": "precos.parquet", "liquidity_volumes": "volumes.parquet", "supplementary_prices": "suplementares.parquet",
                                                               "signal_reference_series": ["a/series_b3.parquet", "b/series_b3.parquet"]}}), encoding="utf8")
    monkeypatch.setattr(me, "vintage_vista", lambda root, vintage: [])
    monkeypatch.setattr(market, "vista_quotes", lambda paths, tickers, bdi, alert_bdi=(), start=None, end=None: q.filter(pl.col("ticker").is_in(tickers)))
    cfg = {"formacao": "mercado/formacao.json", "corte": CUT.isoformat(), "cotahist": "mercado/cotahist", "eventos": "mercado/eventos", "yahoo": "mercado/yahoo",
           "documentados": "mercado/documentados.csv", "parcelas": None, "formula_dia_ex": "reinvest",
           "series": {"a/series_b3.parquet": {"bdi": "v1", "alerta": [], "documentados": False}, "b/series_b3.parquet": None}}
    return tmp_path, cfg


def test_o_arquivo_anterior_vem_primeiro_sem_mudanca_e_a_safra_depois(world):
    root, cfg = world
    out = root / "saida"
    manifest = me.build(cfg, root, out)
    for new, old in (("precos.parquet", "precos.parquet"), ("volumes_liquidez.parquet", "volumes.parquet"), ("series/a.parquet", "a/series_b3.parquet"),
                     ("series_b3_formacao.parquet", "suplementares.parquet")):
        frame, frozen = pl.read_parquet(out / new), pl.read_parquet(root / "mercado" / old)
        assert frame.head(frozen.height).equals(frozen) and frame["date"].to_list()[frozen.height:] == DAYS[6:10], new
        assert manifest["saidas"][new]["linhas_depois_do_corte"] == 4
    adjusted = pl.read_parquet(out / "precos.parquet")["adjusted_close"].to_list()
    assert adjusted == pytest.approx(CLOSES)  # a captura em outro nível volta ao do arquivo congelado
    swapped = json.loads((out / "insumos.json").read_text("utf8"))
    assert swapped["signal_reference_series"] == ["series/a.parquet", {"sem_mudanca": "b/series_b3.parquet"}]
    assert pl.read_csv(out / "fontes_extensao.csv")["provider_symbol"].to_list() == ["ABCD3.SA"]
    assert all(me.against(manifest, me.build(cfg, root, root / "de_novo")).values())
    changed = json.loads(json.dumps(manifest))
    changed["saidas"]["precos.parquet"]["sha256"] = "outro"
    assert [n for n, same in me.against(manifest, changed).items() if not same] == ["precos.parquet"]
    with pytest.raises(SystemExit, match="pasta nova"):
        me.build(cfg, root, out)


def test_a_montagem_para_no_corte_errado_e_na_serie_sem_receita(world):
    root, cfg = world
    with pytest.raises(SystemExit, match="não no corte"):
        me.build(cfg | {"corte": DAYS[4].isoformat()}, root, root / "s1")
    with pytest.raises(SystemExit, match="no corte .* ou antes"):
        me.build(cfg | {"corte": DAYS[9].isoformat()}, root, root / "s2")
    with pytest.raises(SystemExit, match="tem 0 entradas"):
        me.build(cfg | {"series": {"a/series_b3.parquet": None}}, root, root / "s3")
    with pytest.raises(SystemExit, match="serve a duas|tem 1|não é série"):
        me.build(cfg | {"series": cfg["series"] | {"c/series_b3.parquet": None}}, root, root / "s4")
    for bad in ({"formula_dia_ex": "outra"}, {"extra": 1}, {"series": {"a/series_b3.parquet": {"bdi": "v3", "alerta": [], "documentados": False}}}):
        with pytest.raises(SystemExit):
            me.validate(cfg | bad)


def test_parcelas_iguais_somam_com_prova_e_a_repeticao_sem_prova_vai_a_fila(world):
    root, cfg = world
    record = lambda day, value: {"code": "ABCD", "typeStock": "ON", "corporateAction": "DIVIDENDO", "lastDatePriorEx": day.strftime("%d/%m/%Y"), "valueCash": value,
                                 "quotedPerShares": "1", "dateApproval": "01/06/2026"}
    (root / "mercado/eventos_novos").mkdir()
    pl.read_parquet(root / "mercado/eventos/eventos_acoes.parquet").write_parquet(root / "mercado/eventos_novos/eventos_acoes.parquet")
    pl.DataFrame([record(DAYS[6], "0,1")] * 2 + [record(DAYS[7], "0,2")] * 2).write_parquet(root / "mercado/eventos_novos/eventos_dinheiro.parquet")
    company = pl.read_parquet(root / "mercado/a/series_b3.parquet")["company_id"][0]
    proven = {"company_id": company, **{k: v for k, v in record(DAYS[6], "0,1").items() if k != "code"}, "n": 2, "conta": 2, "prova": "yahoo"}
    pl.DataFrame([proven]).write_csv(root / "mercado/parcelas.csv")
    me.build(cfg | {"eventos": ["mercado/eventos", "mercado/eventos_novos"], "parcelas": "mercado/parcelas.csv"}, root, root / "s")
    paid = pl.read_parquet(root / "s/series/a.parquet").filter(pl.col("cash_per_share") > 0)
    assert paid.select("date", "cash_per_share").rows() == [(DAYS[7], pytest.approx(.2)), (DAYS[8], pytest.approx(.2))]
    line = pl.read_csv(root / "s/fila_mercado.csv").filter(pl.col("tipo") == "provento_repetido_sem_prova")
    assert line.select("item", "data").rows() == [("ABCD3.B3", DAYS[7].isoformat())]
    with pytest.raises(SystemExit, match="lista de pastas"):
        me.validate(cfg | {"eventos": []})


def test_a_serie_congelada_tem_de_estar_na_formula_declarada():
    from cadeia_sintetica import TICKERS, b3_series
    from datetime import date
    import tempfile
    with tempfile.TemporaryDirectory() as folder:
        company, ticker = next(iter(TICKERS.items()))
        days = [date(2021, 8, d) for d in (9, 10, 11)]
        prices = Path(folder) / "precos.parquet"
        pl.concat([pl.DataFrame({"provider_symbol": t + ".SA", "date": days, "close": [10.0, 9.5, 9.6]}) for t in TICKERS.values()]).write_parquet(prices)
        series = {f: pl.read_parquet(b3_series(prices, Path(folder) / f"{f}.parquet", {(company, "2021-08-10"): .1}, formula=f)) for f in me.FORMULAS}
    for formula, other in (me.FORMULAS, me.FORMULAS[::-1]):
        assert me.ex_day_formula(series[formula], formula, "a") == []
        with pytest.raises(SystemExit, match=f"está na fórmula {formula}"):
            me.ex_day_formula(series[formula], other, "a")


def test_a_fila_lista_o_que_a_emenda_nao_resolve():
    empty = {"without_new_bars": [], "frozen_disagrees": []}
    report = {"series_b3": {"a": empty | {"breaks": [{"provider_symbol": "A.B3", "date": "2026-07-01", "break_reason": "unrecorded_cash_event"}], "isin_changed": [],
                                          "splice_revisions": [{"provider_symbol": "B.B3", "column": "close", "frozen": 1.0, "recomputed": 2.0}]}},
              "volumes": empty | {"without_new_bars": ["C.B3"]},
              "yahoo": {"without_capture": ["D.SA"], "without_overlap": [], "frozen_disagrees": [], "close_differs": [{"provider_symbol": "E.SA", "frozen": 1.0, "capture": 10.0}]}}
    assert dict(me.queue(report, CUT).select("tipo", "item").iter_rows()) == {
        "quebra_de_segmento": "A.B3", "revisao_na_emenda": "B.B3", "sem_barra_nova": "C.B3", "yahoo_sem_captura": "D.SA", "yahoo_close_em_outra_escala": "E.SA"}


def test_a_configuracao_da_prova_do_bloco8_cobre_as_series_da_v17():
    root = Path(__file__).resolve().parents[1]
    cfg = me.validate(json.loads((root / "config/mercado/bloco8_prova.json").read_text("utf8")))
    inputs = json.loads((root / cfg["formacao"]).read_text("utf8"))["inputs"]
    plan = me.recipes(inputs["signal_reference_series"], cfg["series"])
    old = json.loads((root / "versionado/insumos/formacao/mercado_bloco8/manifest.json").read_text("utf8"))
    expected = {n for n in old["saidas"] if n.startswith("series/")}
    assert {f"series/{n.removesuffix('/series_b3.parquet').replace('/', '__')}.parquet" for _, n, spec in plan if spec} == expected
    assert cfg["corte"] == old["corte"]


def so_b3(root, cfg, index=True):
    """A mesma safra sem o Yahoo: a série da B3 na fórmula canônica dá os preços, e um csv, o índice."""
    data = root / "mercado"
    s = series_of(quotes(CLOSES), *events()).with_columns(pl.lit("ABCD3.B3").alias("provider_symbol"))
    s.write_parquet(data / "canonica.parquet")
    frozen = pl.read_parquet(data / "precos.parquet")
    frozen = pl.concat([frozen, frozen.with_columns(pl.lit("^BVSP").alias("provider_symbol"), pl.lit(100.0).alias("adjusted_close"))])
    frozen.write_parquet(data / "precos.parquet")
    pl.DataFrame({"date": [DAYS[9]], "close": [110.0], "fonte": ["página de estatísticas da B3"]}).write_csv(data / "indice.csv")
    return cfg | {"yahoo": None, me.B3_PRICES: {"serie": "mercado/canonica.parquet", "indice": "mercado/indice.csv" if index else None}}


def test_sem_o_yahoo_o_preco_segue_a_serie_da_b3_e_o_indice_o_documento(world):
    root, cfg = world
    frozen = pl.read_parquet(root / "mercado/precos.parquet")
    me.build(so_b3(root, cfg), root, root / "saida")
    new = pl.read_parquet(root / "saida/precos.parquet")
    share, index = (new.filter(pl.col("provider_symbol") == s).sort("date") for s in ("ABCD3.SA", "^BVSP"))
    assert share.head(frozen.height).equals(frozen) and share["date"].to_list()[frozen.height:] == DAYS[6:10]
    b3 = pl.read_parquet(root / "mercado/canonica.parquet").sort("date")["adjusted_close"].to_list()
    assert share["adjusted_close"][-1] / share["adjusted_close"][5] == pytest.approx(b3[9] / b3[5])
    assert not share["adjusted_close_returned"].to_list()[-1] and index["adjusted_close"][-1] == 110.0 and index["date"][-1] == DAYS[9]
    assert set(pl.read_csv(root / "saida/fontes_extensao.csv")["snapshot"]) == {"mercado/canonica.parquet", "mercado/indice.csv"}


def test_sem_o_indice_ele_vai_a_fila_e_o_papel_segue(world):
    root, cfg = world
    me.build(so_b3(root, cfg, index=False), root, root / "saida")
    queue = pl.read_csv(root / "saida/fila_mercado.csv", infer_schema_length=0)
    assert queue.filter(pl.col("tipo") == "yahoo_sem_captura")["item"].to_list() == ["^BVSP"]


def yahoo_frozen(prices):
    n = len(prices)
    return pl.DataFrame({"provider_symbol": ["ABCD3.SA"] * n, "date": list(prices), "adjusted_close": list(prices.values()), "volume": [1] * n, "isin": ["BR1"] * n,
                         "currency": ["BRL"] * n, "timezone": ["x"] * n})


def test_o_provento_entre_o_ultimo_negocio_e_o_corte_conta_uma_vez():
    """Provento de 10% com dia ex em DAYS[2], sem negócio: o ajustado do Yahoo já anda nesse dia, e o da B3 só no negócio seguinte."""
    frozen = yahoo_frozen({DAYS[1]: 9.0, DAYS[2]: 10.0})
    bars = pl.DataFrame({"provider_symbol": ["ABCD3.B3"] * 2, "date": [DAYS[1], DAYS[3]], "adjusted_close": [90.0, 100.0], "volume": [9] * 2, "isin": ["BR1"] * 2,
                         "adjustment_segment": [1, 1], "break_reason": pl.Series([None, None], dtype=pl.String)})
    tail, _ = me.b3_prices(frozen, bars, DAYS[2], DAYS[3])
    assert tail["adjusted_close"].to_list() == pytest.approx([10.0])


def test_o_papel_com_pregao_na_b3_que_o_congelado_nao_tem_nao_se_estende():
    frozen = yahoo_frozen({DAYS[1]: 5.0})
    bars = pl.DataFrame({"provider_symbol": ["ABCD3.B3"] * 3, "date": [DAYS[1], DAYS[2], DAYS[3]], "adjusted_close": [10.0, 11.0, 12.0], "volume": [9] * 3, "isin": ["BR1"] * 3,
                         "adjustment_segment": [1] * 3, "break_reason": pl.Series([None] * 3, dtype=pl.String)})
    tail, report = me.b3_prices(frozen, bars, DAYS[2], DAYS[3])
    assert not tail.height
    assert report["frozen_disagrees"] == [{"provider_symbol": "ABCD3.SA", "ultima_congelada": DAYS[1].isoformat(), "barras_antes_do_corte": 1}]


def test_o_preco_da_b3_para_no_pregao_em_que_a_serie_quebra():
    frozen = yahoo_frozen({DAYS[1]: 5.0, DAYS[2]: 5.0})
    bars = pl.DataFrame({"provider_symbol": ["ABCD3.B3"] * 4, "date": [DAYS[1], DAYS[3], DAYS[4], DAYS[5]], "adjusted_close": [10.0, 11.0, 50.0, 51.0], "volume": [9] * 4,
                         "isin": ["BR1"] * 4, "adjustment_segment": [1, 1, 2, 2], "break_reason": [None, None, "unrecorded_cash_event", None]})
    tail, report = me.b3_prices(frozen, bars, DAYS[2], DAYS[5])
    assert tail["date"].to_list() == [DAYS[3]] and tail["adjusted_close"].to_list() == [5.5]  # sem negócio no corte, a B3 parte do anterior
    assert report["stopped_at_break"] == [{"provider_symbol": "ABCD3.SA", "date": DAYS[4].isoformat(), "break_reason": "unrecorded_cash_event"}]


@pytest.mark.parametrize("change", [{"yahoo": None}, {me.B3_PRICES: {"serie": "x", "indice": None}}, {"yahoo": None, me.B3_PRICES: {"serie": "x"}}])
def test_ou_o_yahoo_ou_a_serie_da_b3_nunca_os_dois(world, change):
    root, cfg = world
    with pytest.raises(SystemExit, match="yahoo"):
        me.build(cfg | change, root, root / "saida")


def test_a_serie_da_b3_de_outra_safra_para(world):
    root, cfg = world
    cfg = so_b3(root, cfg)
    pl.read_parquet(root / "mercado/canonica.parquet").filter(pl.col("date") < DAYS[9]).write_parquet(root / "mercado/curta.parquet")
    cfg[me.B3_PRICES]["serie"] = "mercado/curta.parquet"
    with pytest.raises(SystemExit, match="mesma safra"):
        me.build(cfg, root, root / "saida")
