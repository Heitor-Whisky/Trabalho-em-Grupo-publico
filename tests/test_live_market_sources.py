import json
import shutil
from datetime import date
from types import SimpleNamespace

import polars as pl
import pytest

from marketdata.live import market, market_sources as ms


def test_issuer_codes_gives_a_shared_code_to_the_last_company():
    a = pl.DataFrame({"company_id": ["OLD", "OLD"], "date": [date(2014, 1, 2), date(2014, 6, 2)], "source_ticker": ["AMBV4", "AMBV4"],
                      "provider_symbol": ["AMBV4.B3", "AMBV4.B3"]})
    b = pl.DataFrame({"company_id": ["NEW", "NEW"], "date": [date(2013, 1, 2), date(2026, 9, 30)], "source_ticker": ["AMBV4", "ABEV3"],
                      "provider_symbol": ["ABEV3.B3", "ABEV3.B3"]})
    company_of, shared = ms.issuer_codes([a, b])
    assert company_of == {"AMBV": "OLD", "ABEV": "NEW"}
    assert [(s["code"], s["companhias"], s["escolhida"]) for s in shared] == [("AMBV", ["NEW", "OLD"], "OLD")]


def test_renew_cotahist_writes_a_new_dated_vintage_and_refuses_an_existing_one(tmp_path, sample_cotahist_zip, monkeypatch):
    class Downloader:
        def download_file(self, url, destination, **kwargs):
            shutil.copyfile(sample_cotahist_zip, destination)
            return SimpleNamespace(success=True, error_message=None)

    out = ms.renew_cotahist(tmp_path, date(2026, 11, 26), 2023, downloader=Downloader())
    folder = tmp_path / "data/research/cotahist_b3_20261126"
    assert out["safra"] == str(folder) and not (folder.with_name(folder.name + ".parcial")).exists()
    assert out["vista"]["linhas"] == 3 and out["vista"]["ultimo_pregao"] == "2023-01-02"
    assert pl.read_parquet(folder / "vista/COTAHIST_VISTA_2023.parquet").height == 3
    assert ms.latest_cotahist(tmp_path) == folder
    (tmp_path / ms.OLD_VISTA).mkdir(parents=True)
    for year in (2022, 2023):
        pl.DataFrame({"x": [1]}).write_parquet(tmp_path / ms.OLD_VISTA / f"COTAHIST_VISTA_{year}.parquet")
    assert [p.name for p in ms.vintage_vista(tmp_path)] == ["COTAHIST_VISTA_2022.parquet", "COTAHIST_VISTA_2023.parquet"]
    assert ms.vintage_vista(tmp_path)[-1].parent == folder / "vista"
    with pytest.raises(FileExistsError):
        ms.renew_cotahist(tmp_path, date(2026, 11, 26), 2023, downloader=Downloader())


def yahoo_setup(tmp_path):
    old = tmp_path / "data/research/precos_yahoo_v17/workspace"
    rows = []
    for symbol, binding in (("ABCD3.SA", {"isin": "BR1"}), ("^BVSP", {})):
        snap = old / symbol
        snap.mkdir(parents=True)
        (snap / "manifest.json").write_text(json.dumps({"query": {"symbol": symbol, "start": "2010-01-01", "binding": binding}}))
        rows.append({"provider_symbol": symbol, "status": "observed", "snapshot": str(snap.relative_to(tmp_path)).replace("/", "\\")})
    rows.append({"provider_symbol": "GONE3.SA", "status": "provider_symbol_not_found", "snapshot": "x"})
    pl.DataFrame(rows).write_csv(tmp_path / "data/research/precos_yahoo_v17/fontes.csv")
    config = tmp_path / "cfg/formacao.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"inputs": {"sources": "../data/research/precos_yahoo_v17/fontes.csv"}}))
    return config.relative_to(tmp_path)


