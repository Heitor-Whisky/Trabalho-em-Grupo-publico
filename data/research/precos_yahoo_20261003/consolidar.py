"""Consolida a coleta Yahoo das recuperadas com a v6: precos.parquet, fontes.csv, cobertura.csv e verificacao.json.

Executar da raiz, depois do `marketdata extract`: python data/research/precos_yahoo_20261003/consolidar.py <pasta_do_snapshot> [...]
(uma pasta de snapshot por pedido: o principal e os complementares). Nada é baixado aqui.
Mesmas tabelas e colunas de data/research/precos_yahoo_20261002/consolidar.py. As linhas da v6
(data/research/precos_yahoo_20261002/v6) entram sem alteração, seguidas das novas; nenhum símbolo novo existe na v6.
Conferências gravadas em verificacao.json: as linhas da v6 iguais às originais; o hash de cada captura nova igual ao
do fontes.csv; o calendário de pregões (market_calendar sem o Ibovespa, 20 símbolos) com as mesmas datas da formação v8.
"""
import hashlib
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.services.extraction_service import ExtractionBundle
from marketdata.services.formation_panel import market_calendar
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V6 = ROOT / "data/research/precos_yahoo_20261002/v6"
CALENDAR_V8 = ROOT / "data/audits/formacao_v8_20261002/resultado/calendario.parquet"
COLUMNS = ["provider_symbol", "isin", "date", "open", "high", "low", "close", "adjusted_close", "adjusted_close_returned", "volume", "currency", "timezone"]


def main():
    prices_v6 = pl.read_parquet(V6 / "precos.parquet")
    sources_v6 = pl.read_csv(V6 / "fontes.csv", infer_schema_length=0)
    coverage_v6 = pl.read_csv(V6 / "cobertura.csv", infer_schema_length=0)
    new_prices, new_sources, new_coverage = [], [], []
    for folder in sys.argv[1:]:
        bundle = ExtractionBundle.load(folder)
        new_prices.append(bundle.tables["prices"].select(COLUMNS))
        new_coverage.append(bundle.tables["coverage"])
        for snapshot in bundle.manifest.get("diagnostics", {}).get("snapshots", []):
            new_sources.append({"provider_symbol": snapshot["query"]["symbol"], "status": snapshot["status"], "snapshot": snapshot["path"],
                                "chart_sha256": snapshot.get("hashes", {}).get("chart.json"), "obtained_at": snapshot.get("obtained_at")})
    prices_new = pl.concat(new_prices, how="vertical")
    sources_new = pl.DataFrame(new_sources, schema={c: pl.String for c in ["provider_symbol", "status", "snapshot", "chart_sha256", "obtained_at"]})
    if set(sources_new["provider_symbol"].to_list()) & set(sources_v6["provider_symbol"].to_list()) or sources_new["provider_symbol"].is_duplicated().any():
        raise ValueError("símbolo novo repetido ou já presente na v6")
    if prices_new.schema != prices_v6.schema:
        bad = {c: (str(prices_new.schema[c]), str(prices_v6.schema[c])) for c in COLUMNS if prices_new.schema[c] != prices_v6.schema[c]}
        if set(bad) - {"volume"}:
            raise ValueError(f"esquema diferente da v6: {bad}")
        volume = prices_new["volume"].drop_nulls()
        if not (volume.is_finite().all() and (volume == volume.round(0)).all()):
            raise ValueError("volume não inteiro nas barras novas")
        prices_new = prices_new.with_columns(pl.col("volume").cast(prices_v6.schema["volume"]))
    prices = pl.concat([prices_v6, prices_new.sort("provider_symbol", "date")], how="vertical")
    prices.write_parquet(O / "precos.parquet", compression="zstd")
    sources = pl.concat([sources_v6, sources_new.sort("provider_symbol")], how="vertical")
    sources.write_csv(O / "fontes.csv")
    coverage = pl.concat([coverage_v6, pl.concat(new_coverage, how="diagonal_relaxed").cast(pl.String)], how="diagonal_relaxed")
    coverage.write_csv(O / "cobertura.csv")
    # Checks.
    reread = pl.read_parquet(O / "precos.parquet")
    v6_equal = reread.head(prices_v6.height).equals(prices_v6)
    observed = sources_new.filter(pl.col("status") == "observed")
    hashes_ok = all(hashlib.sha256((ROOT / p / "chart.json").read_bytes()).hexdigest() == h for p, h in observed.select("snapshot", "chart_sha256").iter_rows())
    calendar = market_calendar(reread.filter(pl.col("provider_symbol") != "^BVSP"), 20)
    v8_dates = pl.read_parquet(CALENDAR_V8)["date"]
    same_dates = calendar["date"].sort().equals(v8_dates.sort())
    first = prices_new.filter(pl.col("volume") > 0).group_by("provider_symbol").agg(pl.col("date").min().alias("primeira_barra"), pl.col("date").max().alias("ultima_barra"))
    summary = {"simbolos_v6": sources_v6.height, "simbolos_novos": sources_new.height,
               "novos_por_situacao": sources_new.group_by("status").len().sort("status").to_dicts(),
               "barras_v6": prices_v6.height, "barras_novas": prices_new.height, "linhas_v6_identicas": v6_equal,
               "capturas_novas_com_hash_conferido": hashes_ok, "calendario_mesmas_datas_da_v8": same_dates, "calendario_dias": calendar.height,
               "novos_observados": sorted(observed["provider_symbol"].to_list()),
               "inputs_sha256": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [V6 / "precos.parquet", V6 / "fontes.csv", V6 / "cobertura.csv", CALENDAR_V8]},
               "snapshots": sys.argv[1:], "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "verificacao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    first.sort("provider_symbol").write_csv(O / "primeira_ultima_barra_novos.csv")
    if not (v6_equal and hashes_ok and same_dates):
        raise ValueError("conferência falhou: " + json.dumps({k: summary[k] for k in ["linhas_v6_identicas", "capturas_novas_com_hash_conferido", "calendario_mesmas_datas_da_v8"]}))
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs_sha256", "novos_observados")}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
