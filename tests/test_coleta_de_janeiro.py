"""A coleta de mercado de janeiro: ZIPs baixados à mão, retomada no mesmo dia, licença e o que ainda não saiu nas fontes (ensaio de 24/12/2026)."""
import json
import shutil
from datetime import date
from types import SimpleNamespace

import httpx
import polars as pl
import pytest

from marketdata.live import market_sources as ms, sources
from marketdata.sources.bcb.sgs import collect_series
from tests.test_live_market_sources import FakeYahoo, events_setup, yahoo_setup

HOJE = date(2027, 1, 5)


def cotahist_vintage(root, last="2027-01-04"):
    folder = root / "data/research/cotahist_b3_20270105"
    folder.mkdir(parents=True)
    (folder / "manifest.json").write_text(json.dumps({"vista": {"ultimo_pregao": last}}))
    return folder


def test_the_zips_a_person_downloaded_make_the_vintage_and_stay_where_they_are(tmp_path, sample_cotahist_zip):
    hand = tmp_path / "baixados"
    hand.mkdir()
    shutil.copyfile(sample_cotahist_zip, hand / "cotahist_a2023.zip")
    out = ms.renew_cotahist(tmp_path, date(2026, 11, 26), 2023, downloader=ms.LocalZips(hand))
    assert out["origem"] == "baixado à mão" and out["vista"]["linhas"] == 3 and (hand / "cotahist_a2023.zip").exists()


def test_a_missing_or_broken_zip_stops_without_a_vintage(tmp_path):
    hand = tmp_path / "baixados"
    hand.mkdir()
    with pytest.raises(RuntimeError, match="não está em"):
        ms.renew_cotahist(tmp_path, date(2026, 11, 26), 2023, downloader=ms.LocalZips(hand))
    (hand / "COTAHIST_A2023.ZIP").write_bytes(b"<html>")
    with pytest.raises(RuntimeError, match="ZIP inteiro"):
        ms.renew_cotahist(tmp_path, date(2026, 11, 26), 2023, downloader=ms.LocalZips(hand))
    assert not list((tmp_path / "data/research").glob("cotahist_b3_*"))


@pytest.mark.parametrize("first,last", [("2026-01-02", "2026-11-25"), ("2025-01-02", "2025-12-30")])
def test_an_old_year_that_is_not_whole_or_is_another_year_stops(tmp_path, monkeypatch, first, last):
    def parse(archive, target):
        year = archive.stem[-4:]
        target.parent.mkdir(parents=True, exist_ok=True)
        a, b = (first, last) if year == "2026" else ("2027-01-04", "2027-01-04")
        pl.DataFrame({"date": [b]}).write_parquet(target)
        return {"source_sha256": "a", "target_sha256": "b", "rows": 1, "first": a, "last": b, "other_market_lines_of_wrong_length": []}

    monkeypatch.setattr(ms.market, "parse_cotahist_vista", parse)
    (tmp_path / ms.OLD_VISTA).mkdir(parents=True)
    pl.DataFrame({"date": ["2026-10-01"]}).write_parquet(tmp_path / ms.OLD_VISTA / "COTAHIST_VISTA_2026.parquet")
    downloader = SimpleNamespace(download_file=lambda url, destination, **k: SimpleNamespace(success=True, error_message=None))
    with pytest.raises(ValueError, match="não é o ano 2026 inteiro"):
        ms.renew_cotahist(tmp_path, HOJE, downloader=downloader)
    assert not list((tmp_path / "data/research").glob("cotahist_b3_*"))


def test_b3_again_on_the_same_day_keeps_the_cotahist_and_goes_to_the_events(tmp_path, monkeypatch):
    cotahist_vintage(tmp_path)
    monkeypatch.setattr(ms, "cvm_mapping_sources", lambda root: None)
    monkeypatch.setattr(ms, "renew_cotahist", lambda *a, **k: pytest.fail("a safra do dia já existe"))
    monkeypatch.setattr(ms, "renew_events", lambda *a, **k: {"safra": "x"})
    out = ms.renew_b3(tmp_path, HOJE)
    assert out["cotahist"]["ja_existia"] and out["cotahist"]["vista"]["ultimo_pregao"] == "2027-01-04" and out["eventos"] == {"safra": "x"}


def test_events_without_the_month_that_just_closed_do_not_become_a_vintage(tmp_path, monkeypatch):
    from marketdata.sources.b3 import listed_companies

    config, _ = events_setup(tmp_path)
    com = ["30/10/2026"]

    def collect(folder, company_of, names, last, **kwargs):
        pl.DataFrame({"code": ["ABCD"], "lastDatePriorEx": com}).write_parquet(folder / "eventos_dinheiro.parquet")
        return {}

    monkeypatch.setattr(listed_companies, "collect_to_folder", collect)
    target = tmp_path / "data/research/eventos_b3_20261207"
    for n in (1, 2):  # a segunda tentativa começa do zero
        with pytest.raises(RuntimeError, match="11/2026"):
            ms.renew_events(tmp_path, date(2026, 12, 7), config=config)
        assert not target.exists() and target.with_name(f"{target.name}.sem_o_mes_{n}").exists() and not target.with_name(target.name + ".parcial").exists()
    com[0] = "30/11/2026"
    ms.renew_events(tmp_path, date(2026, 12, 7), config=config)
    assert target.exists()


