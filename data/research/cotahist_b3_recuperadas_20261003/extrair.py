"""Cotações diárias da B3 (COTAHIST 2010-2026) dos papéis das 58 companhias recuperadas na round14 (etapa 7c da base v9).

Executar da raiz: python data/research/cotahist_b3_recuperadas_20261003/extrair.py
Mesmo procedimento de data/research/cotahist_b3_20261002/extrair.py (mesmas ZIPs anuais, mercado à vista 010, uma linha
por ticker e pregão), com três diferenças, todas restritas às recuperadas:
- tickers: os das janelas revisadas da round14 (intervalos_revisados.parquet) das 58 companhias, nenhum deles entre os
  465 da extração da v8, e só os pares (ticker, ISIN) dessas janelas;
- códigos BDI: a política de preços v2 desta pasta (politica_precos_v2.json), que aceita o BDI 58 como o mesmo papel,
  com alerta, por decisão do pesquisador (03/10/2026), só para as recuperadas. As 277 continuam com a política do round5;
- os pregões isolados de preço incompatível descartados das janelas na round14 (Tecblu TENE7 e Wetzel MWET3) ficam fora,
  pela mesma regra (universe_review.isolated_prints sobre as cotações fora das janelas originais da aba Tickers).
Sem recorte de datas: os pregões de 2010 (primeiro ano de liquidez) e de 2026 entram, como na v8.
Saídas: politica_precos_v2.json, anos/COTAHIST_<ano>.parquet, cotacoes.parquet (com bdi_alert = BDI 58),
pregoes_descartados.csv e manifest.json.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.services.universe_review import SAME_SECURITY_BDI, isolated_prints
from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
FOLDERS = [ROOT / "data/raw/b3/cotahist", ROOT / "data/research/round3/raw"]
ROUND14 = ROOT / "data/research/round14"
V8_QUOTES = ROOT / "data/research/cotahist_b3_20261002/cotacoes.parquet"
POLICY_V1 = ROOT / "data/research/round5/research_policy_v1.json"
RECOVERED = "recovered_round14_boundary_review"
EXPECTED_DROPPED = {("TENE7", "2017-02-08"), ("MWET3", "2016-09-26"), ("MWET3", "2016-09-27")}  # round14/LEIA_ME.md


def policy_v2():
    policy = json.loads(POLICY_V1.read_text("utf8"))["price_policy"]
    policy["bdi"]["58"] = dict(policy["bdi"]["58"], decision="allow_with_alert", scope="recovered_round14_tickers_only",
                               reason="Mesmo ticker, ISIN e espécie, com preços contínuos: tratado como o mesmo papel, com alerta "
                                      "(decisão do pesquisador em 03/10/2026; data/research/round14/LEIA_ME.md). Só para os papéis "
                                      "das 58 companhias recuperadas; as 277 seguem a política v1 do round5.")
    policy["version"] = "price_policy_v2_20261003"
    policy["base"] = {"file": str(POLICY_V1.relative_to(ROOT)), "sha256": compute_file_sha256(POLICY_V1)}
    (O / "politica_precos_v2.json").write_text(json.dumps(policy, ensure_ascii=False, indent=2), "utf8")
    return policy


def main():
    policy = policy_v2()
    allowed_bdi = sorted(k for k, v in policy["bdi"].items() if v.get("decision") in ("allow", "allow_with_alert"))
    alert_bdi = sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow_with_alert")
    assert allowed_bdi == sorted(SAME_SECURITY_BDI) and alert_bdi == ["58"], (allowed_bdi, alert_bdi)
    sel = pl.read_parquet(ROUND14 / "selecao_335.parquet")
    ids58 = sel.filter(pl.col("reasons").list.contains(RECOVERED))["company_id"].to_list()
    windows = pl.read_parquet(ROUND14 / "intervalos_revisados.parquet").filter(pl.col("company_id").is_in(ids58))
    keys = windows.select("company_id", "ticker", "isin").unique()
    tickers = sorted(set(keys["ticker"].to_list()))
    v8_tickers = set(pl.read_parquet(V8_QUOTES, columns=["ticker"])["ticker"].unique().to_list())
    assert len(ids58) == 58 and not set(tickers) & v8_tickers, "ticker das recuperadas já está na extração da v8"
    assert keys.group_by("ticker", "isin").agg(pl.col("company_id").n_unique()).filter(pl.col("company_id") > 1).height == 0
    (O / "anos").mkdir(exist_ok=True)
    files, parts = {}, []
    for year in range(2010, 2027):
        source = next((f / f"COTAHIST_A{year}.ZIP" for f in FOLDERS if (f / f"COTAHIST_A{year}.ZIP").exists()), None)
        if source is None:
            raise FileNotFoundError(f"COTAHIST_A{year}.ZIP")
        target = O / "anos" / f"COTAHIST_{year}.parquet"
        if not target.exists():
            CotahistParser().parse_to_parquet(source, target, tickers=tickers)
        files[str(source.relative_to(ROOT))] = compute_file_sha256(source)
        parts.append(pl.scan_parquet(target))
        print(year, "ok", flush=True)
    v8_manifest = json.loads((V8_QUOTES.parent / "manifest.json").read_text("utf8"))["source_files_sha256"]
    assert all(v8_manifest.get(k, v) == v for k, v in files.items()), "ZIP da COTAHIST diferente da usada na v8"
    quotes = (pl.concat(parts, how="diagonal_relaxed")
              .filter(pl.col("market_type_code").cast(pl.String).str.zfill(3).is_in(policy["markets"])
                      & pl.col("bdi_code").cast(pl.String).is_in(allowed_bdi))
              .join(keys.select("ticker", "isin").lazy(), on=["ticker", "isin"], how="semi")
              .collect())
    # Isolated prints outside the original sheet windows (the round14 rule), dropped as in the revised windows.
    sys.path.insert(0, str(ROUND14))
    import reavaliar_60 as R
    sheet = R.load_sheet(set(ids58))
    marked = R.inside(R.keyed(quotes.select("ticker", "isin", pl.col("date").str.slice(0, 10).str.to_date().alias("date"),
                                            pl.col("close_per_unit").alias("close"), "source_line"), sheet), sheet)
    odd = isolated_prints(marked.select("company_id", "ticker", "isin", "date", "close"), keys=("company_id", "ticker", "isin"))
    odd = odd.join(marked.filter(~pl.col("inside")).select("company_id", "ticker", "isin", "date").unique(),
                   on=["company_id", "ticker", "isin", "date"], how="semi")
    dropped = {(t, str(d)) for t, d in odd.select("ticker", "date").iter_rows()}
    assert dropped == EXPECTED_DROPPED, dropped
    odd_keys = odd.select("ticker", "isin", pl.col("date").cast(pl.String))
    removed = quotes.join(odd_keys, on=["ticker", "isin", "date"], how="semi")
    quotes = quotes.join(odd_keys, on=["ticker", "isin", "date"], how="anti")
    dup = quotes.group_by("ticker", "date").len().filter(pl.col("len") > 1)
    quotes = (quotes.sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True)
              .with_columns(pl.col("bdi_code").cast(pl.String).is_in(alert_bdi).alias("bdi_alert")))
    quotes.write_parquet(O / "cotacoes.parquet", compression="zstd")
    removed.select("ticker", "isin", "date", "bdi_code", "close_per_unit", "trades_count", "volume").write_csv(O / "pregoes_descartados.csv")
    manifest = {"source_files_sha256": files, "policy": {"file": "politica_precos_v2.json", "sha256": compute_file_sha256(O / "politica_precos_v2.json")},
                "inputs_sha256": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in
                                  [ROUND14 / "selecao_335.parquet", ROUND14 / "intervalos_revisados.parquet", V8_QUOTES]},
                "companies": len(ids58), "tickers_requested": len(tickers), "tickers_found": quotes["ticker"].n_unique(),
                "rows": quotes.height, "first": str(quotes["date"].min()), "last": str(quotes["date"].max()),
                "rows_by_bdi": {r["bdi_code"]: r["len"] for r in quotes.group_by("bdi_code").len().sort("bdi_code").iter_rows(named=True)},
                "rows_by_year": {r["y"]: r["len"] for r in quotes.group_by(pl.col("date").str.slice(0, 4).alias("y")).len().sort("y").iter_rows(named=True)},
                "bdi_alert_rows_by_ticker": {r["ticker"]: r["len"] for r in quotes.filter(pl.col("bdi_alert")).group_by("ticker").len().sort("ticker").iter_rows(named=True)},
                "isolated_prints_dropped": sorted(f"{t} {d}" for t, d in dropped), "ticker_days_with_more_than_one_record": dup.height,
                "markets": policy["markets"], "allowed_bdi": allowed_bdi, "alert_bdi": alert_bdi,
                "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("source_files_sha256", "bdi_alert_rows_by_ticker", "inputs_sha256")},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