class FakeYahoo:
    def __init__(self, research):
        self.research, self.request = research, None

    def fetch(self, request):
        self.request = request
        partial = next(p for p in self.research.iterdir() if p.name.endswith(".parcial"))
        snap = partial / "workspace/yahoo/k/s"
        snap.mkdir(parents=True)
        prices = pl.DataFrame({"provider_symbol": ["ABCD3.SA"], "isin": ["BR1"], "date": [date(2026, 11, 25)], "open": [1.0], "high": [1.0],
                               "low": [1.0], "close": [1.0], "adjusted_close": [1.0], "adjusted_close_returned": [True], "volume": [10.0],
                               "currency": ["BRL"], "timezone": ["America/Sao_Paulo"]})
        coverage = pl.DataFrame({"provider_symbol": ["ABCD3.SA", "^BVSP"], "status": ["observed_completeness_unknown", "provider_query_rejected"]})
        return ({"prices": prices, "coverage": coverage},
                {"snapshots": [{"path": str(snap), "status": "observed", "query": {"symbol": "ABCD3.SA"}, "hashes": {"chart.json": "h"}, "obtained_at": "t"}]})


def test_renew_yahoo_repeats_the_formation_request_up_to_a_closed_session(tmp_path):
    research = tmp_path / "data/research"
    config = yahoo_setup(tmp_path)
    with pytest.raises(ValueError, match="encerrado"):
        ms.renew_yahoo(tmp_path, date(2026, 11, 26), date(2026, 11, 26), config=config, source=FakeYahoo(research))
    fake = FakeYahoo(research)
    out = ms.renew_yahoo(tmp_path, date(2026, 11, 26), date(2026, 11, 25), config=config, source=fake)
    assert fake.request.identifiers == ["ABCD3.SA", "^BVSP"] and fake.request.bindings == {"ABCD3.SA": {"isin": "BR1"}}
    assert str(fake.request.start) == "2010-01-01" and str(fake.request.end) == "2026-11-25"
    folder = tmp_path / "data/research/precos_yahoo_20261126"
    fontes = pl.read_csv(folder / "fontes.csv")
    assert fontes.rows() == [("ABCD3.SA", "observed", "data/research/precos_yahoo_20261126/workspace/yahoo/k/s", "h", "t"),
                             ("^BVSP", "provider_query_rejected", None, None, None)]
    assert pl.read_parquet(folder / "precos.parquet")["volume"].dtype == pl.Int64
    assert out["fim"] == "2026-11-25" and out["linhas"] == 1


def test_vista_blanks_other_market_lines_of_a_wrong_length(tmp_path):
    import zipfile

    from conftest import make_cotahist_line

    def archive(name, *lines):
        path = tmp_path / name
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("COTAHIST_A2026.TXT", "".join(lines).encode("latin1"))
        return path

    spot = make_cotahist_line(data="20261022", codneg="ABCD3")
    # The B3 line of 26/11/2026: a UTF-8 "Â" read as latin1 adds one character to a market 017 line.
    term = make_cotahist_line(data="20261022", codneg="FR0T5L", tpmerc="017", nomres="FROTA OCEANI")
    term = term[:27] + "FROTA OCEÃ\x82NI" + term[39:]
    out = market.parse_cotahist_vista(archive("a.zip", term, spot), tmp_path / "a.parquet")
    assert out["rows"] == 1 and pl.read_parquet(tmp_path / "a.parquet")["source_line"].to_list() == [2]
    assert out["other_market_lines_of_wrong_length"] == [{"linha": 1, "mercado": "017", "ticker": "FR0T5L", "pregao": "20261022", "tamanho": 246}]
    with pytest.raises(ValueError, match="245"):
        market.parse_cotahist_vista(archive("b.zip", spot[:30] + "x" + spot[30:]), tmp_path / "b.parquet")


