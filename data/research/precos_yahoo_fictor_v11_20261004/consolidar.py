"""Consolida a coleta Yahoo da BR_CVM_015423 (Atom/Fictor): precos.parquet, fontes.csv, cobertura.csv, verificacao.json e
primeira_ultima_barra_novos.csv, todos SÓ com os símbolos desta coleta (a coleta consolidada da v11 não é regravada).

Executar da raiz, depois do `marketdata extract`: python data/research/precos_yahoo_fictor_v11_20261004/consolidar.py <pasta_do_snapshot>
Cópia adaptada de data/research/precos_yahoo_v11_20261004/consolidar.py. Diferenças:
- as saídas não são concatenadas com a coleta da v11 (data/research/precos_yahoo_v11_20261004/precos.parquet fica intacto); o
  script só confere que nenhum símbolo desta coleta existe lá e que o esquema das barras é o mesmo (concatenação vertical
  sem conversão);
- a conferência do calendário (market_calendar com 20 símbolos) não se aplica a 2 símbolos: confere-se, no lugar dela, que
  toda barra cai num pregão do calendário da formação v9 e que nenhuma é posterior ao corte de 01/10/2026.
Conferências gravadas em verificacao.json (e que interrompem o script se falharem): o hash de cada captura igual ao do
fontes.csv; símbolos novos; esquema igual ao da v11; barras no calendário da v9; nenhuma barra depois do corte.
"""
import hashlib
import json
import sys
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.services.extraction_service import ExtractionBundle
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V11 = ROOT / "data/research/precos_yahoo_v11_20261004"
CALENDAR_V9 = ROOT / "data/audits/formacao_v9_20261003/resultado/calendario.parquet"
COLUMNS = ["provider_symbol", "isin", "date", "open", "high", "low", "close", "adjusted_close", "adjusted_close_returned", "volume", "currency", "timezone"]
CUTOFF = date(2026, 10, 1)


def main():
    prices_v11_schema = pl.read_parquet_schema(V11 / "precos.parquet")
    symbols_v11 = set(pl.scan_parquet(V11 / "precos.parquet").select("provider_symbol").unique().collect()["provider_symbol"].to_list())
    sources_v11 = pl.read_csv(V11 / "fontes.csv", infer_schema_length=0)
    new_prices, new_sources, new_coverage, new_events = [], [], [], []
    for folder in sys.argv[1:]:
        bundle = ExtractionBundle.load(folder)
        new_prices.append(bundle.tables["prices"].select(COLUMNS))
        new_coverage.append(bundle.tables["coverage"])
        if "events" in bundle.tables and bundle.tables["events"].height:
            new_events.append(bundle.tables["events"])
        for snapshot in bundle.manifest.get("diagnostics", {}).get("snapshots", []):
            new_sources.append({"provider_symbol": snapshot["query"]["symbol"], "status": snapshot["status"], "snapshot": snapshot["path"],
                                "chart_sha256": snapshot.get("hashes", {}).get("chart.json"), "obtained_at": snapshot.get("obtained_at")})
    prices = pl.concat(new_prices, how="vertical").sort("provider_symbol", "date")
    sources = pl.DataFrame(new_sources, schema={c: pl.String for c in ["provider_symbol", "status", "snapshot", "chart_sha256", "obtained_at"]})
    if set(sources["provider_symbol"].to_list()) & set(sources_v11["provider_symbol"].to_list()) or sources["provider_symbol"].is_duplicated().any():
        raise ValueError("símbolo novo repetido ou já presente na coleta da v11")
    if set(prices["provider_symbol"].unique().to_list()) & symbols_v11:
        raise ValueError("barra nova de símbolo já presente na coleta da v11")
    if prices.schema != prices_v11_schema:
        bad = {c: (str(prices.schema[c]), str(prices_v11_schema[c])) for c in COLUMNS if prices.schema[c] != prices_v11_schema[c]}
        if set(bad) - {"volume"}:
            raise ValueError(f"esquema diferente da v11: {bad}")
        volume = prices["volume"].drop_nulls()
        if not (volume.is_finite().all() and (volume == volume.round(0)).all()):
            raise ValueError("volume não inteiro nas barras novas")
        prices = prices.with_columns(pl.col("volume").cast(prices_v11_schema["volume"]))
    prices.write_parquet(O / "precos.parquet", compression="zstd")
    sources.sort("provider_symbol").write_csv(O / "fontes.csv")
    coverage = pl.concat(new_coverage, how="diagonal_relaxed").cast(pl.String)
    coverage.write_csv(O / "cobertura.csv")
    events = pl.concat(new_events, how="diagonal_relaxed") if new_events else pl.DataFrame()
    # Checks.
    reread = pl.read_parquet(O / "precos.parquet")
    same_schema = dict(reread.schema) == dict(prices_v11_schema)
    observed = sources.filter(pl.col("status") == "observed")
    hashes_ok = all(hashlib.sha256((ROOT / p / "chart.json").read_bytes()).hexdigest() == h for p, h in observed.select("snapshot", "chart_sha256").iter_rows())
    calendar = pl.read_parquet(CALENDAR_V9).select("date")
    off_calendar = reread.join(calendar, on="date", how="anti").height
    after_cutoff = reread.filter(pl.col("date") > CUTOFF).height
    first = reread.filter(pl.col("volume") > 0).group_by("provider_symbol").agg(pl.col("date").min().alias("primeira_barra"), pl.col("date").max().alias("ultima_barra"))
    summary = {"simbolos_novos": sources.height, "novos_por_situacao": sources.group_by("status").len().sort("status").to_dicts(),
               "barras_novas": reread.height, "barras_por_simbolo": reread.group_by("provider_symbol").agg(
                   pl.len().alias("barras"), pl.col("date").min().cast(pl.String).alias("primeira"), pl.col("date").max().cast(pl.String).alias("ultima")).sort("provider_symbol").to_dicts(),
               "eventos_yahoo": events.height,
               "esquema_igual_ao_da_v11": same_schema, "capturas_novas_com_hash_conferido": hashes_ok,
               "barras_fora_do_calendario_da_formacao_v9": off_calendar, "barras_novas_depois_do_corte": after_cutoff,
               "novos_observados": sorted(observed["provider_symbol"].to_list()),
               "novos_nao_encontrados": sorted(sources.filter(pl.col("status") != "observed")["provider_symbol"].to_list()),
               "inputs_sha256": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                                 [V11 / "precos.parquet", V11 / "fontes.csv", CALENDAR_V9] + sorted(O.glob("pedido_yahoo*.json"))},
               "snapshots": sys.argv[1:], "code_sha256": compute_file_sha256(Path(__file__))}
    first.sort("provider_symbol").write_csv(O / "primeira_ultima_barra_novos.csv")
    summary["outputs_sha256"] = {p: compute_file_sha256(O / p) for p in ["precos.parquet", "fontes.csv", "cobertura.csv", "primeira_ultima_barra_novos.csv"]}
    (O / "verificacao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    if not (same_schema and hashes_ok) or off_calendar or after_cutoff:
        raise ValueError("conferência falhou: " + json.dumps({k: summary[k] for k in ["esquema_igual_ao_da_v11", "capturas_novas_com_hash_conferido",
                                                                                       "barras_fora_do_calendario_da_formacao_v9", "barras_novas_depois_do_corte"]}))
    print(json.dumps({k: v for k, v in summary.items() if k not in ("inputs_sha256", "outputs_sha256")}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
