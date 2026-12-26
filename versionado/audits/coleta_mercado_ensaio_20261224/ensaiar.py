"""Ensaio do dia 05/01/2027 com respostas simuladas (mundo.py): os coletores, a montagem do mercado e as séries da B3, com o código do pacote.

    python versionado/audits/coleta_mercado_ensaio_20261224/ensaiar.py <raiz nova> <COTAHIST guardada> <séries que não estão no git> <cad_cia_aberta.csv> <resultado.json>
"""
import json
import os
import shutil
import sys
import time
from datetime import date
from pathlib import Path

RAIZ, COTAHIST, SERIES, CADASTRO, SAIDA = (Path(a).resolve() for a in sys.argv[1:6])
os.environ["MARKETDATA_ROOT"] = str(RAIZ)
sys.path.insert(0, str(Path(__file__).resolve().parent))
REPO = Path(__file__).resolve().parents[3]

import httpx  # noqa: E402
import polars as pl  # noqa: E402

import mundo  # noqa: E402
from marketdata.live import market, market_sources as ms, mercado_estendido, series_canonicas, sources  # noqa: E402

R = RAIZ / "data/research"
passos = {}


def passo(nome, f):
    t = time.time()
    try:
        out = {"ok": True, "resultado": f()}
    except BaseException as erro:  # noqa: BLE001  SystemExit também é resultado
        out = {"ok": False, "erro": f"{type(erro).__name__}: {erro}"[:600]}
    out["segundos"] = round(time.time() - t, 1)
    passos[nome] = out
    print(nome, json.dumps(out, ensure_ascii=False, default=str)[:900], flush=True)
    SAIDA.write_text(json.dumps(passos, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    return out


def preparar():
    for nome in ("versionado", "config"):
        mundo.ligar(REPO / nome, RAIZ / nome)
    mundo.ligar(COTAHIST / "cotahist_vista_v11_20261004", R / "cotahist_vista_v11_20261004")
    mundo.ligar(SERIES, R)
    safra = RAIZ / "data/raw/safras/20261224"
    (safra / "fca").mkdir(parents=True)
    (safra / "manifest.json").write_text("{}")
    (safra / "cad").mkdir()
    shutil.copy2(CADASTRO, safra / "cad/cad_cia_aberta.csv")
    for ano in (2025, 2026):
        shutil.copy2(REPO / f"versionado/insumos/base/fca/fca_cia_aberta_{ano}.zip", safra / "fca")
    real = pl.read_parquet(COTAHIST / "cotahist_b3_20261126/vista/COTAHIST_VISTA_2026.parquet")
    tudo = mundo.estender_vista(real)
    zips = {a: mundo.zip_cotahist(tudo.filter(pl.col("date").str.starts_with(str(a))), a) for a in (2026, 2027)}
    novo = pl.read_parquet(REPO / "versionado/research/precos_yahoo_20261126/precos.parquet")
    respostas = mundo.graficos(novo, tudo)
    # as capturas antigas só existem no PC: do que elas guardam, a coleta lê o pedido
    antigas = pl.read_csv(REPO / "versionado/research/precos_yahoo_v12_20261017/fontes.csv", infer_schema_length=0).filter(pl.col("status") == "observed")
    isin = dict(novo.group_by("provider_symbol").agg(pl.col("isin").last()).iter_rows())
    for s, p in antigas.select("provider_symbol", "snapshot").iter_rows():
        pasta = RAIZ / p.replace("\\", "/")
        pasta.mkdir(parents=True, exist_ok=True)
        (pasta / "manifest.json").write_text(json.dumps({"query": {"symbol": s, "start": "2010-01-01", "binding": {"isin": isin[s]} if isin.get(s) else {}}}))
    return zips, respostas, novo


def precos_do_bloco8(novo):
    """Os preços que a formação B leu, refeitos: a v17 até 01/10/2026 e a emenda com as capturas de 26/11/2026."""
    velho = pl.read_parquet(REPO / "versionado/research/precos_yahoo_v12_20261017/precos.parquet")
    pasta = RAIZ / "capturas_20261126"
    pasta.mkdir()
    capturas = {}
    vazio = pl.DataFrame({"date": ["2026-01-01"], "market_type_code": ["010"], "ticker": ["X"], "close_raw": [1.0], "quote_factor": [1]})
    for n, (s, r) in enumerate(mundo.graficos(novo.filter(pl.col("date") <= mundo.CORTE), vazio).items()):
        capturas[s] = pasta / f"{n}.json"
        capturas[s].write_text(json.dumps(r))
    cauda, _ = market.extend_yahoo(velho, {s: p for s, p in capturas.items() if s in set(velho["provider_symbol"])}, date(2026, 10, 1), mundo.CORTE)
    market.splice(velho, cauda).write_parquet(R / "mercado_vivo_bloco8_20261126/precos.parquet", compression="zstd")
    return {"linhas_da_emenda": cauda.height}


def formacao_b():
    cfg = json.loads((REPO / "config/mercado/rodada6.json").read_text("utf8"))
    vivo = R / "mercado_vivo_bloco8_20261126"
    series = [str(vivo / "series" / n) if "/" not in n else str(R / n) for n in cfg["series"]]
    destino = RAIZ / "formacao_b/formacao.json"
    destino.parent.mkdir()
    destino.write_text(json.dumps({"inputs": {"prices": str(vivo / "precos.parquet"), "liquidity_volumes": str(vivo / "volumes_liquidez.parquet"),
                                              "supplementary_prices": str(vivo / "series_b3_formacao.parquet"), "signal_reference_series": series}}))
    return cfg | {"formacao": str(destino)}


def cdi_da_safra(ate, falha=None):
    guardado = pl.read_parquet(REPO / "versionado/research/cdi_bcb_20261126/cdi_diario.parquet")
    return sources.renew_cdi(RAIZ, mundo.HOJE, transport=mundo.bcb(guardado, ate, falha), sleep=lambda s: None)


def main():
    zips, respostas, novo = preparar()
    hoje, sem_espera = mundo.HOJE, {"min_interval": 0, "sleep": lambda s: None}
    eventos = REPO / "versionado/research/eventos_b3_20261126"
    baixador = lambda faltam=(): mundo.Baixador(zips, faltam)
    pasta = lambda nome: R / f"{nome}_{hoje:%Y%m%d}"

    # B3
    passo("cotahist_sem_o_arquivo_de_2027", lambda: ms.renew_cotahist(RAIZ, hoje, downloader=baixador({2027})))
    real_cotahist = ms.renew_cotahist
    ms.renew_cotahist = lambda root=None, today=None, **k: real_cotahist(root, today, downloader=baixador(), **k)
    passo("b3_cai_no_meio_dos_eventos", lambda: ms.renew_b3(RAIZ, hoje, transport=mundo.b3(eventos, "PETR"), **sem_espera))
    if "No such file" in passos["b3_cai_no_meio_dos_eventos"].get("erro", ""):  # código de 24/12: a coleta procura em versionado/ as séries que estão em data/
        mundo.ligar(SERIES, RAIZ / "versionado/research")
        for velho, novo_ in json.loads((REPO / "config/insumos.json").read_text("utf8"))["movidos"].items():
            if velho.startswith("research/serie_b3") and (REPO / "versionado" / novo_).is_dir():
                mundo.ligar(REPO / "versionado" / novo_, RAIZ / "versionado" / velho)
        shutil.rmtree(pasta("cotahist_b3"))
        passo("b3_cai_no_meio_dos_eventos_com_as_series_copiadas", lambda: ms.renew_b3(RAIZ, hoje, transport=mundo.b3(eventos, "PETR"), **sem_espera))
    passo("b3_ainda_sem_os_proventos_de_dezembro", lambda: ms.renew_b3(RAIZ, hoje, transport=mundo.b3(eventos, dezembro=False), **sem_espera))
    if not passo("b3_de_novo_no_mesmo_dia", lambda: ms.renew_b3(RAIZ, hoje, transport=mundo.b3(eventos), **sem_espera))["ok"]:
        passo("eventos_a_mao", lambda: ms.renew_events(RAIZ, hoje, transport=mundo.b3(eventos), **sem_espera))

    # Yahoo
    import yfinance
    yfinance.Ticker = mundo.yahoo_falso(respostas, recusar={"PETR4.SA", "VALE3.SA"}, sem_ultimo={"WEGE3.SA"})
    passo("yahoo_na_noite_de_04_01", lambda: ms.renew_yahoo(RAIZ, mundo.FIM))
    passo("yahoo_recusa_dois_e_falta_uma_barra", lambda: ms.renew_yahoo(RAIZ, hoje))
    yfinance.Ticker = mundo.yahoo_falso(respostas)
    if not passo("yahoo_de_novo_no_mesmo_dia", lambda: ms.renew_yahoo(RAIZ, hoje))["ok"]:
        shutil.move(pasta("precos_yahoo"), RAIZ / "yahoo_incompleto")
        passo("yahoo_do_zero", lambda: ms.renew_yahoo(RAIZ, hoje))

    # CDI
    passo("cdi_cai_no_meio", lambda: cdi_da_safra(mundo.FIM, 2015))
    for nome, ate in (("cdi_sem_taxa_nenhuma_de_2027", date(2026, 12, 30)), ("cdi_com_a_taxa_de_04_01", mundo.FIM)):
        if passo(nome, lambda: cdi_da_safra(ate))["erro" if "erro" in passos[nome] else "ok"] is not True and "já existe" in passos[nome]["erro"]:
            shutil.move(pasta("cdi_bcb"), RAIZ / f"antes_de_{nome}")
            passo(nome + "_depois_de_tirar_a_pasta", lambda: cdi_da_safra(ate))

    # NEFIN
    corpo = (REPO / "versionado/research/nefin_20261018/nefin_factors.csv").read_bytes()
    passo("nefin_igual", lambda: sources.renew_nefin(RAIZ, hoje, transport=httpx.MockTransport(lambda r: httpx.Response(200, content=corpo))))
    passo("nefin_fora_do_ar", lambda: sources.renew_nefin(RAIZ, hoje, transport=httpx.MockTransport(lambda r: httpx.Response(503))))

    # montagem e séries
    passo("precos_do_bloco8", lambda: precos_do_bloco8(novo))

    def montar():
        m = mercado_estendido.build(formacao_b(), RAIZ, RAIZ / "mercado_rodada6")
        fila = pl.read_csv(RAIZ / "mercado_rodada6/fila_mercado.csv", infer_schema_length=0)
        return {"fim": m["fim"], "saidas": {n: {k: s[k] for k in ("linhas", "linhas_depois_do_corte")} for n, s in m["saidas"].items()},
                "fila": dict(fila.group_by("tipo").len().sort("tipo").iter_rows())}
    passo("mercado_estendido", montar)

    def series():
        cfg = json.loads((REPO / "config/fase_f/series_canonicas_rodada6.json").read_text("utf8"))
        series_canonicas.build(cfg, RAIZ, RAIZ / "series_b3_rodada6")
        s = pl.read_parquet(RAIZ / "series_b3_rodada6/series_b3.parquet")
        fila = pl.read_csv(RAIZ / "series_b3_rodada6/fila_series.csv", infer_schema_length=0)
        return {"simbolos": s["provider_symbol"].n_unique(), "fim": str(s["date"].max()), "fila": dict(fila.group_by("tipo").len().sort("tipo").iter_rows())}
    passo("series_canonicas", series)

    def provento():
        dia = min(d for d in mundo.pregoes() if d > mundo.PROVENTO["com"])
        s = pl.read_parquet(RAIZ / "series_b3_rodada6/series_b3.parquet").filter((pl.col("provider_symbol") == "PETR4.B3") & (pl.col("date") == dia))
        return s.select("date", "close", "cash_per_share", "ex_marks", "break_reason").to_dicts()
    passo("provento_simulado", provento)


if __name__ == "__main__":
    main()