def test_promote_tries_again_while_the_folder_is_held(tmp_path, monkeypatch):
    partial, target = tmp_path / "a.parcial", tmp_path / "a"
    partial.mkdir()
    real, calls = type(partial).rename, []

    def rename(self, other):
        calls.append(1)
        if len(calls) < 3:
            raise PermissionError("held")
        return real(self, other)

    monkeypatch.setattr(type(partial), "rename", rename)
    ms._promote(partial, target, sleep=lambda s: None)
    assert target.exists() and len(calls) == 3
    partial.mkdir()
    calls.clear()
    with pytest.raises(PermissionError):
        ms._promote(partial, tmp_path / "b", attempts=2, sleep=lambda s: None)


def test_codes_after_series_map_by_fca_cnpj_and_list_the_rest_with_a_cause():
    traded = pl.DataFrame({"code": ["DUPL", "FASA", "FICT", "MULT", "NOCV", "ZZZZ"],
                           "tickers": [["DUPL3"], ["FASA3"], ["FICT3"], ["MULT3"], ["NOCV3"], ["ZZZZ34"]],
                           "primeiro_pregao": ["2026-10-02"] * 6, "ultimo_pregao": ["2026-11-25"] * 6})
    declared = pl.DataFrame({"code": ["DUPL", "DUPL", "FASA", "FICT", "MULT", "NOCV"],
                             "cnpj_digitos": ["111", "222", "359", "359", "333", "444"]})
    companies = pl.DataFrame({"cnpj_digitos": ["111", "222", "359", "333", "333"],
                              "company_id": ["BR_CVM_000001", "BR_CVM_000002", "BR_CVM_015423", "BR_CVM_000010", "BR_CVM_000011"],
                              "situacao": ["ATIVO", "ATIVO", "ATIVO", "CANCELADA", "ATIVO"]})
    company_of, added, left_out = ms.codes_after_series(traded, declared, companies)
    assert company_of == {"FASA": "BR_CVM_015423", "FICT": "BR_CVM_015423", "MULT": "BR_CVM_000011"}
    assert [(a["code"], a["cnpj"], a["motivo"] == ms.ADDED_REASON) for a in added] == [("FASA", "359", True), ("FICT", "359", True), ("MULT", "333", True)]
    assert [(r["code"], r["causa"]) for r in left_out] == [("DUPL", "codigo_declarado_por_mais_de_um_cnpj_no_fca"), ("NOCV", "cnpj_sem_codigo_cvm_no_cadastro"),
                                                           ("ZZZZ", "codigo_sem_cnpj_no_fca")]


def events_setup(tmp_path, with_fca=True):
    """A formation whose reference series ends on 01/10/2026: ATOM (015423, which trades as FICT and then FASA after it) and ABCD; a COTAHIST vintage;
    a CVM vintage with the FCA and the registry."""
    import zipfile

    research = tmp_path / "data/research"
    series_path = research / "serie/series_b3.parquet"
    series_path.parent.mkdir(parents=True)
    pl.DataFrame({"company_id": ["BR_CVM_015423", "BR_CVM_015423", "BR_CVM_000100"], "date": [date(2024, 12, 18), date(2026, 10, 1), date(2026, 10, 1)],
                  "source_ticker": ["ATOM3", "ATOM3", "ABCD3"], "provider_symbol": ["ATOM3.B3", "ATOM3.B3", "ABCD3.B3"]}).write_parquet(series_path)
    config = tmp_path / "cfg/formacao.json"
    config.parent.mkdir()
    config.write_text(json.dumps({"inputs": {"signal_reference_series": ["../data/research/serie/series_b3.parquet"]}}))
    vintage = research / "cotahist_b3_20261207"
    (vintage / "vista").mkdir(parents=True)
    (vintage / "manifest.json").write_text(json.dumps({"ano": 2026, "vista": {"arquivo": "vista/COTAHIST_VISTA_2026.parquet"}}))
    rows = [("ATOM3", "2026-10-01", "02", "ATOMPAR"), ("ABCD3", "2026-10-01", "02", "ABCD"), ("ABCD3", "2026-11-20", "02", "ABCD"),
            ("FICT3", "2026-10-05", "02", "FICTOR"), ("FASA3", "2026-11-24", "02", "FICTOR ALIM"), ("ZZZZ34", "2026-11-24", "02", "ZZZZ DRN"),
            ("OPCX3", "2026-11-24", "96", "FRAC")]  # BDI 96 is outside BDI v1
    pl.DataFrame({"ticker": [r[0] for r in rows], "date": [r[1] for r in rows], "market_type_code": ["010"] * len(rows), "bdi_code": [r[2] for r in rows],
                  "source_line": list(range(len(rows))), "short_name": [r[3] for r in rows]}).write_parquet(vintage / "vista/COTAHIST_VISTA_2026.parquet")
    cvm = tmp_path / "data/raw/safras/20261207"
    (cvm / "cad").mkdir(parents=True)
    (cvm / "manifest.json").write_text("{}")
    (cvm / "cad/cad_cia_aberta.csv").write_bytes("CNPJ_CIA;DENOM_SOCIAL;CD_CVM;DT_INI_SIT;SIT\n00.359.742/0001-08;FICTOR ALIMENTOS S.A.;15423;1996-02-28;ATIVO\n".encode("latin1"))
    if with_fca:
        (cvm / "fca").mkdir()
        body = "CNPJ_Companhia;Valor_Mobiliario;Codigo_Negociacao\n00.359.742/0001-08;Ações Ordinárias;FASA3\n00.359.742/0001-08;Ações Ordinárias;FICT3\n"
        with zipfile.ZipFile(cvm / "fca/fca_cia_aberta_2026.zip", "w") as z:
            z.writestr("fca_cia_aberta_valor_mobiliario_2026.csv", body.encode("latin1"))
    return config.relative_to(tmp_path), series_path


