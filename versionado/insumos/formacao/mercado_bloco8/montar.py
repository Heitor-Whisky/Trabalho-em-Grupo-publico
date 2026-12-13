"""Bloco 8, etapa 8.5: os insumos de mercado da formação viva, por emenda (marketdata/live/market.py, decisão do pesquisador de 26/11/2026:
congelar e emendar). O arquivo da v17 vem primeiro, sem mudança, e a extensão de 02/10 a 25/11/2026 vem das safras de 26/11/2026.

Executar da raiz: python data/research/mercado_vivo_bloco8_20261126/montar.py
Insumos estendidos (o resto da formação v17 fica como está, e a configuração viva aponta os demais):
- precos.parquet: os preços do Yahoo da v12 (precos_yahoo_v12_20261017) mais a extensão das capturas de precos_yahoo_20261126;
- volumes_liquidez.parquet: os volumes da v16 mais o COTAHIST à vista (BDI v2) da safra cotahist_b3_20261126;
- series/<origem>.parquet: as cinco séries de referência B3 com receita (as três sem papel vivo ficam como estão), com os eventos de
  eventos_b3_20261126 e, nas origens da v15, os eventos documentados;
- series_b3_formacao.parquet: os preços suplementares da v16, mais a projeção das séries estendidas;
- fontes_extensao.csv: a captura de cada símbolo do Yahoo estendido. O fontes.csv da formação é o da v12, sem mudança, porque tem uma linha
  por símbolo; as colunas entry_snapshot e exit_snapshot de uma ponta depois de 01/10 citam a captura antiga, e a certa está aqui.
O CDI é o da safra cdi_bcb_20261126 inteiro (igual ao da v17 até 01/10, sobreposicao.json). O NEFIN não mudou (termina em 08/09/2026).
Saídas: os arquivos acima, relatorio.json (os relatórios de cada extensão: a fila de curadoria do mercado) e manifest.json (sha256 das
fontes e das saídas). Uma saída existente diferente do recalculado para a execução.
"""
import json
import os
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from marketdata.live import market
from marketdata.live.market_sources import vintage_vista
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
R = ROOT / "data/research"
FORMATION = ROOT / "data/audits/formacao_v17_20261030/formacao_v17.json"
COTAHIST = R / "cotahist_b3_20261126"
EVENTS = R / "eventos_b3_20261126"
YAHOO = R / "precos_yahoo_20261126"
DOCUMENTED = R / "eventos_documentados_v15_20261024/eventos_documentados.csv"
CUT = date(2026, 10, 1)
# origem da série de referência: (BDI, BDI com alerta, eventos documentados da v15); None: origem sem papel vivo (prova_extensao.py)
ORIGINS = {
    "serie_b3_v15_20261024/serie_b3_20261002": (market.BDI_V1, (), True),
    "serie_b3_recuperadas_20261003": (market.BDI_V1, ("58",), False),
    "serie_b3_v15_20261024/serie_b3_v11_20261004": (market.BDI_V1, (), True),
    "serie_b3_sucessoes_v11_20261004": (market.BDI_V1, ("58",), False),
    "serie_b3_fictor_v11_20261004": None,
    "serie_b3_smiles_v11_2_20261005": None,
    "serie_b3_v15_20261024/serie_b3_v12_20261017": (market.BDI_V1, (), True),
    "serie_b3_v12_1_20261017": None,
}


def path_of(value: str) -> Path:
    return Path(os.path.normpath(os.path.join(str(FORMATION.parent), value)))


def origin_name(path: str) -> str:
    return path.split("/research/")[1].rsplit("/", 1)[0]


