"""O que os avisos aos acionistas lidos em 24/12/2026 mudam nas janelas da base da v17. Não muda nada: só mede.

    python versionado/audits/avisos_ipe_20261224/medir.py <pasta das séries canônicas sem estas linhas> <pasta dos anos da COTAHIST>

1. ``eventos.csv`` (já em ``eventos_documentados.csv``): a janela que passa por um dos dias, com a conta de ``eventos_acoes_b3_20261223/medir.py``, em ``janelas.csv``;
2. ``direitos.csv``: a janela com direito de subscrição pela regra E10 (``versionado/insumos/base/reconstrucoes_subscricoes_e10.csv``), em ``direitos_janelas.csv``."""
import importlib.util
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
WINDOWS = HERE.parent / "proventos_fras_le_20261224/direitos_fora_do_e10.csv"
TICK, FLOOR_BAND, MATERIAL = .01, 1.0, 1.0  # preço mínimo da B3; banda de um tique e diferença, em pontos percentuais


def events_module():
    spec = importlib.util.spec_from_file_location("eventos_b3", HERE.parent / "eventos_acoes_b3_20261223/medir.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def last_close(quotes, ticker, ex, until):
    """Último fechamento do primeiro direito com este código: outro direito da mesma companhia tem outro ISIN."""
    bars = quotes.filter((pl.col("ticker") == ticker) & pl.col("date").is_between(pl.lit(ex), pl.lit(until))).sort("date").collect()
    if bars.is_empty():
        return None
    bars = bars.filter(pl.col("isin") == bars["isin"][0])
    return bars["close_per_unit"][-1], bars["date"][-1]


def decide(measured, difference, theoretical, other_break, floor=False):
    """A decisão da regra E10. ``measured``: todo direito da janela tem preço utilizável (``usable``); ``theoretical``: o Yahoo baixou os preços de antes do
    dia ex por um fator teórico; ``floor``: um direito no preço mínimo com um tique acima de 1 ponto. A v17 suspendeu as 35 janelas assim, também as 22 em que o Yahoo
    não ajustou (``correcoes_retorno_v17.parquet``; a coluna ``decisao`` do E10 ainda diz manter)."""
    if measured and not other_break:
        return "corrigir" if abs(difference) > MATERIAL else "manter"
    return "suspender" if theoretical or floor else "manter com alerta"


def at_floor(ratio, price, band):
    return bool(ratio and price) and price <= TICK and band > FLOOR_BAND


def usable(ratio, price, band):
    """O direito no preço mínimo só mede alguma coisa se um tique dele vale até 1 ponto do retorno: é a condição das 35 linhas ``direito_no_piso`` do E10."""
    return bool(ratio and price) and not at_floor(ratio, price, band)


def rights(series, quotes):
    read = pl.read_csv(HERE / "direitos.csv", infer_schema_length=0)
    rows = []
    for w in pl.read_csv(WINDOWS, infer_schema_length=0).iter_rows(named=True):
        bars = series.filter((pl.col("provider_symbol") == w["ticker"] + ".B3") & pl.col("date").is_between(pl.lit(w["entry_date"]).str.to_date(), pl.lit(w["exit_date"]).str.to_date())).sort("date")
        days = bars.with_columns(((pl.col("close") * pl.col("share_ratio") + pl.col("cash_per_share")) / pl.col("close").shift(1)).alias("gross"))[1:]
        alone, yahoo = 100 * (days["gross"].product() - 1), float(w["v17_pct"])
        found, value, bands = [], 0.0, []
        given = read.filter((pl.col("ticker") == w["ticker"]) & (pl.col("formation_date") == w["formation_date"])).sort("dia_ex").to_dicts()  # um ou mais direitos
        for r in given:
            ex, ratio = pl.lit(r["dia_ex"]).str.to_date(), float(r["novas_por_acao"] or 0)
            before, until_ex = bars.filter(pl.col("date") < ex)["close"][-1], days.filter(pl.col("date") < ex)["gross"].product()
            price, seen = (last_close(quotes, r["direito"], r["dia_ex"], w["exit_date"]) if r["direito"] and ratio else None) or (None, None)
            bands.append(100 * ratio * TICK / before)
            value += 100 * until_ex * ratio * (price or 0) / before
            found.append((price, seen, usable(ratio, price, bands[-1]), at_floor(ratio, price, bands[-1])))
        ex_days = [r["dia_ex"] for r in given] or [w["dia_ex"]]
        broken = days.filter(pl.col("break_reason").is_not_null() & ~pl.col("date").cast(pl.String).is_in(ex_days))["date"].to_list()
        # o bônus da VIVR3 (08/02/2024) valia um tique: não conta como outra quebra
        other = [d for d in broken if (w["ticker"], str(d)) != ("VIVR3", "2024-02-08")]
        priced = bool(found) and all(f[0] for f in found)
        value = alone + value if priced else None
        joined = lambda values: ";".join(str(v) for v in values if v is not None) or None
        rows.append({"company_id": w["company_id"], "ticker": w["ticker"], "formation_date": w["formation_date"], "dia_ex": ";".join(ex_days),
                     "novas_por_acao": joined(r["novas_por_acao"] for r in given), "direito": joined(r["direito"] for r in given),
                     "preco_do_direito": joined(f[0] for f in found), "preco_em": joined(f[1] for f in found), "v17_pct": yahoo, "sem_o_direito_pct": round(alone, 4),
                     "com_o_direito_pct": value and round(value, 4), "diferenca": value and round(value - yahoo, 4),
                     "banda_um_tique": round(sum(bands), 4) if any(bands) else None, "outra_quebra": ";".join(map(str, other)),
                     "decisao": decide(bool(found) and all(f[2] for f in found), (value or 0) - yahoo, abs(alone - yahoo) > .05, other, any(f[3] for f in found))})
    return pl.DataFrame(rows, infer_schema_length=None).sort("formation_date", "ticker")


if __name__ == "__main__":
    bars = pl.read_parquet(Path(sys.argv[1]) / "series_b3.parquet")
    module = events_module()
    windows = module.windows(module.with_events(bars, HERE / "eventos.csv"))
    windows.with_columns(pl.col("return_future_pct", "return_b3_pct", "difference").round(4)).write_csv(HERE / "janelas.csv")
    years = [str(p) for p in sorted(Path(sys.argv[2]).glob("COTAHIST_VISTA_*.parquet"))]
    table = rights(bars, pl.concat([pl.scan_parquet(p).select("ticker", "date", "isin", "close_per_unit") for p in years]))
    table.write_csv(HERE / "direitos_janelas.csv")
    print(windows)
    print(dict(table["decisao"].value_counts().iter_rows()))