class Refusing(FakeYahoo):
    """Recusa o índice nas primeiras ``refusals`` chamadas."""

    def __init__(self, research, refusals):
        super().__init__(research)
        self.refusals, self.refreshed = refusals, []

    def fetch(self, request, refresh=False):
        if refresh:
            self.refreshed.append(request.identifiers)
        for old in (p / "workspace/yahoo/k/s" for p in self.research.iterdir() if p.name.endswith(".parcial")):
            if old.exists():
                shutil.rmtree(old)
        tables, meta = super().fetch(request)
        self.refusals -= 1
        if self.refusals < 0:
            tables["coverage"] = tables["coverage"].with_columns(pl.lit("no_records_returned").alias("status"))
        return tables, meta


def test_yahoo_with_a_failed_request_stays_partial_and_the_next_run_completes_it(tmp_path):
    config, research = yahoo_setup(tmp_path), tmp_path / "data/research"
    fake = Refusing(research, 1)
    args = dict(today=date(2026, 11, 26), end=date(2026, 11, 25), config=config, source=fake)
    with pytest.raises(RuntimeError, match=r"\^BVSP"):
        ms.renew_yahoo(tmp_path, **args)
    assert not (research / "precos_yahoo_20261126").exists() and (research / "precos_yahoo_20261126.parcial").exists()
    out = ms.renew_yahoo(tmp_path, **args)
    assert out["pedidos_que_falharam"] == [] and (research / "precos_yahoo_20261126/precos.parquet").exists() and not (research / "precos_yahoo_20261126/a_refazer.json").exists()


def test_yahoo_without_the_last_session_of_a_share_that_traded_asks_for_it_again(tmp_path, monkeypatch):
    config, research = yahoo_setup(tmp_path), tmp_path / "data/research"
    monkeypatch.setattr(ms, "_traded_on", lambda root, day: {"ABCD3"})
    fake = Refusing(research, 0)
    args = dict(today=date(2026, 11, 28), end=date(2026, 11, 27), config=config, source=fake)  # a captura para em 25/11
    for _ in range(2):
        with pytest.raises(RuntimeError, match="ABCD3.SA"):
            ms.renew_yahoo(tmp_path, **args)
    assert fake.refreshed == [["ABCD3.SA"]]


def test_only_a_share_that_traded_or_an_index_misses_the_last_session():
    prices = pl.DataFrame({"provider_symbol": ["AAAA3.SA"], "date": [HOJE], "close": [1.0], "adjusted_close": [1.0]})
    observed = ["AAAA3.SA", "BBBB3.SA", "CCCC3.SA", "^BVSP"]
    assert ms.without_last_session(prices, observed, {"AAAA3", "BBBB3"}, HOJE) == ["BBBB3.SA", "^BVSP"]
    assert ms.without_last_session(prices, observed, None, HOJE) == ["^BVSP"]


def bcb(last_day):
    def handler(request):
        day = request.url.params["dataInicial"]
        if day.endswith("2027") and last_day is None:
            return httpx.Response(404)
        return httpx.Response(200, json=[{"data": last_day if day.endswith("2027") else "30/12/2026", "valor": "0.05"}])
    return httpx.MockTransport(handler)


def test_the_cdi_waits_for_the_last_session_and_then_completes(tmp_path):
    cotahist_vintage(tmp_path)
    folder = tmp_path / "data/research/cdi_bcb_20270105"
    with pytest.raises(RuntimeError, match="ainda não saiu"):
        sources.renew_cdi(tmp_path, HOJE, 2026, transport=bcb(None))
    assert not folder.exists()
    out = sources.renew_cdi(tmp_path, HOJE, 2026, transport=bcb("04/01/2027"))
    assert out["fim"] == "2027-01-04" and pl.read_parquet(folder / "cdi_diario.parquet").height == 2


def test_a_closed_year_that_answers_404_still_stops(tmp_path):
    with pytest.raises(httpx.HTTPStatusError):
        collect_series(tmp_path, 12, 2020, date(2020, 12, 31), transport=httpx.MockTransport(lambda request: httpx.Response(404)))


@pytest.mark.parametrize("fonte,licenca,message", [("b3", None, "licen"), ("yahoo", "  ", "licen"), ("cotahist", None, "--zips")])
def test_no_automated_collection_without_a_licence(monkeypatch, fonte, licenca, message):
    for name in ("renew_b3", "renew_yahoo", "renew_cotahist"):
        monkeypatch.setattr(ms, name, lambda *a, **k: pytest.fail("não pode coletar"))
    with pytest.raises(SystemExit, match=message):
        sources.run(SimpleNamespace(fonte=fonte, licenca=licenca, zips=None, fim=None, aceitar_faltas=False))


def test_the_licence_is_kept_with_the_vintage(monkeypatch, tmp_path):
    monkeypatch.setattr(ms, "renew_yahoo", lambda **k: {"safra": str(tmp_path)})
    sources.run(SimpleNamespace(fonte="yahoo", licenca="resposta do provedor de 04/01/2027", zips=None, fim=None, aceitar_faltas=False))
    assert json.loads((tmp_path / "licenca.json").read_text("utf8"))["licenca"].startswith("resposta")
