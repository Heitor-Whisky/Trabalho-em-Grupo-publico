"""Mede sobre a formação da v17 a regra "B3 em todo mês completo" do momento e dos betas (24/12/2026).

    python -P versionado/audits/sinais_b3_20261224/medir.py <series_b3.parquet> <pasta nova>

Três formações dos sinais, com os mesmos preços, janelas e fatores da v17: ``v17`` (a chave desligada e as séries que ela leu, que têm de devolver as colunas
publicadas), ``series`` (a regra antiga com as séries canônicas) e ``regra`` (as séries canônicas com ``b3_complete_months``). A conferência é a do passo da
cadeia (marketdata/cadeia_base/sinais.py), que recalcula o momento completo direto da série. Cerca de 3 minutos e 5 GB.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.cadeia_base import retornos, sinais
from marketdata.services import market_signals
from marketdata.services.formation_panel import capitalization_columns, load_signal_reference_series, market_calendar, with_supplementary
from marketdata.utils.paths import localizar

ROOT = Path(__file__).resolve().parents[3]
FORMATION = ROOT / "versionado/audits/formacao_v17_20261030"
BASE = ROOT / "versionado/exports/mestrado_didatico_v17_20261030/base_principal.parquet"
LIMITS = {"mom_12_1": (.0001, .01, .05), "beta_capm": (.01, .05, .2), "beta_ff3_mkt": (.01, .05, .2)}


def formations(series: Path) -> tuple:
    cfg = json.loads((FORMATION / "formacao_v17.json").read_text("utf8"))
    inputs, options = cfg["inputs"], cfg["market_signals"]
    path = lambda p: localizar((FORMATION / p).resolve())
    published = pl.read_parquet(FORMATION / "resultado/painel_formacao.parquet")
    signal = [n for n in published.columns if n in {*market_signals.COLUMNS, *market_signals.EVENT_COLUMNS, *market_signals.COMPOUND_COLUMNS, *sinais.SIGNAL_COLUMNS, "market_value_reference"}]
    prices = pl.read_parquet(path(inputs["prices"])).filter(pl.col("provider_symbol") != cfg["benchmark_symbol"])
    prices = with_supplementary(prices, pl.read_parquet(path(inputs["supplementary_prices"])), market_calendar(prices, cfg["minimum_symbols_per_day"]))
    trades = pl.read_parquet(path(inputs["liquidity_volumes"]), columns=["provider_symbol", "date", "quantity"]).filter(pl.col("quantity") > 0).select("provider_symbol", "date")
    common = dict(successions=pl.read_csv(path(inputs["liquidity_successions"]), infer_schema_length=0), trades=trades)
    capitalization = pl.read_parquet(path(inputs["market_capitalization"]), columns=capitalization_columns(options))
    factors = market_signals.load_factors(path(inputs["market_factors"]))
    rule = json.loads(json.dumps(options))
    rule["event_corrections"][sinais.OPTION] = True
    old, new = load_signal_reference_series([path(p) for p in inputs[sinais.SERIES]]), load_signal_reference_series([series])
    run = lambda reference, opts: market_signals.add_market_signals(published.drop(signal), prices, factors, capitalization, opts, reference=reference, **common).select(published.columns)
    return published, {"v17": run(old, options), "series": run(new, options), "regra": run(new, rule)}, old, new


def far(a: pl.DataFrame, b: pl.DataFrame) -> dict:
    j = a.join(b, on=sinais.KEY, suffix="_b")
    out = {}
    for name, limits in LIMITS.items():
        apart = (j[name + "_b"] - j[name]).abs()
        out[name] = {f"acima_de_{x}": int((apart > x).sum()) for x in limits} | {"ganham": int((j[name].is_null() & j[name + "_b"].is_not_null()).sum()), "perdem": int((j[name].is_not_null() & j[name + "_b"].is_null()).sum())}
    return out


def main(series: Path, target: Path) -> None:
    target.mkdir(parents=True)
    published, runs, old, new = formations(series)
    close = lambda n: published[n].is_null().equals(runs["v17"][n].is_null()) and ((published[n] - runs["v17"][n]).abs().max() or 0) < 1e-12 if published.schema[n] == pl.Float64 else published[n].equals(runs["v17"][n])
    checked, _, moved = sinais.compare_formation(runs["v17"], runs["regra"], new)
    base = retornos._keyed(pl.read_parquet(BASE)).select(sinais.KEY)
    keyed = {n: retornos._keyed(f) for n, f in runs.items()}
    main_rows = {n: f.join(base, on=sinais.KEY, how="semi") for n, f in keyed.items()}
    symbols = published["provider_symbol"].drop_nulls().unique().to_list()
    summary = {"linhas_com_papel": published["provider_symbol"].is_not_null().sum(), "colunas_da_v17_que_nao_voltam": [n for n in published.columns if not close(n)],
               "meses_que_a_serie_nova_perde": sinais.lost_months(old, new, symbols).height, "conferencia": checked,
               "rotulo_do_momento": {str(k): n for k, n in runs["regra"].filter(pl.col("provider_symbol").is_not_null()).group_by("mom_adjustment").len().sort("mom_adjustment").iter_rows()},
               "formacao": {"so_as_series": far(keyed["v17"], keyed["series"]), "so_a_regra": far(keyed["series"], keyed["regra"]), "as_duas": far(keyed["v17"], keyed["regra"])},
               "base_principal": {"linhas": base.height, "as_duas": far(main_rows["v17"], main_rows["regra"])},
               "signal_adjusted": {n: int(f["signal_adjusted"].sum()) for n, f in runs.items()}}
    (target / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    names = published.with_columns(pl.col("formation_date").cast(pl.String)).select(*sinais.KEY, "ticker")
    listed = moved.filter(((pl.col("depois") - pl.col("antes")).abs() > pl.when(pl.col("medida") == "mom_12_1").then(.01).otherwise(.05)) | pl.col("antes").is_null() | pl.col("depois").is_null())
    listed.filter(pl.col("medida").is_in(["mom_12_1", "beta_capm"])).join(names, on=sinais.KEY, how="left").with_columns(pl.col("antes", "depois").round(6)).write_csv(target / "sinais_que_mudam.csv")
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
