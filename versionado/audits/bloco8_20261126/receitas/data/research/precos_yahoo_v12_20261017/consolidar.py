"""Consolida a coleta Yahoo das companhias novas da v12 com a coleta consolidada da v11 (a da formação v11.2): precos.parquet,
fontes.csv, cobertura.csv, verificacao.json e primeira_ultima_barra_novos.csv.

Executar da raiz, depois do `marketdata extract`: python data/research/precos_yahoo_v12_20261017/consolidar.py <pasta_do_snapshot> [...]
(uma pasta de snapshot por pedido: o principal e os complementares). Nada é baixado aqui.
Cópia adaptada de data/research/precos_yahoo_v11_20261004/consolidar.py. A base é a coleta consolidada da v11
(data/research/precos_yahoo_v11_20261004: v6 + v9 + as 32 da v11), cujas linhas entram SEM alteração e primeiro, seguidas das
novas; nenhum símbolo novo existe na base (os já pedidos estão em pedido_ja_coletados.csv). O calendário de pregões é conferido
contra o da formação v11.2.
Conferências gravadas em verificacao.json (e que interrompem o script se falharem): as linhas da v9 iguais às originais
(precos, fontes e cobertura); o hash de cada captura nova igual ao do fontes.csv; o calendário de pregões
(market_calendar sem o Ibovespa, 20 símbolos) com as mesmas datas do calendário da formação v9; nenhuma barra depois do
corte de 01/10/2026.
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.services.extraction_service import ExtractionBundle
from marketdata.services.formation_panel import market_calendar
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V9 = ROOT / "data/research/precos_yahoo_v11_20261004"  # base consolidada (nome da variável mantido da cópia)
CALENDAR_V9 = ROOT / "data/audits/formacao_v11_2_20261005/resultado/calendario.parquet"
COLUMNS = ["provider_symbol", "isin", "date", "open", "high", "low", "close", "adjusted_close", "adjusted_close_returned", "volume", "currency", "timezone"]
CUTOFF = date(2026, 10, 1)


def main():
    prices_v9 = pl.read_parquet(V9 / "precos.parquet")
    sources_v9 = pl.read_csv(V9 / "fontes.csv", infer_schema_length=0)
    coverage_v9 = pl.read_csv(V9 / "cobertura.csv", infer_schema_length=0)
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
    if set(sources_new["provider_symbol"].to_list()) & set(sources_v9["provider_symbol"].to_list()) or sources_new["provider_symbol"].is_duplicated().any():
        raise ValueError("símbolo novo repetido ou já presente na v9")
    if set(prices_new["provider_symbol"].unique().to_list()) & set(prices_v9["provider_symbol"].unique().to_list()):
        raise ValueError("barra nova de símbolo já presente na v9")
    if prices_new.schema != prices_v9.schema:
        bad = {c: (str(prices_new.schema[c]), str(prices_v9.schema[c])) for c in COLUMNS if prices_new.schema[c] != prices_v9.schema[c]}
        if set(bad) - {"volume"}:
            raise ValueError(f"esquema diferente da v9: {bad}")
        volume = prices_new["volume"].drop_nulls()
        if not (volume.is_finite().all() and (volume == volume.round(0)).all()):
            raise ValueError("volume não inteiro nas barras novas")
        prices_new = prices_new.with_columns(pl.col("volume").cast(prices_v9.schema["volume"]))
    prices = pl.concat([prices_v9, prices_new.sort("provider_symbol", "date")], how="vertical")
    prices.write_parquet(O / "precos.parquet", compression="zstd")
    sources = pl.concat([sources_v9, sources_new.sort("provider_symbol")], how="vertical")
    sources.write_csv(O / "fontes.csv")
    coverage = pl.concat([coverage_v9, pl.concat(new_coverage, how="diagonal_relaxed").cast(pl.String)], how="diagonal_relaxed")
    coverage.write_csv(O / "cobertura.csv")
    # Checks.
    reread = pl.read_parquet(O / "precos.parquet")
    v9_equal = reread.head(prices_v9.height).equals(prices_v9) and reread.height == prices_v9.height + prices_new.height
    sources_reread = pl.read_csv(O / "fontes.csv", infer_schema_length=0)
    coverage_reread = pl.read_csv(O / "cobertura.csv", infer_schema_length=0)
    sources_v9_equal = sources_reread.head(sources_v9.height).equals(sources_v9)
    coverage_v9_equal = coverage_reread.head(coverage_v9.height).select(coverage_v9.columns).equals(coverage_v9) and coverage_reread.columns[:len(coverage_v9.columns)] == coverage_v9.columns
    observed = sources_new.filter(pl.col("status") == "observed")
    hashes_ok = all(hashlib.sha256((ROOT / p / "chart.json").read_bytes()).hexdigest() == h for p, h in observed.select("snapshot", "chart_sha256").iter_rows())
    calendar = market_calendar(reread.filter(pl.col("provider_symbol") != "^BVSP"), 20)
    v9_dates = pl.read_parquet(CALENDAR_V9)["date"]
    same_dates = calendar["date"].sort().equals(v9_dates.sort())
    after_cutoff = prices_new.filter(pl.col("date") > CUTOFF).height
    first = prices_new.filter(pl.col("volume") > 0).group_by("provider_symbol").agg(pl.col("date").min().alias("primeira_barra"), pl.col("date").max().alias("ultima_barra"))
    summary = {"simbolos_v9": sources_v9.height, "simbolos_novos": sources_new.height,
               "novos_por_situacao": sources_new.group_by("status").len().sort("status").to_dicts(),
               "barras_v9": prices_v9.height, "barras_novas": prices_new.height, "linhas_v9_identicas": v9_equal,
               "fontes_v9_identicas": sources_v9_equal, "cobertura_v9_identica": coverage_v9_equal,
               "capturas_novas_com_hash_conferido": hashes_ok, "calendario_mesmas_datas_da_formacao_v9": same_dates, "calendario_dias": calendar.height,
               "barras_novas_depois_do_corte": after_cutoff,
               "novos_observados": sorted(observed["provider_symbol"].to_list()),
               "novos_nao_encontrados": sorted(sources_new.filter(pl.col("status") != "observed")["provider_symbol"].to_list()),
               "inputs_sha256": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                                 [V9 / "precos.parquet", V9 / "fontes.csv", V9 / "cobertura.csv", CALENDAR_V9] + sorted(O.glob("pedido_yahoo*.json"))},
               "snapshots": sys.argv[1:], "code_sha256": compute_file_sha256(Path(__file__))}
    first.sort("provider_symbol").write_csv(O / "primeira_ultima_barra_novos.csv")
    summary["outputs_sha256"] = {p: compute_file_sha256(O / p) for p in ["precos.parquet", "fontes.csv", "cobertura.csv", "primeira_ultima_barra_novos.csv"]}
    (O / "verificacao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    checks = ["linhas_v9_identicas", "fontes_v9_identicas", "cobertura_v9_identica", "capturas_novas_com_hash_conferido", "calendario_mesmas_datas_da_formacao_v9"]
    if not all(summary[k] for k in checks) or after_cutoff:
        raise ValueError("conferência falhou: " + json.dumps({k: summary[k] for k in checks + ["barras_novas_depois_do_corte"]}))
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs_sha256", "outputs_sha256")}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