def test_renew_events_queries_the_codes_traded_after_the_series(tmp_path, monkeypatch):
    from marketdata.sources.b3 import listed_companies

    config, series_path = events_setup(tmp_path)
    seen = {}

    def collect(folder, company_of, names, last, **kwargs):
        seen.update(company_of=company_of, names=names, last=last)
        return {"cash_events": 0}

    monkeypatch.setattr(listed_companies, "collect_to_folder", collect)
    out = ms.renew_events(tmp_path, date(2026, 12, 7), config=config)
    old, _ = ms.issuer_codes([pl.read_parquet(series_path)])
    assert old == {"ATOM": "BR_CVM_015423", "ABCD": "BR_CVM_000100"}
    assert seen["company_of"] == old | {"FASA": "BR_CVM_015423", "FICT": "BR_CVM_015423"}
    assert seen["last"]["FASA"] == "FICTOR ALIM" and seen["last"]["ATOM"] == "ATOMPAR" and "OPCX" not in seen["company_of"]
    assert out["codigos_acrescentados"] == ["FASA", "FICT"] and out["codigos_sem_companhia"] == ["ZZZZ"] and out["codigos_das_series"] == 2
    pedido = json.loads((tmp_path / "data/research/eventos_b3_20261207/pedido.json").read_text(encoding="utf8"))
    assert pedido["origem_do_codigo"] == {"ABCD": "series", "ATOM": "series", "FASA": "negociado_depois_das_series", "FICT": "negociado_depois_das_series"}
    after = pedido["depois_das_series"]
    assert after["fim_das_series"] == "2026-10-01" and after["fca"] == ["data/raw/safras/20261207/fca/fca_cia_aberta_2026.zip"]
    assert [(a["code"], a["companhia"], a["tickers"]) for a in after["acrescentados"]] == [("FASA", "BR_CVM_015423", ["FASA3"]), ("FICT", "BR_CVM_015423", ["FICT3"])]
    assert [(r["code"], r["causa"]) for r in after["sem_companhia"]] == [("ZZZZ", "codigo_sem_cnpj_no_fca")]


def test_renew_events_stops_without_an_fca(tmp_path):
    config, _ = events_setup(tmp_path, with_fca=False)
    with pytest.raises(FileNotFoundError, match="FCA"):
        ms.renew_events(tmp_path, date(2026, 12, 7), config=config)
    assert not (tmp_path / "data/research/eventos_b3_20261207.parcial").exists()
