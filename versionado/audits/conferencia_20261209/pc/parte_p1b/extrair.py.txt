"""Cotações diárias da B3 de 2009 (COTAHIST_A2009.ZIP) no mesmo recorte de data/research/cotahist_b3_20261002: os tickers candidatos e seus
antecessores (data/audits/formacao_v6_20261002), mercado à vista e os códigos BDI permitidos pela política de preços do round5. Preços sem ajuste.
Serve à janela de onze meses das linhas de 2010-01 a 2010-11 na liquidez da classe (decisão de 10/12/2026).

Executar da raiz: python data/research/cotahist_b3_2009_20261210/extrair.py <COTAHIST_A2009.ZIP> <research_policy_v1.json>
O ZIP é dado baixado: o parser só fatia o texto do arquivo de largura fixa. A política do round5 não está versionada no repositório público e vem
do PC. Saídas: anos/COTAHIST_2009.parquet, cotacoes.parquet e manifest.json.
"""
import json
import sys
from pathlib import Path

import polars as pl

from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent


def main(source: Path, policy_path: Path):
    cand = pl.read_csv(ROOT / "data/audits/formacao_v6_20261002/candidatos/candidatos_brutos.csv", infer_schema_length=0)
    tickers = sorted(set(cand["ticker"].to_list()))
    policy = json.loads(policy_path.read_text("utf8"))["price_policy"]
    allowed_bdi = sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow")
    (O / "anos").mkdir(exist_ok=True)
    target = O / "anos" / "COTAHIST_2009.parquet"
    if not target.exists():
        CotahistParser().parse_to_parquet(source, target, tickers=tickers)
    quotes = (pl.scan_parquet(target)
              .filter(pl.col("market_type_code").cast(pl.String).str.zfill(3).is_in(policy["markets"]) & pl.col("bdi_code").cast(pl.String).is_in(allowed_bdi))
              .collect())
    if not (str(quotes["date"].min()).startswith("2009") and str(quotes["date"].max()).startswith("2009")):
        raise SystemExit(f"{source}: datas fora de 2009 ({quotes['date'].min()} a {quotes['date'].max()})")
    dup = quotes.group_by("ticker", "date").len().filter(pl.col("len") > 1)
    quotes = quotes.sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True)
    quotes.write_parquet(O / "cotacoes.parquet", compression="zstd")
    manifest = {"source_files_sha256": {source.name: compute_file_sha256(source)}, "policy_sha256": compute_file_sha256(policy_path),
                "tickers_requested": len(tickers), "tickers_found": quotes["ticker"].n_unique(), "rows": quotes.height,
                "first": str(quotes["date"].min()), "last": str(quotes["date"].max()), "markets": policy["markets"], "allowed_bdi": allowed_bdi,
                "ticker_days_with_more_than_one_record": dup.height, "anos_COTAHIST_2009_parquet_bytes": target.stat().st_size}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "source_files_sha256"}, ensure_ascii=False))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