def write(frame: pl.DataFrame, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        old = pl.read_parquet(path) if path.suffix == ".parquet" else pl.read_csv(path, infer_schema_length=0)
        new = frame if path.suffix == ".parquet" else frame.cast(pl.String)
        if not old.equals(new):
            raise SystemExit(f"{path.name} existente difere do recalculado")
        return
    if path.suffix == ".parquet":
        frame.write_parquet(path, compression="zstd")
    else:
        frame.write_csv(path)


def main():
    cfg = json.loads(FORMATION.read_text("utf8"))["inputs"]
    end = date.fromisoformat(json.loads((COTAHIST / "manifest.json").read_text("utf8"))["vista"]["ultimo_pregao"])
    vista = vintage_vista(ROOT, COTAHIST)
    report, outputs, sources = {"corte": CUT.isoformat(), "fim": end.isoformat()}, {}, {}

    prices = pl.read_parquet(path_of(cfg["prices"]))
    observed = pl.read_csv(YAHOO / "fontes.csv", infer_schema_length=0).filter(pl.col("status") == "observed")
    captures = {s: ROOT / Path(p.replace("\\", "/")) / "chart.json" for s, p in observed.select("provider_symbol", "snapshot").iter_rows()}
    captures = {s: p for s, p in captures.items() if s in set(prices["provider_symbol"])}
    tail, report["yahoo"] = market.extend_yahoo(prices, captures, CUT, end)
    outputs["precos.parquet"] = market.splice(prices, tail)
    extended = sorted(set(tail["provider_symbol"]))
    outputs["fontes_extensao.csv"] = observed.filter(pl.col("provider_symbol").is_in(extended)).select(
        "provider_symbol", pl.col("snapshot").str.replace_all(r"\\", "/"), *[c for c in ("chart_sha256", "isin") if c in observed.columns]).sort("provider_symbol")
    sources["precos"] = path_of(cfg["prices"])

    volumes = pl.read_parquet(path_of(cfg["liquidity_volumes"]))
    quotes = market.vista_quotes(vista, market.lineage_tickers(market.live_symbols(volumes, CUT)), market.BDI_V2,
                                 start=CUT - timedelta(days=market.STALE_DAYS + 31), end=end)
    tail, report["volumes"] = market.extend_volumes(volumes, quotes, CUT, end)
    outputs["volumes_liquidez.parquet"] = market.splice(volumes, tail)
    sources["volumes"] = path_of(cfg["liquidity_volumes"])

    cash_raw, stock_raw = pl.read_parquet(EVENTS / "eventos_dinheiro.parquet"), pl.read_parquet(EVENTS / "eventos_acoes.parquet")
    tails, report["series_b3"] = [], {}
    for path in cfg["signal_reference_series"]:
        origin = origin_name(path)
        spec = ORIGINS[origin]
        if spec is None:
            continue
        series = pl.read_parquet(path_of(path))
        bdi, alert, documented = spec
        quotes = market.vista_quotes(vista, market.lineage_tickers(market.live_symbols(series, CUT)), bdi, alert,
                                     start=min(CUT - timedelta(days=market.STALE_DAYS + 31), market.quotes_start(series, CUT)), end=end)
        extra = market.documented_records(DOCUMENTED, series) if documented else ((), ())
        cash, stock = market.b3_events(cash_raw, stock_raw, market.company_codes(series), *extra)
        tail, report["series_b3"][origin] = market.extend_b3_series(series, quotes, cash, stock, CUT, end)
        outputs[f"series/{origin.replace('/', '__')}.parquet"] = market.splice(series, tail)
        sources[f"serie {origin}"] = path_of(path)
        tails.append(tail)
        print(origin, report["series_b3"][origin]["extended"], "de", report["series_b3"][origin]["live"], flush=True)
    supp = pl.read_parquet(path_of(cfg["supplementary_prices"]))
    outputs["series_b3_formacao.parquet"] = market.splice(supp, pl.concat([market.project_series(t, supp) for t in tails]))
    sources["suplementares"] = path_of(cfg["supplementary_prices"])

    for name, frame in outputs.items():
        write(frame, O / name)
    sources |= {"eventos_dinheiro": EVENTS / "eventos_dinheiro.parquet", "eventos_acoes": EVENTS / "eventos_acoes.parquet", "yahoo_fontes": YAHOO / "fontes.csv",
                "documentados": DOCUMENTED, **{f"cotahist {p.name}": p for p in vista}}
    (O / "relatorio.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    manifest = {"corte": CUT.isoformat(), "fim": end.isoformat(),
                "fontes": {k: {"arquivo": p.relative_to(ROOT).as_posix(), "sha256": compute_file_sha256(p)} for k, p in sources.items()},
                "saidas": {name: {"linhas": frame.height, "linhas_depois_do_corte": frame.filter(pl.col("date") > CUT).height if "date" in frame.columns else None,
                                  "sha256": compute_file_sha256(O / name)} for name, frame in outputs.items()}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    print(json.dumps({k: (v["linhas"], v["linhas_depois_do_corte"]) for k, v in manifest["saidas"].items()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
